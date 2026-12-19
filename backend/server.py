from dotenv import load_dotenv
from pathlib import Path
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

import os
import io
import uuid
import random
import logging
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Literal

import jwt
import bcrypt
import secrets
import hashlib
import requests
import pandas as pd
from permissions import level, matrix_for, ROLE_LABELS, SANTRI_BASIC_FIELDS
from fastapi import FastAPI, APIRouter, HTTPException, Depends, Request, UploadFile, File, Form, Response
from fastapi.responses import StreamingResponse
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field, EmailStr, ConfigDict

# reportlab imports
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage

# Twilio client (graceful import)
try:
    from twilio.rest import Client as TwilioClient
except Exception:
    TwilioClient = None

# ---------- Emergent Object Storage ----------
STORAGE_BASE = (os.environ.get("INTEGRATION_PROXY_URL") or "").strip() or "https://integrations.emergentagent.com"
STORAGE_URL = STORAGE_BASE.rstrip("/") + "/objstore/api/v1/storage"
EMERGENT_KEY = os.environ.get("EMERGENT_LLM_KEY", "").strip()
APP_PREFIX = "pesantren-alhikmah"
_storage_key: Optional[str] = None
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "").rstrip("/")

def init_storage(force: bool = False):
    global _storage_key
    if _storage_key and not force:
        return _storage_key
    if not EMERGENT_KEY:
        return None
    try:
        r = requests.post(f"{STORAGE_URL}/init", json={"emergent_key": EMERGENT_KEY}, timeout=30)
        r.raise_for_status()
        _storage_key = r.json()["storage_key"]
        return _storage_key
    except Exception as e:
        logger.warning(f"Storage init gagal: {e}")
        return None

def put_object(path: str, data: bytes, content_type: str) -> dict:
    key = init_storage()
    if not key:
        raise HTTPException(500, "Storage tidak tersedia")
    r = requests.put(
        f"{STORAGE_URL}/objects/{path}",
        headers={"X-Storage-Key": key, "Content-Type": content_type},
        data=data, timeout=120,
    )
    if r.status_code in (401, 403, 404):
        # try refreshing key once
        key = init_storage(force=True)
        r = requests.put(
            f"{STORAGE_URL}/objects/{path}",
            headers={"X-Storage-Key": key, "Content-Type": content_type},
            data=data, timeout=120,
        )
    r.raise_for_status()
    return r.json()

def get_object(path: str) -> tuple:
    key = init_storage()
    if not key:
        raise HTTPException(500, "Storage tidak tersedia")
    r = requests.get(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": key}, timeout=60)
    if r.status_code in (401, 403, 404):
        key = init_storage(force=True)
        r = requests.get(f"{STORAGE_URL}/objects/{path}", headers={"X-Storage-Key": key}, timeout=60)
    r.raise_for_status()
    return r.content, r.headers.get("Content-Type", "application/octet-stream")

async def create_media_token(storage_path: str, content_type: str, ttl_seconds: int = 60*60*24*30) -> str:
    """Register a media token so the file can be served publicly via /api/media/{token}."""
    token = secrets.token_urlsafe(24)
    await db.media_tokens.insert_one({
        "token": token, "storage_path": storage_path, "content_type": content_type,
        "created_at": now_utc().isoformat(),
        "expires_at": (now_utc() + timedelta(seconds=ttl_seconds)).isoformat(),
    })
    return token

def public_media_url(token: str) -> str:
    base = PUBLIC_BASE_URL or ""
    return f"{base}/api/media/{token}"

# ---------- DB ----------
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# ---------- App ----------
app = FastAPI(title="Portal Pesantren API")
api = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("pesantren")

JWT_SECRET = os.environ.get("JWT_SECRET", "")
JWT_ALG = "HS256"
WEAK_DEFAULT_PASSWORDS = {"admin123", "lembaga123", "wali123", "password", "12345678"}

def _strong_secret(v: str) -> bool:
    return len(v) >= 32 and "default" not in v.lower() and "change-in-production" not in v.lower() and "d3f4ult" not in v.lower()

def _strong_password(v: str) -> bool:
    return len(v) >= 12 and v.lower() not in WEAK_DEFAULT_PASSWORDS

async def init_jwt_secret():
    global JWT_SECRET
    if _strong_secret(JWT_SECRET):
        return
    doc = await db.app_config.find_one({"_id": "jwt_secret"})
    if not doc:
        await db.app_config.update_one({"_id": "jwt_secret"}, {"$setOnInsert": {"value": secrets.token_urlsafe(64)}}, upsert=True)
        doc = await db.app_config.find_one({"_id": "jwt_secret"})
    JWT_SECRET = doc["value"]
    logger.info("JWT_SECRET bawaan lemah, memakai secret acak yang tersimpan di database")

def new_otp() -> str:
    return f"{secrets.randbelow(1000000):06d}"

OTP_MAX_ATTEMPTS = 5
OTP_COOLDOWN_SEC = 60
OTP_MAX_PER_HOUR = 5

async def _otp_request_allowed(email: str, kind: str) -> bool:
    now = now_utc()
    q = {"email": email, "kind": kind}
    if await db.otp_requests.count_documents({**q, "created_at": {"$gt": now - timedelta(seconds=OTP_COOLDOWN_SEC)}}):
        return False
    if await db.otp_requests.count_documents({**q, "created_at": {"$gt": now - timedelta(hours=1)}}) >= OTP_MAX_PER_HOUR:
        return False
    await db.otp_requests.insert_one({**q, "created_at": now})
    return True

async def _require_otp_request(email: str, kind: str):
    if not await _otp_request_allowed(email, kind):
        raise HTTPException(429, "Terlalu sering meminta kode OTP. Tunggu 1 menit lalu coba lagi (maks. 5 kali per jam).")
ACCESS_TTL_MIN = 60 * 24  # 1 day token for simplicity in MVP


# ---------- Twilio WhatsApp ----------
TWILIO_SID = os.environ.get("TWILIO_ACCOUNT_SID", "").strip()
TWILIO_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "").strip()
TWILIO_WA_FROM = os.environ.get("TWILIO_WHATSAPP_NUMBER", "").strip()
TWILIO_ENABLED = bool(TWILIO_SID and TWILIO_TOKEN and TWILIO_WA_FROM and TwilioClient)
_tw_client = TwilioClient(TWILIO_SID, TWILIO_TOKEN) if TWILIO_ENABLED else None

def _normalize_id_number(no_hp: str) -> str:
    """Convert Indonesian phone (08..., 62..., +62...) to E.164 (+62...)."""
    if not no_hp:
        return ""
    n = "".join(ch for ch in no_hp if ch.isdigit() or ch == "+")
    if n.startswith("+"):
        return n
    if n.startswith("0"):
        return "+62" + n[1:]
    if n.startswith("62"):
        return "+" + n
    return "+" + n

def send_whatsapp(to_number: str, body: str, media_url: Optional[str] = None) -> dict:
    """Send WA via Twilio. Optional media_url attaches image/PDF. Returns dict with `sent` bool."""
    to = _normalize_id_number(to_number)
    if not TWILIO_ENABLED or not to:
        return {"sent": False, "reason": "twilio_not_configured", "to": to}
    try:
        kwargs = {
            "from_": f"whatsapp:{TWILIO_WA_FROM}",
            "to": f"whatsapp:{to}",
            "body": body,
        }
        if media_url:
            kwargs["media_url"] = [media_url]
        msg = _tw_client.messages.create(**kwargs)
        return {"sent": True, "sid": msg.sid, "to": to}
    except Exception as e:
        logger.warning(f"Twilio WA gagal: {e}")
        return {"sent": False, "reason": str(e), "to": to}

# ---------- Helpers ----------
def now_utc() -> datetime:
    return datetime.now(timezone.utc)

def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()

def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode(), hashed.encode())
    except Exception:
        return False

def create_token(user_id: str, role: str, email: str) -> str:
    payload = {
        "sub": user_id,
        "role": role,
        "email": email,
        "exp": now_utc() + timedelta(minutes=ACCESS_TTL_MIN),
        "type": "access",
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALG)

def clean(doc):
    if doc is None:
        return None
    doc.pop("_id", None)
    doc.pop("password_hash", None)
    return doc

async def get_current_user(request: Request) -> dict:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(401, "Tidak terautentikasi")
    token = auth[7:]
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALG])
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, "Sesi berakhir, silakan login kembali")
    except jwt.InvalidTokenError:
        raise HTTPException(401, "Token tidak valid")
    user = await db.users.find_one({"id": payload["sub"]})
    if not user:
        raise HTTPException(401, "Pengguna tidak ditemukan")
    if user.get("aktif") is False:
        raise HTTPException(401, "Akun dinonaktifkan")
    return clean(user)

FORBIDDEN_MSG = "Anda tidak memiliki akses ke modul ini"

def require_perm(module: str, write: bool = False, staff_only: bool = False):
    """Deny-by-default check against the central PERMISSIONS matrix."""
    async def checker(user: dict = Depends(get_current_user)):
        lv = level(user["role"], module)
        if lv == "X" or (write and lv != "F") or (staff_only and user["role"] == "wali_santri"):
            raise HTTPException(403, FORBIDDEN_MSG)
        return user
    return checker

