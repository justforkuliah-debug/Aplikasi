"""Iteration 5: Absensi Excel upload, Prestasi Santri, Buku Tabungan."""
import os
import io
import uuid
import pytest
import requests
import pandas as pd
from pymongo import MongoClient

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
S1 = "448e96cc-c222-416f-8190-67e44fd86a4a"  # SANTRI001 linked to wali
TEST_DATE = "2023-03-15"

# 1x1 PNG
PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")


def login(e, p):
    r = requests.post(f"{API}/auth/login", json={"email": e, "password": p}, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="module")
def adm():
    return login("qa.admin@pesantren.id", "QaAdmin#Preview2026")


@pytest.fixture(scope="module")
def lem():
    return login("qa.lembaga@pesantren.id", "QaLembaga#Preview2026")


@pytest.fixture(scope="module")
def wali():
    return login("qa.wali@pesantren.id", "QaWali#Preview2026")


@pytest.fixture(scope="module")
def mongo():
    env = {}
    for line in open("/app/backend/.env"):
        if "=" in line:
            k, v = line.strip().split("=", 1)
            env[k] = v.strip('"')
    c = MongoClient(env["MONGO_URL"])
    return c[env["DB_NAME"]]


@pytest.fixture(scope="module")
def other_santri(mongo):
    """TEST_ santri belonging to a foreign lembaga (inserted directly, removed after)."""
    sid = str(uuid.uuid4())
    mongo.santri.insert_one({"id": sid, "nis": "TEST" + uuid.uuid4().hex[:6], "nama": "TEST_Foreign",
                             "lembaga_id": "TEST_other_lembaga", "kode_unik": "TESTF" + uuid.uuid4().hex[:5]})
    yield sid
    mongo.santri.delete_one({"id": sid})
    mongo.prestasi.delete_many({"santri_id": sid})
    mongo.tabungan.delete_many({"santri_id": sid})


@pytest.fixture(scope="module")
def created(mongo):
    ids = {"prestasi": [], "tabungan": []}
    yield ids
    for pid in ids["prestasi"]:
        mongo.prestasi.delete_one({"id": pid})
    for tid in ids["tabungan"]:
        mongo.tabungan.delete_one({"id": tid})
    mongo.absensi.delete_many({"santri_id": S1, "tanggal": TEST_DATE, "recorded_by": "lembaga@pesantren.id"})


def mk_prestasi(h, sid=S1, file=None, judul="TEST_Juara"):
    data = {"santri_id": sid, "judul": judul, "kategori": "akademik", "tingkat": "provinsi",
            "tanggal": "2024-05-01", "deskripsi": "TEST desc"}
    files = {"sertifikat": file} if file else None
    return requests.post(f"{API}/prestasi", data=data, files=files, headers=h, timeout=60)


# ---------- Absensi Excel ----------
def test_absensi_template(lem):
    r = requests.get(f"{API}/absensi/template", headers=lem, timeout=30)
    assert r.status_code == 200
    df = pd.read_excel(io.BytesIO(r.content))
    assert {"nis", "tanggal", "semester", "status"}.issubset(set(df.columns))


def test_absensi_template_forbidden_wali(wali):
    assert requests.get(f"{API}/absensi/template", headers=wali, timeout=30).status_code == 403


