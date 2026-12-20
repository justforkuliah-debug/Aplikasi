"""Keuangan Pondok (keuangan lembaga). Akses: modul "keuangan" (Yayasan & super_admin = F, lainnya X)."""
import io
import random
import uuid
from datetime import date, timedelta
from typing import List, Optional

import pandas as pd
from fastapi import Depends, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from server import (api, db, require_perm, now_utc, ROOT_DIR, APP_PREFIX, put_object, create_media_token,
                    public_media_url, logger)

KEU = "keuangan"
NOT_DELETED = {"deleted": {"$ne": True}}
DEFAULT_KATEGORI = {
    "masuk": ["SPP/Syahriyah", "Uang Pangkal/Pendaftaran", "Wakaf dan Donasi", "Infaq/Sedekah", "Bantuan/Hibah",
              "Usaha Pondok (kantin, koperasi, laundry)", "Lain-lain"],
    "keluar": ["Operasional Harian", "Konsumsi/Dapur", "Gaji dan Honor Asatidz/Staf", "Listrik/Air/Internet",
               "Pembangunan dan Perawatan", "Kegiatan dan Program", "Pendidikan (KMI)", "Kesehatan", "Transportasi", "Lain-lain"],
}
DEFAULT_PENGATURAN = {"saldo_awal_kas": 0.0, "saldo_awal_bank": 0.0,
                      "penandatangan": [{"jabatan": "Ketua Yayasan", "nama": "(nama Ketua Yayasan)"},
                                        {"jabatan": "Bendahara", "nama": "(nama Bendahara)"}]}


# ---------- helpers ----------
def ta_of(d: str) -> str:
    y, m = int(d[:4]), int(d[5:7])
    return f"{y}/{y+1}" if m >= 7 else f"{y-1}/{y}"


def ta_range(ta: str) -> tuple:
    y = int(ta[:4])
    return f"{y}-07-01", f"{y+1}-06-30"


def month_of(d: str) -> str:
    return d[:7]


def group_key(d: str, mode: str) -> str:
    y, m = int(d[:4]), int(d[5:7])
    if mode == "harian":
        return d
    if mode == "triwulan":
        return f"{y} T{(m - 1) // 3 + 1}"
    if mode == "semester":
        return f"Ganjil {ta_of(d)}" if m >= 7 else f"Genap {ta_of(d)}"
    if mode == "tahunan":
        return ta_of(d)
    return d[:7]


async def pengaturan() -> dict:
    doc = await db.app_config.find_one({"_id": "keuangan_pengaturan"}, {"_id": 0}) or {}
    return {**DEFAULT_PENGATURAN, **doc}


async def audit_keu(user: dict, action: str, target: str, detail: str, before=None, after=None):
    await db.audit_logs.insert_one({
        "id": str(uuid.uuid4()), "user_id": user["id"], "user_nama": user.get("nama", ""), "role": user["role"],
        "action": action, "module": KEU, "target": target, "detail": detail, "before": before, "after": after,
        "created_at": now_utc().isoformat()})


async def is_locked(tanggal: str) -> bool:
    return bool(await db.keu_periode.find_one({"bulan": month_of(tanggal), "status": "tutup"}))


async def assert_open(tanggal: str):
    if await is_locked(tanggal):
        raise HTTPException(423, f"Periode {month_of(tanggal)} sudah ditutup. Gunakan jurnal koreksi.")


async def sync_proyek(proyek_id: Optional[str]):
    if not proyek_id:
        return
    total = sum([t["jumlah"] async for t in db.keu_transaksi.find({"proyek_id": proyek_id, "tipe": "keluar", **NOT_DELETED})])
    await db.records.update_one({"id": proyek_id, "kind": "pembangunan"}, {"$set": {"realisasi": total}})


def tx_query(dari=None, sampai=None, tipe=None, kategori_id=None, metode=None) -> dict:
    q = dict(NOT_DELETED)
    if dari or sampai:
        q["tanggal"] = {**({"$gte": dari} if dari else {}), **({"$lte": sampai} if sampai else {})}
    if tipe:
        q["tipe"] = tipe
    if kategori_id:
        q["kategori_id"] = kategori_id
    if metode:
        q["metode"] = metode
    return q


async def saldo_sebelum(tanggal: str, metode: Optional[str] = None) -> dict:
    p = await pengaturan()
    kas, bank = p["saldo_awal_kas"], p["saldo_awal_bank"]
    async for t in db.keu_transaksi.find({**NOT_DELETED, "tanggal": {"$lt": tanggal}}, {"tipe": 1, "jumlah": 1, "metode": 1}):
        v = t["jumlah"] if t["tipe"] == "masuk" else -t["jumlah"]
        if t.get("metode") == "tunai":
            kas += v
        else:
            bank += v
    if metode == "tunai":
        return {"kas": kas, "bank": 0, "total": kas}
    if metode == "transfer":
        return {"kas": 0, "bank": bank, "total": bank}
    return {"kas": kas, "bank": bank, "total": kas + bank}


async def ringkasan(dari: str, sampai: str, kategori_id=None, metode=None, mode="bulanan") -> dict:
    txs = await db.keu_transaksi.find(tx_query(dari, sampai, None, kategori_id, metode), {"_id": 0}).sort("tanggal", 1).to_list(20000)
    masuk = sum(t["jumlah"] for t in txs if t["tipe"] == "masuk")
    keluar = sum(t["jumlah"] for t in txs if t["tipe"] == "keluar")
    awal = await saldo_sebelum(dari, metode)
    rekap, per_kat = {}, {"masuk": {}, "keluar": {}}
    for t in txs:
        r = rekap.setdefault(group_key(t["tanggal"], mode), {"masuk": 0.0, "keluar": 0.0})
        r[t["tipe"]] += t["jumlah"]
        per_kat[t["tipe"]][t["kategori_nama"]] = per_kat[t["tipe"]].get(t["kategori_nama"], 0) + t["jumlah"]
    return {
        "dari": dari, "sampai": sampai, "saldo_awal": awal["total"], "pemasukan": masuk, "pengeluaran": keluar,
        "surplus": masuk - keluar, "saldo_akhir": awal["total"] + masuk - keluar,
        "rekap": [{"periode": k, **v, "surplus": v["masuk"] - v["keluar"]} for k, v in sorted(rekap.items())],
        "per_kategori_masuk": [{"kategori": k, "jumlah": v} for k, v in sorted(per_kat["masuk"].items(), key=lambda x: -x[1])],
        "per_kategori_keluar": [{"kategori": k, "jumlah": v} for k, v in sorted(per_kat["keluar"].items(), key=lambda x: -x[1])],
        "transaksi": txs,
    }


