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
import pandas as pd
from fastapi import FastAPI, APIRouter, HTTPException, Depends, Request, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field, EmailStr, ConfigDict

# ---------- DB ----------
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# ---------- App ----------
app = FastAPI(title="Portal Pesantren API")
api = APIRouter(prefix="/api")

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("pesantren")

JWT_SECRET = os.environ["JWT_SECRET"]
JWT_ALG = "HS256"
ACCESS_TTL_MIN = 60 * 24  # 1 day token for simplicity in MVP

Role = Literal["admin", "lembaga", "wali"]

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
    return clean(user)

def require_roles(*roles: str):
    async def checker(user: dict = Depends(get_current_user)):
        if user.get("role") not in roles:
            raise HTTPException(403, "Akses ditolak untuk peran ini")
        return user
    return checker

# ---------- Models ----------
class RegisterIn(BaseModel):
    nama: str
    email: EmailStr
    no_hp: str
    password: str

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class VerifyOtpIn(BaseModel):
    email: EmailStr
    otp: str

class LembagaCreateIn(BaseModel):
    nama: str
    kode: str
    email: EmailStr
    password: str
    deskripsi: Optional[str] = ""

class BeritaIn(BaseModel):
    judul: str
    ringkasan: str
    konten: str
    gambar_url: Optional[str] = ""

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
    kode_unik: str

# ---------- Auth Routes ----------
@api.post("/auth/register")
async def register(body: RegisterIn):
    email = body.email.lower().strip()
    existing = await db.users.find_one({"email": email})
    if existing:
        raise HTTPException(400, "Email sudah terdaftar")
    user = {
        "id": str(uuid.uuid4()),
        "nama": body.nama,
        "email": email,
        "no_hp": body.no_hp,
        "password_hash": hash_password(body.password),
        "role": "wali",
        "verified": False,
        "linked_santri_ids": [],
        "created_at": now_utc().isoformat(),
    }
    await db.users.insert_one(user)
    otp = f"{random.randint(0, 999999):06d}"
    await db.otps.insert_one({
        "email": email,
        "otp": otp,
        "expires_at": (now_utc() + timedelta(minutes=10)).isoformat(),
        "created_at": now_utc().isoformat(),
    })
    logger.info(f"[OTP] {email} -> {otp}")
    return {
        "message": "Registrasi berhasil. Silakan verifikasi OTP.",
        "email": email,
        "demo_otp": otp,  # MOCKED OTP for demo mode
    }

@api.post("/auth/verify-otp")
async def verify_otp(body: VerifyOtpIn):
    email = body.email.lower().strip()
    rec = await db.otps.find_one({"email": email, "otp": body.otp})
    if not rec:
        raise HTTPException(400, "Kode OTP salah")
    if datetime.fromisoformat(rec["expires_at"]) < now_utc():
        raise HTTPException(400, "Kode OTP telah kadaluarsa")
    await db.users.update_one({"email": email}, {"$set": {"verified": True}})
    await db.otps.delete_many({"email": email})
    user = await db.users.find_one({"email": email})
    token = create_token(user["id"], user["role"], user["email"])
    return {"message": "Verifikasi berhasil", "token": token, "user": clean(user)}

@api.post("/auth/resend-otp")
async def resend_otp(body: dict):
    email = (body.get("email") or "").lower().strip()
    if not email:
        raise HTTPException(400, "Email wajib diisi")
    user = await db.users.find_one({"email": email})
    if not user:
        raise HTTPException(404, "Pengguna tidak ditemukan")
    otp = f"{random.randint(0, 999999):06d}"
    await db.otps.delete_many({"email": email})
    await db.otps.insert_one({
        "email": email,
        "otp": otp,
        "expires_at": (now_utc() + timedelta(minutes=10)).isoformat(),
        "created_at": now_utc().isoformat(),
    })
    logger.info(f"[OTP-RESEND] {email} -> {otp}")
    return {"message": "OTP dikirim ulang", "demo_otp": otp}

@api.post("/auth/login")
async def login(body: LoginIn):
    email = body.email.lower().strip()
    user = await db.users.find_one({"email": email})
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(401, "Email atau kata sandi salah")
    if user["role"] == "wali" and not user.get("verified", False):
        # send OTP and force verification
        otp = f"{random.randint(0, 999999):06d}"
        await db.otps.delete_many({"email": email})
        await db.otps.insert_one({
            "email": email, "otp": otp,
            "expires_at": (now_utc() + timedelta(minutes=10)).isoformat(),
            "created_at": now_utc().isoformat(),
        })
        logger.info(f"[OTP-LOGIN] {email} -> {otp}")
        return {"requires_otp": True, "email": email, "demo_otp": otp}
    token = create_token(user["id"], user["role"], user["email"])
    return {"message": "Login berhasil", "token": token, "user": clean(user)}

