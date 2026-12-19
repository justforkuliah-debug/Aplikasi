"""Iteration 6: security fixes (weak seed passwords, OTP leak, JWT secret, one-time kode_tautan)."""
import os
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"

QA_ADMIN = ("qa.admin@pesantren.id", "QaAdmin#Preview2026")
QA_LEMBAGA = ("qa.lembaga@pesantren.id", "QaLembaga#Preview2026")
QA_WALI = ("qa.wali@pesantren.id", "QaWali#Preview2026")
QA_WALI2 = ("qa.wali2@pesantren.id", "QaWali2#Preview2026")


def _env(path, key):
    for line in open(path):
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')
    return None


MONGO_URL = os.environ.get("MONGO_URL") or _env("/app/backend/.env", "MONGO_URL")
DB_NAME = os.environ.get("DB_NAME") or _env("/app/backend/.env", "DB_NAME")
ENV_JWT_SECRET = _env("/app/backend/.env", "JWT_SECRET")
mdb = MongoClient(MONGO_URL)[DB_NAME]

S1_NIS, S2_NIS = "20240001", "20240002"


def login(email, password):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": password}, timeout=30)
    assert r.status_code == 200, f"login failed {r.status_code}: {r.text}"
    return r.json()["token"]


def H(t):
    return {"Authorization": f"Bearer {t}"}


def no_otp_leak(data, otp=None):
    s = str(data)
    assert "demo_otp" not in data
    if otp:
        assert otp not in s


@pytest.fixture(scope="module")
def admin_token():
    return login(*QA_ADMIN)


@pytest.fixture(scope="module")
def lembaga_token():
    return login(*QA_LEMBAGA)


@pytest.fixture(scope="module")
def santri_ids():
    return {s["nis"]: s["id"] for s in mdb.santri.find({"nis": {"$in": [S1_NIS, S2_NIS]}})}


@pytest.fixture(scope="module")
def created_users():
    emails = []
    yield emails
    for e in emails:
        mdb.users.delete_one({"email": e})
        mdb.otps.delete_many({"email": e})
        mdb.password_reset_otps.delete_many({"email": e})


def _new_wali(created_users, verify=True):
    email = f"test_iter6_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/register", json={"nama": "TEST_Wali", "email": email, "no_hp": "081200009999",
                                                     "password": "TestPass#2026"}, timeout=30)
    assert r.status_code == 200, r.text
    created_users.append(email)
    data = r.json()
    if not verify:
        return email, data, None
    otp = mdb.otps.find_one({"email": email})["otp"]
    v = requests.post(f"{API}/auth/verify-otp", json={"email": email, "otp": otp}, timeout=30)
    assert v.status_code == 200, v.text
    return email, data, v.json()["token"]


# ---------- Fix1: weak default seeded passwords ----------
@pytest.mark.parametrize("email,pw", [("admin@pesantren.id", "admin123"), ("lembaga@pesantren.id", "lembaga123"),
                                      ("wali@pesantren.id", "wali123")])
