"""RBAC module routes. Every route checks the central PERMISSIONS matrix via require_perm / check_perm."""
import io
import uuid
from typing import Dict, List, Optional

from fastapi import Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as RLImage

from permissions import level, can_read, STAFF_ROLES, ROLE_LABELS
from server import (api, db, get_current_user, require_perm, check_perm, assert_santri_access, linked_santri_ids,
                    audit, notify_walis, now_utc, hash_password, _norm_hp, _saldo_santri, ROOT_DIR, FORBIDDEN_MSG)

# ---------- Generic santri/administrative records ----------
TXT, DATE, NUM = "text", "date", "number"
BAHASA = ["arab", "inggris"]
RECORD_KINDS: Dict[str, dict] = {
    "pelanggaran": {"module": "pelanggaran", "santri": True, "notify": ("Catatan pelanggaran", "pelanggaran"),
                    "fields": {"tanggal": DATE, "kategori": ["ringan", "sedang", "berat"], "deskripsi": TXT, "tindakan": TXT}},
    "aktivitas": {"module": "evaluasi", "santri": True,
                  "fields": {"tanggal": DATE, "kegiatan": TXT, "catatan": TXT}},
    "pelanggaran_bahasa": {"module": "bahasa", "santri": True, "notify": ("Catatan pelanggaran bahasa", "pelanggaran"),
                           "fields": {"tanggal": DATE, "bahasa": BAHASA, "deskripsi": TXT, "tindakan": TXT}},
    "evaluasi_bahasa": {"module": "bahasa", "santri": True,
                        "fields": {"periode": TXT, "bahasa": BAHASA, "nilai": NUM, "catatan": TXT}},
    "prestasi_bahasa": {"module": "bahasa", "santri": True, "notify": ("Prestasi bahasa", "prestasi"),
                        "fields": {"tanggal": DATE, "bahasa": BAHASA, "judul": TXT, "tingkat": TXT}},
    "pembangunan": {"module": "pembangunan", "santri": False,
                    "fields": {"nama": TXT, "deskripsi": TXT, "anggaran": NUM, "realisasi": NUM, "progres": NUM,
                               "status": ["rencana", "berjalan", "selesai"], "target_selesai": DATE}},
    "administrasi": {"module": "pembangunan", "santri": False,
                     "fields": {"tanggal": DATE, "judul": TXT, "kategori": ["surat_masuk", "surat_keluar", "inventaris", "lainnya"], "keterangan": TXT}},
}
REQUIRED = {"pelanggaran": ["tanggal", "deskripsi"], "aktivitas": ["tanggal", "kegiatan"], "pelanggaran_bahasa": ["tanggal", "deskripsi"],
            "evaluasi_bahasa": ["periode", "nilai"], "prestasi_bahasa": ["tanggal", "judul"], "pembangunan": ["nama"], "administrasi": ["tanggal", "judul"]}


def _kind(kind: str) -> dict:
    if kind not in RECORD_KINDS:
        raise HTTPException(404, "Jenis data tidak dikenal")
    return RECORD_KINDS[kind]


def _validate(kind: str, body: dict) -> dict:
    cfg, out = _kind(kind), {}
    for f, t in cfg["fields"].items():
        v = body.get(f, "")
        if t == NUM:
            try:
                v = float(v or 0)
            except (TypeError, ValueError):
                raise HTTPException(400, f"{f} harus angka")
            if f in ("nilai", "progres") and not 0 <= v <= 100:
                raise HTTPException(400, f"{f} harus 0–100")
        elif isinstance(t, list):
            v = str(v or t[0])
            if v not in t:
                raise HTTPException(400, f"{f} harus salah satu dari: {', '.join(t)}")
        else:
            v = str(v or "").strip()[:2000]
        out[f] = v
    for f in REQUIRED.get(kind, []):
        if out.get(f) in ("", None):
            raise HTTPException(400, f"{f} wajib diisi")
    return out