async def linked_santri_ids(user: dict) -> list:
    if user["role"] != "wali_santri":
        return []
    return [lnk["santri_id"] async for lnk in db.wali_santri_link.find({"user_id": user["id"]})]

async def assert_santri_access(user: dict, santri_id: str) -> dict:
    """Relationship check: wali only reaches linked santri (403); others need an existing santri (404)."""
    if user["role"] == "wali_santri" and not await db.wali_santri_link.find_one({"user_id": user["id"], "santri_id": santri_id}):
        raise HTTPException(403, "Anda tidak memiliki akses ke data santri ini")
    s = await db.santri.find_one({"id": santri_id, "deleted": {"$ne": True}}, {"_id": 0})
    if not s:
        raise HTTPException(404, "Santri tidak ditemukan")
    return s

def santri_view(user: dict, s: dict) -> dict:
    if level(user["role"], "santri") == "R":
        return {k: s.get(k, "") for k in SANTRI_BASIC_FIELDS}
    return {k: v for k, v in s.items() if k not in ("foto_path",)}

async def audit(user: dict, action: str, module: str, target: str, detail: str = ""):
    await db.audit_logs.insert_one({
        "id": str(uuid.uuid4()), "user_id": user["id"], "user_nama": user.get("nama", ""), "role": user["role"],
        "action": action, "module": module, "target": target, "detail": detail, "created_at": now_utc().isoformat(),
    })

async def notify_walis(santri_id: str, judul: str, pesan: str, jenis: str):
    ids = [lnk["user_id"] async for lnk in db.wali_santri_link.find({"santri_id": santri_id})]
    if ids:
        await db.notifikasi.insert_many([{
            "id": str(uuid.uuid4()), "user_id": uid, "santri_id": santri_id, "jenis": jenis,
            "judul": judul, "pesan": pesan, "dibaca": False, "created_at": now_utc().isoformat(),
        } for uid in ids])

# ---------- Models ----------
class RegisterIn(BaseModel):
    nama: str
    email: EmailStr
    no_hp: str
    password: str

class LoginIn(BaseModel):
    identifier: str
    password: str

class VerifyOtpIn(BaseModel):
    email: EmailStr
    otp: str

class LembagaCreateIn(BaseModel):
    nama: str
    kode: str
    deskripsi: Optional[str] = ""

class BeritaIn(BaseModel):
    judul: str
    ringkasan: str
    konten: str
    gambar_url: Optional[str] = ""
    broadcast_wa: Optional[bool] = False

class ForgotPasswordIn(BaseModel):
    email: EmailStr

class ResetPasswordIn(BaseModel):
    email: EmailStr
    otp: str
    password_baru: str

class PendaftaranIn(BaseModel):
    nama_lengkap: str
    nama_wali: str
    no_hp_wali: str
    asal_sekolah: str
    jenjang: str
    tanggal_lahir: str
    alamat: str
    catatan: Optional[str] = ""

class LinkSantriIn(BaseModel):
    kode_tautan: str

class AbsensiRowIn(BaseModel):
    santri_id: str
    status: Literal["hadir", "izin", "sakit", "alpa"]
    catatan: Optional[str] = ""

class AbsensiBatchIn(BaseModel):
    tanggal: str  # YYYY-MM-DD
    semester: str
    rows: List[AbsensiRowIn]

class ProfilPondokIn(BaseModel):
    alamat: str = ""
    email: str = ""
    whatsapp: str = ""
    sejarah: str = ""
    visi: str = ""
    misi: List[str] = []

class KegiatanIn(BaseModel):
    judul: str
    deskripsi: Optional[str] = ""
    kategori: Literal["ujian", "libur", "khataman", "rapat", "lainnya"]
    tanggal_mulai: str
    tanggal_selesai: Optional[str] = None
    lokasi: Optional[str] = ""

class TransaksiTabunganIn(BaseModel):
    santri_id: str
    tipe: Literal["setor", "tarik"]
    nominal: float
    catatan: Optional[str] = ""

# ---------- Auth Routes ----------
OTP_NOT_SENT_MSG = "Kode OTP belum dapat dikirim karena layanan WhatsApp belum aktif. Silakan hubungi pihak pesantren."

async def _check_otp(collection, email: str, otp: str) -> dict:
    rec = await collection.find_one({"email": email})
    if not rec:
        raise HTTPException(400, "Kode OTP salah atau kadaluarsa")
    if datetime.fromisoformat(rec["expires_at"]) < now_utc():
        await collection.delete_many({"email": email})
        raise HTTPException(400, "Kode OTP telah kadaluarsa")
    if not secrets.compare_digest(rec["otp"], otp.strip()):
        attempts = rec.get("attempts", 0) + 1
        if attempts >= OTP_MAX_ATTEMPTS:
            await collection.delete_many({"email": email})
            raise HTTPException(400, "Terlalu banyak percobaan. Silakan minta kode OTP baru.")
        await collection.update_one({"_id": rec["_id"]}, {"$set": {"attempts": attempts}})
        raise HTTPException(400, "Kode OTP salah")
    return rec

def _norm_hp(no: str) -> str:
    d = "".join(ch for ch in (no or "") if ch.isdigit())
    return "0" + d[2:] if d.startswith("62") else d

@api.post("/auth/login")
async def login(body: LoginIn):
    ident = body.identifier.strip()
    candidates = []
    if "@" in ident:
        u = await db.users.find_one({"email": ident.lower()})
        candidates = [u] if u else []
    else:
        hp = _norm_hp(ident)
        if hp:
            candidates = await db.users.find({"role": "wali_santri", "no_hp_norm": hp}).to_list(10)
        if not candidates:
            santri = await db.santri.find_one({"nis": ident, "deleted": {"$ne": True}})
            if santri:
                ids = [lnk["user_id"] async for lnk in db.wali_santri_link.find({"santri_id": santri["id"]})]
                candidates = await db.users.find({"id": {"$in": ids}, "role": "wali_santri"}).to_list(10)
    user = next((u for u in candidates if verify_password(body.password, u.get("password_hash", ""))), None)
    if not user:
        raise HTTPException(401, "Akun atau kata sandi salah")
    if user.get("aktif") is False:
        raise HTTPException(403, "Akun dinonaktifkan. Hubungi pihak pondok.")
    token = create_token(user["id"], user["role"], user.get("email", ""))
    return {"message": "Login berhasil", "token": token, "user": await _me_payload(clean(user))}

async def _me_payload(user: dict) -> dict:
    user["permissions"] = matrix_for(user["role"])
    user["role_label"] = ROLE_LABELS.get(user["role"], user["role"])
    if user["role"] == "wali_santri":
        ids = await linked_santri_ids(user)
        user["linked_santri"] = await db.santri.find({"id": {"$in": ids}, "deleted": {"$ne": True}}, {"_id": 0}).to_list(50)
    return user

@api.get("/auth/me")
async def me(user: dict = Depends(get_current_user)):
    return await _me_payload(user)

# ---------- Lembaga / Jenjang ----------
@api.get("/lembaga")
async def list_lembaga(user: dict = Depends(get_current_user)):
    return await db.lembaga.find({}, {"_id": 0}).to_list(500)

@api.post("/lembaga")
async def create_lembaga(body: LembagaCreateIn, user: dict = Depends(require_perm("konten", write=True))):
    if await db.lembaga.find_one({"kode": body.kode}):
        raise HTTPException(400, "Kode jenjang sudah dipakai")
    lid = str(uuid.uuid4())
    await db.lembaga.insert_one({"id": lid, "nama": body.nama, "kode": body.kode,
                                 "deskripsi": body.deskripsi or "", "created_at": now_utc().isoformat()})
    return {"message": "Jenjang dibuat", "lembaga_id": lid}

# ---------- Santri (biodata induk / EMIS) ----------
EMIS_FIELDS = ["nis", "nisn", "nik", "nama", "jenis_kelamin", "tempat_lahir", "tanggal_lahir", "jenjang", "kelas",
               "asrama", "nama_ayah", "nama_ibu", "no_hp_wali", "alamat"]

@api.get("/santri")
async def list_santri(user: dict = Depends(require_perm("santri"))):
    q = {"deleted": {"$ne": True}}
    if user["role"] == "wali_santri":
        q["id"] = {"$in": await linked_santri_ids(user)}
    items = await db.santri.find(q, {"_id": 0}).sort("nama", 1).to_list(5000)
    return [santri_view(user, x) for x in items]

@api.get("/santri/template")
async def santri_template(_: dict = Depends(require_perm("santri", write=True))):
    df = pd.DataFrame([{**{f: "" for f in EMIS_FIELDS}, "nis": "20240001", "nama": "Contoh Santri", "lembaga_kode": "ALH-SMP",
                        "jenjang": "SMP", "kelas": "7A", "asrama": "Asrama Abu Bakar", "jenis_kelamin": "L", "tanggal_lahir": "2012-05-10"}])
    buf = io.BytesIO(); df.to_excel(buf, index=False, sheet_name="Santri"); buf.seek(0)
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": "attachment; filename=template_santri.xlsx"})