def test_default_accounts_locked(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    assert r.status_code == 401, r.text


@pytest.mark.parametrize("creds", [QA_ADMIN, QA_LEMBAGA, QA_WALI, QA_WALI2])
def test_qa_accounts_login(creds):
    r = requests.post(f"{API}/auth/login", json={"email": creds[0], "password": creds[1]}, timeout=30)
    assert r.status_code == 200, r.text
    assert r.json()["user"]["email"] == creds[0]
    assert "password_hash" not in r.json()["user"]


def test_bcrypt_hash_format():
    u = mdb.users.find_one({"email": QA_ADMIN[0]})
    assert u["password_hash"].startswith("$2b$")


# ---------- Fix2: no OTP in responses ----------
def test_register_no_otp_leak(created_users):
    email, data, _ = _new_wali(created_users, verify=False)
    otp = mdb.otps.find_one({"email": email})["otp"]
    no_otp_leak(data, otp)
    assert data["otp_terkirim_via_wa"] is False
    assert "WhatsApp" in data["message"]


def test_login_unverified_no_otp_leak(created_users):
    email, _, _ = _new_wali(created_users, verify=False)
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": "TestPass#2026"}, timeout=30)
    assert r.status_code == 200
    d = r.json()
    assert d["requires_otp"] is True and "token" not in d
    no_otp_leak(d, mdb.otps.find_one({"email": email})["otp"])
    assert "WhatsApp" in d.get("message", "")


def test_resend_no_otp_leak(created_users):
    email, _, _ = _new_wali(created_users, verify=False)
    r = requests.post(f"{API}/auth/resend-otp", json={"email": email}, timeout=30)
    assert r.status_code == 200
    no_otp_leak(r.json(), mdb.otps.find_one({"email": email})["otp"])


def test_forgot_password_no_otp_leak(created_users):
    email, _, _ = _new_wali(created_users)
    r = requests.post(f"{API}/auth/forgot-password", json={"email": email}, timeout=30)
    assert r.status_code == 200
    no_otp_leak(r.json(), mdb.password_reset_otps.find_one({"email": email})["otp"])
    r2 = requests.post(f"{API}/auth/forgot-password", json={"email": "nobody_iter6@example.com"}, timeout=30)
    assert r2.status_code == 200 and r2.json()["message"] == r.json()["message"]


def test_verify_otp_wrong_then_lockout(created_users):
    email, _, _ = _new_wali(created_users, verify=False)
    real = mdb.otps.find_one({"email": email})["otp"]
    wrong = "000000" if real != "000000" else "111111"
    for i in range(4):
        r = requests.post(f"{API}/auth/verify-otp", json={"email": email, "otp": wrong}, timeout=30)
        assert r.status_code == 400
    r = requests.post(f"{API}/auth/verify-otp", json={"email": email, "otp": wrong}, timeout=30)
    assert r.status_code == 400 and "Terlalu banyak percobaan" in r.json()["detail"]
    # real OTP no longer works
    r = requests.post(f"{API}/auth/verify-otp", json={"email": email, "otp": real}, timeout=30)
    assert r.status_code == 400


def test_verify_otp_correct_from_mongo(created_users):
    email, _, token = _new_wali(created_users)
    me = requests.get(f"{API}/auth/me", headers=H(token), timeout=30)
    assert me.status_code == 200 and me.json()["verified"] is True


def test_reset_password_flow(created_users):
    email, _, _ = _new_wali(created_users)
    requests.post(f"{API}/auth/forgot-password", json={"email": email}, timeout=30)
    otp = mdb.password_reset_otps.find_one({"email": email})["otp"]
    wrong = "000000" if otp != "000000" else "111111"
    r = requests.post(f"{API}/auth/reset-password", json={"email": email, "otp": wrong, "password_baru": "NewPass#2026"}, timeout=30)
    assert r.status_code == 400
    r = requests.post(f"{API}/auth/reset-password", json={"email": email, "otp": otp, "password_baru": "short"}, timeout=30)
    assert r.status_code == 400 and "8" in r.json()["detail"]
    r = requests.post(f"{API}/auth/reset-password", json={"email": email, "otp": otp, "password_baru": "NewPass#2026"}, timeout=30)
    assert r.status_code == 200, r.text
    assert requests.post(f"{API}/auth/login", json={"email": email, "password": "NewPass#2026"}, timeout=30).status_code == 200
    assert requests.post(f"{API}/auth/login", json={"email": email, "password": "TestPass#2026"}, timeout=30).status_code == 401
    # OTP single-use
    r = requests.post(f"{API}/auth/reset-password", json={"email": email, "otp": otp, "password_baru": "Again#20266"}, timeout=30)
    assert r.status_code == 400


def test_reset_password_lockout(created_users):
    email, _, _ = _new_wali(created_users)
    requests.post(f"{API}/auth/forgot-password", json={"email": email}, timeout=30)
    otp = mdb.password_reset_otps.find_one({"email": email})["otp"]
    wrong = "000000" if otp != "000000" else "111111"
    last = None
    for _ in range(5):
        last = requests.post(f"{API}/auth/reset-password", json={"email": email, "otp": wrong, "password_baru": "NewPass#2026"}, timeout=30)
    assert "Terlalu banyak percobaan" in last.json()["detail"]
    r = requests.post(f"{API}/auth/reset-password", json={"email": email, "otp": otp, "password_baru": "NewPass#2026"}, timeout=30)
    assert r.status_code == 400


# ---------- Fix3: JWT secret ----------
def test_forged_token_with_env_secret_rejected():
    u = mdb.users.find_one({"email": QA_ADMIN[0]})
    tok = jwt.encode({"sub": u["id"], "role": "admin", "email": u["email"], "type": "access",
                      "exp": datetime.now(timezone.utc) + timedelta(hours=1)}, ENV_JWT_SECRET, algorithm="HS256")
    r = requests.get(f"{API}/auth/me", headers=H(tok), timeout=30)
    assert r.status_code == 401 and r.json()["detail"] == "Token tidak valid"


def test_forged_token_with_common_secrets_rejected():
    u = mdb.users.find_one({"email": QA_ADMIN[0]})
    for sec in ["secret", "changeme", "", "pesantren-secret"]:
        tok = jwt.encode({"sub": u["id"], "role": "admin", "email": u["email"],
                          "exp": datetime.now(timezone.utc) + timedelta(hours=1)}, sec or "x", algorithm="HS256")
        assert requests.get(f"{API}/auth/me", headers=H(tok), timeout=30).status_code == 401


def test_alg_none_rejected():
    u = mdb.users.find_one({"email": QA_ADMIN[0]})
    tok = jwt.encode({"sub": u["id"], "role": "admin", "email": u["email"]}, None, algorithm="none")
    assert requests.get(f"{API}/auth/me", headers=H(tok), timeout=30).status_code == 401


def test_jwt_secret_in_db():
    doc = mdb.app_config.find_one({"_id": "jwt_secret"})
    assert doc and len(doc["value"]) >= 64 and doc["value"] != ENV_JWT_SECRET


def test_real_token_works(admin_token):
    r = requests.get(f"{API}/auth/me", headers=H(admin_token), timeout=30)
    assert r.status_code == 200 and r.json()["role"] == "admin"


# ---------- Fix4: one-time kode_tautan ----------
def test_link_with_kode_unik_fails(created_users):
    _, _, token = _new_wali(created_users)
    for payload in [{"kode_tautan": "SANTRI002"}, {"kode_unik": "SANTRI002"}]:
        r = requests.post(f"{API}/wali/link-santri", headers=H(token), json=payload, timeout=30)
        assert r.status_code in (400, 404, 422), r.text
    me = requests.get(f"{API}/auth/me", headers=H(token), timeout=30).json()
    assert me["linked_santri"] == []


def test_kode_tautan_permissions(admin_token, lembaga_token, santri_ids):
    sid = santri_ids[S1_NIS]
    wali = login(*QA_WALI)
    assert requests.post(f"{API}/santri/{sid}/kode-tautan", headers=H(wali), timeout=30).status_code == 403
    assert requests.post(f"{API}/santri/{sid}/kode-tautan", timeout=30).status_code == 401
    assert requests.post(f"{API}/santri/nonexistent-id/kode-tautan", headers=H(admin_token), timeout=30).status_code == 404
    # foreign lembaga santri
    fid = f"TEST_foreign_{uuid.uuid4().hex[:6]}"
    mdb.santri.insert_one({"id": fid, "nis": f"TESTF{uuid.uuid4().hex[:6]}", "nama": "TEST_Foreign",
                           "lembaga_id": "TEST_other_lembaga", "kode_unik": "TESTF" + uuid.uuid4().hex[:6]})
    try:
        r = requests.post(f"{API}/santri/{fid}/kode-tautan", headers=H(lembaga_token), timeout=30)
        assert r.status_code == 403
        r = requests.post(f"{API}/santri/{fid}/kode-tautan", headers=H(admin_token), timeout=30)
        assert r.status_code == 200
    finally:
        mdb.santri.delete_one({"id": fid})
        mdb.link_codes.delete_many({"santri_id": fid})


def test_kode_tautan_format_and_one_time(admin_token, lembaga_token, santri_ids, created_users):
    import re
    sid = santri_ids[S1_NIS]
    r = requests.post(f"{API}/santri/{sid}/kode-tautan", headers=H(lembaga_token), timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    assert re.fullmatch(r"[A-Z2-9]{4}-[A-Z2-9]{4}-[A-Z2-9]{4}", d["kode_tautan"])
    exp = datetime.fromisoformat(d["berlaku_sampai"])
    assert timedelta(days=29) < exp - datetime.now(timezone.utc) <= timedelta(days=30, minutes=1)
    # code stored hashed, not plaintext
    rec = mdb.link_codes.find_one({"santri_id": sid})
    assert d["kode_tautan"] not in str(rec)

    _, _, w1 = _new_wali(created_users)
    _, _, w2 = _new_wali(created_users)
    # lowercase + no dashes
    code_variant = d["kode_tautan"].replace("-", "").lower()
    r = requests.post(f"{API}/wali/link-santri", headers=H(w1), json={"kode_tautan": code_variant}, timeout=30)
    assert r.status_code == 200, r.text
    assert r.json()["santri"]["id"] == sid
    me = requests.get(f"{API}/auth/me", headers=H(w1), timeout=30).json()
    assert [s["id"] for s in me["linked_santri"]] == [sid]
    # reuse fails
    r = requests.post(f"{API}/wali/link-santri", headers=H(w2), json={"kode_tautan": d["kode_tautan"]}, timeout=30)
    assert r.status_code == 404


def test_kode_tautan_regenerate_invalidates_previous(admin_token, santri_ids, created_users):
    sid = santri_ids[S2_NIS]
    c1 = requests.post(f"{API}/santri/{sid}/kode-tautan", headers=H(admin_token), timeout=30).json()["kode_tautan"]
    c2 = requests.post(f"{API}/santri/{sid}/kode-tautan", headers=H(admin_token), timeout=30).json()["kode_tautan"]
    assert c1 != c2
    _, _, w = _new_wali(created_users)
    assert requests.post(f"{API}/wali/link-santri", headers=H(w), json={"kode_tautan": c1}, timeout=30).status_code == 404
    assert requests.post(f"{API}/wali/link-santri", headers=H(w), json={"kode_tautan": c2}, timeout=30).status_code == 200


def test_kode_tautan_expired_rejected(admin_token, santri_ids, created_users):
    sid = santri_ids[S2_NIS]
    c = requests.post(f"{API}/santri/{sid}/kode-tautan", headers=H(admin_token), timeout=30).json()["kode_tautan"]
    mdb.link_codes.update_one({"santri_id": sid}, {"$set": {"expires_at": (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()}})
    _, _, w = _new_wali(created_users)
    r = requests.post(f"{API}/wali/link-santri", headers=H(w), json={"kode_tautan": c}, timeout=30)
    assert r.status_code == 404
    mdb.link_codes.delete_many({"santri_id": sid})


def test_link_bad_format_400(created_users):
    _, _, w = _new_wali(created_users)
    r = requests.post(f"{API}/wali/link-santri", headers=H(w), json={"kode_tautan": "ABC"}, timeout=30)
    assert r.status_code == 400


def test_link_endpoint_wali_only(admin_token):
    r = requests.post(f"{API}/wali/link-santri", headers=H(admin_token), json={"kode_tautan": "AAAA-BBBB-CCCC"}, timeout=30)
    assert r.status_code == 403