def test_absensi_upload_upsert_and_errors(lem, created):
    def upload(status):
        df = pd.DataFrame([
            {"nis": "20240001", "nama": "A", "tanggal": TEST_DATE, "semester": "Ganjil 2022/2023", "status": status, "catatan": "TEST"},
            {"nis": "X999TEST", "nama": "X", "tanggal": TEST_DATE, "semester": "Ganjil 2022/2023", "status": "hadir", "catatan": ""},
            {"nis": "20240001", "nama": "A", "tanggal": TEST_DATE, "semester": "Ganjil 2022/2023", "status": "bolos", "catatan": ""},
        ])
        buf = io.BytesIO(); df.to_excel(buf, index=False); buf.seek(0)
        return requests.post(f"{API}/absensi/upload", headers=lem, timeout=60,
                             files={"file": ("a.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    r = upload("izin")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["diproses"] == 1 and d["dilewati"] == 2
    assert any("X999TEST" in e for e in d["errors"]), d
    assert any("bolos" in e for e in d["errors"])
    r2 = upload("sakit")
    assert r2.status_code == 200
    recs = requests.get(f"{API}/absensi/santri/{S1}", headers=lem, timeout=30).json()["records"]
    same = [x for x in recs if x["tanggal"] == TEST_DATE]
    assert len(same) == 1 and same[0]["status"] == "sakit"


def test_absensi_upload_invalid_file(lem):
    r = requests.post(f"{API}/absensi/upload", headers=lem, files={"file": ("a.xlsx", b"notexcel", "application/octet-stream")}, timeout=30)
    assert r.status_code == 400


def test_absensi_upload_missing_columns(lem):
    buf = io.BytesIO(); pd.DataFrame([{"nis": "20240001"}]).to_excel(buf, index=False)
    r = requests.post(f"{API}/absensi/upload", headers=lem, files={"file": ("a.xlsx", buf.getvalue(), "application/octet-stream")}, timeout=30)
    assert r.status_code == 400


def test_absensi_upload_blank_tanggal(lem, mongo):
    """Row with empty tanggal should be rejected, not stored as 'NaT'."""
    buf = io.BytesIO()
    pd.DataFrame([{"nis": "20240001", "tanggal": None, "semester": "TEST", "status": "hadir"}]).to_excel(buf, index=False)
    r = requests.post(f"{API}/absensi/upload", headers=lem, files={"file": ("a.xlsx", buf.getvalue(), "application/octet-stream")}, timeout=30)
    bad = mongo.absensi.find_one({"santri_id": S1, "tanggal": "NaT"})
    if bad:
        mongo.absensi.delete_one({"_id": bad["_id"]})
    assert r.status_code == 200
    assert bad is None, f"Blank tanggal stored as NaT: response={r.json()}"


# ---------- Prestasi ----------
def test_prestasi_create_lembaga_with_cert_and_media(lem, created):
    r = mk_prestasi(lem, file=("c.png", PNG, "image/png"))
    assert r.status_code == 200, r.text
    d = r.json(); created["prestasi"].append(d["id"])
    assert d["judul"] == "TEST_Juara" and "/api/media/" in d["sertifikat_url"]
    m = requests.get(d["sertifikat_url"], timeout=30)
    assert m.status_code == 200 and m.headers["content-type"].startswith("image/")
    lst = requests.get(f"{API}/prestasi/santri/{S1}", headers=lem, timeout=30).json()
    assert any(p["id"] == d["id"] for p in lst)


def test_prestasi_create_admin_no_cert(adm, created):
    r = mk_prestasi(adm, judul="TEST_Admin")
    assert r.status_code == 200
    created["prestasi"].append(r.json()["id"])
    assert r.json()["sertifikat_url"] == ""


def test_prestasi_non_image_rejected(lem):
    r = mk_prestasi(lem, file=("c.pdf", b"%PDF-1.4", "application/pdf"))
    assert r.status_code == 400


def test_prestasi_big_image_rejected(lem):
    r = mk_prestasi(lem, file=("c.png", b"\0" * (3 * 1024 * 1024 + 10), "image/png"))
    assert r.status_code == 400


def test_prestasi_lembaga_cross_403(lem, adm, other_santri, created):
    assert mk_prestasi(lem, sid=other_santri).status_code == 403
    assert requests.get(f"{API}/prestasi/santri/{other_santri}", headers=lem, timeout=30).status_code == 403
    r = mk_prestasi(adm, sid=other_santri)
    assert r.status_code == 200
    pid = r.json()["id"]; created["prestasi"].append(pid)
    assert requests.delete(f"{API}/prestasi/{pid}", headers=lem, timeout=30).status_code == 403


def test_prestasi_wali(wali, lem, other_santri, created):
    assert requests.get(f"{API}/prestasi/santri/{S1}", headers=wali, timeout=30).status_code == 200
    assert requests.get(f"{API}/prestasi/santri/{other_santri}", headers=wali, timeout=30).status_code == 403
    assert mk_prestasi(wali).status_code == 403
    pid = created["prestasi"][0]
    assert requests.delete(f"{API}/prestasi/{pid}", headers=wali, timeout=30).status_code == 403


def test_prestasi_404(adm):
    assert mk_prestasi(adm, sid="nonexistent").status_code == 404
    assert requests.delete(f"{API}/prestasi/nonexistent", headers=adm, timeout=30).status_code == 404


def test_rapor_contains_prestasi(adm, created):
    r = requests.get(f"{API}/rapor/{S1}", headers=adm, timeout=60)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    import subprocess, tempfile
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(r.content); f.flush()
        text = subprocess.run(["pdftotext", f.name, "-"], capture_output=True, text=True).stdout
    assert "Prestasi Santri" in text and "TEST_Juara" in text


def test_prestasi_delete(lem):
    r = mk_prestasi(lem, judul="TEST_Del")
    pid = r.json()["id"]
    assert requests.delete(f"{API}/prestasi/{pid}", headers=lem, timeout=30).status_code == 200
    lst = requests.get(f"{API}/prestasi/santri/{S1}", headers=lem, timeout=30).json()
    assert all(p["id"] != pid for p in lst)


# ---------- Tabungan ----------
def tx(h, sid, tipe, nominal):
    return requests.post(f"{API}/tabungan/transaksi", headers=h, timeout=30,
                         json={"santri_id": sid, "tipe": tipe, "nominal": nominal, "catatan": "TEST_tx"})


def test_tabungan_setor_tarik_saldo(lem, adm, created):
    s0 = requests.get(f"{API}/tabungan/santri/{S1}", headers=lem, timeout=30).json()["saldo"]
    r = tx(lem, S1, "setor", 10000); assert r.status_code == 200, r.text
    created["tabungan"].append(r.json()["transaksi"]["id"])
    assert r.json()["saldo"] == s0 + 10000
    r = tx(adm, S1, "tarik", 4000); assert r.status_code == 200
    created["tabungan"].append(r.json()["transaksi"]["id"])
    g = requests.get(f"{API}/tabungan/santri/{S1}", headers=adm, timeout=30).json()
    assert g["saldo"] == s0 + 6000
    assert any(t["id"] == created["tabungan"][-1] for t in g["transaksi"])


def test_tabungan_invalid(lem):
    assert tx(lem, S1, "setor", 0).status_code == 400
    assert tx(lem, S1, "setor", -5).status_code == 400
    assert tx(lem, S1, "tarik", 10**12).status_code == 400
    assert tx(lem, S1, "hapus", 100).status_code == 422
    assert tx(lem, "nonexistent", "setor", 100).status_code == 404


def test_tabungan_cross_and_wali(lem, wali, other_santri):
    assert tx(lem, other_santri, "setor", 100).status_code == 403
    assert requests.get(f"{API}/tabungan/santri/{other_santri}", headers=lem, timeout=30).status_code == 403
    assert requests.get(f"{API}/tabungan/santri/{S1}", headers=wali, timeout=30).status_code == 200
    assert requests.get(f"{API}/tabungan/santri/{other_santri}", headers=wali, timeout=30).status_code == 403
    assert tx(wali, S1, "setor", 100).status_code == 403


def test_absensi_upload_nis_float_when_blank_row(lem):
    """A blank NIS row makes pandas parse the column as float -> '20240001.0' should still match."""
    buf = io.BytesIO()
    pd.DataFrame([{"nis": 20240001, "tanggal": TEST_DATE, "semester": "TEST", "status": "hadir"},
                  {"nis": None, "tanggal": TEST_DATE, "semester": "TEST", "status": "hadir"}]).to_excel(buf, index=False)
    r = requests.post(f"{API}/absensi/upload", headers=lem, files={"file": ("a.xlsx", buf.getvalue(), "application/octet-stream")}, timeout=30)
    assert r.status_code == 200
    assert r.json()["diproses"] == 1, r.json()