@api.get("/santri/export-emis")
async def export_emis(user: dict = Depends(require_perm("akademik", write=True))):
    items = await db.santri.find({"deleted": {"$ne": True}}, {"_id": 0}).sort("nama", 1).to_list(5000)
    df = pd.DataFrame([{f.upper(): x.get(f, "") for f in EMIS_FIELDS} for x in items] or [{f.upper(): "" for f in EMIS_FIELDS}])
    buf = io.BytesIO(); df.to_excel(buf, index=False, sheet_name="EMIS"); buf.seek(0)
    await audit(user, "export", "santri", "emis", f"{len(items)} santri")
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": "attachment; filename=data_emis_santri.xlsx"})

def _read_excel_str(content: bytes) -> "pd.DataFrame":
    df = pd.read_excel(io.BytesIO(content), dtype=str).fillna("")
    df.columns = df.columns.str.lower().str.strip()
    if "nis" in df.columns:
        df["nis"] = df["nis"].str.strip().str.replace(r"\.0$", "", regex=True)
    return df

async def _upsert_santri(data: dict, lembaga: Optional[dict]) -> str:
    data = {k: str(v).strip() for k, v in data.items() if k in EMIS_FIELDS}
    if lembaga:
        data["lembaga_id"], data["lembaga_nama"] = lembaga["id"], lembaga["nama"]
    data["updated_at"] = now_utc().isoformat()
    existing = await db.santri.find_one({"nis": data["nis"]})
    if existing:
        await db.santri.update_one({"nis": data["nis"]}, {"$set": {**data, "deleted": False}})
        return "updated"
    await db.santri.insert_one({**data, "id": str(uuid.uuid4()), "kode_unik": f"S{data['nis']}", "created_at": now_utc().isoformat()})
    return "inserted"

@api.post("/santri/upload")
async def upload_santri(file: UploadFile = File(...), user: dict = Depends(require_perm("santri", write=True))):
    try:
        df = _read_excel_str(await file.read())
    except Exception as e:
        raise HTTPException(400, f"File Excel tidak valid: {e}")
    if not {"nis", "nama"}.issubset(set(df.columns)):
        raise HTTPException(400, "Kolom wajib: nis, nama")
    counts, errors = {"inserted": 0, "updated": 0}, []
    for idx, row in df.iterrows():
        if not row.get("nis") or not row.get("nama"):
            errors.append(f"Baris {idx+2}: NIS/nama kosong")
            continue
        lembaga = await db.lembaga.find_one({"kode": row.get("lembaga_kode", "")}) if row.get("lembaga_kode") else None
        counts[await _upsert_santri(dict(row), lembaga)] += 1
    await audit(user, "import", "santri", "excel", f"{counts['inserted']} baru, {counts['updated']} diperbarui")
    return {"message": "Sinkronisasi selesai", **counts, "errors": errors}

class SantriIn(BaseModel):
    nis: str
    nama: str
    nisn: str = ""
    nik: str = ""
    jenis_kelamin: Literal["L", "P"] = "L"
    tempat_lahir: str = ""
    tanggal_lahir: str = ""
    jenjang: str = ""
    kelas: str = ""
    asrama: str = ""
    nama_ayah: str = ""
    nama_ibu: str = ""
    no_hp_wali: str = ""
    alamat: str = ""
    lembaga_id: Optional[str] = None

@api.post("/santri")
async def create_santri(body: SantriIn, user: dict = Depends(require_perm("santri", write=True))):
    if await db.santri.find_one({"nis": body.nis.strip(), "deleted": {"$ne": True}}):
        raise HTTPException(400, "NIS sudah terdaftar")
    lembaga = await db.lembaga.find_one({"id": body.lembaga_id}) if body.lembaga_id else None
    await _upsert_santri(body.model_dump(), lembaga)
    s = await db.santri.find_one({"nis": body.nis.strip()}, {"_id": 0})
    await audit(user, "create", "santri", s["id"], f"{s['nama']} ({s['nis']})")
    return s

@api.put("/santri/{santri_id}")
async def update_santri(santri_id: str, body: SantriIn, user: dict = Depends(require_perm("santri", write=True))):
    old = await assert_santri_access(user, santri_id)
    data = {k: str(v).strip() for k, v in body.model_dump().items() if k in EMIS_FIELDS}
    if data["nis"] != old["nis"] and await db.santri.find_one({"nis": data["nis"]}):
        raise HTTPException(400, "NIS sudah dipakai santri lain")
    if body.lembaga_id:
        lembaga = await db.lembaga.find_one({"id": body.lembaga_id})
        if lembaga:
            data["lembaga_id"], data["lembaga_nama"] = lembaga["id"], lembaga["nama"]
    changed = [k for k in data if str(old.get(k, "")) != data[k]]
    await db.santri.update_one({"id": santri_id}, {"$set": {**data, "updated_at": now_utc().isoformat()}})
    await audit(user, "update", "santri", santri_id, f"{old['nama']}: ubah {', '.join(changed) or '-'}")
    return await db.santri.find_one({"id": santri_id}, {"_id": 0})

@api.delete("/santri/{santri_id}")
async def delete_santri(santri_id: str, user: dict = Depends(require_perm("santri", write=True))):
    s = await assert_santri_access(user, santri_id)
    await db.santri.update_one({"id": santri_id}, {"$set": {"deleted": True, "deleted_at": now_utc().isoformat()}})
    await audit(user, "delete", "santri", santri_id, f"{s['nama']} ({s['nis']})")
    return {"message": "Santri dihapus"}

# ---------- Nilai ----------
@api.get("/nilai/template")
async def nilai_template(user: dict = Depends(require_perm("akademik", write=True))):
    santri_list = await db.santri.find({"deleted": {"$ne": True}}, {"_id": 0}).to_list(3)
    rows = [{"nis": x.get("nis", ""), "nama": x.get("nama", ""), "semester": "Ganjil 2026/2027", "mata_pelajaran": "Bahasa Arab",
             "nilai_tugas": 85, "nilai_uts": 80, "nilai_uas": 88, "nilai_akhir": 84} for x in santri_list or [{"nis": "20240001", "nama": "Contoh"}]]
    buf = io.BytesIO(); pd.DataFrame(rows).to_excel(buf, index=False, sheet_name="Nilai"); buf.seek(0)
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": "attachment; filename=template_nilai.xlsx"})

@api.post("/nilai/upload")
async def upload_nilai(file: UploadFile = File(...), user: dict = Depends(require_perm("akademik", write=True))):
    try:
        df = _read_excel_str(await file.read())
    except Exception as e:
        raise HTTPException(400, f"File Excel tidak valid: {e}")
    required = {"nis", "semester", "mata_pelajaran", "nilai_akhir"}
    if not required.issubset(set(df.columns)):
        raise HTTPException(400, f"Kolom wajib: {', '.join(required)}")
    inserted, errors, touched = 0, [], {}
    for idx, row in df.iterrows():
        nis = str(row.get("nis", "")).strip()
        santri = await db.santri.find_one({"nis": nis, "deleted": {"$ne": True}})
        if not santri:
            errors.append(f"Baris {idx+2}: NIS {nis} tidak ditemukan")
            continue
        try:
            nilai = {
                "id": str(uuid.uuid4()), "santri_id": santri["id"], "nis": nis,
                "semester": str(row.get("semester", "")).strip(),
                "mata_pelajaran": str(row.get("mata_pelajaran", "")).strip(),
                **{k: float(row.get(k, 0) or 0) for k in ("nilai_tugas", "nilai_uts", "nilai_uas", "nilai_akhir")},
                "created_at": now_utc().isoformat(),
            }
        except ValueError:
            errors.append(f"Baris {idx+2}: nilai harus angka")
            continue
        await db.nilai.update_one({"santri_id": santri["id"], "semester": nilai["semester"], "mata_pelajaran": nilai["mata_pelajaran"]},
                                  {"$set": nilai}, upsert=True)
        inserted += 1
        touched[santri["id"]] = nilai["semester"]
    for sid, sem in touched.items():
        await notify_walis(sid, "Nilai & rapor baru", f"Nilai semester {sem} telah dirilis. Rapor terbaru bisa diunduh.", "rapor")
    return {"message": "Upload nilai selesai", "diproses": inserted, "errors": errors, "notifikasi": len(touched)}

@api.get("/nilai/santri/{santri_id}")
async def get_nilai_santri(santri_id: str, user: dict = Depends(require_perm("akademik"))):
    santri = await assert_santri_access(user, santri_id)
    nilai = await db.nilai.find({"santri_id": santri_id}, {"_id": 0}).to_list(1000)
    return {"santri": santri_view(user, santri), "nilai": nilai}

