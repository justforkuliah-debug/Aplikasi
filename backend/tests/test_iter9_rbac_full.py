# Iteration 9: full RBAC matrix (super_admin/kmi/pengasuhan/yayasan/bahasa/wali_santri), accounts, audit, notifikasi
import io
import os
import uuid
import pytest
import requests
import pandas as pd
from pathlib import Path


def _base():
    v = os.environ.get("REACT_APP_BACKEND_URL")
    if not v:
        for line in Path("/app/frontend/.env").read_text().splitlines():
            if line.startswith("REACT_APP_BACKEND_URL="):
                v = line.split("=", 1)[1].strip()
    return v.rstrip("/")


BASE = _base() + "/api"
CREDS = {
    "super_admin": ("qa.super@pesantren.id", "QaSuper#Preview2026"),
    "kmi": ("qa.lembaga@pesantren.id", "QaLembaga#Preview2026"),
    "pengasuhan": ("qa.pengasuhan@pesantren.id", "QaPengasuhan#Preview2026"),
    "yayasan": ("qa.yayasan@pesantren.id", "QaYayasan#Preview2026"),
    "bahasa": ("qa.bahasa@pesantren.id", "QaBahasa#Preview2026"),
    "wali": ("081299990002", "QaWali#Preview2026"),
    "wali2": ("081299990003", "QaWali2#Preview2026"),
}
STATE = {}


def login(ident, pw):
    return requests.post(f"{BASE}/auth/login", json={"identifier": ident, "password": pw}, timeout=30)


def H(role):
    return {"Authorization": f"Bearer {STATE['tok'][role]}"}


def get(role, path, **kw):
    return requests.get(f"{BASE}{path}", headers=H(role), timeout=30, **kw)


def post(role, path, **kw):
    return requests.post(f"{BASE}{path}", headers=H(role), timeout=60, **kw)


def xlsx(rows):
    buf = io.BytesIO()
    pd.DataFrame(rows).to_excel(buf, index=False)
    return buf.getvalue()


@pytest.fixture(scope="module", autouse=True)
def setup():
    STATE["tok"], STATE["me"] = {}, {}
    for r, (i, p) in CREDS.items():
        res = login(i, p)
        assert res.status_code == 200, f"login {r}: {res.status_code} {res.text}"
        STATE["tok"][r] = res.json()["token"]
        STATE["me"][r] = res.json()["user"]
    linked = {s["nis"]: s["id"] for s in STATE["me"]["wali"]["linked_santri"]}
    STATE["s1"], STATE["s2"] = linked["20240001"], linked["20240002"]
    # create a TEST_ santri not linked to any wali ("other")
    nis = "TEST" + uuid.uuid4().hex[:6]
    r = post("kmi", "/santri", json={"nis": nis, "nama": "TEST_Other Santri", "kelas": "9A", "asrama": "TEST_Asrama",
                                     "nisn": "123", "nik": "321", "nama_ayah": "TEST_Ayah"})
    assert r.status_code == 200, r.text
    STATE["other"], STATE["other_nis"] = r.json()["id"], nis
    STATE["users"] = []
    yield
    # cleanup
    requests.delete(f"{BASE}/santri/{STATE['other']}", headers=H("kmi"), timeout=30)
    for uid in STATE["users"]:
        requests.delete(f"{BASE}/users/{uid}", headers=H("super_admin"), timeout=30)
    for kind, rid, role in STATE.get("records", []):
        requests.delete(f"{BASE}/records/{kind}/{rid}", headers=H(role), timeout=30)


# ---- (a) lembaga 403 matrix ----
X_MATRIX = [
    (["pengasuhan", "kmi", "bahasa"], ["/tabungan/santri/{s1}", "/tabungan/santri/{s1}/pdf", "/records/pembangunan", "/records/administrasi"]),
    (["pengasuhan", "yayasan", "bahasa"], ["/nilai/santri/{s1}", "/rapor/{s1}", "/stats/nilai-per-mapel", "/santri/export-emis"]),
    (["kmi", "yayasan", "bahasa"], ["/records/pelanggaran", "/prestasi/santri/{s1}", "/evaluasi-sikap/santri/{s1}", "/records/aktivitas",
                                    "/evaluasi-sikap/status?periode=x", "/absensi/santri/{s1}?jenis=asrama"]),
    (["kmi", "pengasuhan", "yayasan"], ["/records/pelanggaran_bahasa", "/records/evaluasi_bahasa", "/records/prestasi_bahasa"]),
    (["kmi", "pengasuhan", "yayasan", "bahasa"], ["/users/staff_dummy_get", "/audit"]),
]


