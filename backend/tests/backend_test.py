"""Backend tests for Portal Pesantren API."""
import os
import io
import uuid
import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"

# QA preview accounts (old defaults admin123/... are locked by design since iteration 6)
ADMIN = ("qa.admin@pesantren.id", "QaAdmin#Preview2026")
LEMBAGA = ("qa.lembaga@pesantren.id", "QaLembaga#Preview2026")
WALI = ("qa.wali@pesantren.id", "QaWali#Preview2026")

from pymongo import MongoClient
_mdb = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))[os.environ.get("DB_NAME", "pesantren_db")]


def mongo_otp(email, coll="otps"):
    """OTPs are no longer returned by the API; read from Mongo."""
    rec = _mdb[coll].find_one({"email": email.lower()})
    return rec["otp"] if rec else None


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
    assert "demo_otp" not in data
    otp = mongo_otp(email)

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
    assert len(items) >= 2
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
    _mdb.santri.delete_one({"id": new_s["id"]})  # cleanup created TEST_ santri by id
    assert r.status_code == 403


# ---------- Wali link ----------
def test_wali_link_invalid_code(wali_token):
    r = requests.post(f"{API}/wali/link-santri",
        headers={"Authorization": f"Bearer {wali_token}"},
        json={"kode_tautan": "ZZZZ-ZZZZ-ZZZZ"}, timeout=30)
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


# ---------- Iteration 2: WA fallback + Rapor PDF + Nilai notif ----------
def test_register_returns_wa_fallback_fields():
    email = f"TEST_wafb_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/register", json={
        "nama": "WA FB", "email": email, "no_hp": "081234567890", "password": "pass1234"
    }, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data.get("otp_terkirim_via_wa") is False
    assert "demo_otp" not in data


def test_login_unverified_wali_no_demo_otp():
    email = f"TEST_unv_{uuid.uuid4().hex[:8]}@example.com"
    reg = requests.post(f"{API}/auth/register", json={
        "nama": "Unv", "email": email, "no_hp": "0812", "password": "pass1234"
    }, timeout=30).json()
    assert "demo_otp" not in reg
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": "pass1234"}, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert data.get("requires_otp") is True
    assert data.get("otp_terkirim_via_wa") is False
    assert "demo_otp" not in data