async def _build_rapor_pdf(santri_id: str) -> Optional[bytes]:
    santri = await db.santri.find_one({"id": santri_id}, {"_id": 0})
    if not santri:
        return None
    nilai = await db.nilai.find({"santri_id": santri_id}, {"_id": 0}).sort("mata_pelajaran", 1).to_list(500)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=1.5*cm, bottomMargin=1.5*cm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('t', parent=styles['Title'], textColor=colors.HexColor('#065F46'), fontSize=20, spaceAfter=6)
    sub_style = ParagraphStyle('s', parent=styles['Normal'], textColor=colors.HexColor('#64748B'), fontSize=10, spaceAfter=12)
    label_style = ParagraphStyle('l', parent=styles['Normal'], fontSize=9, textColor=colors.HexColor('#64748B'))
    story = []
    logo_path = ROOT_DIR / "assets" / "logo.png"
    if logo_path.exists():
        logo = RLImage(str(logo_path), width=2.2*cm, height=2.2*cm)
        logo.hAlign = "CENTER"
        story.append(logo)
        story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph("PONDOK PESANTREN AL-JAUHAR TUNGKARAN", title_style))
    story.append(Paragraph("Rapor Nilai Semester · Portal Pesantren Al-Jauhar Tungkaran", sub_style))

    # Photo (if any)
    photo_cell = ""
    if santri.get("foto_path"):
        try:
            img_bytes, _ = get_object(santri["foto_path"])
            photo_cell = RLImage(io.BytesIO(img_bytes), width=3*cm, height=3*cm)
        except Exception as e:
            logger.warning(f"Gagal muat foto santri untuk rapor: {e}")
            photo_cell = ""

    info = [
        [photo_cell, "Nama Santri", santri.get("nama", "-"), "NIS", santri.get("nis", "-")],
        ["",         "Kode Unik",   santri.get("kode_unik", "-"), "Kelas", f"{santri.get('jenjang','')} · {santri.get('kelas','')}"],
        ["",         "Lembaga",     santri.get("lembaga_nama", "-"), "Jenis Kelamin", santri.get("jenis_kelamin", "-")],
    ]
    info_t = Table(info, colWidths=[3.2*cm, 2.5*cm, 5*cm, 3*cm, 3.5*cm])
    info_t.setStyle(TableStyle([
        ('SPAN', (0,0), (0,-1)),
        ('BACKGROUND', (1,0), (1,-1), colors.HexColor('#F1F5F9')),
        ('BACKGROUND', (3,0), (3,-1), colors.HexColor('#F1F5F9')),
        ('TEXTCOLOR', (1,0), (1,-1), colors.HexColor('#475569')),
        ('TEXTCOLOR', (3,0), (3,-1), colors.HexColor('#475569')),
        ('FONTSIZE', (0,0), (-1,-1), 9),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6), ('TOPPADDING', (0,0), (-1,-1), 6),
        ('GRID', (1,0), (-1,-1), 0.25, colors.HexColor('#E2E8F0')),
        ('BOX', (0,0), (0,-1), 0.5, colors.HexColor('#065F46')),
    ]))
    story.append(info_t)
    story.append(Spacer(1, 0.6*cm))

    if not nilai:
        story.append(Paragraph("Belum ada nilai dirilis untuk santri ini.", styles['Normal']))
    else:
        semesters = sorted({n.get("semester", "") for n in nilai})
        for sem in semesters:
            story.append(Paragraph(f"Semester: <b>{sem}</b>", styles['Heading4']))
            rows_sem = [n for n in nilai if n.get("semester") == sem]
            data = [["Mata Pelajaran", "Tugas", "UTS", "UAS", "Akhir", "Predikat"]]
            total = 0
            for n in rows_sem:
                akhir = float(n.get("nilai_akhir", 0))
                total += akhir
                predikat = "A" if akhir >= 85 else "B" if akhir >= 75 else "C" if akhir >= 65 else "D"
                data.append([n.get("mata_pelajaran", "-"), f"{n.get('nilai_tugas',0):g}", f"{n.get('nilai_uts',0):g}", f"{n.get('nilai_uas',0):g}", f"{akhir:g}", predikat])
            avg = total / len(rows_sem) if rows_sem else 0
            data.append(["Rata-rata", "", "", "", f"{avg:.2f}", ""])
            t = Table(data, colWidths=[5*cm, 2*cm, 2*cm, 2*cm, 2*cm, 2*cm])
            t.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#065F46')),
                ('TEXTCOLOR', (0,0), (-1,0), colors.white),
                ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
                ('BACKGROUND', (0,-1), (-1,-1), colors.HexColor('#D1FAE5')),
                ('FONTNAME', (0,-1), (-1,-1), 'Helvetica-Bold'),
                ('FONTSIZE', (0,0), (-1,-1), 9),
                ('ALIGN', (1,0), (-1,-1), 'CENTER'),
                ('GRID', (0,0), (-1,-1), 0.25, colors.HexColor('#CBD5E1')),
                ('BOTTOMPADDING', (0,0), (-1,-1), 6), ('TOPPADDING', (0,0), (-1,-1), 6),
            ]))
            story.append(t)
            story.append(Spacer(1, 0.5*cm))

    # Rekap absensi
    absensi = await db.absensi.find({"santri_id": santri_id, "jenis": {"$ne": "asrama"}}, {"_id": 0}).to_list(1000)
    if absensi:
        story.append(Paragraph("Rekap Kehadiran Kelas", styles['Heading4']))
        summary: dict = {}
        for a in absensi:
            sem = a.get("semester", "-")
            s_ = summary.setdefault(sem, {"hadir": 0, "izin": 0, "sakit": 0, "alpa": 0, "total": 0})
            st = a.get("status", "")
            if st in s_:
                s_[st] += 1
            s_["total"] += 1
        abs_rows = [["Semester", "Hadir", "Izin", "Sakit", "Alpa", "Total"]]
        for sem, v in sorted(summary.items()):
            abs_rows.append([sem, v["hadir"], v["izin"], v["sakit"], v["alpa"], v["total"]])
        abs_t = Table(abs_rows, colWidths=[6*cm, 2*cm, 2*cm, 2*cm, 2*cm, 2*cm])
        abs_t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#065F46')),
            ('TEXTCOLOR', (0,0), (-1,0), colors.white),
            ('FONTNAME', (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE', (0,0), (-1,-1), 9),
            ('ALIGN', (1,0), (-1,-1), 'CENTER'),
            ('GRID', (0,0), (-1,-1), 0.25, colors.HexColor('#CBD5E1')),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6), ('TOPPADDING', (0,0), (-1,-1), 6),
        ]))
        story.append(abs_t)
        story.append(Spacer(1, 0.5*cm))

    story.append(Spacer(1, 1*cm))
    story.append(Paragraph("<i>Dokumen ini digenerate otomatis oleh Portal Pesantren Al-Jauhar Tungkaran.<br/>Barakallahu fiikum.</i>", label_style))
    doc.build(story)
    buf.seek(0)
    return buf.read()

async def _upload_rapor_and_get_url(santri_id: str) -> Optional[str]:
    """Generate rapor PDF, upload to storage, return public media URL."""
    pdf = await _build_rapor_pdf(santri_id)
    if not pdf:
        return None
    path = f"{APP_PREFIX}/rapor/{santri_id}/{uuid.uuid4().hex}.pdf"
    try:
        put_object(path, pdf, "application/pdf")
    except Exception as e:
        logger.error(f"Gagal upload rapor ke storage: {e}")
        return None
    token = await create_media_token(path, "application/pdf", ttl_seconds=60*60*24*90)
    return public_media_url(token)