def test_a_forbidden_matrix():
    fails = []
    for roles, paths in X_MATRIX:
        for role in roles:
            for p in paths:
                if p == "/users/staff_dummy_get":
                    continue
                path = p.format(s1=STATE["s1"])
                r = get(role, path)
                if r.status_code != 403:
                    fails.append(f"{role} GET {path} -> {r.status_code}")
    # pengasuhan/yayasan/bahasa cannot list users
    for role in ["pengasuhan", "yayasan", "bahasa"]:
        r = get(role, "/users")
        if r.status_code != 403:
            fails.append(f"{role} GET /users -> {r.status_code}")
    assert not fails, fails


def test_a_allowed_reads():
    ok = [("kmi", "/nilai/santri/{s1}"), ("kmi", "/rapor/{s1}"), ("kmi", "/stats/nilai-per-mapel"), ("kmi", "/santri/export-emis"),
          ("pengasuhan", "/records/pelanggaran"), ("pengasuhan", "/prestasi/santri/{s1}"), ("pengasuhan", "/evaluasi-sikap/santri/{s1}"),
          ("bahasa", "/records/pelanggaran_bahasa"), ("yayasan", "/tabungan/santri/{s1}"), ("yayasan", "/records/pembangunan"),
          ("yayasan", "/records/administrasi"), ("super_admin", "/audit"), ("super_admin", "/tabungan/santri/{s1}")]
    fails = []
    for role, p in ok:
        r = get(role, p.format(s1=STATE["s1"]))
        if r.status_code != 200:
            fails.append(f"{role} {p} -> {r.status_code}")
    assert not fails, fails


def test_a_dashboard_sections():
    expect = {
        "kmi": ({"akademik"}, {"total_saldo_tabsis", "pelanggaran_terbaru", "pembangunan", "pelanggaran_bahasa_terbaru", "total_akun", "total_prestasi", "evaluasi_terisi"}),
        "pengasuhan": ({"pelanggaran_terbaru", "total_prestasi", "evaluasi_terisi"}, {"total_saldo_tabsis", "akademik", "pembangunan", "pelanggaran_bahasa_terbaru", "total_akun"}),
        "yayasan": ({"total_saldo_tabsis", "pembangunan"}, {"akademik", "pelanggaran_terbaru", "pelanggaran_bahasa_terbaru", "total_akun"}),
        "bahasa": ({"pelanggaran_bahasa_terbaru", "tren_disiplin_bahasa"}, {"total_saldo_tabsis", "akademik", "pelanggaran_terbaru", "pembangunan", "total_akun"}),
        "super_admin": ({"akademik", "total_saldo_tabsis", "pembangunan", "pelanggaran_terbaru", "total_akun"}, set()),
    }
    fails = []
    for role, (must, must_not) in expect.items():
        r = get(role, "/dashboard/ringkasan")
        assert r.status_code == 200, f"{role} {r.status_code}"
        keys = set(r.json())
        if not must <= keys:
            fails.append(f"{role} missing {must - keys}")
        if keys & must_not:
            fails.append(f"{role} leaks {keys & must_not}")
    assert not fails, fails


