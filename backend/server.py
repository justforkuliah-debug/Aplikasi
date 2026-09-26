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

# Twilio + PDF (optional / graceful)
try:
    from twilio.rest import Client as TwilioClient
except Exception:
    TwilioClient = None
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle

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

def send_whatsapp(to_number: str, body: str) -> dict:
    """Send WA via Twilio. Returns dict with `sent` bool and message/error info."""
    to = _normalize_id_number(to_number)
    if not TWILIO_ENABLED or not to:
        return {"sent": False, "reason": "twilio_not_configured", "to": to}
    try:
        msg = _tw_client.messages.create(
            from_=f"whatsapp:{TWILIO_WA_FROM}",
            to=f"whatsapp:{to}",
            body=body,
        )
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
    wa_res = send_whatsapp(body.no_hp, f"Assalamu'alaikum {body.nama},\n\nKode OTP Portal Pesantren Al-Hikmah Anda: *{otp}*\nBerlaku 10 menit.\n\nJangan bagikan kode ini kepada siapapun.")
    resp = {
        "message": "Registrasi berhasil. Silakan verifikasi OTP.",
        "email": email,
        "otp_terkirim_via_wa": wa_res["sent"],
    }
    if not wa_res["sent"]:
        resp["demo_otp"] = otp  # MOCKED fallback when Twilio not configured
    return resp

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
    wa_res = send_whatsapp(user.get("no_hp", ""), f"Kode OTP Portal Pesantren Al-Hikmah: *{otp}* (berlaku 10 menit)")
    resp = {"message": "OTP dikirim ulang", "otp_terkirim_via_wa": wa_res["sent"]}
    if not wa_res["sent"]:
        resp["demo_otp"] = otp
    return resp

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
        wa_res = send_whatsapp(user.get("no_hp", ""), f"Kode OTP masuk Portal Pesantren: *{otp}*")
        resp = {"requires_otp": True, "email": email, "otp_terkirim_via_wa": wa_res["sent"]}
        if not wa_res["sent"]:
            resp["demo_otp"] = otp
        return resp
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

    # Notifikasi WA ke wali (async best-effort)
    santri_ids_updated = list({str(r.get("nis", "")).strip() for _, r in df.iterrows()})
    notif_sent = 0
    if santri_ids_updated:
        santri_docs = await db.santri.find({"nis": {"$in": santri_ids_updated}, "lembaga_id": user["lembaga_id"]}, {"_id": 0}).to_list(500)
        santri_id_list = [s["id"] for s in santri_docs]
        walis = await db.users.find({"role": "wali", "linked_santri_ids": {"$in": santri_id_list}}, {"_id": 0}).to_list(500)
        for wali in walis:
            anak_names = [s["nama"] for s in santri_docs if s["id"] in wali.get("linked_santri_ids", [])]
            if not anak_names:
                continue
            msg = f"Assalamu'alaikum {wali['nama']},\n\nNilai baru telah dirilis untuk: {', '.join(anak_names)}.\nSilakan cek Portal Pesantren Al-Hikmah untuk detail.\n\nBarakallah."
            r = send_whatsapp(wali.get("no_hp", ""), msg)
            if r["sent"]:
                notif_sent += 1
    return {"message": "Upload nilai selesai", "diproses": inserted, "ditolak_lembaga_lain": skipped_other_lembaga, "errors": errors, "notifikasi_wa_terkirim": notif_sent}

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

@api.get("/rapor/{santri_id}")
async def rapor_pdf(santri_id: str, user: dict = Depends(get_current_user)):
    # same access rules as get_nilai_santri
    if user["role"] == "wali" and santri_id not in user.get("linked_santri_ids", []):
        raise HTTPException(403, "Anda tidak memiliki akses ke rapor ini")
    if user["role"] == "lembaga":
        s = await db.santri.find_one({"id": santri_id})
        if not s or s.get("lembaga_id") != user.get("lembaga_id"):
            raise HTTPException(403, "Santri bukan milik lembaga Anda")
    santri = await db.santri.find_one({"id": santri_id}, {"_id": 0})
    if not santri:
        raise HTTPException(404, "Santri tidak ditemukan")
    nilai = await db.nilai.find({"santri_id": santri_id}, {"_id": 0}).sort("mata_pelajaran", 1).to_list(500)

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=1.5*cm, bottomMargin=1.5*cm)
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('t', parent=styles['Title'], textColor=colors.HexColor('#065F46'), fontSize=20, spaceAfter=6)
    sub_style = ParagraphStyle('s', parent=styles['Normal'], textColor=colors.HexColor('#64748B'), fontSize=10, spaceAfter=12)
    label_style = ParagraphStyle('l', parent=styles['Normal'], fontSize=9, textColor=colors.HexColor('#64748B'))
    story = []
    story.append(Paragraph("PONDOK PESANTREN AL-HIKMAH", title_style))
    story.append(Paragraph("Rapor Nilai Semester · Portal Pesantren Al-Hikmah", sub_style))

    info = [
        ["Nama Santri", santri.get("nama", "-"), "NIS", santri.get("nis", "-")],
        ["Kode Unik", santri.get("kode_unik", "-"), "Kelas", f"{santri.get('jenjang','')} · {santri.get('kelas','')}"],
        ["Lembaga", santri.get("lembaga_nama", "-"), "Jenis Kelamin", santri.get("jenis_kelamin", "-")],
    ]
    info_t = Table(info, colWidths=[3.5*cm, 6*cm, 3.5*cm, 4*cm])
    info_t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (0,-1), colors.HexColor('#F1F5F9')),
        ('BACKGROUND', (2,0), (2,-1), colors.HexColor('#F1F5F9')),
        ('TEXTCOLOR', (0,0), (0,-1), colors.HexColor('#475569')),
        ('TEXTCOLOR', (2,0), (2,-1), colors.HexColor('#475569')),
        ('FONTSIZE', (0,0), (-1,-1), 9),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6), ('TOPPADDING', (0,0), (-1,-1), 6),
        ('GRID', (0,0), (-1,-1), 0.25, colors.HexColor('#E2E8F0')),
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

    story.append(Spacer(1, 1*cm))
    story.append(Paragraph("<i>Dokumen ini digenerate otomatis oleh Portal Pesantren Al-Hikmah.<br/>Barakallahu fiikum.</i>", label_style))
    doc.build(story)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=rapor_{santri.get('nis','santri')}.pdf"})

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
    # Berita seed (upsert by judul so new HTML content replaces old text)
    seed_berita = [
        ("Pembukaan Tahun Ajaran Baru 1446 H",
         "Pondok Pesantren Al-Hikmah resmi membuka tahun ajaran baru dengan tema 'Generasi Qurani Berakhlak Mulia'.",
         "<p><em>Bismillahirrahmanirrahim.</em> Pondok Pesantren Al-Hikmah dengan penuh syukur membuka tahun ajaran baru 1446 H.</p><p>Acara pembukaan dihadiri seluruh <strong>asatidz</strong> dan <strong>santri</strong>. Tahun ini kami menyambut <strong>320 santri baru</strong> di berbagai jenjang.</p><h3>Agenda Tahun Ini</h3><ul><li>Peningkatan program tahfizh</li><li>Kelas literasi digital untuk santri</li><li>Kegiatan pengabdian masyarakat</li></ul>",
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