async def anggaran_vs_realisasi(ta: str) -> dict:
    dari, sampai = ta_range(ta)
    targets = {a["kategori_id"]: a["target"] async for a in db.keu_anggaran.find({"ta": ta})}
    kats = await db.keu_kategori.find({"aktif": {"$ne": False}}, {"_id": 0}).to_list(200)
    real = {}
    async for t in db.keu_transaksi.find(tx_query(dari, sampai)):
        real[t["kategori_id"]] = real.get(t["kategori_id"], 0) + t["jumlah"]
    kategori = [{"kategori_id": k["id"], "kategori": k["nama"], "tipe": k["tipe"], "target": targets.get(k["id"], 0),
                 "realisasi": real.get(k["id"], 0),
                 "persen": round(100 * real.get(k["id"], 0) / targets[k["id"]], 1) if targets.get(k["id"]) else None} for k in kats]
    proyek = []
    async for p in db.records.find({"kind": "pembangunan", **NOT_DELETED}, {"_id": 0}):
        ang = float(p.get("anggaran") or 0)
        rl = float(p.get("realisasi") or 0)
        proyek.append({"id": p["id"], "nama": p.get("nama", ""), "anggaran": ang, "realisasi": rl, "progres": float(p.get("progres") or 0),
                       "persen": round(100 * rl / ang, 1) if ang else None})
    return {"ta": ta, "kategori": kategori, "proyek": proyek}


async def tunggakan() -> dict:
    items = await db.keu_tagihan.find({**NOT_DELETED, "status": {"$ne": "lunas"}}, {"_id": 0}).to_list(20000)
    per_kelas, per_asrama = {}, {}
    for t in items:
        sisa = t["nominal"] - t.get("dibayar", 0)
        for d, k in ((per_kelas, t.get("kelas") or "-"), (per_asrama, t.get("asrama") or "-")):
            g = d.setdefault(k, {"jumlah_tagihan": 0, "santri": set(), "total": 0.0})
            g["jumlah_tagihan"] += 1
            g["santri"].add(t["santri_id"])
            g["total"] += sisa
    fmt = lambda d: [{"grup": k, "jumlah_tagihan": v["jumlah_tagihan"], "jumlah_santri": len(v["santri"]), "total": v["total"]} for k, v in sorted(d.items())]  # noqa: E731
    return {"total": sum(t["nominal"] - t.get("dibayar", 0) for t in items), "jumlah_tagihan": len(items),
            "per_kelas": fmt(per_kelas), "per_asrama": fmt(per_asrama)}


# ---------- Kategori ----------
class KategoriIn(BaseModel):
    tipe: str
    nama: str


@api.get("/keuangan/kategori")
async def list_kategori(user: dict = Depends(require_perm(KEU))):
    return await db.keu_kategori.find({"aktif": {"$ne": False}}, {"_id": 0}).sort([("tipe", 1), ("urut", 1)]).to_list(200)


@api.post("/keuangan/kategori")
async def add_kategori(body: KategoriIn, user: dict = Depends(require_perm(KEU, write=True))):
    if body.tipe not in ("masuk", "keluar") or not body.nama.strip():
        raise HTTPException(400, "Tipe harus masuk/keluar dan nama wajib diisi")
    doc = {"id": str(uuid.uuid4()), "tipe": body.tipe, "nama": body.nama.strip(), "aktif": True, "urut": 999}
    await db.keu_kategori.insert_one(doc)
    await audit_keu(user, "create", doc["id"], f"Kategori {doc['tipe']}: {doc['nama']}", None, {"nama": doc["nama"]})
    return {k: v for k, v in doc.items() if k != "_id"}


@api.put("/keuangan/kategori/{kid}")
async def edit_kategori(kid: str, body: KategoriIn, user: dict = Depends(require_perm(KEU, write=True))):
    old = await db.keu_kategori.find_one({"id": kid}, {"_id": 0})
    if not old:
        raise HTTPException(404, "Kategori tidak ditemukan")
    await db.keu_kategori.update_one({"id": kid}, {"$set": {"nama": body.nama.strip()}})
    await db.keu_transaksi.update_many({"kategori_id": kid}, {"$set": {"kategori_nama": body.nama.strip()}})
    await audit_keu(user, "update", kid, "Ubah kategori", {"nama": old["nama"]}, {"nama": body.nama.strip()})
    return {"message": "Kategori diperbarui"}


@api.delete("/keuangan/kategori/{kid}")
async def nonaktif_kategori(kid: str, user: dict = Depends(require_perm(KEU, write=True))):
    await db.keu_kategori.update_one({"id": kid}, {"$set": {"aktif": False}})
    await audit_keu(user, "nonaktif", kid, "Nonaktifkan kategori")
    return {"message": "Kategori dinonaktifkan"}


# ---------- Transaksi ----------
class TransaksiIn(BaseModel):
    tipe: str
    tanggal: str
    kategori_id: str
    pihak: str = ""
    jumlah: float
    metode: str = "tunai"
    nomor_bukti: str = ""
    keterangan: str = ""
    proyek_id: Optional[str] = None


class KoreksiIn(BaseModel):
    jumlah_benar: float
    keterangan: str = ""


async def _validate_tx(body: TransaksiIn) -> dict:
    if body.tipe not in ("masuk", "keluar"):
        raise HTTPException(400, "Tipe harus masuk atau keluar")
    if body.metode not in ("tunai", "transfer"):
        raise HTTPException(400, "Metode harus tunai atau transfer")
    if body.jumlah <= 0:
        raise HTTPException(400, "Jumlah harus lebih dari 0")
    try:
        date.fromisoformat(body.tanggal)
    except ValueError:
        raise HTTPException(400, "Tanggal tidak valid (YYYY-MM-DD)")
    kat = await db.keu_kategori.find_one({"id": body.kategori_id, "tipe": body.tipe})
    if not kat:
        raise HTTPException(400, "Kategori tidak sesuai tipe transaksi")
    if body.proyek_id and not await db.records.find_one({"id": body.proyek_id, "kind": "pembangunan", **NOT_DELETED}):
        raise HTTPException(400, "Proyek pembangunan tidak ditemukan")
    data = body.model_dump()
    data["kategori_nama"] = kat["nama"]
    data["proyek_id"] = body.proyek_id if body.tipe == "keluar" else None
    return data