# ---- (b) R roles on santri ----
def test_b_read_roles_cannot_write_santri():
    fails = []
    for role in ["pengasuhan", "yayasan", "bahasa"]:
        calls = [
            requests.post(f"{BASE}/santri", headers=H(role), json={"nis": "TESTX1", "nama": "TEST_x"}, timeout=30),
            requests.put(f"{BASE}/santri/{STATE['other']}", headers=H(role), json={"nis": STATE["other_nis"], "nama": "TEST_hack"}, timeout=30),
            requests.delete(f"{BASE}/santri/{STATE['other']}", headers=H(role), timeout=30),
            requests.post(f"{BASE}/santri/upload", headers=H(role), files={"file": ("a.xlsx", xlsx([{"nis": "TESTX2", "nama": "TEST_y"}]))}, timeout=30),
            requests.post(f"{BASE}/santri/{STATE['other']}/foto", headers=H(role), files={"file": ("a.png", b"\x89PNG", "image/png")}, timeout=30),
        ]
        for i, c in enumerate(calls):
            if c.status_code != 403:
                fails.append(f"{role} call#{i} -> {c.status_code}")
        r = get(role, "/santri")
        assert r.status_code == 200
        extra = set().union(*[set(x) for x in r.json()]) - {"id", "nis", "nama", "kelas", "asrama", "foto_url", "jenis_kelamin"}
        if extra:
            fails.append(f"{role} sees extra fields {extra}")
    assert not fails, fails


# ---- (c) wali ----
def test_c_wali_scoping():
    r = get("wali", "/santri")
    assert r.status_code == 200
    assert {x["id"] for x in r.json()} == {STATE["s1"], STATE["s2"]}
    r2 = get("wali2", "/santri")
    assert {x["id"] for x in r2.json()} == {STATE["s2"]}
    o, s1 = STATE["other"], STATE["s1"]
    fails = []
    for role, sid in [("wali", o), ("wali2", s1)]:
        for p in ["/wali/anak/{x}/ringkasan", "/nilai/santri/{x}", "/rapor/{x}", "/tabungan/santri/{x}", "/tabungan/santri/{x}/pdf",
                  "/evaluasi-sikap/santri/{x}", "/evaluasi-sikap/santri/{x}/pdf", "/prestasi/santri/{x}", "/records/pelanggaran?santri_id={x}",
                  "/records/pelanggaran_bahasa?santri_id={x}", "/absensi/santri/{x}"]:
            rr = get(role, p.format(x=sid))
            if rr.status_code != 403:
                fails.append(f"{role} {p} -> {rr.status_code}")
    for p in ["/users", "/audit", "/records/pembangunan", "/records/administrasi", "/stats/nilai-per-mapel", "/dashboard/ringkasan",
              "/santri/export-emis", "/evaluasi-sikap/status?periode=x"]:
        rr = get("wali", p)
        if rr.status_code != 403:
            fails.append(f"wali {p} -> {rr.status_code}")
    assert not fails, fails


def test_c_wali_writes_forbidden():
    s1 = STATE["s1"]
    calls = {
        "POST santri": requests.post(f"{BASE}/santri", headers=H("wali"), json={"nis": "TESTW", "nama": "TEST_w"}, timeout=30),
        "PUT santri": requests.put(f"{BASE}/santri/{s1}", headers=H("wali"), json={"nis": "20240001", "nama": "x"}, timeout=30),
        "DELETE santri": requests.delete(f"{BASE}/santri/{s1}", headers=H("wali"), timeout=30),
        "POST pelanggaran": post("wali", "/records/pelanggaran", json={"santri_id": s1, "data": {"tanggal": "2026-01-01", "deskripsi": "x"}}),
        "POST evaluasi": post("wali", "/evaluasi-sikap", json={"santri_id": s1, "periode": "x", "nilai": {"disiplin": 90}}),
        "POST tabsis": post("wali", "/tabungan/transaksi", json={"santri_id": s1, "tipe": "setor", "nominal": 1000}),
        "POST prestasi": post("wali", "/prestasi", data={"santri_id": s1, "judul": "x", "kategori": "x", "tingkat": "x", "tanggal": "2026-01-01"}),
        "POST absensi": post("wali", "/absensi/batch", json={"tanggal": "2026-01-01", "semester": "x", "rows": [{"santri_id": s1, "status": "hadir"}]}),
        "POST users/wali": post("wali", "/users/wali", json={"nama": "x", "no_hp": "0811111", "password": "12345678", "santri_ids": [s1]}),
        "POST nilai": post("wali", "/nilai/upload", files={"file": ("a.xlsx", xlsx([{"nis": "20240001", "semester": "x", "mata_pelajaran": "x", "nilai_akhir": 1}]))}),
        "POST pembangunan": post("wali", "/records/pembangunan", json={"data": {"nama": "x"}}),
    }
    bad = {k: v.status_code for k, v in calls.items() if v.status_code != 403}
    assert not bad, bad


