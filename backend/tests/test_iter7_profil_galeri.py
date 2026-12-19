"""Iteration 7: Profil Pondok (GET/PUT /api/profil), Galeri (list/upload/delete), rapor PDF logo."""
import io
import os
import struct
import zlib

import pytest
import requests

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"

QA_ADMIN = ("qa.admin@pesantren.id", "QaAdmin#Preview2026")
QA_LEMBAGA = ("qa.lembaga@pesantren.id", "QaLembaga#Preview2026")
QA_WALI = ("qa.wali@pesantren.id", "QaWali#Preview2026")
DEFAULT_ALAMAT = "Jl. Padang Anyar RT.006 RW.000, Desa Tungkaran, Kecamatan Martapura, Kabupaten Banjar, Kalimantan Selatan"


def login(email, password):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": password}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["token"]


def H(t):
    return {"Authorization": f"Bearer {t}"}


def tiny_png():
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    raw = b"\x00\xff\x00\x00"
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


@pytest.fixture(scope="module")
def admin_token():
    return login(*QA_ADMIN)


@pytest.fixture(scope="module")
def lembaga_token():
    return login(*QA_LEMBAGA)


@pytest.fixture(scope="module")
def wali_token():
    return login(*QA_WALI)


@pytest.fixture(scope="module")
def original_profil():
    return requests.get(f"{API}/profil", timeout=30).json()


@pytest.fixture(scope="module")
def created_galeri(admin_token):
    ids = []
    yield ids
    for i in ids:
        requests.delete(f"{API}/galeri/{i}", headers=H(admin_token), timeout=30)


# --- Profil public GET
def test_get_profil_public(original_profil):
    p = original_profil
    for k in ("alamat", "email", "whatsapp", "sejarah", "visi", "misi"):
        assert k in p
    assert p["alamat"] == DEFAULT_ALAMAT
    assert isinstance(p["misi"], list) and len(p["misi"]) >= 1
    assert "<p>" in p["sejarah"]
    assert "_id" not in p


# --- Profil PUT RBAC
def test_put_profil_rbac(lembaga_token, wali_token):
    body = {"alamat": "x", "email": "", "whatsapp": "", "sejarah": "", "visi": "", "misi": []}
    assert requests.put(f"{API}/profil", json=body, timeout=30).status_code == 401
    assert requests.put(f"{API}/profil", json=body, headers=H(lembaga_token), timeout=30).status_code == 403
    assert requests.put(f"{API}/profil", json=body, headers=H(wali_token), timeout=30).status_code == 403
    assert requests.get(f"{API}/profil", timeout=30).json()["alamat"] == DEFAULT_ALAMAT


# --- Profil PUT admin + persistence + misi blank drop, then restore
def test_put_profil_admin_and_restore(admin_token, original_profil):
    body = {"alamat": DEFAULT_ALAMAT, "email": "TEST_info@example.com", "whatsapp": "0812-3456-7890",
            "sejarah": "<p>TEST_sejarah</p>", "visi": "TEST_visi", "misi": ["TEST_m1", "  ", "", " TEST_m2 "]}
    r = requests.put(f"{API}/profil", json=body, headers=H(admin_token), timeout=30)
    assert r.status_code == 200, r.text
    assert r.json()["misi"] == ["TEST_m1", "TEST_m2"]
    g = requests.get(f"{API}/profil", timeout=30).json()
    assert g["email"] == "TEST_info@example.com" and g["whatsapp"] == "0812-3456-7890"
    assert g["sejarah"] == "<p>TEST_sejarah</p>" and g["visi"] == "TEST_visi"
    assert g["misi"] == ["TEST_m1", "TEST_m2"]
    # restore
    restore = {k: original_profil[k] for k in ("alamat", "sejarah", "visi", "misi")}
    restore.update({"email": "", "whatsapp": ""})
    r = requests.put(f"{API}/profil", json=restore, headers=H(admin_token), timeout=30)
    assert r.status_code == 200
    g = requests.get(f"{API}/profil", timeout=30).json()
    assert g["email"] == "" and g["whatsapp"] == "" and g["alamat"] == DEFAULT_ALAMAT