AUDIT_FIELDS = ("tipe", "tanggal", "kategori_nama", "pihak", "jumlah", "metode", "nomor_bukti", "keterangan", "proyek_id")


@api.get("/keuangan/transaksi")
async def list_transaksi(dari: Optional[str] = None, sampai: Optional[str] = None, tipe: Optional[str] = None,
                         kategori_id: Optional[str] = None, metode: Optional[str] = None, user: dict = Depends(require_perm(KEU))):
    items = await db.keu_transaksi.find(tx_query(dari, sampai, tipe, kategori_id, metode), {"_id": 0, "lampiran_path": 0}).sort(
        [("tanggal", -1), ("created_at", -1)]).to_list(5000)
    locked = {p["bulan"] async for p in db.keu_periode.find({"status": "tutup"})}
    for t in items:
        t["terkunci"] = month_of(t["tanggal"]) in locked
    return items


@api.post("/keuangan/transaksi")
async def create_transaksi_keu(body: TransaksiIn, user: dict = Depends(require_perm(KEU, write=True))):
    data = await _validate_tx(body)
    await assert_open(data["tanggal"])
    doc = {**data, "id": str(uuid.uuid4()), "lampiran_url": "", "deleted": False, "created_by": user["email"], "created_at": now_utc().isoformat()}
    await db.keu_transaksi.insert_one(doc)
    await sync_proyek(doc["proyek_id"])
    await audit_keu(user, "create", doc["id"], f"{'Pemasukan' if doc['tipe'] == 'masuk' else 'Pengeluaran'} {doc['kategori_nama']} Rp {doc['jumlah']:,.0f}".replace(",", "."),
                    None, {k: doc[k] for k in AUDIT_FIELDS})
    return {k: v for k, v in doc.items() if k != "_id"}


@api.put("/keuangan/transaksi/{tid}")
async def update_transaksi_keu(tid: str, body: TransaksiIn, user: dict = Depends(require_perm(KEU, write=True))):
    old = await db.keu_transaksi.find_one({"id": tid, **NOT_DELETED}, {"_id": 0})
    if not old:
        raise HTTPException(404, "Transaksi tidak ditemukan")
    await assert_open(old["tanggal"])
    data = await _validate_tx(body)
    await assert_open(data["tanggal"])
    await db.keu_transaksi.update_one({"id": tid}, {"$set": {**data, "updated_by": user["email"], "updated_at": now_utc().isoformat()}})
    for pid in {old.get("proyek_id"), data["proyek_id"]}:
        await sync_proyek(pid)
    await audit_keu(user, "update", tid, f"Ubah transaksi {old['kategori_nama']}", {k: old.get(k) for k in AUDIT_FIELDS}, {k: data.get(k) for k in AUDIT_FIELDS})
    return {"message": "Transaksi diperbarui"}


@api.delete("/keuangan/transaksi/{tid}")
async def delete_transaksi_keu(tid: str, user: dict = Depends(require_perm(KEU, write=True))):
    old = await db.keu_transaksi.find_one({"id": tid, **NOT_DELETED}, {"_id": 0})
    if not old:
        raise HTTPException(404, "Transaksi tidak ditemukan")
    await assert_open(old["tanggal"])
    await db.keu_transaksi.update_one({"id": tid}, {"$set": {"deleted": True, "deleted_by": user["email"], "deleted_at": now_utc().isoformat()}})
    await sync_proyek(old.get("proyek_id"))
    if old.get("tagihan_id"):
        await _recalc_tagihan(old["tagihan_id"])
    await audit_keu(user, "delete", tid, f"Hapus transaksi {old['kategori_nama']} Rp {old['jumlah']:,.0f}".replace(",", "."), {k: old.get(k) for k in AUDIT_FIELDS}, None)
    return {"message": "Transaksi dihapus"}


@api.post("/keuangan/transaksi/{tid}/koreksi")
async def koreksi_transaksi(tid: str, body: KoreksiIn, user: dict = Depends(require_perm(KEU, write=True))):
    old = await db.keu_transaksi.find_one({"id": tid, **NOT_DELETED}, {"_id": 0})
    if not old:
        raise HTTPException(404, "Transaksi tidak ditemukan")
    selisih = round(body.jumlah_benar - old["jumlah"], 2)
    if selisih == 0:
        raise HTTPException(400, "Jumlah benar sama dengan jumlah tercatat")
    today = now_utc().date().isoformat()
    await assert_open(today)
    doc = {k: old.get(k) for k in ("tipe", "kategori_id", "kategori_nama", "pihak", "metode", "proyek_id")}
    doc.update({"id": str(uuid.uuid4()), "tanggal": today, "jumlah": selisih, "nomor_bukti": f"KOREKSI-{old.get('nomor_bukti') or tid[:8]}",
                "keterangan": f"Jurnal koreksi atas transaksi {old['tanggal']} ({old.get('nomor_bukti') or '-'}): {body.keterangan}".strip(),
                "koreksi_dari": tid, "lampiran_url": "", "deleted": False, "created_by": user["email"], "created_at": now_utc().isoformat()})
    await db.keu_transaksi.insert_one(doc)
    await sync_proyek(doc.get("proyek_id"))
    await audit_keu(user, "koreksi", tid, f"Jurnal koreksi selisih Rp {selisih:,.0f}".replace(",", "."), {"jumlah": old["jumlah"]}, {"jumlah_benar": body.jumlah_benar})
    return {k: v for k, v in doc.items() if k != "_id"}


@api.post("/keuangan/transaksi/{tid}/lampiran")
async def upload_lampiran(tid: str, file: UploadFile = File(...), user: dict = Depends(require_perm(KEU, write=True))):
    old = await db.keu_transaksi.find_one({"id": tid, **NOT_DELETED})
    if not old:
        raise HTTPException(404, "Transaksi tidak ditemukan")
    await assert_open(old["tanggal"])
    data = await file.read()
    ct = file.content_type or ""
    if ct not in ("image/jpeg", "image/png", "image/webp", "application/pdf"):
        raise HTTPException(400, "Lampiran harus foto (JPG/PNG/WEBP) atau PDF")
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(400, "Lampiran maksimal 5MB")
    path = f"{APP_PREFIX}/keuangan/{tid}/{uuid.uuid4().hex}.{'pdf' if ct == 'application/pdf' else ct.split('/')[-1]}"
    put_object(path, data, ct)
    url = public_media_url(await create_media_token(path, ct, ttl_seconds=60 * 60 * 24 * 365 * 5))
    await db.keu_transaksi.update_one({"id": tid}, {"$set": {"lampiran_url": url, "lampiran_path": path}})
    await audit_keu(user, "lampiran", tid, f"Unggah bukti ({ct})")
    return {"lampiran_url": url}