def test_c_wali_own_child_ok():
    s1 = STATE["s1"]
    r = get("wali", f"/wali/anak/{s1}/ringkasan")
    assert r.status_code == 200, r.text
    d = r.json()
    for k in ["santri", "akademik", "evaluasi_sikap", "pelanggaran", "prestasi", "bahasa", "tabsis", "absensi_asrama"]:
        assert k in d
    assert "foto_path" not in d["santri"]
    for p in [f"/rapor/{s1}", f"/tabungan/santri/{s1}/pdf", f"/evaluasi-sikap/santri/{s1}/pdf"]:
        rr = get("wali", p)
        assert rr.status_code == 200 and rr.content[:4] == b"%PDF", f"{p} {rr.status_code}"
    assert get("wali", f"/nilai/santri/{s1}").status_code == 200
    assert get("wali", f"/tabungan/santri/{s1}").status_code == 200


# ---- Login ----
def test_login_variants():
    assert login("qa.super@pesantren.id", "QaSuper#Preview2026").status_code == 200
    r = login("6281299990002", "QaWali#Preview2026")
    assert r.status_code == 200, r.text
    assert r.json()["user"]["role"] == "wali_santri"
    r = login("+62 812-9999-0002", "QaWali#Preview2026")
    assert r.status_code == 200, r.text
    r = login("20240001", "QaWali#Preview2026")
    assert r.status_code == 200 and r.json()["user"]["role"] == "wali_santri"
    # wali2 via child NIS shared with wali
    assert login("20240002", "QaWali2#Preview2026").status_code == 200
    assert login("20240001", "QaWali2#Preview2026").status_code == 401
    assert login("qa.super@pesantren.id", "wrong").status_code == 401
    assert requests.post(f"{BASE}/auth/register", json={"nama": "x", "email": "a@b.co", "no_hp": "1", "password": "12345678"}, timeout=30).status_code in (404, 405)


def test_me_payload():
    r = get("wali", "/auth/me")
    d = r.json()
    assert d["role_label"] == "Wali Santri"
    assert d["permissions"]["tabsis"] == "R*" and d["permissions"]["pembangunan"] == "X"
    assert {s["nis"] for s in d["linked_santri"]} == {"20240001", "20240002"}
    k = get("kmi", "/auth/me").json()
    assert k["permissions"]["santri"] == "F" and k["permissions"]["tabsis"] == "X" and k["role_label"] == "KMI"
    assert "password_hash" not in k


def test_tanya_kabar_removed():
    for role in ["super_admin", "wali"]:
        assert get(role, "/tanya-kabar").status_code == 404
    assert post("wali", "/tanya-kabar", json={"pesan": "x"}).status_code in (404, 405)


# ---- KMI ----
def test_kmi_santri_crud_and_audit():
    nis = "TEST" + uuid.uuid4().hex[:6]
    full = {"nis": nis, "nama": "TEST_KMI Santri", "nisn": "999", "nik": "888", "jenis_kelamin": "P", "tempat_lahir": "Martapura",
            "tanggal_lahir": "2012-01-01", "jenjang": "SMP", "kelas": "7A", "asrama": "TEST_A", "nama_ayah": "A", "nama_ibu": "B",
            "no_hp_wali": "0811", "alamat": "Jl"}
    r = post("kmi", "/santri", json=full)
    assert r.status_code == 200, r.text
    sid = r.json()["id"]
    assert r.json()["nisn"] == "999"
    assert post("kmi", "/santri", json=full).status_code == 400  # dup NIS
    r = requests.put(f"{BASE}/santri/{sid}", headers=H("kmi"), json={**full, "kelas": "7B"}, timeout=30)
    assert r.status_code == 200 and r.json()["kelas"] == "7B" and r.json()["nik"] == "888"
    assert requests.delete(f"{BASE}/santri/{sid}", headers=H("kmi"), timeout=30).status_code == 200
    assert sid not in {x["id"] for x in get("kmi", "/santri").json()}
    logs = get("super_admin", "/audit", params={"module": "santri"}).json()
    acts = {(l["action"]) for l in logs if l["target"] == sid}
    assert {"create", "update", "delete"} <= acts, acts
    assert all(l["module"] == "santri" for l in logs)