async def _attach_santri_names(items: list) -> list:
    ids = list({i["santri_id"] for i in items if i.get("santri_id")})
    names = {s["id"]: s for s in await db.santri.find({"id": {"$in": ids}}, {"_id": 0, "id": 1, "nama": 1, "kelas": 1}).to_list(5000)}
    for i in items:
        s = names.get(i.get("santri_id"), {})
        i["santri_nama"], i["santri_kelas"] = s.get("nama", "-"), s.get("kelas", "")
    return items


class RecordIn(BaseModel):
    santri_id: Optional[str] = None
    data: dict


@api.get("/records/{kind}")
async def list_records(kind: str, santri_id: Optional[str] = None, user: dict = Depends(get_current_user)):
    cfg = _kind(kind)
    check_perm(user, cfg["module"])
    q: dict = {"kind": kind, "deleted": {"$ne": True}}
    if cfg["santri"]:
        if santri_id:
            await assert_santri_access(user, santri_id)
            q["santri_id"] = santri_id
        elif user["role"] == "wali_santri":
            q["santri_id"] = {"$in": await linked_santri_ids(user)}
    sort_key = "periode" if "periode" in cfg["fields"] else ("tanggal" if "tanggal" in cfg["fields"] else "created_at")
    items = await db.records.find(q, {"_id": 0}).sort(sort_key, -1).to_list(2000)
    return await _attach_santri_names(items) if cfg["santri"] else items


@api.post("/records/{kind}")
async def create_record(kind: str, body: RecordIn, user: dict = Depends(get_current_user)):
    cfg = _kind(kind)
    check_perm(user, cfg["module"], write=True)
    data = _validate(kind, body.data)
    santri = None
    if cfg["santri"]:
        if not body.santri_id:
            raise HTTPException(400, "Santri wajib dipilih")
        santri = await assert_santri_access(user, body.santri_id)
    doc = {"id": str(uuid.uuid4()), "kind": kind, "santri_id": body.santri_id if cfg["santri"] else None, **data,
           "created_by": user["email"], "created_by_nama": user.get("nama", ""), "created_at": now_utc().isoformat()}
    await db.records.insert_one(doc)
    await audit(user, "create", cfg["module"], doc["id"], f"{kind}: {santri['nama'] if santri else data.get('nama') or data.get('judul', '')}")
    if santri and cfg.get("notify"):
        judul, jenis = cfg["notify"]
        await notify_walis(santri["id"], judul, f"{santri['nama']}: {data.get('deskripsi') or data.get('judul', '')}", jenis)
    doc.pop("_id", None)
    return doc


@api.put("/records/{kind}/{record_id}")
async def update_record(kind: str, record_id: str, body: RecordIn, user: dict = Depends(get_current_user)):
    cfg = _kind(kind)
    check_perm(user, cfg["module"], write=True)
    if not await db.records.find_one({"id": record_id, "kind": kind, "deleted": {"$ne": True}}):
        raise HTTPException(404, "Data tidak ditemukan")
    data = _validate(kind, body.data)
    await db.records.update_one({"id": record_id}, {"$set": {**data, "updated_at": now_utc().isoformat(), "updated_by": user["email"]}})
    await audit(user, "update", cfg["module"], record_id, kind)
    return await db.records.find_one({"id": record_id}, {"_id": 0})


@api.delete("/records/{kind}/{record_id}")
async def delete_record(kind: str, record_id: str, user: dict = Depends(get_current_user)):
    cfg = _kind(kind)
    check_perm(user, cfg["module"], write=True)
    r = await db.records.update_one({"id": record_id, "kind": kind, "deleted": {"$ne": True}},
                                    {"$set": {"deleted": True, "deleted_by": user["email"], "deleted_at": now_utc().isoformat()}})
    if not r.matched_count:
        raise HTTPException(404, "Data tidak ditemukan")
    await audit(user, "delete", cfg["module"], record_id, kind)
    return {"message": "Data dihapus"}


# ---------- Evaluasi sikap & kepribadian (tanpa ranking) ----------
ASPEK_SIKAP = {
    "Kepribadian dan Sikap": ["kepondokmodernan", "dedikasi", "kedewasaan", "inisiatif", "motivasi", "sopan_santun", "ketepatan"],
    "Interaksi dan Peran": ["komunikasi", "daya_tangkap", "kepemimpinan"],
    "Keseharian dan Ibadah": ["disiplin", "ketaatan", "ibadah", "bacaan_quran", "kondisi_kesehatan"],
}
ALL_ASPEK = [a for g in ASPEK_SIKAP.values() for a in g]