# ---------- Periode ----------
@api.get("/keuangan/periode")
async def list_periode(ta: Optional[str] = None, user: dict = Depends(require_perm(KEU))):
    ta = ta or ta_of(now_utc().date().isoformat())
    y = int(ta[:4])
    months = [f"{y}-{m:02d}" for m in range(7, 13)] + [f"{y+1}-{m:02d}" for m in range(1, 7)]
    status = {p["bulan"]: p async for p in db.keu_periode.find({"bulan": {"$in": months}}, {"_id": 0})}
    out = []
    for b in months:
        n = await db.keu_transaksi.count_documents({**NOT_DELETED, "tanggal": {"$regex": f"^{b}"}})
        p = status.get(b, {})
        out.append({"bulan": b, "status": p.get("status", "buka"), "ditutup_oleh": p.get("ditutup_oleh"), "ditutup_at": p.get("ditutup_at"), "jumlah_transaksi": n})
    return {"ta": ta, "bulan": out}


async def _set_periode(user: dict, bulan: str, status: str):
    await db.keu_periode.update_one({"bulan": bulan}, {"$set": {"bulan": bulan, "status": status, "ditutup_oleh": user["email"] if status == "tutup" else None,
                                                                 "ditutup_at": now_utc().isoformat() if status == "tutup" else None}}, upsert=True)


@api.post("/keuangan/periode/{bulan}/{aksi}")
async def ubah_periode(bulan: str, aksi: str, user: dict = Depends(require_perm(KEU, write=True))):
    if aksi not in ("tutup", "buka"):
        raise HTTPException(400, "Aksi harus tutup atau buka")
    if bulan.startswith("ta-"):
        y = int(bulan[3:7])
        months = [f"{y}-{m:02d}" for m in range(7, 13)] + [f"{y+1}-{m:02d}" for m in range(1, 7)]
    else:
        months = [bulan]
    for b in months:
        await _set_periode(user, b, "tutup" if aksi == "tutup" else "buka")
    await audit_keu(user, f"periode_{aksi}", bulan, f"{'Tutup' if aksi == 'tutup' else 'Buka'} periode {bulan}")
    return {"message": f"Periode {bulan} {'ditutup' if aksi == 'tutup' else 'dibuka'}"}


# ---------- Anggaran ----------
class AnggaranItem(BaseModel):
    kategori_id: str
    target: float


class AnggaranIn(BaseModel):
    ta: str
    items: List[AnggaranItem]


@api.get("/keuangan/anggaran")
async def get_anggaran(ta: Optional[str] = None, user: dict = Depends(require_perm(KEU))):
    return await anggaran_vs_realisasi(ta or ta_of(now_utc().date().isoformat()))


@api.put("/keuangan/anggaran")
async def set_anggaran(body: AnggaranIn, user: dict = Depends(require_perm(KEU, write=True))):
    before = {a["kategori_id"]: a["target"] async for a in db.keu_anggaran.find({"ta": body.ta})}
    for it in body.items:
        if it.target < 0:
            raise HTTPException(400, "Target tidak boleh negatif")
        await db.keu_anggaran.update_one({"ta": body.ta, "kategori_id": it.kategori_id}, {"$set": {"target": it.target}}, upsert=True)
    await audit_keu(user, "anggaran", body.ta, f"Atur anggaran TA {body.ta}", before, {i.kategori_id: i.target for i in body.items})
    return {"message": "Anggaran disimpan"}


# ---------- Tagihan SPP (manual per santri) ----------
class TagihanIn(BaseModel):
    santri_ids: List[str]
    bulan: str
    nominal: float
    keterangan: str = "SPP/Syahriyah"


class BayarIn(BaseModel):
    jumlah: float
    metode: str = "tunai"
    tanggal: str
    nomor_bukti: str = ""


async def _recalc_tagihan(tag_id: str):
    tag = await db.keu_tagihan.find_one({"id": tag_id})
    if not tag:
        return
    paid = sum([t["jumlah"] async for t in db.keu_transaksi.find({"tagihan_id": tag_id, **NOT_DELETED})])
    await db.keu_tagihan.update_one({"id": tag_id}, {"$set": {"dibayar": paid, "status": "lunas" if paid >= tag["nominal"] else ("sebagian" if paid > 0 else "belum")}})


@api.get("/keuangan/tagihan")
async def list_tagihan(status: Optional[str] = None, user: dict = Depends(require_perm(KEU))):
    q = dict(NOT_DELETED)
    if status:
        q["status"] = status
    return await db.keu_tagihan.find(q, {"_id": 0}).sort([("bulan", -1), ("santri_nama", 1)]).to_list(10000)


@api.post("/keuangan/tagihan")
async def create_tagihan(body: TagihanIn, user: dict = Depends(require_perm(KEU, write=True))):
    if body.nominal <= 0 or not body.santri_ids or len(body.bulan) != 7:
        raise HTTPException(400, "Pilih santri, bulan (YYYY-MM), dan nominal > 0")
    santri = await db.santri.find({"id": {"$in": body.santri_ids}, **NOT_DELETED}, {"_id": 0, "id": 1, "nama": 1, "nis": 1, "kelas": 1, "asrama": 1}).to_list(5000)
    made = 0
    for s in santri:
        if await db.keu_tagihan.find_one({"santri_id": s["id"], "bulan": body.bulan, "keterangan": body.keterangan, **NOT_DELETED}):
            continue
        await db.keu_tagihan.insert_one({"id": str(uuid.uuid4()), "santri_id": s["id"], "santri_nama": s["nama"], "nis": s["nis"], "kelas": s.get("kelas", ""),
                                         "asrama": s.get("asrama", ""), "bulan": body.bulan, "nominal": body.nominal, "keterangan": body.keterangan,
                                         "dibayar": 0.0, "status": "belum", "deleted": False, "created_by": user["email"], "created_at": now_utc().isoformat()})
        made += 1
    await audit_keu(user, "tagihan", body.bulan, f"Buat {made} tagihan {body.keterangan} {body.bulan} @ Rp {body.nominal:,.0f}".replace(",", "."))
    return {"message": f"{made} tagihan dibuat", "dibuat": made}