def test_kmi_excel_import_export():
    nis = "TEST" + uuid.uuid4().hex[:6]
    r = post("kmi", "/santri/upload", files={"file": ("s.xlsx", xlsx([{"nis": nis, "nama": "TEST_Import", "kelas": "8C", "nisn": "77"}]))})
    assert r.status_code == 200 and r.json()["inserted"] == 1, r.text
    s = next(x for x in get("kmi", "/santri").json() if x["nis"] == nis)
    assert s["nisn"] == "77"
    e = get("kmi", "/santri/export-emis")
    assert e.status_code == 200
    df = pd.read_excel(io.BytesIO(e.content), dtype=str)
    assert "NISN" in df.columns and nis in set(df["NIS"])
    requests.delete(f"{BASE}/santri/{s['id']}", headers=H("kmi"), timeout=30)


def test_kmi_nilai_upload_notifies_wali():
    before = get("wali2", "/notifikasi").json()["belum_dibaca"]
    sem = "TEST_Sem " + uuid.uuid4().hex[:4]
    r = post("kmi", "/nilai/upload", files={"file": ("n.xlsx", xlsx([{"nis": "20240002", "semester": sem, "mata_pelajaran": "TEST_Mapel", "nilai_akhir": 88}]))})
    assert r.status_code == 200 and r.json()["diproses"] == 1, r.text
    n = get("wali2", "/notifikasi").json()
    assert n["belum_dibaca"] >= before + 1
    assert any(i["jenis"] == "rapor" and sem in i["pesan"] for i in n["items"])


def test_absensi_jenis_split():
    s1 = STATE["other"]
    body = {"tanggal": "2026-12-01", "semester": "TEST_sem", "rows": [{"santri_id": s1, "status": "izin"}]}
    assert post("kmi", "/absensi/batch?jenis=kelas", json=body).status_code == 200
    assert post("kmi", "/absensi/batch?jenis=asrama", json=body).status_code == 403
    assert post("pengasuhan", "/absensi/batch?jenis=asrama", json={**body, "rows": [{"santri_id": s1, "status": "sakit"}]}).status_code == 200
    assert post("pengasuhan", "/absensi/batch?jenis=kelas", json=body).status_code == 403
    k = get("kmi", f"/absensi/santri/{s1}?jenis=kelas").json()
    a = get("pengasuhan", f"/absensi/santri/{s1}?jenis=asrama").json()
    assert k["records"][0]["status"] == "izin" and a["records"][0]["status"] == "sakit"
    up = post("kmi", "/absensi/upload?jenis=kelas", files={"file": ("a.xlsx", xlsx([{"nis": STATE["other_nis"], "tanggal": "2026-12-02", "semester": "TEST_sem", "status": "hadir"}]))})
    assert up.status_code == 200 and up.json()["diproses"] == 1, up.text