def predikat(n: float) -> dict:
    if n >= 85:
        return {"predikat": "Sangat Baik", "huruf": "A"}
    if n >= 70:
        return {"predikat": "Baik", "huruf": "B"}
    if n >= 55:
        return {"predikat": "Cukup", "huruf": "C"}
    return {"predikat": "Perlu Bimbingan", "huruf": "D"}


def _with_predikat(ev: dict) -> dict:
    ev["detail"] = {a: {"nilai": v, **predikat(v)} for a, v in ev.get("nilai", {}).items()}
    return ev


class EvaluasiIn(BaseModel):
    santri_id: str
    periode: str
    nilai: Dict[str, float]
    catatan: str = ""


@api.get("/evaluasi-sikap/aspek")
async def aspek_sikap(user: dict = Depends(require_perm("evaluasi"))):
    return ASPEK_SIKAP


@api.get("/evaluasi-sikap/santri/{santri_id}")
async def evaluasi_santri(santri_id: str, user: dict = Depends(require_perm("evaluasi"))):
    await assert_santri_access(user, santri_id)
    items = await db.evaluasi_sikap.find({"santri_id": santri_id, "deleted": {"$ne": True}}, {"_id": 0}).sort("periode", -1).to_list(100)
    return [_with_predikat(e) for e in items]


@api.get("/evaluasi-sikap/status")
async def evaluasi_status(periode: str, user: dict = Depends(require_perm("evaluasi", staff_only=True))):
    """Who has been evaluated in a period — names only, alphabetical, never scores (no ranking)."""
    done = {e["santri_id"] async for e in db.evaluasi_sikap.find({"periode": periode, "deleted": {"$ne": True}}, {"santri_id": 1})}
    santri = await db.santri.find({"deleted": {"$ne": True}}, {"_id": 0, "id": 1, "nama": 1, "kelas": 1}).sort("nama", 1).to_list(5000)
    return [{**s, "sudah_dinilai": s["id"] in done} for s in santri]


@api.post("/evaluasi-sikap")
async def simpan_evaluasi(body: EvaluasiIn, user: dict = Depends(require_perm("evaluasi", write=True))):
    santri = await assert_santri_access(user, body.santri_id)
    unknown = set(body.nilai) - set(ALL_ASPEK)
    if unknown:
        raise HTTPException(400, f"Aspek tidak dikenal: {', '.join(unknown)}")
    if any(not 1 <= v <= 100 for v in body.nilai.values()):
        raise HTTPException(400, "Nilai aspek harus 1–100")
    doc = {"santri_id": body.santri_id, "periode": body.periode.strip(), "nilai": body.nilai, "catatan": body.catatan.strip()[:3000],
           "penilai": user.get("nama", ""), "updated_by": user["email"], "updated_at": now_utc().isoformat(), "deleted": False}
    await db.evaluasi_sikap.update_one({"santri_id": body.santri_id, "periode": doc["periode"]},
                                       {"$set": doc, "$setOnInsert": {"id": str(uuid.uuid4())}}, upsert=True)
    await audit(user, "upsert", "evaluasi", body.santri_id, f"Evaluasi sikap {santri['nama']} · {doc['periode']}")
    return _with_predikat(await db.evaluasi_sikap.find_one({"santri_id": body.santri_id, "periode": doc["periode"]}, {"_id": 0}))


@api.delete("/evaluasi-sikap/{eval_id}")
async def hapus_evaluasi(eval_id: str, user: dict = Depends(require_perm("evaluasi", write=True))):
    r = await db.evaluasi_sikap.update_one({"id": eval_id}, {"$set": {"deleted": True, "deleted_by": user["email"]}})
    if not r.matched_count:
        raise HTTPException(404, "Evaluasi tidak ditemukan")
    await audit(user, "delete", "evaluasi", eval_id, "evaluasi sikap")
    return {"message": "Evaluasi dihapus"}