@api.post("/keuangan/tagihan/{tag_id}/bayar")
async def bayar_tagihan(tag_id: str, body: BayarIn, user: dict = Depends(require_perm(KEU, write=True))):
    tag = await db.keu_tagihan.find_one({"id": tag_id, **NOT_DELETED})
    if not tag:
        raise HTTPException(404, "Tagihan tidak ditemukan")
    sisa = tag["nominal"] - tag.get("dibayar", 0)
    if body.jumlah <= 0 or body.jumlah > sisa:
        raise HTTPException(400, f"Jumlah harus 1 – Rp {sisa:,.0f}".replace(",", "."))
    kat = await db.keu_kategori.find_one({"tipe": "masuk", "nama": "SPP/Syahriyah"}) or await db.keu_kategori.find_one({"tipe": "masuk"})
    tx = TransaksiIn(tipe="masuk", tanggal=body.tanggal, kategori_id=kat["id"], pihak=f"{tag['santri_nama']} ({tag['nis']})", jumlah=body.jumlah,
                     metode=body.metode, nomor_bukti=body.nomor_bukti, keterangan=f"{tag['keterangan']} {tag['bulan']}")
    res = await create_transaksi_keu(tx, user)
    await db.keu_transaksi.update_one({"id": res["id"]}, {"$set": {"tagihan_id": tag_id, "santri_id": tag["santri_id"]}})
    await _recalc_tagihan(tag_id)
    return {"message": "Pembayaran tercatat", "transaksi_id": res["id"]}


@api.delete("/keuangan/tagihan/{tag_id}")
async def hapus_tagihan(tag_id: str, user: dict = Depends(require_perm(KEU, write=True))):
    tag = await db.keu_tagihan.find_one({"id": tag_id, **NOT_DELETED})
    if not tag:
        raise HTTPException(404, "Tagihan tidak ditemukan")
    if tag.get("dibayar", 0) > 0:
        raise HTTPException(400, "Tagihan yang sudah dibayar tidak bisa dihapus")
    await db.keu_tagihan.update_one({"id": tag_id}, {"$set": {"deleted": True}})
    await audit_keu(user, "hapus_tagihan", tag_id, f"{tag['santri_nama']} {tag['bulan']}")
    return {"message": "Tagihan dihapus"}


@api.get("/keuangan/tunggakan")
async def get_tunggakan(user: dict = Depends(require_perm(KEU))):
    return await tunggakan()


# ---------- Pengaturan ----------
class Penandatangan(BaseModel):
    jabatan: str
    nama: str


class PengaturanIn(BaseModel):
    saldo_awal_kas: float
    saldo_awal_bank: float
    penandatangan: List[Penandatangan]


@api.get("/keuangan/pengaturan")
async def get_pengaturan(user: dict = Depends(require_perm(KEU))):
    return await pengaturan()


@api.put("/keuangan/pengaturan")
async def set_pengaturan(body: PengaturanIn, user: dict = Depends(require_perm(KEU, write=True))):
    before = await pengaturan()
    data = body.model_dump()
    await db.app_config.update_one({"_id": "keuangan_pengaturan"}, {"$set": data}, upsert=True)
    await audit_keu(user, "pengaturan", "pengaturan", "Ubah pengaturan keuangan", before, data)
    return await pengaturan()


@api.delete("/keuangan/data-contoh")
async def hapus_data_contoh(user: dict = Depends(require_perm("pengguna", write=True))):
    r = await db.keu_transaksi.update_many({"contoh": True, **NOT_DELETED}, {"$set": {"deleted": True, "deleted_by": user["email"]}})
    await db.keu_tagihan.update_many({"contoh": True}, {"$set": {"deleted": True}})
    await db.records.update_many({"contoh": True}, {"$set": {"deleted": True}})
    await db.keu_anggaran.delete_many({"contoh": True})
    await audit_keu(user, "hapus_data_contoh", "keuangan", f"{r.modified_count} transaksi contoh dihapus")
    return {"message": f"{r.modified_count} transaksi contoh dihapus"}


# ---------- Laporan & Dashboard ----------
def _resolve_range(ta: Optional[str], dari: Optional[str], sampai: Optional[str], bulan: Optional[str]) -> tuple:
    if dari and sampai:
        return dari, sampai
    if bulan:
        y, m = int(bulan[:4]), int(bulan[5:7])
        last = (date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)).isoformat()
        return f"{bulan}-01", last
    return ta_range(ta or ta_of(now_utc().date().isoformat()))


def _prev_range(dari: str, sampai: str) -> tuple:
    d0, d1 = date.fromisoformat(dari), date.fromisoformat(sampai)
    span = d1 - d0
    return (d0 - span - timedelta(days=1)).isoformat(), (d0 - timedelta(days=1)).isoformat()


def _pct(cur: float, prev: float) -> Optional[float]:
    return round(100 * (cur - prev) / abs(prev), 1) if prev else None


@api.get("/keuangan/laporan")
async def laporan(ta: Optional[str] = None, dari: Optional[str] = None, sampai: Optional[str] = None, bulan: Optional[str] = None,
                  kategori_id: Optional[str] = None, metode: Optional[str] = None, mode: str = "bulanan", user: dict = Depends(require_perm(KEU))):
    dari, sampai = _resolve_range(ta, dari, sampai, bulan)
    r = await ringkasan(dari, sampai, kategori_id, metode, mode)
    r["anggaran"] = await anggaran_vs_realisasi(ta_of(sampai))
    r["tunggakan"] = await tunggakan()
    return r


async def _reminders(user: dict, avr: dict, tung: dict) -> list:
    today = now_utc().date()
    out = []
    if tung["jumlah_tagihan"]:
        out.append({"key": "tunggakan", "level": "warning", "pesan": f"{tung['jumlah_tagihan']} tagihan SPP belum lunas (Rp {tung['total']:,.0f})".replace(",", ".")})
    for k in avr["kategori"]:
        if k["tipe"] == "keluar" and k["persen"] is not None and k["persen"] >= 90:
            out.append({"key": f"anggaran-{k['kategori_id']}", "level": "danger" if k["persen"] >= 100 else "warning",
                        "pesan": f"Anggaran {k['kategori']} terserap {k['persen']}%"})
    prev_month = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    if not await db.keu_periode.find_one({"bulan": prev_month, "status": "tutup"}):
        out.append({"key": f"periode-{prev_month}", "level": "info", "pesan": f"Periode {prev_month} belum ditutup"})
    stamp = today.isoformat()
    for r in out:
        key = f"keu:{r['key']}:{stamp}"
        if not await db.notifikasi.find_one({"user_id": user["id"], "key": key}):
            await db.notifikasi.insert_one({"id": str(uuid.uuid4()), "user_id": user["id"], "key": key, "jenis": "keuangan", "judul": "Pengingat Keuangan",
                                            "pesan": r["pesan"], "dibaca": False, "created_at": now_utc().isoformat()})
    return out