# ---- Pengasuhan ----
def test_pengasuhan_records_prestasi_evaluasi():
    s1 = STATE["s1"]
    STATE.setdefault("records", [])
    before = get("wali", "/notifikasi").json()["belum_dibaca"]
    r = post("pengasuhan", "/records/pelanggaran", json={"santri_id": s1, "data": {"tanggal": "2026-12-01", "kategori": "ringan", "deskripsi": "TEST_terlambat"}})
    assert r.status_code == 200, r.text
    rid = r.json()["id"]
    STATE["records"].append(("pelanggaran", rid, "pengasuhan"))
    r = requests.put(f"{BASE}/records/pelanggaran/{rid}", headers=H("pengasuhan"), json={"santri_id": s1, "data": {"tanggal": "2026-12-01", "kategori": "sedang", "deskripsi": "TEST_upd"}}, timeout=30)
    assert r.status_code == 200 and r.json()["kategori"] == "sedang"
    assert post("pengasuhan", "/records/pelanggaran", json={"santri_id": s1, "data": {"tanggal": "2026-12-01", "kategori": "xx", "deskripsi": "d"}}).status_code == 400
    a = post("pengasuhan", "/records/aktivitas", json={"santri_id": s1, "data": {"tanggal": "2026-12-01", "kegiatan": "TEST_ronda"}})
    assert a.status_code == 200
    STATE["records"].append(("aktivitas", a.json()["id"], "pengasuhan"))
    # wali sees own child pelanggaran
    wl = get("wali", f"/records/pelanggaran?santri_id={s1}").json()
    assert any(x["id"] == rid for x in wl)
    # prestasi with certificate (1x1 png)
    png = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")
    p = post("pengasuhan", "/prestasi", data={"santri_id": s1, "judul": "TEST_Juara", "kategori": "olahraga", "tingkat": "kabupaten", "tanggal": "2026-12-01"},
             files={"sertifikat": ("c.png", png, "image/png")})
    assert p.status_code == 200, p.text
    assert p.json()["sertifikat_url"]
    pid = p.json()["id"]
    assert any(x["id"] == pid for x in get("wali", f"/prestasi/santri/{s1}").json())
    assert requests.delete(f"{BASE}/prestasi/{pid}", headers=H("pengasuhan"), timeout=30).status_code == 200
    # evaluasi with predikat
    per = "TEST_" + uuid.uuid4().hex[:4]
    e = post("pengasuhan", "/evaluasi-sikap", json={"santri_id": s1, "periode": per, "nilai": {"disiplin": 85, "ibadah": 70, "kedewasaan": 55, "inisiatif": 54}, "catatan": "TEST"})
    assert e.status_code == 200, e.text
    d = e.json()["detail"]
    assert d["disiplin"]["huruf"] == "A" and d["ibadah"]["huruf"] == "B" and d["kedewasaan"]["huruf"] == "C" and d["inisiatif"]["predikat"] == "Perlu Bimbingan"
    assert post("pengasuhan", "/evaluasi-sikap", json={"santri_id": s1, "periode": per, "nilai": {"disiplin": 101}}).status_code == 400
    assert post("pengasuhan", "/evaluasi-sikap", json={"santri_id": s1, "periode": per, "nilai": {"disiplin": 0}}).status_code == 400
    assert post("pengasuhan", "/evaluasi-sikap", json={"santri_id": s1, "periode": per, "nilai": {"bogus": 50}}).status_code == 400
    st = get("pengasuhan", f"/evaluasi-sikap/status?periode={per}").json()
    row = next(x for x in st if x["id"] == s1)
    assert row["sudah_dinilai"] is True and "nilai" not in row and set(row) <= {"id", "nama", "kelas", "sudah_dinilai"}
    assert requests.delete(f"{BASE}/evaluasi-sikap/{e.json()['id']}", headers=H("pengasuhan"), timeout=30).status_code == 200
    n = get("wali", "/notifikasi").json()
    assert n["belum_dibaca"] >= before + 2  # pelanggaran + prestasi
    jen = {i["jenis"] for i in n["items"][:5]}
    assert {"pelanggaran", "prestasi"} <= jen, jen
    assert post("wali", "/notifikasi/baca").status_code == 200
    assert get("wali", "/notifikasi").json()["belum_dibaca"] == 0


# ---- Bahasa & Yayasan ----
def test_bahasa_crud():
    s1 = STATE["s1"]
    STATE.setdefault("records", [])
    for kind, data in [("pelanggaran_bahasa", {"tanggal": "2026-12-01", "bahasa": "arab", "deskripsi": "TEST_bhs"}),
                       ("evaluasi_bahasa", {"periode": "TEST_2026", "bahasa": "inggris", "nilai": 80}),
                       ("prestasi_bahasa", {"tanggal": "2026-12-01", "bahasa": "arab", "judul": "TEST_pidato", "tingkat": "pondok"})]:
        r = post("bahasa", f"/records/{kind}", json={"santri_id": s1, "data": data})
        assert r.status_code == 200, f"{kind} {r.text}"
        STATE["records"].append((kind, r.json()["id"], "bahasa"))
        assert any(x["id"] == r.json()["id"] for x in get("wali", f"/records/{kind}?santri_id={s1}").json())
    assert post("bahasa", "/records/evaluasi_bahasa", json={"santri_id": s1, "data": {"periode": "x", "nilai": 150}}).status_code == 400
    kind, rid, _ = STATE["records"][-1]
    assert requests.delete(f"{BASE}/records/{kind}/{rid}", headers=H("bahasa"), timeout=30).status_code == 200
    assert requests.delete(f"{BASE}/records/{kind}/{rid}", headers=H("bahasa"), timeout=30).status_code == 404