@api.get("/auth/me")
async def me(user: dict = Depends(get_current_user)):
    # enrich with linked santri info for wali
    if user["role"] == "wali":
        ids = user.get("linked_santri_ids", [])
        santri = await db.santri.find({"id": {"$in": ids}}, {"_id": 0}).to_list(100)
        user["linked_santri"] = santri
    return user

# ---------- Lembaga (Admin) ----------
@api.get("/lembaga")
async def list_lembaga(user: dict = Depends(get_current_user)):
    items = await db.lembaga.find({}, {"_id": 0}).to_list(500)
    return items

@api.post("/lembaga")
async def create_lembaga(body: LembagaCreateIn, _: dict = Depends(require_roles("admin"))):
    if await db.lembaga.find_one({"kode": body.kode}):
        raise HTTPException(400, "Kode lembaga sudah dipakai")
    if await db.users.find_one({"email": body.email.lower()}):
        raise HTTPException(400, "Email sudah terdaftar")
    lid = str(uuid.uuid4())
    await db.lembaga.insert_one({
        "id": lid, "nama": body.nama, "kode": body.kode,
        "deskripsi": body.deskripsi or "", "created_at": now_utc().isoformat(),
    })
    await db.users.insert_one({
        "id": str(uuid.uuid4()), "nama": body.nama, "email": body.email.lower(),
        "no_hp": "", "password_hash": hash_password(body.password),
        "role": "lembaga", "verified": True, "lembaga_id": lid,
        "created_at": now_utc().isoformat(),
    })
    return {"message": "Lembaga dibuat", "lembaga_id": lid}

# ---------- Santri ----------
@api.get("/santri")
async def list_santri(user: dict = Depends(get_current_user)):
    q = {}
    if user["role"] == "lembaga":
        q["lembaga_id"] = user.get("lembaga_id")
    elif user["role"] == "wali":
        q["id"] = {"$in": user.get("linked_santri_ids", [])}
    items = await db.santri.find(q, {"_id": 0}).to_list(2000)
    return items