# ---------- PDF helpers (hanya untuk santri yang boleh diakses) ----------
def _pdf(title: str, santri: dict, sections: List[tuple]) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=1.5 * cm, bottomMargin=1.5 * cm)
    st = getSampleStyleSheet()
    story = []
    logo = ROOT_DIR / "assets" / "logo.png"
    if logo.exists():
        img = RLImage(str(logo), width=2 * cm, height=2 * cm)
        img.hAlign = "CENTER"
        story.append(img)
    story += [Paragraph("PONDOK PESANTREN AL-JAUHAR TUNGKARAN", st["Title"]), Paragraph(title, st["Heading3"]),
              Paragraph(f"{santri['nama']} · NIS {santri['nis']} · Kelas {santri.get('kelas', '-')} · {santri.get('asrama', '')}", st["Normal"]),
              Spacer(1, 0.4 * cm)]
    for heading, rows in sections:
        story.append(Paragraph(heading, st["Heading4"]))
        if len(rows) <= 1:
            story.append(Paragraph("<i>Belum ada data.</i>", st["Normal"]))
        else:
            t = Table([[Paragraph(str(c), st["BodyText"]) for c in r] for r in rows], repeatRows=1)
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#065F46")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                                   ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")), ("FONTSIZE", (0, 0), (-1, -1), 9)]))
            story.append(t)
        story.append(Spacer(1, 0.4 * cm))
    doc.build(story)
    return buf.getvalue()