def test_yayasan_tabsis_and_pembangunan():
    o = STATE["other"]
    r = post("yayasan", "/tabungan/transaksi", json={"santri_id": o, "tipe": "setor", "nominal": 50000, "catatan": "TEST"})
    assert r.status_code == 200 and r.json()["saldo"] == 50000
    assert post("yayasan", "/tabungan/transaksi", json={"santri_id": o, "tipe": "tarik", "nominal": 60000}).status_code == 400
    assert post("yayasan", "/tabungan/transaksi", json={"santri_id": o, "tipe": "setor", "nominal": 0}).status_code == 400
    r = post("yayasan", "/tabungan/transaksi", json={"santri_id": o, "tipe": "tarik", "nominal": 50000})
    assert r.status_code == 200 and r.json()["saldo"] == 0
    logs = get("super_admin", "/audit", params={"module": "tabsis"}).json()
    assert len([l for l in logs if l["target"] == o]) >= 2
    for role in ["kmi", "pengasuhan", "bahasa"]:
        assert post(role, "/tabungan/transaksi", json={"santri_id": o, "tipe": "setor", "nominal": 1}).status_code == 403
    STATE.setdefault("records", [])
    for kind, data in [("pembangunan", {"nama": "TEST_Masjid", "anggaran": 1000, "progres": 20, "status": "berjalan"}),
                       ("administrasi", {"tanggal": "2026-12-01", "judul": "TEST_Surat", "kategori": "surat_masuk"})]:
        r = post("yayasan", f"/records/{kind}", json={"data": data})
        assert r.status_code == 200, r.text
        rid = r.json()["id"]
        STATE["records"].append((kind, rid, "yayasan"))
        u = requests.put(f"{BASE}/records/{kind}/{rid}", headers=H("yayasan"), json={"data": {**data, "keterangan": "x", "progres": 50}}, timeout=30)
        assert u.status_code == 200
        assert post("kmi", f"/records/{kind}", json={"data": data}).status_code == 403
    # wali tabsis notification
    n = get("wali2", "/notifikasi").json()
    assert isinstance(n["items"], list)


# ---- Accounts ----
def test_accounts_super_admin():
    em = f"test_staff_{uuid.uuid4().hex[:6]}@example.com"
    r = post("super_admin", "/users/staff", json={"nama": "TEST_Staff", "email": em, "role": "bahasa", "password": "TestPass#123"})
    assert r.status_code == 200, r.text
    uid = r.json()["id"]
    STATE["users"].append(uid)
    assert login(em, "TestPass#123").status_code == 200
    assert post("super_admin", "/users/staff", json={"nama": "x", "email": em, "role": "bahasa", "password": "TestPass#123"}).status_code == 400
    assert post("super_admin", "/users/staff", json={"nama": "x", "email": "t2" + em, "role": "wali_santri", "password": "TestPass#123"}).status_code == 400
    r = requests.put(f"{BASE}/users/{uid}/role", headers=H("super_admin"), json={"role": "yayasan"}, timeout=30)
    assert r.status_code == 200
    t = login(em, "TestPass#123").json()
    assert t["user"]["role"] == "yayasan"
    assert post("super_admin", f"/users/{uid}/reset-password", json={"password_baru": "NewPass#456"}).status_code == 200
    assert login(em, "NewPass#456").status_code == 200
    assert requests.put(f"{BASE}/users/{uid}/aktif", headers=H("super_admin"), json={"aktif": False}, timeout=30).status_code == 200
    assert login(em, "NewPass#456").status_code == 403
    assert requests.get(f"{BASE}/auth/me", headers={"Authorization": f"Bearer {t['token']}"}, timeout=30).status_code == 401
    # KMI cannot create staff, change role, delete
    assert post("kmi", "/users/staff", json={"nama": "x", "email": "k" + em, "role": "kmi", "password": "TestPass#123"}).status_code == 403
    assert requests.put(f"{BASE}/users/{uid}/role", headers=H("kmi"), json={"role": "kmi"}, timeout=30).status_code == 403
    assert requests.delete(f"{BASE}/users/{uid}", headers=H("kmi"), timeout=30).status_code == 403
    # KMI cannot touch staff (404)
    assert post("kmi", f"/users/{uid}/reset-password", json={"password_baru": "Hack#12345"}).status_code == 404
    assert requests.put(f"{BASE}/users/{uid}/aktif", headers=H("kmi"), json={"aktif": True}, timeout=30).status_code == 404
    # super cannot delete self
    me = STATE["me"]["super_admin"]["id"]
    assert requests.delete(f"{BASE}/users/{me}", headers=H("super_admin"), timeout=30).status_code == 400
    # super deletes
    d = requests.delete(f"{BASE}/users/{uid}", headers=H("super_admin"), timeout=30)
    assert d.status_code == 200
    STATE["users"].remove(uid)
    assert uid not in {u["id"] for u in get("super_admin", "/users").json()}
    assert any(l["target"] == uid and l["action"] == "delete" for l in get("super_admin", "/audit", params={"module": "pengguna"}).json())