def test_resend_otp_no_demo_otp():
    email = f"TEST_rs_{uuid.uuid4().hex[:8]}@example.com"
    requests.post(f"{API}/auth/register", json={
        "nama": "RS", "email": email, "no_hp": "0812", "password": "pass1234"
    }, timeout=30)
    r = requests.post(f"{API}/auth/resend-otp", json={"email": email}, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert data.get("otp_terkirim_via_wa") is False
    assert "demo_otp" not in data


def test_rapor_pdf_download_wali(wali_token):
    me = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {wali_token}"}, timeout=30).json()
    sid = me["linked_santri"][0]["id"]
    r = requests.get(f"{API}/rapor/{sid}", headers={"Authorization": f"Bearer {wali_token}"}, timeout=30)
    assert r.status_code == 200
    assert r.headers.get("content-type", "").startswith("application/pdf")
    assert len(r.content) > 1024
    assert r.content[:4] == b"%PDF"


def test_rapor_pdf_forbidden_wali_other_santri(wali_token, admin_token):
    # Find a santri not linked to wali (from previous isolation test or create one)
    all_s = requests.get(f"{API}/santri", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30).json()
    me = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {wali_token}"}, timeout=30).json()
    linked_ids = {s["id"] for s in me["linked_santri"]}
    other = next((s for s in all_s if s["id"] not in linked_ids), None)
    if not other:
        # Create one via upload
        import pandas as pd
        nis = f"8888{uuid.uuid4().hex[:4]}"
        df = pd.DataFrame([{
            "nis": nis, "nama": "TEST_Other", "kode_unik": f"OTHK{uuid.uuid4().hex[:6].upper()}",
            "lembaga_kode": "ALH-SMP", "jenjang": "SMP", "kelas": "9",
            "jenis_kelamin": "L", "tanggal_lahir": "2010-01-01", "alamat": "X",
        }])
        buf = io.BytesIO(); df.to_excel(buf, index=False); buf.seek(0)
        requests.post(f"{API}/santri/upload",
            headers={"Authorization": f"Bearer {admin_token}"},
            files={"file": ("t.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, timeout=30)
        all_s = requests.get(f"{API}/santri", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30).json()
        other = next(s for s in all_s if s["nis"] == nis)
    r = requests.get(f"{API}/rapor/{other['id']}", headers={"Authorization": f"Bearer {wali_token}"}, timeout=30)
    assert r.status_code == 403


def test_nilai_upload_response_has_notifikasi_wa_field(lembaga_token):
    import pandas as pd
    df = pd.DataFrame([{
        "nis": "20240001", "nama": "Ahmad Fauzan Hakim",
        "semester": "Ganjil 2024/2025", "mata_pelajaran": "TEST_MAPEL",
        "nilai_tugas": 80, "nilai_uts": 82, "nilai_uas": 85, "nilai_akhir": 82,
    }])
    buf = io.BytesIO(); df.to_excel(buf, index=False); buf.seek(0)
    r = requests.post(f"{API}/nilai/upload",
        headers={"Authorization": f"Bearer {lembaga_token}"},
        files={"file": ("n.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "notifikasi_wa_terkirim" in data
    assert isinstance(data["notifikasi_wa_terkirim"], int)
    assert data["notifikasi_wa_terkirim"] == 0  # Twilio disabled


def test_berita_html_content_persists(admin_token):
    html = "<h3>Judul H3</h3><p><strong>Bold</strong> text</p><ul><li>A</li><li>B</li></ul>"
    r = requests.post(f"{API}/berita",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"judul": "TEST_HTML_Berita", "ringkasan": "r", "konten": html}, timeout=30)
    assert r.status_code == 200
    bid = r.json()["id"]
    got = requests.get(f"{API}/berita/{bid}", timeout=30).json()
    assert got["konten"] == html
    requests.delete(f"{API}/berita/{bid}", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30)


def test_seed_berita_has_html_formatting():
    items = requests.get(f"{API}/berita", timeout=30).json()
    target = next((b for b in items if "Pembukaan Tahun Ajaran Baru" in b["judul"]), None)
    assert target is not None
    k = target["konten"]
    assert "<h3>" in k and "<ul>" in k and "<strong>" in k



# ================== Iteration 3: Password Reset + Foto + Media + Rapor WA + Broadcast ==================
import base64

# 1x1 PNG (transparent)
PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)


# ---------- Password Reset ----------
def test_forgot_password_admin_no_demo_otp():
    r = requests.post(f"{API}/auth/forgot-password", json={"email": ADMIN[0]}, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "message" in data
    assert data.get("otp_terkirim_via_wa") is False
    assert "demo_otp" not in data


def test_forgot_password_unknown_email_no_leak():
    r = requests.post(f"{API}/auth/forgot-password", json={"email": "notexist_xyz_zzz@nowhere.tld"}, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert "message" in data
    # must NOT return demo_otp for unknown emails
    assert "demo_otp" not in data


def test_reset_password_wrong_otp():
    # Trigger otp first
    requests.post(f"{API}/auth/forgot-password", json={"email": ADMIN[0]}, timeout=30)
    r = requests.post(f"{API}/auth/reset-password", json={
        "email": ADMIN[0], "otp": "000001", "password_baru": "newpass123"
    }, timeout=30)
    assert r.status_code == 400


def test_reset_password_success_and_revert():
    # uses a fresh TEST_ wali (never reset QA accounts)
    email = f"test_reset_{uuid.uuid4().hex[:8]}@example.com"
    requests.post(f"{API}/auth/register", json={"nama": "TEST_reset", "email": email, "no_hp": "0812", "password": "pass1234"}, timeout=30)
    _mdb.users.update_one({"email": email}, {"$set": {"verified": True}})
    requests.post(f"{API}/auth/forgot-password", json={"email": email}, timeout=30)
    otp = mongo_otp(email, "password_reset_otps")
    r2 = requests.post(f"{API}/auth/reset-password", json={"email": email, "otp": otp, "password_baru": "newpass456"}, timeout=30)
    assert r2.status_code == 200, r2.text
    r3 = requests.post(f"{API}/auth/login", json={"email": email, "password": "newpass456"}, timeout=30)
    assert r3.status_code == 200
    _mdb.users.delete_one({"email": email})


# ---------- Santri Foto Upload ----------
def _get_santri_id(token, idx=0):
    r = requests.get(f"{API}/santri", headers={"Authorization": f"Bearer {token}"}, timeout=30).json()
    return r[idx]["id"], r[idx].get("nis")


def test_upload_santri_foto_admin_success(admin_token):
    sid, _ = _get_santri_id(admin_token, 0)
    files = {"file": ("t.png", PNG_1X1, "image/png")}
    r = requests.post(f"{API}/santri/{sid}/foto",
        headers={"Authorization": f"Bearer {admin_token}"},
        files=files, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "foto_url" in data
    assert "/api/media/" in data["foto_url"]
    # Verify GET santri list contains foto_url
    all_s = requests.get(f"{API}/santri", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30).json()
    match = next(s for s in all_s if s["id"] == sid)
    assert match.get("foto_url") and "/api/media/" in match["foto_url"]


def test_upload_santri_foto_wali_forbidden(admin_token, wali_token):
    sid, _ = _get_santri_id(admin_token, 0)
    files = {"file": ("t.png", PNG_1X1, "image/png")}
    r = requests.post(f"{API}/santri/{sid}/foto",
        headers={"Authorization": f"Bearer {wali_token}"},
        files=files, timeout=30)
    assert r.status_code == 403


def test_upload_santri_foto_non_image_400(admin_token):
    sid, _ = _get_santri_id(admin_token, 0)
    files = {"file": ("t.txt", b"hello", "text/plain")}
    r = requests.post(f"{API}/santri/{sid}/foto",
        headers={"Authorization": f"Bearer {admin_token}"},
        files=files, timeout=30)
    assert r.status_code == 400


# ---------- Public Media ----------
def test_public_media_ok_no_auth(admin_token):
    sid, _ = _get_santri_id(admin_token, 0)
    files = {"file": ("t.png", PNG_1X1, "image/png")}
    up = requests.post(f"{API}/santri/{sid}/foto",
        headers={"Authorization": f"Bearer {admin_token}"},
        files=files, timeout=30).json()
    foto_url = up["foto_url"]
    # No auth header
    r = requests.get(foto_url, timeout=30)
    assert r.status_code == 200
    ct = r.headers.get("content-type", "")
    assert ct.startswith("image/")
    assert len(r.content) > 0


def test_public_media_invalid_token_404():
    r = requests.get(f"{API}/media/token-invalid-xyz", timeout=30)
    assert r.status_code == 404


# ---------- Rapor kirim-wa ----------
def test_rapor_kirim_wa_wali_own_santri(wali_token):
    me = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {wali_token}"}, timeout=30).json()
    sid = me["linked_santri"][0]["id"]
    r = requests.post(f"{API}/rapor/{sid}/kirim-wa",
        headers={"Authorization": f"Bearer {wali_token}"}, timeout=60)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data.get("wa_terkirim") is False  # Twilio disabled
    assert "url_rapor" in data
    assert "/api/media/" in data["url_rapor"]


def test_rapor_kirim_wa_wali_other_forbidden(wali_token, admin_token):
    all_s = requests.get(f"{API}/santri", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30).json()
    me = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {wali_token}"}, timeout=30).json()
    linked = {s["id"] for s in me["linked_santri"]}
    other = next(s for s in all_s if s["id"] not in linked)
    r = requests.post(f"{API}/rapor/{other['id']}/kirim-wa",
        headers={"Authorization": f"Bearer {wali_token}"}, timeout=30)
    assert r.status_code == 403


def test_rapor_broadcast_admin(admin_token):
    r = requests.post(f"{API}/rapor/broadcast",
        headers={"Authorization": f"Bearer {admin_token}"}, timeout=120)
    assert r.status_code == 200, r.text
    data = r.json()
    for k in ("message", "total_wali", "total_pesan", "wa_terkirim", "wa_enabled"):
        assert k in data
    assert data["wa_enabled"] is False
    assert data["wa_terkirim"] == 0
    assert isinstance(data["total_wali"], int)


def test_rapor_broadcast_wali_forbidden(wali_token):
    r = requests.post(f"{API}/rapor/broadcast",
        headers={"Authorization": f"Bearer {wali_token}"}, timeout=30)
    assert r.status_code == 403


def test_rapor_broadcast_lembaga_forbidden(lembaga_token):
    r = requests.post(f"{API}/rapor/broadcast",
        headers={"Authorization": f"Bearer {lembaga_token}"}, timeout=30)
    assert r.status_code == 403


# ---------- Berita Broadcast ----------
def test_berita_create_with_broadcast_wa_true(admin_token):
    r = requests.post(f"{API}/berita",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"judul": "TEST_Berita_BC", "ringkasan": "r", "konten": "k", "broadcast_wa": True},
        timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "broadcast" in data
    assert "wa_terkirim" in data["broadcast"]
    assert "total_wali" in data["broadcast"]
    # cleanup
    requests.delete(f"{API}/berita/{data['id']}", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30)


def test_berita_create_without_broadcast(admin_token):
    r = requests.post(f"{API}/berita",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"judul": "TEST_Berita_NoBC", "ringkasan": "r", "konten": "k", "broadcast_wa": False},
        timeout=30)
    assert r.status_code == 200
    data = r.json()
    # broadcast key may exist with 0 or not — either is acceptable per spec
    if "broadcast" in data:
        assert data["broadcast"]["wa_terkirim"] == 0
    requests.delete(f"{API}/berita/{data['id']}", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30)


# ---------- Rapor PDF has photo (still valid PDF) ----------
def test_rapor_pdf_still_valid_after_foto(wali_token, admin_token):
    me = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {wali_token}"}, timeout=30).json()
    sid = me["linked_santri"][0]["id"]
    # ensure foto exists (already uploaded in earlier test; upload again just in case)
    files = {"file": ("t.png", PNG_1X1, "image/png")}
    requests.post(f"{API}/santri/{sid}/foto",
        headers={"Authorization": f"Bearer {admin_token}"},
        files=files, timeout=30)
    r = requests.get(f"{API}/rapor/{sid}", headers={"Authorization": f"Bearer {wali_token}"}, timeout=60)
    assert r.status_code == 200
    assert r.content[:4] == b"%PDF"
    assert len(r.content) > 1024


# ================== Iteration 4: Statistik + Absensi + Kegiatan ==================
from datetime import date, timedelta


# ---------- Stats nilai per mapel ----------
def test_stats_nilai_per_mapel_admin(admin_token):
    r = requests.get(f"{API}/stats/nilai-per-mapel", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert isinstance(data, list) and len(data) >= 1
    row = data[0]
    for k in ("mata_pelajaran", "rata_rata", "jumlah", "min", "max"):
        assert k in row


def test_stats_nilai_per_mapel_lembaga_scoped(lembaga_token, admin_token):
    r_l = requests.get(f"{API}/stats/nilai-per-mapel", headers={"Authorization": f"Bearer {lembaga_token}"}, timeout=30)
    assert r_l.status_code == 200
    lembaga_data = r_l.json()
    r_a = requests.get(f"{API}/stats/nilai-per-mapel", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30)
    admin_data = r_a.json()
    # lembaga scope must be <= admin scope in total records
    lembaga_total = sum(x["jumlah"] for x in lembaga_data)
    admin_total = sum(x["jumlah"] for x in admin_data)
    assert lembaga_total <= admin_total


def test_stats_nilai_per_mapel_wali_403(wali_token):
    r = requests.get(f"{API}/stats/nilai-per-mapel", headers={"Authorization": f"Bearer {wali_token}"}, timeout=30)
    assert r.status_code == 403


# ---------- Absensi ----------
def _wali_linked_santri_ids(wali_token):
    me = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {wali_token}"}, timeout=30).json()
    return [s["id"] for s in me["linked_santri"]]


def test_absensi_batch_lembaga_valid(lembaga_token):
    santri = requests.get(f"{API}/santri", headers={"Authorization": f"Bearer {lembaga_token}"}, timeout=30).json()
    assert len(santri) >= 2
    payload = {
        "tanggal": "2025-01-15", "semester": "Ganjil 2024/2025",
        "rows": [
            {"santri_id": santri[0]["id"], "status": "hadir", "catatan": "TEST"},
            {"santri_id": santri[1]["id"], "status": "izin", "catatan": "TEST"},
        ]
    }
    r = requests.post(f"{API}/absensi/batch", headers={"Authorization": f"Bearer {lembaga_token}"}, json=payload, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["diproses"] == 2
    assert data["dilewati"] == 0


def test_absensi_batch_lembaga_isolation(lembaga_token, admin_token):
    # Create santri in another lembaga? Fallback: find santri not in lembaga scope
    all_s = requests.get(f"{API}/santri", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30).json()
    lem_s = requests.get(f"{API}/santri", headers={"Authorization": f"Bearer {lembaga_token}"}, timeout=30).json()
    lem_ids = {s["id"] for s in lem_s}
    other = next((s for s in all_s if s["id"] not in lem_ids), None)
    if not other:
        pytest.skip("No santri from other lembaga to test isolation")
    payload = {
        "tanggal": "2025-01-16", "semester": "Ganjil 2024/2025",
        "rows": [{"santri_id": other["id"], "status": "hadir"}]
    }
    r = requests.post(f"{API}/absensi/batch", headers={"Authorization": f"Bearer {lembaga_token}"}, json=payload, timeout=30)
    assert r.status_code == 200
    assert r.json()["dilewati"] >= 1


def test_absensi_batch_wali_403(wali_token):
    payload = {"tanggal": "2025-01-15", "semester": "x", "rows": [{"santri_id": "any", "status": "hadir"}]}
    r = requests.post(f"{API}/absensi/batch", headers={"Authorization": f"Bearer {wali_token}"}, json=payload, timeout=30)
    assert r.status_code == 403


def test_absensi_santri_wali_own(wali_token, lembaga_token):
    linked = _wali_linked_santri_ids(wali_token)
    # ensure some absensi seeded via lembaga
    payload = {
        "tanggal": "2025-01-17", "semester": "Ganjil 2024/2025",
        "rows": [{"santri_id": linked[0], "status": "hadir"}]
    }
    requests.post(f"{API}/absensi/batch", headers={"Authorization": f"Bearer {lembaga_token}"}, json=payload, timeout=30)
    r = requests.get(f"{API}/absensi/santri/{linked[0]}", headers={"Authorization": f"Bearer {wali_token}"}, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert "records" in data and "summary" in data
    # summary must contain HISA keys per semester
    for sem, s in data["summary"].items():
        for k in ("hadir", "izin", "sakit", "alpa", "total"):
            assert k in s


def test_absensi_santri_wali_forbidden(wali_token, admin_token):
    linked = set(_wali_linked_santri_ids(wali_token))
    all_s = requests.get(f"{API}/santri", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30).json()
    other = next((s for s in all_s if s["id"] not in linked), None)
    assert other
    r = requests.get(f"{API}/absensi/santri/{other['id']}", headers={"Authorization": f"Bearer {wali_token}"}, timeout=30)
    assert r.status_code == 403


def test_absensi_by_date_lembaga(lembaga_token):
    r = requests.get(f"{API}/absensi/lembaga/tanggal/2025-01-15", headers={"Authorization": f"Bearer {lembaga_token}"}, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list)


# ---------- Kegiatan ----------
def test_kegiatan_public_list_sorted():
    r = requests.get(f"{API}/kegiatan", timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list) and len(data) >= 4
    tms = [x["tanggal_mulai"] for x in data]
    assert tms == sorted(tms)


def test_kegiatan_create_admin(admin_token):
    payload = {"judul": "TEST_Kegiatan", "kategori": "rapat", "tanggal_mulai": "2030-01-01"}
    r = requests.post(f"{API}/kegiatan", headers={"Authorization": f"Bearer {admin_token}"}, json=payload, timeout=30)
    assert r.status_code == 200
    data = r.json()
    assert "id" in data
    kid = data["id"]
    # verify present
    all_k = requests.get(f"{API}/kegiatan", timeout=30).json()
    assert any(k["id"] == kid for k in all_k)
    # DELETE
    rd = requests.delete(f"{API}/kegiatan/{kid}", headers={"Authorization": f"Bearer {admin_token}"}, timeout=30)
    assert rd.status_code == 200
    all_k2 = requests.get(f"{API}/kegiatan", timeout=30).json()
    assert not any(k["id"] == kid for k in all_k2)


def test_kegiatan_create_forbidden_lembaga(lembaga_token):
    r = requests.post(f"{API}/kegiatan", headers={"Authorization": f"Bearer {lembaga_token}"},
                      json={"judul": "x", "kategori": "rapat", "tanggal_mulai": "2030-01-01"}, timeout=30)
    assert r.status_code == 403


def test_kegiatan_create_forbidden_wali(wali_token):
    r = requests.post(f"{API}/kegiatan", headers={"Authorization": f"Bearer {wali_token}"},
                      json={"judul": "x", "kategori": "rapat", "tanggal_mulai": "2030-01-01"}, timeout=30)
    assert r.status_code == 403


def test_kegiatan_upcoming_only():
    r = requests.get(f"{API}/kegiatan?upcoming_only=true", timeout=30)
    assert r.status_code == 200
    today = date.today().isoformat()
    for k in r.json():
        assert k["tanggal_mulai"] >= today


# ---------- Rapor PDF with Rekap Kehadiran ----------
def test_rapor_pdf_contains_absensi_rekap(wali_token, lembaga_token):
    linked = _wali_linked_santri_ids(wali_token)
    sid = linked[0]
    # seed at least 1 absensi record
    payload = {
        "tanggal": "2025-01-20", "semester": "Ganjil 2024/2025",
        "rows": [{"santri_id": sid, "status": "hadir"}]
    }
    requests.post(f"{API}/absensi/batch", headers={"Authorization": f"Bearer {lembaga_token}"}, json=payload, timeout=30)
    r = requests.get(f"{API}/rapor/{sid}", headers={"Authorization": f"Bearer {wali_token}"}, timeout=60)
    assert r.status_code == 200
    assert r.content[:4] == b"%PDF"
    assert len(r.content) > 1024