def _pdf_response(data: bytes, name: str) -> StreamingResponse:
    return StreamingResponse(io.BytesIO(data), media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename={name}.pdf"})


@api.get("/evaluasi-sikap/santri/{santri_id}/pdf")
async def evaluasi_pdf(santri_id: str, user: dict = Depends(require_perm("evaluasi"))):
    santri = await assert_santri_access(user, santri_id)
    evs = [_with_predikat(e) for e in await db.evaluasi_sikap.find({"santri_id": santri_id, "deleted": {"$ne": True}}, {"_id": 0}).sort("periode", -1).to_list(20)]
    sections = []
    for ev in evs:
        rows = [["Aspek", "Nilai", "Predikat"]]
        for grup, aspek in ASPEK_SIKAP.items():
            for a in aspek:
                if a in ev["detail"]:
                    d = ev["detail"][a]
                    rows.append([f"{grup} › {a.replace('_', ' ').title()}", f"{d['nilai']:.0f}", f"{d['predikat']} ({d['huruf']})"])
        sections.append((f"Periode {ev['periode']}", rows))
        if ev.get("catatan"):
            sections.append(("Catatan", [["Catatan"], [ev["catatan"]]]))
    return _pdf_response(_pdf("Evaluasi Sikap & Kepribadian (bahan evaluasi bersama wali)", santri, sections or [("Evaluasi", [[""]])]), f"evaluasi_{santri['nis']}")


@api.get("/tabungan/santri/{santri_id}/pdf")
async def tabsis_pdf(santri_id: str, user: dict = Depends(require_perm("tabsis"))):
    santri = await assert_santri_access(user, santri_id)
    trx = await db.tabungan.find({"santri_id": santri_id}, {"_id": 0}).sort("tanggal", -1).to_list(1000)
    rows = [["Tanggal", "Jenis", "Nominal", "Catatan"]] + [[t["tanggal"][:10], t["tipe"].title(), f"Rp {t['nominal']:,.0f}".replace(",", "."), t.get("catatan", "")] for t in trx]
    saldo = await _saldo_santri(santri_id)
    return _pdf_response(_pdf(f"Riwayat Tabsis · Saldo Rp {saldo:,.0f}".replace(",", "."), santri, [("Transaksi", rows)]), f"tabsis_{santri['nis']}")


# ---------- Tanya Kabar Santri ----------
class TanyaIn(BaseModel):
    santri_id: str
    pesan: str


class BalasIn(BaseModel):
    teks: str


@api.post("/tanya-kabar")
async def kirim_tanya(body: TanyaIn, user: dict = Depends(require_perm("tanya_kabar"))):
    if user["role"] != "wali_santri":
        raise HTTPException(403, FORBIDDEN_MSG)
    santri = await assert_santri_access(user, body.santri_id)
    pesan = body.pesan.strip()
    if not 3 <= len(pesan) <= 1000:
        raise HTTPException(400, "Pesan 3–1000 karakter")
    doc = {"id": str(uuid.uuid4()), "santri_id": santri["id"], "santri_nama": santri["nama"], "wali_id": user["id"],
           "wali_nama": user.get("nama", ""), "pesan": pesan, "balasan": [], "status": "baru", "created_at": now_utc().isoformat()}
    await db.tanya_kabar.insert_one(doc)
    doc.pop("_id", None)
    return doc


@api.get("/tanya-kabar")
async def list_tanya(user: dict = Depends(require_perm("tanya_kabar"))):
    q = {"wali_id": user["id"]} if user["role"] == "wali_santri" else {}
    return await db.tanya_kabar.find(q, {"_id": 0}).sort("created_at", -1).to_list(500)


@api.post("/tanya-kabar/{tanya_id}/balas")
async def balas_tanya(tanya_id: str, body: BalasIn, user: dict = Depends(require_perm("tanya_kabar", write=True))):
    teks = body.teks.strip()
    if not 1 <= len(teks) <= 2000:
        raise HTTPException(400, "Balasan 1–2000 karakter")
    t = await db.tanya_kabar.find_one({"id": tanya_id})
    if not t:
        raise HTTPException(404, "Pesan tidak ditemukan")
    bal = {"oleh": user.get("nama", ""), "teks": teks, "at": now_utc().isoformat()}
    await db.tanya_kabar.update_one({"id": tanya_id}, {"$push": {"balasan": bal}, "$set": {"status": "dibalas"}})
    await db.notifikasi.insert_one({"id": str(uuid.uuid4()), "user_id": t["wali_id"], "santri_id": t["santri_id"], "jenis": "tanya_kabar",
                                    "judul": "Balasan Tanya Kabar", "pesan": f"Pengasuhan membalas pesan Anda tentang {t['santri_nama']}.",
                                    "dibaca": False, "created_at": now_utc().isoformat()})
    return await db.tanya_kabar.find_one({"id": tanya_id}, {"_id": 0})


# ---------- Notifikasi (dalam aplikasi) ----------
@api.get("/notifikasi")
async def list_notifikasi(user: dict = Depends(get_current_user)):
    items = await db.notifikasi.find({"user_id": user["id"]}, {"_id": 0}).sort("created_at", -1).to_list(50)
    return {"items": items, "belum_dibaca": await db.notifikasi.count_documents({"user_id": user["id"], "dibaca": False})}


@api.post("/notifikasi/baca")
async def baca_notifikasi(user: dict = Depends(get_current_user)):
    await db.notifikasi.update_many({"user_id": user["id"], "dibaca": False}, {"$set": {"dibaca": True}})
    return {"message": "ok"}


# ---------- Manajemen akun ----------
class StaffIn(BaseModel):
    nama: str
    email: EmailStr
    role: str
    password: str


class WaliIn(BaseModel):
    nama: str
    no_hp: str
    email: Optional[EmailStr] = None
    password: str
    santri_ids: List[str]


class LinkIn(BaseModel):
    santri_ids: List[str]


class PasswordIn(BaseModel):
    password_baru: str


class AktifIn(BaseModel):
    aktif: bool


class RoleIn(BaseModel):
    role: str


def _check_pw(pw: str):
    if len(pw) < 8:
        raise HTTPException(400, "Kata sandi minimal 8 karakter")


async def _target_user(user: dict, target_id: str) -> dict:
    """super_admin manages everyone; KMI manages wali accounts only (404 for others: not visible)."""
    t = await db.users.find_one({"id": target_id}, {"_id": 0, "password_hash": 0})
    if not t or (user["role"] != "super_admin" and t["role"] != "wali_santri"):
        raise HTTPException(404, "Akun tidak ditemukan")
    return t


async def _set_links(wali_id: str, santri_ids: List[str]):
    valid = [s["id"] for s in await db.santri.find({"id": {"$in": santri_ids}, "deleted": {"$ne": True}}, {"id": 1}).to_list(50)]
    if len(valid) != len(set(santri_ids)) or not valid:
        raise HTTPException(400, "Pilih minimal satu santri yang valid")
    await db.wali_santri_link.delete_many({"user_id": wali_id, "santri_id": {"$nin": valid}})
    for sid in valid:
        await db.wali_santri_link.update_one({"user_id": wali_id, "santri_id": sid}, {"$setOnInsert": {"created_at": now_utc().isoformat()}}, upsert=True)


@api.get("/users")
async def list_users(user: dict = Depends(require_perm("akun_wali"))):
    q = {} if user["role"] == "super_admin" else {"role": "wali_santri"}
    users = await db.users.find(q, {"_id": 0, "password_hash": 0}).sort("nama", 1).to_list(5000)
    links: Dict[str, list] = {}
    async for lnk in db.wali_santri_link.find({}):
        links.setdefault(lnk["user_id"], []).append(lnk["santri_id"])
    names = {s["id"]: s["nama"] for s in await db.santri.find({}, {"_id": 0, "id": 1, "nama": 1}).to_list(5000)}
    for u in users:
        u["role_label"] = ROLE_LABELS.get(u["role"], u["role"])
        if u["role"] == "wali_santri":
            u["santri"] = [{"id": sid, "nama": names.get(sid, "-")} for sid in links.get(u["id"], [])]
    return users


@api.post("/users/staff")
async def create_staff(body: StaffIn, user: dict = Depends(require_perm("pengguna", write=True))):
    if body.role not in STAFF_ROLES:
        raise HTTPException(400, "Role staf tidak valid")
    _check_pw(body.password)
    if await db.users.find_one({"email": body.email.lower()}):
        raise HTTPException(400, "Email sudah terdaftar")
    doc = {"id": str(uuid.uuid4()), "nama": body.nama.strip(), "email": body.email.lower(), "no_hp": "", "role": body.role,
           "password_hash": hash_password(body.password), "aktif": True, "created_at": now_utc().isoformat()}
    await db.users.insert_one(doc)
    await audit(user, "create", "pengguna", doc["id"], f"{doc['nama']} ({body.role})")
    return {"id": doc["id"], "message": "Akun staf dibuat"}


@api.post("/users/wali")
async def create_wali(body: WaliIn, user: dict = Depends(require_perm("akun_wali", write=True))):
    _check_pw(body.password)
    hp = _norm_hp(body.no_hp)
    if len(hp) < 9:
        raise HTTPException(400, "Nomor HP tidak valid")
    if await db.users.find_one({"role": "wali_santri", "no_hp_norm": hp}):
        raise HTTPException(400, "Nomor HP sudah dipakai akun wali lain")
    if body.email and await db.users.find_one({"email": body.email.lower()}):
        raise HTTPException(400, "Email sudah terdaftar")
    doc = {"id": str(uuid.uuid4()), "nama": body.nama.strip(), "no_hp": body.no_hp.strip(), "no_hp_norm": hp, "role": "wali_santri",
           "password_hash": hash_password(body.password), "aktif": True, "created_by": user["email"], "created_at": now_utc().isoformat()}
    if body.email:
        doc["email"] = body.email.lower()
    await db.users.insert_one(doc)
    try:
        await _set_links(doc["id"], body.santri_ids)
    except HTTPException:
        await db.users.delete_one({"id": doc["id"]})
        raise
    await audit(user, "create", "akun_wali", doc["id"], f"{doc['nama']} · {len(body.santri_ids)} santri")
    return {"id": doc["id"], "message": "Akun wali dibuat"}


@api.put("/users/{target_id}/santri")
async def update_links(target_id: str, body: LinkIn, user: dict = Depends(require_perm("akun_wali", write=True))):
    t = await _target_user(user, target_id)
    if t["role"] != "wali_santri":
        raise HTTPException(400, "Hanya akun wali yang bisa dihubungkan ke santri")
    await _set_links(target_id, body.santri_ids)
    await audit(user, "update", "akun_wali", target_id, f"Relasi santri: {len(body.santri_ids)}")
    return {"message": "Relasi santri diperbarui"}


@api.post("/users/{target_id}/reset-password")
async def reset_user_password(target_id: str, body: PasswordIn, user: dict = Depends(require_perm("akun_wali", write=True))):
    t = await _target_user(user, target_id)
    _check_pw(body.password_baru)
    await db.users.update_one({"id": target_id}, {"$set": {"password_hash": hash_password(body.password_baru)}, "$unset": {"seed_locked": ""}})
    await audit(user, "reset_password", "pengguna", target_id, t.get("nama", ""))
    return {"message": "Kata sandi direset"}


@api.put("/users/{target_id}/aktif")
async def set_aktif(target_id: str, body: AktifIn, user: dict = Depends(require_perm("akun_wali", write=True))):
    if target_id == user["id"]:
        raise HTTPException(400, "Tidak bisa menonaktifkan akun sendiri")
    t = await _target_user(user, target_id)
    await db.users.update_one({"id": target_id}, {"$set": {"aktif": body.aktif}})
    await audit(user, "aktif" if body.aktif else "nonaktif", "pengguna", target_id, t.get("nama", ""))
    return {"message": "Status akun diperbarui"}


@api.put("/users/{target_id}/role")
async def set_role(target_id: str, body: RoleIn, user: dict = Depends(require_perm("pengguna", write=True))):
    t = await _target_user(user, target_id)
    if body.role not in STAFF_ROLES or t["role"] not in STAFF_ROLES:
        raise HTTPException(400, "Role hanya bisa diubah antar role staf")
    if target_id == user["id"]:
        raise HTTPException(400, "Tidak bisa mengubah role sendiri")
    await db.users.update_one({"id": target_id}, {"$set": {"role": body.role}})
    await audit(user, "ubah_role", "pengguna", target_id, f"{t['role']} → {body.role}")
    return {"message": "Role diperbarui"}


@api.get("/audit")
async def list_audit(module: Optional[str] = None, user: dict = Depends(require_perm("audit"))):
    q = {"module": module} if module else {}
    return await db.audit_logs.find(q, {"_id": 0}).sort("created_at", -1).to_list(500)


# ---------- Dashboard ringkasan per role ----------
async def _recent_records(kind: str, n: int = 5) -> list:
    return await _attach_santri_names(await db.records.find({"kind": kind, "deleted": {"$ne": True}}, {"_id": 0}).sort("tanggal", -1).to_list(n))


@api.get("/dashboard/ringkasan")
async def ringkasan(user: dict = Depends(require_perm("santri", staff_only=True))):
    role, out = user["role"], {}
    total_santri = await db.santri.count_documents({"deleted": {"$ne": True}})
    out["total_santri"] = total_santri
    if can_read(role, "akademik"):
        sems = await db.nilai.distinct("semester")
        latest = sorted(sems)[-1] if sems else None
        dinilai = len(await db.nilai.distinct("santri_id", {"semester": latest})) if latest else 0
        out["akademik"] = {"semester_terbaru": latest, "santri_dinilai": dinilai, "rapor_siap": dinilai,
                           "progres_nilai": round(100 * dinilai / total_santri) if total_santri else 0}
    if can_read(role, "pelanggaran"):
        out["pelanggaran_terbaru"] = await _recent_records("pelanggaran")
        out["total_pelanggaran"] = await db.records.count_documents({"kind": "pelanggaran", "deleted": {"$ne": True}})
    if can_read(role, "prestasi"):
        out["total_prestasi"] = await db.prestasi.count_documents({})
    if can_read(role, "evaluasi"):
        out["evaluasi_terisi"] = await db.evaluasi_sikap.count_documents({"deleted": {"$ne": True}})
    if can_read(role, "tanya_kabar"):
        out["tanya_kabar_baru"] = await db.tanya_kabar.count_documents({"status": "baru"})
    if can_read(role, "tabsis"):
        agg = await db.tabungan.aggregate([{"$group": {"_id": None,
                                                        "masuk": {"$sum": {"$cond": [{"$eq": ["$tipe", "setor"]}, "$nominal", 0]}},
                                                        "keluar": {"$sum": {"$cond": [{"$eq": ["$tipe", "tarik"]}, "$nominal", 0]}}}}]).to_list(1)
        out["total_saldo_tabsis"] = float(agg[0]["masuk"] - agg[0]["keluar"]) if agg else 0.0
        out["transaksi_terbaru"] = await _attach_santri_names(await db.tabungan.find({}, {"_id": 0}).sort("tanggal", -1).to_list(5))
    if can_read(role, "pembangunan"):
        out["pembangunan"] = await db.records.find({"kind": "pembangunan", "deleted": {"$ne": True}}, {"_id": 0}).sort("created_at", -1).to_list(10)
    if can_read(role, "bahasa"):
        out["pelanggaran_bahasa_terbaru"] = await _recent_records("pelanggaran_bahasa")
        per_bahasa = await db.records.aggregate([{"$match": {"kind": "pelanggaran_bahasa", "deleted": {"$ne": True}}},
                                                  {"$group": {"_id": "$bahasa", "n": {"$sum": 1}}}]).to_list(5)
        out["pelanggaran_per_bahasa"] = {x["_id"]: x["n"] for x in per_bahasa}
        tren = await db.records.aggregate([{"$match": {"kind": "evaluasi_bahasa", "deleted": {"$ne": True}}},
                                           {"$group": {"_id": {"periode": "$periode", "bahasa": "$bahasa"}, "rata": {"$avg": "$nilai"}}},
                                           {"$sort": {"_id.periode": 1}}]).to_list(50)
        out["tren_disiplin_bahasa"] = [{"periode": t["_id"]["periode"], "bahasa": t["_id"]["bahasa"], "rata_rata": round(t["rata"], 1)} for t in tren]
    if can_read(role, "pengguna"):
        out["total_akun"] = await db.users.count_documents({})
    return out


# ---------- Wali: ringkasan satu anak (semua lembaga, read-only) ----------
@api.get("/wali/anak/{santri_id}/ringkasan")
async def wali_ringkasan(santri_id: str, user: dict = Depends(get_current_user)):
    if user["role"] != "wali_santri":
        raise HTTPException(403, FORBIDDEN_MSG)
    santri = await assert_santri_access(user, santri_id)
    santri.pop("foto_path", None)
    nilai = await db.nilai.find({"santri_id": santri_id}, {"_id": 0}).to_list(500)
    sems = sorted({n["semester"] for n in nilai})
    latest_sem = sems[-1] if sems else None

    async def recs(kind: str, n: int = 5):
        return await db.records.find({"kind": kind, "santri_id": santri_id, "deleted": {"$ne": True}}, {"_id": 0}).sort(
            "periode" if kind == "evaluasi_bahasa" else "tanggal", -1).to_list(n)

    async def absen(jenis: str):
        q = {"santri_id": santri_id, "jenis": {"$ne": "asrama"} if jenis == "kelas" else "asrama"}
        summary: dict = {"hadir": 0, "izin": 0, "sakit": 0, "alpa": 0, "total": 0}
        async for a in db.absensi.find(q):
            if a.get("status") in summary:
                summary[a["status"]] += 1
            summary["total"] += 1
        return summary

    ev = await db.evaluasi_sikap.find({"santri_id": santri_id, "deleted": {"$ne": True}}, {"_id": 0}).sort("periode", -1).to_list(1)
    return {
        "santri": santri,
        "akademik": {"semester": latest_sem, "nilai": [n for n in nilai if n["semester"] == latest_sem], "absensi_kelas": await absen("kelas")},
        "evaluasi_sikap": _with_predikat(ev[0]) if ev else None,
        "aspek_sikap": ASPEK_SIKAP,
        "pelanggaran": await recs("pelanggaran"),
        "prestasi": await db.prestasi.find({"santri_id": santri_id}, {"_id": 0}).sort("tanggal", -1).to_list(5),
        "aktivitas": await recs("aktivitas"),
        "absensi_asrama": await absen("asrama"),
        "bahasa": {"evaluasi": await recs("evaluasi_bahasa", 6), "pelanggaran": await recs("pelanggaran_bahasa"),
                   "prestasi": await recs("prestasi_bahasa")},
        "tabsis": {"saldo": await _saldo_santri(santri_id),
                   "transaksi": await db.tabungan.find({"santri_id": santri_id}, {"_id": 0}).sort("tanggal", -1).to_list(10)},
    }