@api.get("/santri/template")
async def santri_template(_: dict = Depends(require_roles("admin"))):
    df = pd.DataFrame([{
        "nis": "20240001", "nama": "Contoh Santri", "kode_unik": "SANTRI001",
        "lembaga_kode": "ALH-SMP", "jenjang": "SMP", "kelas": "7A",
        "jenis_kelamin": "L", "tanggal_lahir": "2012-05-10", "alamat": "Jl. Contoh No. 1",
    }])
    buf = io.BytesIO()
    df.to_excel(buf, index=False, sheet_name="Santri")
    buf.seek(0)
    return StreamingResponse(buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=template_santri.xlsx"})

@api.post("/santri/upload")
async def upload_santri(file: UploadFile = File(...), _: dict = Depends(require_roles("admin"))):
    content = await file.read()
    try:
        df = pd.read_excel(io.BytesIO(content))
    except Exception as e:
        raise HTTPException(400, f"File Excel tidak valid: {e}")
    required = {"nis", "nama", "kode_unik", "lembaga_kode", "jenjang"}
    if not required.issubset(set(df.columns.str.lower())):
        raise HTTPException(400, f"Kolom wajib: {', '.join(required)}")
    df.columns = df.columns.str.lower()
    inserted, updated, errors = 0, 0, []
    for idx, row in df.iterrows():
        nis = str(row.get("nis", "")).strip()
        if not nis:
            errors.append(f"Baris {idx+2}: NIS kosong")
            continue
        lembaga = await db.lembaga.find_one({"kode": str(row.get("lembaga_kode", "")).strip()})
        if not lembaga:
            errors.append(f"Baris {idx+2}: Lembaga {row.get('lembaga_kode')} tidak ditemukan")
            continue
        data = {
            "nis": nis,
            "nama": str(row.get("nama", "")).strip(),
            "kode_unik": str(row.get("kode_unik", "")).strip(),
            "lembaga_id": lembaga["id"],
            "lembaga_nama": lembaga["nama"],
            "jenjang": str(row.get("jenjang", "")).strip(),
            "kelas": str(row.get("kelas", "")).strip(),
            "jenis_kelamin": str(row.get("jenis_kelamin", "")).strip(),
            "tanggal_lahir": str(row.get("tanggal_lahir", "")).strip(),
            "alamat": str(row.get("alamat", "")).strip(),
            "updated_at": now_utc().isoformat(),
        }
        existing = await db.santri.find_one({"nis": nis})
        if existing:
            await db.santri.update_one({"nis": nis}, {"$set": data})
            updated += 1
        else:
            data["id"] = str(uuid.uuid4())
            data["created_at"] = now_utc().isoformat()
            await db.santri.insert_one(data)
            inserted += 1
    return {"message": "Sinkronisasi selesai", "inserted": inserted, "updated": updated, "errors": errors}

# ---------- Nilai ----------
@api.get("/nilai/template")
async def nilai_template(user: dict = Depends(require_roles("lembaga"))):
    santri_list = await db.santri.find({"lembaga_id": user["lembaga_id"]}, {"_id": 0}).to_list(1000)
    rows = []
    for s in santri_list[:3] or [{"nis": "20240001", "nama": "Contoh"}]:
        rows.append({
            "nis": s.get("nis", ""), "nama": s.get("nama", ""),
            "semester": "Ganjil 2024/2025", "mata_pelajaran": "Bahasa Arab",
            "nilai_tugas": 85, "nilai_uts": 80, "nilai_uas": 88, "nilai_akhir": 84,
        })
    df = pd.DataFrame(rows)
    buf = io.BytesIO()
    df.to_excel(buf, index=False, sheet_name="Nilai")
    buf.seek(0)
    return StreamingResponse(buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=template_nilai.xlsx"})

@api.post("/nilai/upload")
async def upload_nilai(file: UploadFile = File(...), user: dict = Depends(require_roles("lembaga"))):
    content = await file.read()
    try:
        df = pd.read_excel(io.BytesIO(content))
    except Exception as e:
        raise HTTPException(400, f"File Excel tidak valid: {e}")
    df.columns = df.columns.str.lower()
    required = {"nis", "semester", "mata_pelajaran", "nilai_akhir"}
    if not required.issubset(set(df.columns)):
        raise HTTPException(400, f"Kolom wajib: {', '.join(required)}")
    inserted, errors, skipped_other_lembaga = 0, [], 0
    for idx, row in df.iterrows():
        nis = str(row.get("nis", "")).strip()
        santri = await db.santri.find_one({"nis": nis})
        if not santri:
            errors.append(f"Baris {idx+2}: NIS {nis} tidak ditemukan")
            continue
        # VALIDASI GANDA - lembaga hanya boleh input nilai untuk santri lembaganya
        if santri["lembaga_id"] != user["lembaga_id"]:
            skipped_other_lembaga += 1
            errors.append(f"Baris {idx+2}: NIS {nis} bukan santri lembaga Anda")
            continue
        nilai = {
            "id": str(uuid.uuid4()),
            "santri_id": santri["id"],
            "nis": nis,
            "lembaga_id": user["lembaga_id"],
            "semester": str(row.get("semester", "")).strip(),
            "mata_pelajaran": str(row.get("mata_pelajaran", "")).strip(),
            "nilai_tugas": float(row.get("nilai_tugas", 0) or 0),
            "nilai_uts": float(row.get("nilai_uts", 0) or 0),
            "nilai_uas": float(row.get("nilai_uas", 0) or 0),
            "nilai_akhir": float(row.get("nilai_akhir", 0) or 0),
            "created_at": now_utc().isoformat(),
        }
        # upsert by (santri_id, semester, mata_pelajaran)
        await db.nilai.update_one(
            {"santri_id": nilai["santri_id"], "semester": nilai["semester"], "mata_pelajaran": nilai["mata_pelajaran"]},
            {"$set": nilai}, upsert=True,
        )
        inserted += 1
    return {"message": "Upload nilai selesai", "diproses": inserted, "ditolak_lembaga_lain": skipped_other_lembaga, "errors": errors}

@api.get("/nilai/santri/{santri_id}")
async def get_nilai_santri(santri_id: str, user: dict = Depends(get_current_user)):
    # SECURITY: double validation - wali can only see their linked children
    if user["role"] == "wali":
        if santri_id not in user.get("linked_santri_ids", []):
            raise HTTPException(403, "Anda tidak memiliki akses ke data santri ini")
    elif user["role"] == "lembaga":
        santri = await db.santri.find_one({"id": santri_id})
        if not santri or santri.get("lembaga_id") != user.get("lembaga_id"):
            raise HTTPException(403, "Santri bukan milik lembaga Anda")
    # admin = full access
    nilai = await db.nilai.find({"santri_id": santri_id}, {"_id": 0}).to_list(1000)
    santri = await db.santri.find_one({"id": santri_id}, {"_id": 0})
    return {"santri": santri, "nilai": nilai}

# ---------- Wali link ----------
@api.post("/wali/link-santri")
async def link_santri(body: LinkSantriIn, user: dict = Depends(require_roles("wali"))):
    kode = body.kode_unik.strip().upper()
    santri = await db.santri.find_one({"kode_unik": kode})
    if not santri:
        raise HTTPException(404, "Kode unik santri tidak ditemukan")
    sid = santri["id"]
    await db.users.update_one(
        {"id": user["id"]},
        {"$addToSet": {"linked_santri_ids": sid}},
    )
    return {"message": f"Berhasil menghubungkan dengan {santri['nama']}", "santri": {k: v for k, v in santri.items() if k != "_id"}}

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
async def create_berita(body: BeritaIn, user: dict = Depends(require_roles("admin"))):
    item = {
        "id": str(uuid.uuid4()),
        "judul": body.judul, "ringkasan": body.ringkasan, "konten": body.konten,
        "gambar_url": body.gambar_url or "",
        "author": user["nama"], "created_at": now_utc().isoformat(),
    }
    await db.berita.insert_one(item)
    return clean(item)

@api.delete("/berita/{berita_id}")
async def delete_berita(berita_id: str, _: dict = Depends(require_roles("admin"))):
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
async def list_pendaftaran(_: dict = Depends(require_roles("admin"))):
    items = await db.pendaftaran.find({}, {"_id": 0}).sort("created_at", -1).to_list(500)
    return items

# ---------- Stats ----------
@api.get("/stats")
async def stats(user: dict = Depends(get_current_user)):
    if user["role"] == "admin":
        return {
            "total_santri": await db.santri.count_documents({}),
            "total_lembaga": await db.lembaga.count_documents({}),
            "total_wali": await db.users.count_documents({"role": "wali"}),
            "total_berita": await db.berita.count_documents({}),
            "total_pendaftaran": await db.pendaftaran.count_documents({}),
        }
    if user["role"] == "lembaga":
        return {
            "total_santri": await db.santri.count_documents({"lembaga_id": user["lembaga_id"]}),
            "total_nilai": await db.nilai.count_documents({"lembaga_id": user["lembaga_id"]}),
        }
    # wali
    return {"total_anak": len(user.get("linked_santri_ids", []))}

# Health
@api.get("/")
async def root():
    return {"message": "Portal Pesantren API"}

app.include_router(api)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=False,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------- Seed ----------
async def seed():
    # Ensure indexes
    await db.users.create_index("email", unique=True)
    await db.santri.create_index("nis", unique=True)
    await db.santri.create_index("kode_unik", unique=True)
    await db.lembaga.create_index("kode", unique=True)

    # Admin
    admin_email = os.environ["ADMIN_EMAIL"].lower()
    if not await db.users.find_one({"email": admin_email}):
        await db.users.insert_one({
            "id": str(uuid.uuid4()), "nama": "Admin Pusat", "email": admin_email,
            "no_hp": "081200000000", "password_hash": hash_password(os.environ["ADMIN_PASSWORD"]),
            "role": "admin", "verified": True, "created_at": now_utc().isoformat(),
        })

    # Lembaga
    lembaga_kode = "ALH-SMP"
    lembaga = await db.lembaga.find_one({"kode": lembaga_kode})
    if not lembaga:
        lid = str(uuid.uuid4())
        lembaga = {
            "id": lid, "nama": "Pesantren Al-Hikmah - SMP", "kode": lembaga_kode,
            "deskripsi": "Jenjang menengah pertama Pondok Pesantren Al-Hikmah",
            "created_at": now_utc().isoformat(),
        }
        await db.lembaga.insert_one(lembaga)

    lembaga_email = os.environ["LEMBAGA_EMAIL"].lower()
    if not await db.users.find_one({"email": lembaga_email}):
        await db.users.insert_one({
            "id": str(uuid.uuid4()), "nama": "Operator Al-Hikmah SMP", "email": lembaga_email,
            "no_hp": "081200000001", "password_hash": hash_password(os.environ["LEMBAGA_PASSWORD"]),
            "role": "lembaga", "verified": True, "lembaga_id": lembaga["id"],
            "created_at": now_utc().isoformat(),
        })

    # Santri (2 anak)
    santri_samples = [
        {"nis": "20240001", "nama": "Ahmad Fauzan Hakim", "kode_unik": "SANTRI001",
         "jenjang": "SMP", "kelas": "8A", "jenis_kelamin": "L",
         "tanggal_lahir": "2011-08-12", "alamat": "Jl. Mawar No. 5, Bandung"},
        {"nis": "20240002", "nama": "Aisyah Nur Hidayah", "kode_unik": "SANTRI002",
         "jenjang": "SMP", "kelas": "7B", "jenis_kelamin": "P",
         "tanggal_lahir": "2012-11-03", "alamat": "Jl. Melati No. 8, Bandung"},
    ]
    santri_ids = []
    for s in santri_samples:
        existing = await db.santri.find_one({"nis": s["nis"]})
        if existing:
            santri_ids.append(existing["id"])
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

    # Wali (verified + linked)
    wali_email = os.environ["WALI_EMAIL"].lower()
    existing_wali = await db.users.find_one({"email": wali_email})
    if not existing_wali:
        await db.users.insert_one({
            "id": str(uuid.uuid4()), "nama": "Bapak Hasan", "email": wali_email,
            "no_hp": "081200000002", "password_hash": hash_password(os.environ["WALI_PASSWORD"]),
            "role": "wali", "verified": True, "linked_santri_ids": santri_ids,
            "created_at": now_utc().isoformat(),
        })
    else:
        await db.users.update_one(
            {"email": wali_email},
            {"$set": {"verified": True, "linked_santri_ids": santri_ids}},
        )

    # Berita sample
    if await db.berita.count_documents({}) == 0:
        await db.berita.insert_many([
            {"id": str(uuid.uuid4()), "judul": "Pembukaan Tahun Ajaran Baru 1446 H",
             "ringkasan": "Pondok Pesantren Al-Hikmah resmi membuka tahun ajaran baru dengan tema 'Generasi Qurani Berakhlak Mulia'.",
             "konten": "Bismillahirrahmanirrahim. Pondok Pesantren Al-Hikmah dengan penuh syukur membuka tahun ajaran baru 1446 H. Acara pembukaan dihadiri seluruh asatidz dan santri. Tahun ini kami menyambut 320 santri baru di berbagai jenjang.",
             "gambar_url": "https://images.unsplash.com/photo-1512970648279-ff3398568f77?w=1200",
             "author": "Admin Pusat", "created_at": now_utc().isoformat()},
            {"id": str(uuid.uuid4()), "judul": "Pengumuman Jadwal Ujian Semester Ganjil",
             "ringkasan": "Jadwal ujian semester ganjil tahun ajaran 2024/2025 telah dirilis. Mohon perhatian seluruh wali santri.",
             "konten": "Berikut jadwal ujian semester ganjil yang akan dilaksanakan mulai 9 Desember 2024 hingga 20 Desember 2024. Wali santri dapat memantau nilai melalui portal resmi setelah ujian selesai.",
             "gambar_url": "https://images.pexels.com/photos/19714750/pexels-photo-19714750.jpeg?auto=compress&cs=tinysrgb&w=1200",
             "author": "Admin Pusat", "created_at": now_utc().isoformat()},
            {"id": str(uuid.uuid4()), "judul": "Khataman Al-Qur'an Massal Akhir Semester",
             "ringkasan": "Kegiatan khataman Al-Qur'an massal akan dilaksanakan di Aula Utama, dihadiri seluruh santri tahfizh.",
             "konten": "Sebagai puncak kegiatan akhir semester, akan dilaksanakan khataman Al-Qur'an massal pada hari Jum'at, pukul 08.00 WIB. Wali santri dimohon hadir.",
             "gambar_url": "https://images.unsplash.com/photo-1719194981461-fa0ec450999e?w=1200",
             "author": "Admin Pusat", "created_at": now_utc().isoformat()},
        ])

    logger.info("Seed selesai")

@app.on_event("startup")
async def startup_event():
    try:
        await seed()
    except Exception as e:
        logger.error(f"Seed gagal: {e}")

@app.on_event("shutdown")
async def shutdown_event():
    client.close()