@api.get("/keuangan/dashboard")
async def dashboard_keu(ta: Optional[str] = None, dari: Optional[str] = None, sampai: Optional[str] = None, bulan: Optional[str] = None,
                        user: dict = Depends(require_perm(KEU))):
    dari, sampai = _resolve_range(ta, dari, sampai, bulan)
    cur = await ringkasan(dari, sampai)
    pd0, pd1 = _prev_range(dari, sampai)
    prev = await ringkasan(pd0, pd1)
    ref = min(date.fromisoformat(sampai), now_utc().date())
    m_d, m_s = _resolve_range(None, None, None, ref.strftime("%Y-%m"))
    bulan_ini = await ringkasan(m_d, m_s)
    pm = (ref.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    bulan_lalu = await ringkasan(*_resolve_range(None, None, None, pm))
    end12 = ref.replace(day=1)
    start12 = date(end12.year - (1 if end12.month < 12 else 0), (end12.month % 12) + 1, 1)
    tren = await ringkasan(start12.isoformat(), m_s, mode="bulanan")
    tri = await ringkasan(dari, sampai, mode="triwulan")
    saldo_now = await saldo_sebelum((sampai and (date.fromisoformat(sampai) + timedelta(days=1)).isoformat()))
    avr = await anggaran_vs_realisasi(ta_of(sampai))
    tung = await tunggakan()
    keluar_target = sum(k["target"] for k in avr["kategori"] if k["tipe"] == "keluar")
    keluar_real = sum(k["realisasi"] for k in avr["kategori"] if k["tipe"] == "keluar")
    masuk_target = sum(k["target"] for k in avr["kategori"] if k["tipe"] == "masuk")
    masuk_real = sum(k["realisasi"] for k in avr["kategori"] if k["tipe"] == "masuk")
    txs = cur.pop("transaksi")
    return {
        "range": {"dari": dari, "sampai": sampai, "ta": ta_of(sampai)},
        "kpi": {
            "pemasukan": cur["pemasukan"], "pemasukan_pct": _pct(cur["pemasukan"], prev["pemasukan"]),
            "pengeluaran": cur["pengeluaran"], "pengeluaran_pct": _pct(cur["pengeluaran"], prev["pengeluaran"]),
            "surplus": cur["surplus"], "surplus_pct": _pct(cur["surplus"], prev["surplus"]),
            "pemasukan_bulan": bulan_ini["pemasukan"], "pemasukan_bulan_pct": _pct(bulan_ini["pemasukan"], bulan_lalu["pemasukan"]),
            "pengeluaran_bulan": bulan_ini["pengeluaran"], "pengeluaran_bulan_pct": _pct(bulan_ini["pengeluaran"], bulan_lalu["pengeluaran"]),
            "bulan_label": ref.strftime("%Y-%m"),
            "saldo_kas": saldo_now["kas"], "saldo_bank": saldo_now["bank"], "saldo_total": saldo_now["total"],
            "penyerapan_anggaran": round(100 * keluar_real / keluar_target, 1) if keluar_target else None,
            "capaian_penerimaan": round(100 * masuk_real / masuk_target, 1) if masuk_target else None,
            "target_penerimaan": masuk_target, "realisasi_penerimaan": masuk_real,
            "tunggakan": tung["total"], "tunggakan_jumlah": tung["jumlah_tagihan"],
        },
        "arus_kas": {"saldo_awal": cur["saldo_awal"], "pemasukan": cur["pemasukan"], "pengeluaran": cur["pengeluaran"], "saldo_akhir": cur["saldo_akhir"]},
        "tren_bulanan": tren["rekap"], "triwulan": tri["rekap"],
        "komposisi_masuk": cur["per_kategori_masuk"], "komposisi_keluar": cur["per_kategori_keluar"],
        "anggaran": avr,
        "top_pengeluaran": sorted([t for t in txs if t["tipe"] == "keluar"], key=lambda t: -t["jumlah"])[:5],
        "terbaru": sorted(txs, key=lambda t: (t["tanggal"], t.get("created_at", "")), reverse=True)[:10],
        "pengingat": await _reminders(user, avr, tung),
    }


# ---------- Ekspor ----------
def rp(n: float) -> str:
    return f"Rp {n:,.0f}".replace(",", ".")


def tgl_id(d: str) -> str:
    bulan = ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November", "Desember"]
    x = date.fromisoformat(d)
    return f"{x.day} {bulan[x.month - 1]} {x.year}"


async def _pdf_laporan(title: str, r: dict, sections: List[tuple]) -> bytes:
    p = await pengaturan()
    prof = await db.app_config.find_one({"_id": "profil_pondok"}) or {}
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, topMargin=1.4 * cm, bottomMargin=1.6 * cm, leftMargin=1.6 * cm, rightMargin=1.6 * cm)
    st = getSampleStyleSheet()
    logo = ROOT_DIR / "assets" / "logo.png"
    kop = [[RLImage(str(logo), width=2 * cm, height=2 * cm) if logo.exists() else "",
            [Paragraph("<b>YAYASAN PONDOK PESANTREN AL-JAUHAR TUNGKARAN</b>", st["Heading3"]),
             Paragraph(prof.get("alamat") or "Desa Tungkaran, Martapura, Kabupaten Banjar, Kalimantan Selatan", st["BodyText"])]]]
    kt = Table(kop, colWidths=[2.4 * cm, 15 * cm])
    kt.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, 0), 1.5, colors.HexColor("#065F46"))]))
    story = [kt, Spacer(1, 0.4 * cm), Paragraph(f"<b>{title}</b>", st["Title"]),
             Paragraph(f"Periode {tgl_id(r['dari'])} s.d. {tgl_id(r['sampai'])}", st["Normal"]), Spacer(1, 0.4 * cm)]
    for heading, rows, widths in sections:
        story.append(Paragraph(f"<b>{heading}</b>", st["Heading4"]))
        if len(rows) <= 1:
            story.append(Paragraph("<i>Tidak ada data.</i>", st["Normal"]))
        else:
            t = Table([[Paragraph(str(c), st["BodyText"]) for c in row] for row in rows], colWidths=widths, repeatRows=1)
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#065F46")), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                                   ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#CBD5E1")), ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                                   ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")])]))
            story.append(t)
        story.append(Spacer(1, 0.35 * cm))
    story.append(Spacer(1, 0.6 * cm))
    story.append(Paragraph(f"Tungkaran, {tgl_id(now_utc().date().isoformat())}", st["Normal"]))
    signers = p["penandatangan"] or DEFAULT_PENGATURAN["penandatangan"]
    sig = Table([[s["jabatan"] for s in signers], ["\n\n\n" for _ in signers], [f"( {s['nama']} )" for s in signers]],
                colWidths=[17.5 * cm / len(signers)] * len(signers))
    sig.setStyle(TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"), ("FONTSIZE", (0, 0), (-1, -1), 10)]))
    story.append(sig)

    def footer(canvas, d):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748B"))
        canvas.drawString(1.6 * cm, 0.9 * cm, f"{title} · Al-Jauhar Tungkaran")
        canvas.drawRightString(A4[0] - 1.6 * cm, 0.9 * cm, f"Halaman {d.page}")
        canvas.restoreState()
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


@api.get("/keuangan/laporan/export")
async def export_laporan(format: str = "pdf", jenis: str = "lengkap", ta: Optional[str] = None, dari: Optional[str] = None, sampai: Optional[str] = None,
                         bulan: Optional[str] = None, kategori_id: Optional[str] = None, metode: Optional[str] = None, mode: str = "bulanan",
                         user: dict = Depends(require_perm(KEU))):
    r = await laporan(ta, dari, sampai, bulan, kategori_id, metode, mode, user)
    arus = [["Uraian", "Jumlah"], ["Saldo awal", rp(r["saldo_awal"])], ["Total pemasukan", rp(r["pemasukan"])],
            ["Total pengeluaran", rp(r["pengeluaran"])], ["Surplus / (Defisit)", rp(r["surplus"])], ["Saldo akhir", rp(r["saldo_akhir"])]]
    rekap = [["Periode", "Pemasukan", "Pengeluaran", "Surplus/Defisit"]] + [[x["periode"], rp(x["masuk"]), rp(x["keluar"]), rp(x["surplus"])] for x in r["rekap"]]
    kat_m = [["Kategori pemasukan", "Jumlah"]] + [[x["kategori"], rp(x["jumlah"])] for x in r["per_kategori_masuk"]]
    kat_k = [["Kategori pengeluaran", "Jumlah"]] + [[x["kategori"], rp(x["jumlah"])] for x in r["per_kategori_keluar"]]
    ang = [["Kategori", "Tipe", "Anggaran", "Realisasi", "%"]] + [[k["kategori"], k["tipe"], rp(k["target"]), rp(k["realisasi"]), f"{k['persen']}%" if k["persen"] is not None else "-"] for k in r["anggaran"]["kategori"]]
    proy = [["Proyek", "Anggaran", "Realisasi", "%"]] + [[p["nama"], rp(p["anggaran"]), rp(p["realisasi"]), f"{p['persen']}%" if p["persen"] is not None else "-"] for p in r["anggaran"]["proyek"]]
    tung = [["Kelas", "Santri", "Tagihan", "Total tunggakan"]] + [[g["grup"], g["jumlah_santri"], g["jumlah_tagihan"], rp(g["total"])] for g in r["tunggakan"]["per_kelas"]]
    tx = [["Tanggal", "Tipe", "Kategori", "Pihak", "Metode", "No. Bukti", "Jumlah"]] + [
        [t["tanggal"], "Masuk" if t["tipe"] == "masuk" else "Keluar", t["kategori_nama"], t.get("pihak", ""), t.get("metode", ""), t.get("nomor_bukti", ""), rp(t["jumlah"])] for t in r["transaksi"]]
    fname = f"laporan_keuangan_{r['dari']}_{r['sampai']}"
    if format == "xlsx":
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as w:
            for name, rows in [("Arus Kas", arus), ("Rekap", rekap), ("Pemasukan per Kategori", kat_m), ("Pengeluaran per Kategori", kat_k),
                               ("Anggaran vs Realisasi", ang), ("Proyek", proy), ("Tunggakan SPP", tung), ("Transaksi", tx)]:
                pd.DataFrame(rows[1:], columns=rows[0]).to_excel(w, sheet_name=name[:31], index=False)
        buf.seek(0)
        await audit_keu(user, "export", "laporan", f"Ekspor Excel {r['dari']}–{r['sampai']}")
        return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                 headers={"Content-Disposition": f"attachment; filename={fname}.xlsx"})
    W = 17.8 * cm
    if jenis == "eksekutif":
        title, sections = "Ringkasan Eksekutif Keuangan", [("Arus Kas", arus, [W * .6, W * .4]), ("Rekap per Periode", rekap, [W * .28, W * .24, W * .24, W * .24]),
                                                            ("Anggaran vs Realisasi", ang, [W * .34, W * .12, W * .2, W * .2, W * .14])]
    else:
        title, sections = "Laporan Pertanggungjawaban Keuangan", [
            ("1. Laporan Arus Kas", arus, [W * .6, W * .4]), ("2. Surplus/Defisit per Periode", rekap, [W * .28, W * .24, W * .24, W * .24]),
            ("3. Pemasukan per Kategori", kat_m, [W * .6, W * .4]), ("4. Pengeluaran per Kategori", kat_k, [W * .6, W * .4]),
            ("5. Anggaran vs Realisasi", ang, [W * .34, W * .12, W * .2, W * .2, W * .14]), ("6. Proyek Pembangunan", proy, [W * .4, W * .22, W * .22, W * .16]),
            ("7. Rekap Tunggakan SPP per Kelas", tung, [W * .3, W * .2, W * .2, W * .3]),
            ("8. Rincian Transaksi", tx, [W * .13, W * .09, W * .2, W * .2, W * .1, W * .12, W * .16])]
    pdf = await _pdf_laporan(title, r, sections)
    await audit_keu(user, "export", "laporan", f"Ekspor PDF {jenis} {r['dari']}–{r['sampai']}")
    return StreamingResponse(io.BytesIO(pdf), media_type="application/pdf", headers={"Content-Disposition": f"attachment; filename={fname}.pdf"})


