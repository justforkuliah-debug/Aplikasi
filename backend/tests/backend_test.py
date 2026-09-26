"""Backend tests for Portal Pesantren API."""
import os
import io
import uuid
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'https://pesantren-portal-6.preview.emergentagent.com').rstrip('/')
API = f"{BASE_URL}/api"

ADMIN = ("admin@pesantren.id", "admin123")
LEMBAGA = ("lembaga@pesantren.id", "lembaga123")
WALI = ("wali@pesantren.id", "wali123")


def login(email, password):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": password}, timeout=30)
    assert r.status_code == 200, f"login failed {r.status_code}: {r.text}"
    return r.json()["token"]


@pytest.fixture(scope="module")
def admin_token():
    return login(*ADMIN)


@pytest.fixture(scope="module")
def lembaga_token():
    return login(*LEMBAGA)


@pytest.fixture(scope="module")
def wali_token():
    return login(*WALI)


# ---------- Health ----------
def test_health():
    r = requests.get(f"{API}/", timeout=15)
    assert r.status_code == 200
    assert "message" in r.json()


# ---------- Auth ----------
def test_login_admin_returns_token():
    r = requests.post(f"{API}/auth/login", json={"email": ADMIN[0], "password": ADMIN[1]}, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert "token" in data and data["user"]["role"] == "admin"


def test_login_invalid():
    r = requests.post(f"{API}/auth/login", json={"email": "nope@x.com", "password": "wrong"}, timeout=30)
    assert r.status_code == 401


def test_register_wali_and_verify_otp():
    email = f"TEST_wali_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/register", json={
        "nama": "Test Wali", "email": email, "no_hp": "08123", "password": "pass1234"
    }, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "demo_otp" in data
    otp = data["demo_otp"]

    # wrong OTP -> 400
    r_bad = requests.post(f"{API}/auth/verify-otp", json={"email": email, "otp": "000000" if otp != "000000" else "111111"}, timeout=30)
    assert r_bad.status_code == 400

    # correct OTP -> 200 + token
    r_ok = requests.post(f"{API}/auth/verify-otp", json={"email": email, "otp": otp}, timeout=30)
    assert r_ok.status_code == 200
    assert "token" in r_ok.json()


def test_register_duplicate_email():
    r = requests.post(f"{API}/auth/register", json={
        "nama": "x", "email": ADMIN[0], "no_hp": "0", "password": "aa"
    }, timeout=30)
    assert r.status_code == 400


def test_me_endpoint(wali_token):
    r = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {wali_token}"}, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert data["role"] == "wali"
    assert "linked_santri" in data
    assert len(data["linked_santri"]) == 2


# ---------- Berita ----------
def test_berita_public_list():
    r = requests.get(f"{API}/berita", timeout=30)
    assert r.status_code == 200
    items = r.json()
    assert len(items) >= 3


def test_berita_detail_and_404():
    items = requests.get(f"{API}/berita", timeout=30).json()
    bid = items[0]["id"]
    r = requests.get(f"{API}/berita/{bid}", timeout=30)
    assert r.status_code == 200
    r404 = requests.get(f"{API}/berita/nonexistent-id", timeout=30)
    assert r404.status_code == 404


def test_berita_create_admin(admin_token):
    r = requests.post(f"{API}/berita",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"judul": "TEST_Berita", "ringkasan": "r", "konten": "k"}, timeout=30)
    assert r.status_code == 200
    bid = r.json()["id"]
    # verify list contains it
    items = requests.get(f"{API}/berita", timeout=30).json()
    assert any(b["id"] == bid for b in items)
    # cleanup
    requests.delete(f"{API}/berita/{bid}", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30)


def test_berita_create_forbidden_wali(wali_token):
    r = requests.post(f"{API}/berita",
        headers={"Authorization": f"Bearer {wali_token}"},
        json={"judul": "x", "ringkasan": "r", "konten": "k"}, timeout=30)
    assert r.status_code == 403


# ---------- Pendaftaran ----------
def test_pendaftaran_submit_and_admin_list(admin_token):
    payload = {
        "nama_lengkap": "TEST_Calon Santri", "nama_wali": "Wali X", "no_hp_wali": "0812",
        "asal_sekolah": "SD Contoh", "jenjang": "SMP", "tanggal_lahir": "2011-01-01",
        "alamat": "Jl. Test", "catatan": "-"
    }
    r = requests.post(f"{API}/pendaftaran", json=payload, timeout=30)
    assert r.status_code == 200
    pid = r.json()["id"]
    # admin sees it
    r_list = requests.get(f"{API}/pendaftaran", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30)
    assert r_list.status_code == 200
    assert any(p["id"] == pid for p in r_list.json())