def test_accounts_kmi_wali():
    hp = "0899" + str(uuid.uuid4().int)[:7]
    r = post("kmi", "/users/wali", json={"nama": "TEST_Wali", "no_hp": hp, "password": "WaliPass#1", "santri_ids": [STATE["other"]]})
    assert r.status_code == 200, r.text
    wid = r.json()["id"]
    STATE["users"].append(wid)
    assert post("kmi", "/users/wali", json={"nama": "TEST_Wali", "no_hp": hp, "password": "WaliPass#1", "santri_ids": [STATE["other"]]}).status_code == 400
    assert post("kmi", "/users/wali", json={"nama": "TEST_W", "no_hp": "0898" + hp[4:], "password": "WaliPass#1", "santri_ids": ["nope"]}).status_code == 400
    lg = login(hp, "WaliPass#1")
    assert lg.status_code == 200
    assert login(STATE["other_nis"], "WaliPass#1").status_code == 200
    wt = lg.json()["token"]
    ws = requests.get(f"{BASE}/santri", headers={"Authorization": f"Bearer {wt}"}, timeout=30).json()
    assert [x["id"] for x in ws] == [STATE["other"]]
    users = get("kmi", "/users").json()
    assert all(u["role"] == "wali_santri" for u in users)
    assert requests.put(f"{BASE}/users/{wid}/santri", headers=H("kmi"), json={"santri_ids": [STATE["other"], STATE["s2"]]}, timeout=30).status_code == 200
    ws = requests.get(f"{BASE}/santri", headers={"Authorization": f"Bearer {wt}"}, timeout=30).json()
    assert {x["id"] for x in ws} == {STATE["other"], STATE["s2"]}
    assert post("kmi", f"/users/{wid}/reset-password", json={"password_baru": "WaliPass#2"}).status_code == 200
    assert login(hp, "WaliPass#2").status_code == 200
    assert post("kmi", f"/users/{wid}/reset-password", json={"password_baru": "short"}).status_code == 400
    # tabsis notif to this wali
    post("yayasan", "/tabungan/transaksi", json={"santri_id": STATE["other"], "tipe": "setor", "nominal": 1000, "catatan": "TEST"})
    n = requests.get(f"{BASE}/notifikasi", headers={"Authorization": f"Bearer {wt}"}, timeout=30).json()
    assert any(i["jenis"] == "tabsis" for i in n["items"])
    post("yayasan", "/tabungan/transaksi", json={"santri_id": STATE["other"], "tipe": "tarik", "nominal": 1000, "catatan": "TEST revert"})
    assert requests.delete(f"{BASE}/users/{wid}", headers=H("kmi"), timeout=30).status_code == 403
    assert requests.delete(f"{BASE}/users/{wid}", headers=H("super_admin"), timeout=30).status_code == 200
    STATE["users"].remove(wid)
    assert login(hp, "WaliPass#2").status_code == 401