# ---------- Seed: kategori bawaan + data contoh 12 bulan ----------
async def seed_keuangan():
    if not await db.keu_kategori.count_documents({}):
        for tipe, names in DEFAULT_KATEGORI.items():
            for i, n in enumerate(names):
                await db.keu_kategori.insert_one({"id": str(uuid.uuid4()), "tipe": tipe, "nama": n, "aktif": True, "urut": i})
    if await db.app_config.find_one({"_id": "keu_seed_v1"}):
        return
    rnd = random.Random(2026)
    kat = {(k["tipe"], k["nama"]): k for k in await db.keu_kategori.find({}, {"_id": 0}).to_list(100)}
    proyek = await db.records.find_one({"kind": "pembangunan", **NOT_DELETED})
    if not proyek:
        proyek = {"id": str(uuid.uuid4()), "kind": "pembangunan", "nama": "Pembangunan Asrama Putra Baru (contoh)", "deskripsi": "Asrama 2 lantai, 12 kamar",
                  "anggaran": 450000000, "realisasi": 0, "progres": 45, "status": "berjalan", "target_selesai": "2027-06-30", "deleted": False,
                  "contoh": True, "created_by": "seed", "created_at": now_utc().isoformat()}
        await db.records.insert_one(dict(proyek))
    today = now_utc().date()
    first = today.replace(day=1)
    plan_in = [("SPP/Syahriyah", 52e6, 62e6, "transfer"), ("Infaq/Sedekah", 3e6, 8e6, "tunai"), ("Usaha Pondok (kantin, koperasi, laundry)", 6e6, 11e6, "tunai"),
               ("Wakaf dan Donasi", 2e6, 25e6, "transfer")]
    plan_out = [("Gaji dan Honor Asatidz/Staf", 24e6, 26e6, "transfer"), ("Konsumsi/Dapur", 14e6, 18e6, "transfer"), ("Listrik/Air/Internet", 3e6, 4.5e6, "transfer"),
                ("Operasional Harian", 2.5e6, 5e6, "tunai"), ("Kegiatan dan Program", 1e6, 7e6, "tunai"), ("Pendidikan (KMI)", 1.5e6, 4e6, "transfer"),
                ("Kesehatan", 0.5e6, 2e6, "tunai"), ("Transportasi", 0.8e6, 2e6, "tunai"), ("Pembangunan dan Perawatan", 8e6, 22e6, "transfer")]
    docs, n = [], 0
    already = await db.keu_transaksi.count_documents({"contoh": True})
    for back in range(11, -1, -1) if not already else []:
        idx = first.year * 12 + first.month - 1 - back
        y, m = idx // 12, idx % 12 + 1
        last_day = 28
        for nama, lo, hi, met in plan_in + plan_out:
            tipe = "masuk" if (nama, lo, hi, met) in plan_in else "keluar"
            k = kat[(tipe, nama)]
            n += 1
            day = rnd.randint(2, last_day)
            if date(y, m, day) > today:
                continue
            docs.append({"id": str(uuid.uuid4()), "tipe": tipe, "tanggal": date(y, m, day).isoformat(), "kategori_id": k["id"], "kategori_nama": nama,
                         "pihak": "Wali santri" if tipe == "masuk" else "Vendor / penerima", "jumlah": float(round(rnd.uniform(lo, hi), -4)), "metode": met,
                         "nomor_bukti": f"{'BKM' if tipe == 'masuk' else 'BKK'}-{y}{m:02d}-{n:04d}", "keterangan": f"{nama} (data contoh)",
                         "proyek_id": proyek["id"] if nama == "Pembangunan dan Perawatan" else None, "lampiran_url": "", "deleted": False, "contoh": True,
                         "created_by": "seed", "created_at": now_utc().isoformat()})
        if m == 7:
            docs.append({"id": str(uuid.uuid4()), "tipe": "masuk", "tanggal": date(y, 7, 15).isoformat(), "kategori_id": kat[("masuk", "Uang Pangkal/Pendaftaran")]["id"],
                         "kategori_nama": "Uang Pangkal/Pendaftaran", "pihak": "Santri baru", "jumlah": 85e6, "metode": "transfer", "nomor_bukti": f"BKM-{y}07-PSB",
                         "keterangan": "Uang pangkal santri baru (data contoh)", "proyek_id": None, "lampiran_url": "", "deleted": False, "contoh": True,
                         "created_by": "seed", "created_at": now_utc().isoformat()})
    if docs:
        await db.keu_transaksi.insert_many(docs)
    await sync_proyek(proyek["id"])
    ta = ta_of(today.isoformat())
    targets = {"SPP/Syahriyah": 690e6, "Infaq/Sedekah": 60e6, "Usaha Pondok (kantin, koperasi, laundry)": 100e6, "Wakaf dan Donasi": 150e6,
               "Uang Pangkal/Pendaftaran": 80e6, "Gaji dan Honor Asatidz/Staf": 300e6, "Konsumsi/Dapur": 190e6, "Listrik/Air/Internet": 45e6,
               "Operasional Harian": 45e6, "Kegiatan dan Program": 40e6, "Pendidikan (KMI)": 30e6, "Kesehatan": 12e6, "Transportasi": 15e6,
               "Pembangunan dan Perawatan": 150e6}
    for (tipe, nama), k in kat.items():
        if nama in targets and not await db.keu_anggaran.find_one({"ta": ta, "kategori_id": k["id"]}):
            await db.keu_anggaran.insert_one({"ta": ta, "kategori_id": k["id"], "target": targets[nama], "contoh": True})
    if not await db.app_config.find_one({"_id": "keuangan_pengaturan"}):
        await db.app_config.insert_one({"_id": "keuangan_pengaturan", **DEFAULT_PENGATURAN, "saldo_awal_kas": 15e6, "saldo_awal_bank": 120e6})
    santri = await db.santri.find(NOT_DELETED, {"_id": 0}).limit(6).to_list(6)
    for s in santri:
        for back in (1, 2):
            b = (today.replace(day=1) - timedelta(days=28 * back)).strftime("%Y-%m")
            if not await db.keu_tagihan.find_one({"santri_id": s["id"], "bulan": b}):
                await db.keu_tagihan.insert_one({"id": str(uuid.uuid4()), "santri_id": s["id"], "santri_nama": s["nama"], "nis": s["nis"], "kelas": s.get("kelas", ""),
                                                 "asrama": s.get("asrama", ""), "bulan": b, "nominal": 450000.0, "keterangan": "SPP/Syahriyah", "dibayar": 0.0,
                                                 "status": "belum", "deleted": False, "contoh": True, "created_by": "seed", "created_at": now_utc().isoformat()})
    await db.app_config.insert_one({"_id": "keu_seed_v1", "at": now_utc().isoformat(), "transaksi": len(docs)})
    logger.info(f"Data contoh keuangan dibuat: {len(docs)} transaksi")