def test_pendaftaran_list_forbidden_public():
    r = requests.get(f"{API}/pendaftaran", timeout=30)
    assert r.status_code == 401


# ---------- Templates ----------
def test_santri_template_admin(admin_token):
    r = requests.get(f"{API}/santri/template", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30)
    assert r.status_code == 200
    assert "spreadsheet" in r.headers.get("content-type", "")
    assert len(r.content) > 100


def test_santri_template_forbidden_lembaga(lembaga_token):
    r = requests.get(f"{API}/santri/template", headers={"Authorization": f"Bearer {lembaga_token}"}, timeout=30)
    assert r.status_code == 403


def test_nilai_template_lembaga(lembaga_token):
    r = requests.get(f"{API}/nilai/template", headers={"Authorization": f"Bearer {lembaga_token}"}, timeout=30)
    assert r.status_code == 200
    assert "spreadsheet" in r.headers.get("content-type", "")


# ---------- Santri scoping ----------
def test_lembaga_lists_only_own_santri(lembaga_token):
    r = requests.get(f"{API}/santri", headers={"Authorization": f"Bearer {lembaga_token}"}, timeout=30)
    assert r.status_code == 200
    items = r.json()
    assert len(items) == 2
    # lembaga_id must all match
    lemb_ids = {s.get("lembaga_id") for s in items}
    assert len(lemb_ids) == 1


def test_admin_lists_all_santri(admin_token):
    r = requests.get(f"{API}/santri", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30)
    assert r.status_code == 200
    assert len(r.json()) >= 2


# ---------- Nilai security ----------
def test_wali_can_view_linked_santri_nilai(wali_token):
    me = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {wali_token}"}, timeout=30).json()
    sid = me["linked_santri"][0]["id"]
    r = requests.get(f"{API}/nilai/santri/{sid}", headers={"Authorization": f"Bearer {wali_token}"}, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert data["santri"]["id"] == sid
    assert len(data["nilai"]) >= 5


def test_wali_forbidden_other_santri(wali_token, admin_token):
    # Create a new santri via upload as admin (not linked to wali)
    import pandas as pd
    nis = f"9999{uuid.uuid4().hex[:4]}"
    kode = f"TESTK{uuid.uuid4().hex[:6].upper()}"
    df = pd.DataFrame([{
        "nis": nis, "nama": "TEST_Isolated", "kode_unik": kode,
        "lembaga_kode": "ALH-SMP", "jenjang": "SMP", "kelas": "9",
        "jenis_kelamin": "L", "tanggal_lahir": "2010-01-01", "alamat": "X",
    }])
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    buf.seek(0)
    files = {"file": ("t.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}
    r_up = requests.post(f"{API}/santri/upload",
        headers={"Authorization": f"Bearer {admin_token}"},
        files=files, timeout=30)
    assert r_up.status_code == 200, r_up.text

    # find new santri id
    all_s = requests.get(f"{API}/santri", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30).json()
    new_s = next(s for s in all_s if s["nis"] == nis)
    r = requests.get(f"{API}/nilai/santri/{new_s['id']}", headers={"Authorization": f"Bearer {wali_token}"}, timeout=30)
    assert r.status_code == 403


# ---------- Wali link ----------
def test_wali_link_invalid_code(wali_token):
    r = requests.post(f"{API}/wali/link-santri",
        headers={"Authorization": f"Bearer {wali_token}"},
        json={"kode_unik": "INVALID_XYZ_999"}, timeout=30)
    assert r.status_code == 404


# ---------- Stats ----------
def test_admin_stats(admin_token):
    r = requests.get(f"{API}/stats", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30)
    assert r.status_code == 200
    data = r.json()
    for k in ("total_santri", "total_lembaga", "total_wali", "total_berita", "total_pendaftaran"):
        assert k in data


def test_lembaga_stats(lembaga_token):
    r = requests.get(f"{API}/stats", headers={"Authorization": f"Bearer {lembaga_token}"}, timeout=30)
    assert r.status_code == 200
    assert "total_santri" in r.json()


def test_no_auth_401():
    r = requests.get(f"{API}/santri", timeout=30)
    assert r.status_code == 401