# --- Galeri list public
def test_galeri_list_public():
    r = requests.get(f"{API}/galeri", timeout=30)
    assert r.status_code == 200
    for g in r.json():
        assert "storage_path" not in g and "_id" not in g
        assert "image_url" in g and "id" in g


# --- Galeri upload RBAC
def test_galeri_upload_rbac(lembaga_token, wali_token):
    f = {"foto": ("a.png", tiny_png(), "image/png")}
    assert requests.post(f"{API}/galeri", files=f, timeout=30).status_code == 401
    assert requests.post(f"{API}/galeri", files={"foto": ("a.png", tiny_png(), "image/png")}, headers=H(lembaga_token), timeout=30).status_code == 403
    assert requests.post(f"{API}/galeri", files={"foto": ("a.png", tiny_png(), "image/png")}, headers=H(wali_token), timeout=30).status_code == 403


# --- Galeri upload validation
def test_galeri_upload_non_image(admin_token):
    r = requests.post(f"{API}/galeri", files={"foto": ("a.txt", b"hello", "text/plain")}, headers=H(admin_token), timeout=30)
    assert r.status_code == 400


def test_galeri_upload_too_big(admin_token):
    big = tiny_png() + b"\x00" * (5 * 1024 * 1024 + 10)
    r = requests.post(f"{API}/galeri", files={"foto": ("big.png", big, "image/png")}, headers=H(admin_token), timeout=60)
    assert r.status_code in (400, 413), r.status_code


# --- Galeri upload -> list -> image served -> delete -> 404
def test_galeri_upload_list_delete(admin_token, created_galeri):
    r = requests.post(f"{API}/galeri", data={"judul": " TEST_foto "},
                      files={"foto": ("t.png", tiny_png(), "image/png")}, headers=H(admin_token), timeout=60)
    assert r.status_code == 200, r.text
    d = r.json()
    created_galeri.append(d["id"])
    assert d["judul"] == "TEST_foto" and "storage_path" not in d
    img = requests.get(d["image_url"], timeout=30)
    assert img.status_code == 200 and img.headers["content-type"].startswith("image/")
    assert img.content[:4] == b"\x89PNG"
    lst = requests.get(f"{API}/galeri", timeout=30).json()
    assert lst[0]["id"] == d["id"]
    rd = requests.delete(f"{API}/galeri/{d['id']}", headers=H(admin_token), timeout=30)
    assert rd.status_code == 200
    created_galeri.remove(d["id"])
    assert d["id"] not in [g["id"] for g in requests.get(f"{API}/galeri", timeout=30).json()]
    assert requests.delete(f"{API}/galeri/{d['id']}", headers=H(admin_token), timeout=30).status_code == 404


def test_galeri_delete_rbac(lembaga_token):
    assert requests.delete(f"{API}/galeri/nonexistent", timeout=30).status_code == 401
    assert requests.delete(f"{API}/galeri/nonexistent", headers=H(lembaga_token), timeout=30).status_code == 403


# --- Rapor PDF contains logo image
def test_rapor_pdf_has_logo(wali_token):
    me = requests.get(f"{API}/auth/me", headers=H(wali_token), timeout=30).json()
    sid = me["linked_santri"][0]["id"]
    r = requests.get(f"{API}/rapor/{sid}", headers=H(wali_token), timeout=30)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    assert b"/Subtype /Image" in r.content or b"/Image" in r.content


# --- Static assets
def test_logo_and_favicon_served():
    for p in ("/logo.png", "/favicon.png"):
        r = requests.get(f"{BASE_URL}{p}", timeout=30)
        assert r.status_code == 200 and r.content[:4] == b"\x89PNG", p