@api.get("/rapor/{santri_id}")
async def rapor_pdf(santri_id: str, user: dict = Depends(require_perm("akademik"))):
    santri = await assert_santri_access(user, santri_id)
    pdf = await _build_rapor_pdf(santri_id)
    return StreamingResponse(io.BytesIO(pdf), media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=rapor_{santri.get('nis','santri')}.pdf"})

@api.post("/rapor/{santri_id}/kirim-wa")
async def kirim_rapor_wa_self(santri_id: str, user: dict = Depends(require_perm("akademik"))):
    if user["role"] != "wali_santri":
        raise HTTPException(403, FORBIDDEN_MSG)
    santri = await assert_santri_access(user, santri_id)
    url = await _upload_rapor_and_get_url(santri_id)
    if not url:
        raise HTTPException(500, "Gagal menyiapkan rapor")
    body = f"Assalamu'alaikum {user['nama']},\n\nBerikut rapor {santri['nama']} ({santri['nis']}).\nBarakallahu fiikum."
    r = send_whatsapp(user.get("no_hp", ""), body, media_url=url)
    if not r["sent"]:
        return {"message": "Rapor siap. WhatsApp belum aktif, silakan unduh manual.", "url_rapor": url, "wa_terkirim": False}
    return {"message": "Rapor dikirim ke WhatsApp Anda", "wa_terkirim": True}

# ---------- Profil Pondok & Galeri ----------
PROFIL_DEFAULT = {
    "alamat": "Jl. Padang Anyar RT.006 RW.000, Desa Tungkaran, Kecamatan Martapura, Kabupaten Banjar, Kalimantan Selatan",
    "email": "",
    "whatsapp": "",
    "sejarah": "<p><em>(Contoh — silakan ganti dari Dashboard Admin › Profil Pondok.)</em></p><p>Pondok Pesantren Al-Jauhar Tungkaran berdiri di Desa Tungkaran, Martapura, sebagai tempat menimba ilmu agama dan ilmu umum bagi generasi muda Kalimantan Selatan.</p>",
    "visi": "(Contoh) Menjadi pondok pesantren yang melahirkan generasi Qurani, berakhlak mulia, berilmu, dan mandiri.",
    "misi": [
        "(Contoh) Menyelenggarakan pendidikan Al-Qur'an dan kitab kuning yang berkualitas",
        "Membina akhlakul karimah dalam kehidupan sehari-hari santri",
        "Memadukan ilmu agama dan ilmu umum",
    ],
}

@api.get("/profil")
async def get_profil():
    doc = await db.app_config.find_one({"_id": "profil_pondok"}, {"_id": 0})
    return {**PROFIL_DEFAULT, **(doc or {})}

@api.put("/profil")
async def update_profil(body: ProfilPondokIn, user: dict = Depends(require_perm("konten", write=True))):
    data = body.model_dump()
    data["misi"] = [m.strip() for m in data["misi"] if m.strip()]
    data["updated_at"] = now_utc().isoformat()
    await db.app_config.update_one({"_id": "profil_pondok"}, {"$set": data}, upsert=True)
    return await get_profil()

@api.get("/galeri")
async def list_galeri():
    return await db.galeri.find({}, {"_id": 0, "storage_path": 0}).sort("created_at", -1).to_list(200)

@api.post("/galeri")
async def upload_galeri(judul: str = Form(""), foto: UploadFile = File(...), user: dict = Depends(require_perm("konten", write=True))):
    data = await foto.read()
    ct = foto.content_type or ""
    if ct not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(400, "Foto harus JPG, PNG, atau WEBP")
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(400, "Foto maksimal 5MB")
    path = f"{APP_PREFIX}/galeri/{uuid.uuid4().hex}.{ct.split('/')[-1]}"
    try:
        put_object(path, data, ct)
    except Exception as e:
        raise HTTPException(500, f"Gagal upload foto: {e}")
    token = await create_media_token(path, ct, ttl_seconds=60*60*24*365*10)
    doc = {"id": str(uuid.uuid4()), "judul": judul.strip(), "image_url": public_media_url(token),
           "storage_path": path, "created_by": user["email"], "created_at": now_utc().isoformat()}
    await db.galeri.insert_one(doc)
    return {k: v for k, v in doc.items() if k not in ("_id", "storage_path")}

@api.delete("/galeri/{foto_id}")
async def delete_galeri(foto_id: str, user: dict = Depends(require_perm("konten", write=True))):
    doc = await db.galeri.find_one({"id": foto_id})
    if not doc:
        raise HTTPException(404, "Foto tidak ditemukan")
    await db.media_tokens.update_many({"storage_path": doc["storage_path"]}, {"$set": {"expires_at": now_utc().isoformat()}})
    await db.galeri.delete_one({"id": foto_id})
    return {"message": "Foto dihapus"}


@api.post("/auth/forgot-password")
async def forgot_password(body: ForgotPasswordIn):
    email = body.email.lower().strip()
    await _require_otp_request(email, "reset")
    user = await db.users.find_one({"email": email})
    # Do not leak whether the email is registered
    if not user:
        return {"message": "Jika email terdaftar, kode OTP telah dikirim.", "otp_terkirim_via_wa": False}
    otp = new_otp()
    await db.password_reset_otps.delete_many({"email": email})
    await db.password_reset_otps.insert_one({
        "email": email, "otp": otp, "attempts": 0,
        "expires_at": (now_utc() + timedelta(minutes=15)).isoformat(),
        "created_at": now_utc().isoformat(),
    })
    wa_res = send_whatsapp(user.get("no_hp", ""), f"Kode reset kata sandi Portal Pesantren: *{otp}*\nBerlaku 15 menit. Abaikan jika Anda tidak meminta reset.")
    if not wa_res["sent"]:
        logger.warning("Reset OTP tidak terkirim: layanan WhatsApp belum aktif")
    return {"message": "Jika email terdaftar, kode OTP telah dikirim.", "otp_terkirim_via_wa": wa_res["sent"]}

@api.post("/auth/reset-password")
async def reset_password(body: ResetPasswordIn):
    email = body.email.lower().strip()
    await _check_otp(db.password_reset_otps, email, body.otp)
    if len(body.password_baru) < 8:
        raise HTTPException(400, "Kata sandi baru minimal 8 karakter")
    await db.users.update_one({"email": email}, {"$set": {"password_hash": hash_password(body.password_baru)}})
    await db.password_reset_otps.delete_many({"email": email})
    return {"message": "Kata sandi berhasil diubah. Silakan login."}

# ---------- Santri Foto ----------
@api.post("/santri/{santri_id}/foto")
async def upload_santri_foto(santri_id: str, file: UploadFile = File(...), user: dict = Depends(require_perm("santri", write=True))):
    santri = await db.santri.find_one({"id": santri_id})
    if not santri:
        raise HTTPException(404, "Santri tidak ditemukan")
    ct = file.content_type or "application/octet-stream"
    if not ct.startswith("image/"):
        raise HTTPException(400, "File harus berupa gambar (jpg/png/webp)")
    data = await file.read()
    if len(data) > 3 * 1024 * 1024:
        raise HTTPException(400, "Ukuran gambar maksimal 3MB")
    ext = ct.split("/")[-1].split(";")[0] or "bin"
    path = f"{APP_PREFIX}/santri/{santri_id}/{uuid.uuid4().hex}.{ext}"
    try:
        put_object(path, data, ct)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Gagal upload foto: {e}")
    token = await create_media_token(path, ct, ttl_seconds=60*60*24*365)
    foto_url = public_media_url(token)
    await db.santri.update_one({"id": santri_id}, {"$set": {"foto_path": path, "foto_url": foto_url, "foto_updated_at": now_utc().isoformat()}})
    return {"message": "Foto santri diperbarui", "foto_url": foto_url}

# ---------- Public Media ----------
@api.get("/media/{token}")
async def public_media(token: str):
    rec = await db.media_tokens.find_one({"token": token})
    if not rec:
        raise HTTPException(404, "Media tidak ditemukan")
    try:
        exp = datetime.fromisoformat(rec["expires_at"])
        if exp < now_utc():
            raise HTTPException(410, "Tautan media kadaluarsa")
    except ValueError:
        pass
    try:
        data, ct = get_object(rec["storage_path"])
    except Exception:
        raise HTTPException(404, "File tidak dapat dimuat")
    return Response(content=data, media_type=rec.get("content_type") or ct or "application/octet-stream")

# ---------- Berita ----------
@api.get("/berita")
async def list_berita():
    items = await db.berita.find({}, {"_id": 0}).sort("created_at", -1).to_list(100)
    return items

@api.get("/berita/{berita_id}")
async def get_berita(berita_id: str):
    item = await db.berita.find_one({"id": berita_id}, {"_id": 0})
    if not item:
        raise HTTPException(404, "Berita tidak ditemukan")
    return item

@api.post("/berita")
async def create_berita(body: BeritaIn, user: dict = Depends(require_perm("konten", write=True))):
    item = {
        "id": str(uuid.uuid4()),
        "judul": body.judul, "ringkasan": body.ringkasan, "konten": body.konten,
        "gambar_url": body.gambar_url or "",
        "author": user["nama"], "created_at": now_utc().isoformat(),
    }
    await db.berita.insert_one(item)
    broadcast_stats = {"wa_terkirim": 0, "total_wali": 0}
    if body.broadcast_wa:
        walis = await db.users.find({"role": "wali_santri", "aktif": {"$ne": False}}, {"_id": 0}).to_list(5000)
        broadcast_stats["total_wali"] = len(walis)
        for wali in walis:
            msg = f"Assalamu'alaikum {wali['nama']},\n\n📢 *Kabar baru dari Al-Jauhar:*\n_{body.judul}_\n\n{body.ringkasan}\n\nBaca selengkapnya di portal pesantren."
            r = send_whatsapp(wali.get("no_hp", ""), msg)
            if r["sent"]:
                broadcast_stats["wa_terkirim"] += 1
    return {**clean(item), "broadcast": broadcast_stats}

@api.delete("/berita/{berita_id}")
async def delete_berita(berita_id: str, _: dict = Depends(require_perm("konten", write=True))):
    await db.berita.delete_one({"id": berita_id})
    return {"message": "Berita dihapus"}

# ---------- Pendaftaran ----------
@api.post("/pendaftaran")
async def submit_pendaftaran(body: PendaftaranIn):
    doc = body.model_dump()
    doc["id"] = str(uuid.uuid4())
    doc["status"] = "baru"
    doc["created_at"] = now_utc().isoformat()
    await db.pendaftaran.insert_one(doc)
    return {"message": "Pendaftaran berhasil dikirim. Tim kami akan menghubungi Anda.", "id": doc["id"]}

@api.get("/pendaftaran")
async def list_pendaftaran(_: dict = Depends(require_perm("konten"))):
    items = await db.pendaftaran.find({}, {"_id": 0}).sort("created_at", -1).to_list(500)
    return items

# Health
@api.get("/")
async def root():
    return {"message": "Portal Pesantren API"}

def check_perm(user: dict, module: str, write: bool = False):
    lv = level(user["role"], module)
    if lv == "X" or (write and lv != "F"):
        raise HTTPException(403, FORBIDDEN_MSG)

# ---------- Statistik (staf akademik saja, bukan ranking) ----------
@api.get("/stats/nilai-per-mapel")
async def stats_nilai_per_mapel(user: dict = Depends(require_perm("akademik", staff_only=True))):
    pipeline = [
        {"$group": {"_id": "$mata_pelajaran", "rata_rata": {"$avg": "$nilai_akhir"}, "jumlah": {"$sum": 1},
                    "min_nilai": {"$min": "$nilai_akhir"}, "max_nilai": {"$max": "$nilai_akhir"}}},
        {"$sort": {"_id": 1}},
    ]
    items = await db.nilai.aggregate(pipeline).to_list(500)
    return [{"mata_pelajaran": i["_id"], "rata_rata": round(i["rata_rata"], 2),
             "jumlah": i["jumlah"], "min": i["min_nilai"], "max": i["max_nilai"]} for i in items]

# ---------- Absensi (kelas = KMI, asrama = Pengasuhan) ----------
ABSENSI_MODULE = {"kelas": "akademik", "asrama": "evaluasi"}

def _absensi_module(jenis: str) -> str:
    if jenis not in ABSENSI_MODULE:
        raise HTTPException(400, "Jenis absensi harus 'kelas' atau 'asrama'")
    return ABSENSI_MODULE[jenis]

def _jenis_q(jenis: str) -> dict:
    return {"jenis": {"$ne": "asrama"}} if jenis == "kelas" else {"jenis": "asrama"}

@api.post("/absensi/batch")
async def absensi_batch(body: AbsensiBatchIn, jenis: str = "kelas", user: dict = Depends(get_current_user)):
    check_perm(user, _absensi_module(jenis), write=True)
    if not body.rows:
        raise HTTPException(400, "Daftar kehadiran kosong")
    tgl = body.tanggal.strip()
    processed, skipped = 0, 0
    for row in body.rows:
        santri = await db.santri.find_one({"id": row.santri_id, "deleted": {"$ne": True}})
        if not santri:
            skipped += 1
            continue
        doc = {"santri_id": row.santri_id, "nis": santri["nis"], "jenis": jenis, "tanggal": tgl, "semester": body.semester,
               "status": row.status, "catatan": row.catatan or "", "recorded_by": user["email"], "updated_at": now_utc().isoformat()}
        await db.absensi.update_one({"santri_id": row.santri_id, "tanggal": tgl, **_jenis_q(jenis)}, {"$set": doc}, upsert=True)
        processed += 1
    return {"message": "Absensi tersimpan", "diproses": processed, "dilewati": skipped}

def _absensi_summary(items: list) -> dict:
    summary: dict = {}
    for a in items:
        s_ = summary.setdefault(a.get("semester", "-"), {"hadir": 0, "izin": 0, "sakit": 0, "alpa": 0, "total": 0})
        if a.get("status") in s_:
            s_[a["status"]] += 1
        s_["total"] += 1
    return summary

@api.get("/absensi/santri/{santri_id}")
async def absensi_santri(santri_id: str, jenis: str = "kelas", user: dict = Depends(get_current_user)):
    check_perm(user, _absensi_module(jenis))
    await assert_santri_access(user, santri_id)
    items = await db.absensi.find({"santri_id": santri_id, **_jenis_q(jenis)}, {"_id": 0}).sort("tanggal", -1).to_list(1000)
    return {"records": items, "summary": _absensi_summary(items)}

@api.get("/absensi/lembaga/tanggal/{tanggal}")
async def absensi_by_date(tanggal: str, jenis: str = "kelas", user: dict = Depends(require_perm("santri", staff_only=True))):
    check_perm(user, _absensi_module(jenis), write=True)
    return await db.absensi.find({"tanggal": tanggal, **_jenis_q(jenis)}, {"_id": 0}).to_list(5000)

@api.get("/absensi/template")
async def absensi_template(jenis: str = "kelas", user: dict = Depends(get_current_user)):
    check_perm(user, _absensi_module(jenis), write=True)
    santri_list = await db.santri.find({"deleted": {"$ne": True}}, {"_id": 0}).to_list(5)
    rows = [{"nis": x.get("nis", ""), "nama": x.get("nama", ""), "tanggal": now_utc().date().isoformat(),
             "semester": "Ganjil 2026/2027", "status": "hadir", "catatan": ""} for x in santri_list or [{"nis": "20240001", "nama": "Contoh"}]]
    buf = io.BytesIO(); pd.DataFrame(rows).to_excel(buf, index=False, sheet_name="Absensi"); buf.seek(0)
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": f"attachment; filename=template_absensi_{jenis}.xlsx"})

@api.post("/absensi/upload")
async def absensi_upload(file: UploadFile = File(...), jenis: str = "kelas", user: dict = Depends(get_current_user)):
    check_perm(user, _absensi_module(jenis), write=True)
    try:
        df = _read_excel_str(await file.read())
    except Exception as e:
        raise HTTPException(400, f"File Excel tidak valid: {e}")
    required = {"nis", "tanggal", "semester", "status"}
    if not required.issubset(set(df.columns)):
        raise HTTPException(400, f"Kolom wajib: {', '.join(required)}")
    valid = {"hadir", "izin", "sakit", "alpa"}
    processed, skipped, errors = 0, 0, []
    for idx, row in df.iterrows():
        nis = str(row.get("nis", "")).strip()
        if not nis:
            continue
        status = str(row.get("status", "")).strip().lower()
        if status not in valid:
            skipped += 1; errors.append(f"Baris {idx+2}: status '{status}' tidak valid"); continue
        santri = await db.santri.find_one({"nis": nis, "deleted": {"$ne": True}})
        if not santri:
            skipped += 1; errors.append(f"Baris {idx+2}: NIS {nis} tidak ditemukan"); continue
        try:
            parsed = pd.to_datetime(row.get("tanggal", ""))
            if pd.isna(parsed):
                raise ValueError("kosong")
            tgl = parsed.date().isoformat()
        except Exception:
            skipped += 1; errors.append(f"Baris {idx+2}: tanggal tidak valid"); continue
        doc = {"santri_id": santri["id"], "nis": nis, "jenis": jenis, "tanggal": tgl, "semester": str(row.get("semester", "")).strip(),
               "status": status, "catatan": str(row.get("catatan", "") or "").strip(), "recorded_by": user["email"], "updated_at": now_utc().isoformat()}
        await db.absensi.update_one({"santri_id": santri["id"], "tanggal": tgl, **_jenis_q(jenis)}, {"$set": doc}, upsert=True)
        processed += 1
    return {"message": "Upload absensi selesai", "diproses": processed, "dilewati": skipped, "errors": errors}

# ---------- Prestasi Ekstrakurikuler (Pengasuhan) ----------
@api.get("/prestasi/santri/{santri_id}")
async def list_prestasi(santri_id: str, user: dict = Depends(require_perm("prestasi"))):
    await assert_santri_access(user, santri_id)
    return await db.prestasi.find({"santri_id": santri_id}, {"_id": 0}).sort("tanggal", -1).to_list(500)

@api.post("/prestasi")
async def create_prestasi(
    santri_id: str = Form(...), judul: str = Form(...), kategori: str = Form(...), tingkat: str = Form(...),
    tanggal: str = Form(...), deskripsi: str = Form(""), sertifikat: Optional[UploadFile] = File(None),
    user: dict = Depends(require_perm("prestasi", write=True)),
):
    santri = await assert_santri_access(user, santri_id)
    sertifikat_url = ""
    if sertifikat:
        data = await sertifikat.read()
        ct = sertifikat.content_type or "application/octet-stream"
        if not ct.startswith("image/"):
            raise HTTPException(400, "Sertifikat harus berupa gambar (JPG/PNG)")
        if len(data) > 3 * 1024 * 1024:
            raise HTTPException(400, "Sertifikat maksimal 3MB")
        path = f"{APP_PREFIX}/prestasi/{santri_id}/{uuid.uuid4().hex}.{ct.split('/')[-1].split(';')[0] or 'bin'}"
        try:
            put_object(path, data, ct)
        except Exception as e:
            raise HTTPException(500, f"Gagal upload sertifikat: {e}")
        sertifikat_url = public_media_url(await create_media_token(path, ct, ttl_seconds=60*60*24*365))
    doc = {"id": str(uuid.uuid4()), "santri_id": santri_id, "nis": santri["nis"], "judul": judul, "kategori": kategori,
           "tingkat": tingkat, "tanggal": tanggal, "deskripsi": deskripsi, "sertifikat_url": sertifikat_url,
           "created_by": user["email"], "created_at": now_utc().isoformat()}
    await db.prestasi.insert_one(doc)
    await notify_walis(santri_id, "Prestasi baru", f"{santri['nama']} meraih prestasi: {judul}", "prestasi")
    return {k: v for k, v in doc.items() if k != "_id"}

@api.delete("/prestasi/{prestasi_id}")
async def delete_prestasi(prestasi_id: str, user: dict = Depends(require_perm("prestasi", write=True))):
    p = await db.prestasi.find_one({"id": prestasi_id})
    if not p:
        raise HTTPException(404, "Prestasi tidak ditemukan")
    await db.prestasi.delete_one({"id": prestasi_id})
    return {"message": "Prestasi dihapus"}

# ---------- Keuangan Santri / Tabsis (Yayasan) ----------
async def _saldo_santri(santri_id: str) -> float:
    agg = await db.tabungan.aggregate([
        {"$match": {"santri_id": santri_id}},
        {"$group": {"_id": None,
                    "masuk": {"$sum": {"$cond": [{"$eq": ["$tipe", "setor"]}, "$nominal", 0]}},
                    "keluar": {"$sum": {"$cond": [{"$eq": ["$tipe", "tarik"]}, "$nominal", 0]}}}},
    ]).to_list(1)
    return float(agg[0]["masuk"] - agg[0]["keluar"]) if agg else 0.0

@api.get("/tabungan/santri/{santri_id}")
async def tabungan_santri(santri_id: str, user: dict = Depends(require_perm("tabsis"))):
    await assert_santri_access(user, santri_id)
    items = await db.tabungan.find({"santri_id": santri_id}, {"_id": 0}).sort("tanggal", -1).to_list(1000)
    return {"saldo": await _saldo_santri(santri_id), "transaksi": items}

@api.post("/tabungan/transaksi")
async def create_transaksi(body: TransaksiTabunganIn, user: dict = Depends(require_perm("tabsis", write=True))):
    if body.nominal <= 0:
        raise HTTPException(400, "Nominal harus lebih besar dari 0")
    santri = await assert_santri_access(user, body.santri_id)
    if body.tipe == "tarik":
        saldo = await _saldo_santri(body.santri_id)
        if body.nominal > saldo:
            raise HTTPException(400, f"Saldo tidak cukup. Saldo saat ini: Rp {saldo:,.0f}".replace(",", "."))
    doc = {"id": str(uuid.uuid4()), "santri_id": body.santri_id, "nis": santri["nis"], "tipe": body.tipe,
           "nominal": float(body.nominal), "catatan": body.catatan or "", "tanggal": now_utc().isoformat(), "recorded_by": user["email"]}
    await db.tabungan.insert_one(doc)
    saldo_baru = await _saldo_santri(body.santri_id)
    await audit(user, body.tipe, "tabsis", body.santri_id, f"{santri['nama']}: Rp {body.nominal:,.0f} · saldo Rp {saldo_baru:,.0f}".replace(",", "."))
    await notify_walis(body.santri_id, "Perubahan saldo Tabsis",
                       f"{'Setoran' if body.tipe == 'setor' else 'Penarikan'} Rp {body.nominal:,.0f} untuk {santri['nama']}. Saldo: Rp {saldo_baru:,.0f}".replace(",", "."), "tabsis")
    return {"message": "Transaksi tersimpan", "saldo": saldo_baru, "transaksi": {k: v for k, v in doc.items() if k != "_id"}}

# ---------- Kegiatan (Kalender) ----------
@api.get("/kegiatan")
async def list_kegiatan(upcoming_only: bool = False):
    q: dict = {}
    if upcoming_only:
        today = now_utc().date().isoformat()
        q["tanggal_mulai"] = {"$gte": today}
    items = await db.kegiatan.find(q, {"_id": 0}).sort("tanggal_mulai", 1).to_list(500)
    return items

@api.post("/kegiatan")
async def create_kegiatan(body: KegiatanIn, user: dict = Depends(require_perm("konten", write=True))):
    doc = body.model_dump()
    doc["id"] = str(uuid.uuid4())
    doc["created_by"] = user["email"]
    doc["created_at"] = now_utc().isoformat()
    if not doc.get("tanggal_selesai"):
        doc["tanggal_selesai"] = doc["tanggal_mulai"]
    await db.kegiatan.insert_one(doc)
    return {k: v for k, v in doc.items() if k != "_id"}

@api.delete("/kegiatan/{kegiatan_id}")
async def delete_kegiatan(kegiatan_id: str, _: dict = Depends(require_perm("konten", write=True))):
    r = await db.kegiatan.delete_one({"id": kegiatan_id})
    if r.deleted_count == 0:
        raise HTTPException(404, "Kegiatan tidak ditemukan")
    return {"message": "Kegiatan dihapus"}

import modules  # noqa: E402,F401  (registers RBAC module routes on `api`)

app.include_router(api)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=False,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- Seed ----------
BRAND_RULES = [("PONDOK PESANTREN AL-HIKMAH", "PONDOK PESANTREN AL-JAUHAR TUNGKARAN"),
               ("Pesantren Al-Hikmah", "Pesantren Al-Jauhar Tungkaran"), ("Al-Hikmah", "Al-Jauhar")]
BRAND_FIELDS = {"lembaga": ["nama", "deskripsi"], "berita": ["judul", "ringkasan", "konten"],
                "kegiatan": ["judul", "deskripsi", "lokasi"], "users": ["nama"]}

async def migrate_brand_name():
    if await db.app_config.find_one({"_id": "brand_aljauhar_v1"}):
        return
    for coll, fields in BRAND_FIELDS.items():
        async for doc in db[coll].find({"$or": [{f: {"$regex": "Al-Hikmah", "$options": "i"}} for f in fields]}):
            upd = {}
            for f in fields:
                v = doc.get(f)
                if isinstance(v, str):
                    nv = v
                    for a, b in BRAND_RULES:
                        nv = nv.replace(a, b)
                    if nv != v:
                        upd[f] = nv
            if upd:
                await db[coll].update_one({"_id": doc["_id"]}, {"$set": upd})
    await db.app_config.insert_one({"_id": "brand_aljauhar_v1", "done_at": now_utc().isoformat()})
    logger.info("Nama pondok diperbarui ke Al-Jauhar Tungkaran")

DEMO_STAFF = [
    ("kmi.demo@pesantren.id", "Ustadz KMI (Contoh)", "kmi"),
    ("pengasuhan.demo@pesantren.id", "Ustadz Pengasuhan (Contoh)", "pengasuhan"),
    ("yayasan.demo@pesantren.id", "Staf Yayasan (Contoh)", "yayasan"),
    ("bahasa.demo@pesantren.id", "Ustadz Bahasa (Contoh)", "bahasa"),
]
ROLE_MIGRATION = {"admin": "super_admin", "lembaga": "kmi", "wali": "wali_santri"}

async def migrate_rbac():
    for old, new in ROLE_MIGRATION.items():
        await db.users.update_many({"role": old}, {"$set": {"role": new}})
    async for u in db.users.find({"linked_santri_ids": {"$exists": True}}):
        for sid in u.get("linked_santri_ids") or []:
            await db.wali_santri_link.update_one({"user_id": u["id"], "santri_id": sid},
                                                 {"$setOnInsert": {"created_at": now_utc().isoformat()}}, upsert=True)
        await db.users.update_one({"_id": u["_id"]}, {"$unset": {"linked_santri_ids": "", "lembaga_id": ""}})
    async for u in db.users.find({"role": "wali_santri", "no_hp_norm": {"$exists": False}}):
        await db.users.update_one({"_id": u["_id"]}, {"$set": {"no_hp_norm": _norm_hp(u.get("no_hp", ""))}})
    await db.users.update_many({"role": "kmi", "lembaga_id": {"$exists": True}}, {"$unset": {"lembaga_id": ""}})
    await db.absensi.update_many({"jenis": {"$exists": False}}, {"$set": {"jenis": "kelas"}})

async def _ensure_seed_account(email: str, env_key: str, weak_default: str, fields: dict) -> bool:
    """Create/rotate a seeded account; never leave it with a weak or published password."""
    pw = os.environ.get(env_key, "")
    strong = _strong_password(pw)
    existing = await db.users.find_one({"email": email})
    if not existing:
        if not strong:
            logger.warning(f"Akun {email} tidak dibuat: {env_key} belum diisi kata sandi kuat (min. 12 karakter)")
            return False
        await db.users.insert_one({"id": str(uuid.uuid4()), "email": email, "password_hash": hash_password(pw),
                                   "verified": True, "created_at": now_utc().isoformat(), **fields})
        return True
    weak_candidates = ({weak_default} if weak_default else set()) | ({pw} if pw and not strong else set())
    if existing.get("seed_locked") and strong:
        await db.users.update_one({"email": email}, {"$set": {"password_hash": hash_password(pw)}, "$unset": {"seed_locked": ""}})
        logger.info(f"Akun {email} dibuka dengan kata sandi kuat dari {env_key}")
    elif any(verify_password(w, existing.get("password_hash", "")) for w in weak_candidates):
        new_hash = hash_password(pw if strong else secrets.token_urlsafe(32))
        update = {"$set": {"password_hash": new_hash}} if strong else {"$set": {"password_hash": new_hash, "seed_locked": True}}
        await db.users.update_one({"email": email}, update)
        logger.warning(f"Kata sandi bawaan akun {email} diganti" + ("" if strong else " (akun dikunci sampai kata sandi kuat diisi)"))
    return False

async def seed():
    # Ensure indexes
    idx = await db.users.index_information()
    if "email_1" in idx and "partialFilterExpression" not in idx["email_1"]:
        await db.users.drop_index("email_1")
    await db.users.create_index("email", unique=True, partialFilterExpression={"email": {"$type": "string"}})
    await db.users.create_index("no_hp_norm")
    await db.wali_santri_link.create_index([("user_id", 1), ("santri_id", 1)], unique=True)
    await db.wali_santri_link.create_index("santri_id")
    await db.santri.create_index("nis", unique=True)
    await db.santri.create_index("kode_unik", unique=True)
    await db.lembaga.create_index("kode", unique=True)
    await db.link_codes.create_index("code_hash")
    await db.link_codes.create_index("santri_id", unique=True)
    await db.otp_requests.create_index("created_at", expireAfterSeconds=3600)

    # Admin
    admin_email = os.environ["ADMIN_EMAIL"].lower()
    await _ensure_seed_account(admin_email, "ADMIN_PASSWORD", "admin123",
                               {"nama": "Super Admin", "no_hp": "081200000000", "role": "super_admin"})

    # Lembaga
    lembaga_kode = "ALH-SMP"
    lembaga = await db.lembaga.find_one({"kode": lembaga_kode})
    if not lembaga:
        lid = str(uuid.uuid4())
        lembaga = {
            "id": lid, "nama": "Pesantren Al-Jauhar Tungkaran - SMP", "kode": lembaga_kode,
            "deskripsi": "Jenjang menengah pertama Pondok Pesantren Al-Jauhar Tungkaran",
            "created_at": now_utc().isoformat(),
        }
        await db.lembaga.insert_one(lembaga)

    lembaga_email = os.environ["LEMBAGA_EMAIL"].lower()
    await _ensure_seed_account(lembaga_email, "LEMBAGA_PASSWORD", "lembaga123",
                               {"nama": "Operator KMI", "no_hp": "081200000001", "role": "kmi"})

    # Akun contoh per role (kata sandi dari DEMO_PASSWORD; tidak dibuat bila lemah)
    for email, nama, role in DEMO_STAFF:
        await _ensure_seed_account(email, "DEMO_PASSWORD", "", {"nama": nama, "no_hp": "", "role": role})

    # Santri (2 anak)
    santri_samples = [
        {"nis": "20240001", "nama": "Ahmad Fauzan Hakim", "kode_unik": "SANTRI001",
         "jenjang": "SMP", "kelas": "8A", "asrama": "Asrama Abu Bakar", "jenis_kelamin": "L", "nisn": "0111234567",
         "tanggal_lahir": "2011-08-12", "alamat": "Jl. Mawar No. 5, Bandung"},
        {"nis": "20240002", "nama": "Aisyah Nur Hidayah", "kode_unik": "SANTRI002",
         "jenjang": "SMP", "kelas": "7B", "asrama": "Asrama Khadijah", "jenis_kelamin": "P", "nisn": "0129876543",
         "tanggal_lahir": "2012-11-03", "alamat": "Jl. Melati No. 8, Bandung"},
    ]
    santri_ids = []
    for s in santri_samples:
        existing = await db.santri.find_one({"nis": s["nis"]})
        if existing:
            santri_ids.append(existing["id"])
            if not existing.get("asrama"):
                await db.santri.update_one({"id": existing["id"]}, {"$set": {"asrama": s["asrama"], "nisn": s["nisn"]}})
            continue
        sid = str(uuid.uuid4())
        doc = {**s, "id": sid, "lembaga_id": lembaga["id"], "lembaga_nama": lembaga["nama"],
               "created_at": now_utc().isoformat(), "updated_at": now_utc().isoformat()}
        await db.santri.insert_one(doc)
        santri_ids.append(sid)

    # Sample nilai
    mapel_samples = [
        ("Bahasa Arab", 85, 82, 88, 85),
        ("Fiqih", 90, 87, 91, 89),
        ("Al-Quran Hadits", 88, 90, 92, 90),
        ("Matematika", 78, 80, 84, 81),
        ("Bahasa Indonesia", 86, 84, 87, 85),
    ]
    for sid in santri_ids:
        for mapel, t, uts, uas, na in mapel_samples:
            await db.nilai.update_one(
                {"santri_id": sid, "semester": "Ganjil 2024/2025", "mata_pelajaran": mapel},
                {"$set": {
                    "id": str(uuid.uuid4()), "santri_id": sid,
                    "nis": next(s["nis"] for s in santri_samples if (await db.santri.find_one({"id": sid}))["nis"] == s["nis"]) if False else (await db.santri.find_one({"id": sid}))["nis"],
                    "lembaga_id": lembaga["id"],
                    "semester": "Ganjil 2024/2025", "mata_pelajaran": mapel,
                    "nilai_tugas": t, "nilai_uts": uts, "nilai_uas": uas, "nilai_akhir": na,
                    "created_at": now_utc().isoformat(),
                }}, upsert=True,
            )

    # Wali demo (hanya dibuat bila WALI_PASSWORD kuat; kata sandi bawaan diganti)
    wali_email = os.environ["WALI_EMAIL"].lower()
    await _ensure_seed_account(wali_email, "DEMO_PASSWORD", "wali123",
                               {"nama": "Bapak Hasan", "no_hp": "081200000002", "no_hp_norm": "081200000002", "role": "wali_santri"})
    wali = await db.users.find_one({"email": wali_email})
    if wali:
        for sid in santri_ids:
            await db.wali_santri_link.update_one({"user_id": wali["id"], "santri_id": sid},
                                                 {"$setOnInsert": {"created_at": now_utc().isoformat()}}, upsert=True)

    # Berita sample
    # Berita seed (upsert by judul so new HTML content replaces old text)
    seed_berita = [
        ("Pembukaan Tahun Ajaran Baru 1446 H",
         "Pondok Pesantren Al-Jauhar Tungkaran resmi membuka tahun ajaran baru dengan tema 'Generasi Qurani Berakhlak Mulia'.",
         "<p><em>Bismillahirrahmanirrahim.</em> Pondok Pesantren Al-Jauhar Tungkaran dengan penuh syukur membuka tahun ajaran baru 1446 H.</p><p>Acara pembukaan dihadiri seluruh <strong>asatidz</strong> dan <strong>santri</strong>. Tahun ini kami menyambut <strong>320 santri baru</strong> di berbagai jenjang.</p><h3>Agenda Tahun Ini</h3><ul><li>Peningkatan program tahfizh</li><li>Kelas literasi digital untuk santri</li><li>Kegiatan pengabdian masyarakat</li></ul>",
         "https://images.unsplash.com/photo-1512970648279-ff3398568f77?w=1200"),
        ("Pengumuman Jadwal Ujian Semester Ganjil",
         "Jadwal ujian semester ganjil tahun ajaran 2024/2025 telah dirilis. Mohon perhatian seluruh wali santri.",
         "<p>Berikut jadwal ujian semester ganjil yang akan dilaksanakan mulai <strong>9 Desember 2024</strong> hingga <strong>20 Desember 2024</strong>.</p><p>Wali santri dapat memantau nilai melalui portal resmi setelah ujian selesai.</p>",
         "https://images.pexels.com/photos/19714750/pexels-photo-19714750.jpeg?auto=compress&cs=tinysrgb&w=1200"),
        ("Khataman Al-Qur'an Massal Akhir Semester",
         "Kegiatan khataman Al-Qur'an massal akan dilaksanakan di Aula Utama, dihadiri seluruh santri tahfizh.",
         "<p>Sebagai puncak kegiatan akhir semester, akan dilaksanakan <strong>khataman Al-Qur'an massal</strong> pada hari Jum'at, pukul 08.00 WIB.</p><p>Wali santri dimohon hadir untuk turut mendoakan putra-putri kita.</p>",
         "https://images.unsplash.com/photo-1719194981461-fa0ec450999e?w=1200"),
    ]
    for judul, ringkasan, konten, gambar in seed_berita:
        existing = await db.berita.find_one({"judul": judul})
        if existing:
            await db.berita.update_one({"judul": judul}, {"$set": {"ringkasan": ringkasan, "konten": konten, "gambar_url": gambar}})
        else:
            await db.berita.insert_one({
                "id": str(uuid.uuid4()), "judul": judul, "ringkasan": ringkasan, "konten": konten,
                "gambar_url": gambar, "author": "Admin Pusat", "created_at": now_utc().isoformat(),
            })

    # Seed kegiatan
    from datetime import date as _date
    today = now_utc().date()
    seed_kegiatan = [
        ("Ujian Semester Ganjil", "ujian", (today + timedelta(days=14)).isoformat(), (today + timedelta(days=25)).isoformat(),
         "Ujian akhir semester ganjil untuk seluruh jenjang. Persiapan mulai H-7.", "Aula Utama & Ruang Kelas"),
        ("Khataman Al-Qur'an Akhir Semester", "khataman", (today + timedelta(days=32)).isoformat(), None,
         "Khataman Al-Qur'an massal seluruh santri tahfizh. Wali dimohon hadir.", "Masjid Al-Jauhar"),
        ("Libur Semester", "libur", (today + timedelta(days=40)).isoformat(), (today + timedelta(days=54)).isoformat(),
         "Libur akhir semester ganjil selama 2 minggu.", "-"),
        ("Rapat Wali Santri", "rapat", (today + timedelta(days=7)).isoformat(), None,
         "Rapat evaluasi tengah semester bersama wali santri.", "Aula Utama"),
    ]
    for judul, kat, mulai, selesai, deskripsi, lokasi in seed_kegiatan:
        if not await db.kegiatan.find_one({"judul": judul}):
            await db.kegiatan.insert_one({
                "id": str(uuid.uuid4()), "judul": judul, "deskripsi": deskripsi,
                "kategori": kat, "tanggal_mulai": mulai, "tanggal_selesai": selesai or mulai,
                "lokasi": lokasi, "created_by": os.environ["ADMIN_EMAIL"].lower(),
                "created_at": now_utc().isoformat(),
            })

    logger.info("Seed selesai")

@app.on_event("startup")
async def startup_event():
    await init_jwt_secret()
    try:
        init_storage()
    except Exception as e:
        logger.warning(f"Storage init warning: {e}")
    try:
        await migrate_rbac()
        await seed()
        await migrate_brand_name()
    except Exception as e:
        logger.error(f"Seed gagal: {e}")

@app.on_event("shutdown")
async def shutdown_event():
    client.close()
