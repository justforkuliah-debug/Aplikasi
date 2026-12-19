# Iteration 8: RBAC (kmi/pengasuhan/yayasan/bahasa/wali_santri/super_admin) matrix enforcement tests
import io
import os
import uuid
import pytest
import requests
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
    "super_admin": ("qa.admin@pesantren.id", "QaAdmin#Preview2026"),
    "kmi": ("qa.lembaga@pesantren.id", "QaLembaga#Preview2026"),
    "pengasuhan": ("qa.pengasuhan@pesantren.id", "QaPengasuhan#Preview2026"),
    "yayasan": ("qa.yayasan@pesantren.id", "QaYayasan#Preview2026"),
    "bahasa": ("qa.bahasa@pesantren.id", "QaBahasa#Preview2026"),
    "wali": ("081299990002", "QaWali#Preview2026"),
    "wali2": ("081299990003", "QaWali2#Preview2026"),
}


def login(ident, pw):
    return requests.post(f"{BASE}/auth/login", json={"identifier": ident, "password": pw}, timeout=30)


@pytest.fixture(scope="module")
def tok():
    out = {}
    for r, (i, p) in CREDS.items():
        res = login(i, p)
        assert res.status_code == 200, f"login {r}: {res.status_code} {res.text}"
        out[r] = res.json()["token"]
    return out


def H(t):
    return {"Authorization": f"Bearer {t}"}


def get(t, path, **kw):
    return requests.get(f"{BASE}{path}", headers=H(t), timeout=30, **kw)


def post(t, path, **kw):
    return requests.post(f"{BASE}{path}", headers=H(t), timeout=30, **kw)


def put(t, path, **kw):
    return requests.put(f"{BASE}{path}", headers=H(t), timeout=30, **kw)


def delete(t, path, **kw):
    return requests.delete(f"{BASE}{path}", headers=H(t), timeout=30, **kw)


@pytest.fixture(scope="module")
def ids(tok):
    me = get(tok["wali"], "/auth/me").json()
    linked = {s["nis"]: s["id"] for s in me["linked_santri"]}
    nis = f"TEST{uuid.uuid4().hex[:6]}"
    r = post(tok["kmi"], "/santri", json={"nis": nis, "nama": f"TEST_Isolated {nis}", "kelas": "7A", "asrama": "TEST", "nik": "123", "alamat": "x"})
    assert r.status_code == 200, r.text
    other = r.json()["id"]
    data = {"s1": linked["20240001"], "s2": linked["20240002"], "other": other, "other_nis": nis}
    yield data
    delete(tok["kmi"], f"/santri/{other}")


# ---------- Login ----------
class TestLogin:
    def test_login_variants(self):
        for ident in ["081299990002", "+6281299990002", "20240001"]:
            r = login(ident, "QaWali#Preview2026")
            assert r.status_code == 200, ident
            assert r.json()["user"]["role"] == "wali_santri"
        assert login("qa.lembaga@pesantren.id", "wrongpass").status_code == 401
        assert login("081299990002", "wrongpass").status_code == 401

    def test_me_payload(self, tok):
        me = get(tok["wali"], "/auth/me").json()
        assert me["role_label"] == "Wali Santri" and "permissions" in me
        assert sorted(s["nis"] for s in me["linked_santri"]) == ["20240001", "20240002"]
        assert "password_hash" not in me
        k = get(tok["kmi"], "/auth/me").json()
        assert k["role"] == "kmi" and k["permissions"]["tabsis"] == "X" and k["permissions"]["santri"] == "F"

    def test_register_removed(self):
        r = requests.post(f"{BASE}/auth/register", json={"nama": "x", "email": "a@b.co", "no_hp": "0812", "password": "12345678"})
        assert r.status_code in (404, 405)


# ---------- (a) X modules -> 403 ----------
class TestForbidden:
    def test_tabsis_pembangunan(self, tok, ids):
        for r in ["kmi", "pengasuhan", "bahasa"]:
            assert get(tok[r], f"/tabungan/santri/{ids['s1']}").status_code == 403, r
            assert get(tok[r], f"/tabungan/santri/{ids['s1']}/pdf").status_code == 403, r
            assert get(tok[r], "/records/pembangunan").status_code == 403, r
            assert get(tok[r], "/records/administrasi").status_code == 403, r

    def test_akademik(self, tok, ids):
        for r in ["pengasuhan", "yayasan", "bahasa"]:
            for p in [f"/nilai/santri/{ids['s1']}", f"/rapor/{ids['s1']}", "/stats/nilai-per-mapel", "/santri/export-emis"]:
                assert get(tok[r], p).status_code == 403, (r, p)

    def test_pengasuhan_modules(self, tok, ids):
        for r in ["kmi", "yayasan", "bahasa"]:
            for p in ["/records/pelanggaran", f"/prestasi/santri/{ids['s1']}", f"/evaluasi-sikap/santri/{ids['s1']}", "/tanya-kabar", "/records/aktivitas"]:
                assert get(tok[r], p).status_code == 403, (r, p)

    def test_bahasa_modules(self, tok):
        for r in ["kmi", "pengasuhan", "yayasan"]:
            for k in ["pelanggaran_bahasa", "evaluasi_bahasa", "prestasi_bahasa"]:
                assert get(tok[r], f"/records/{k}").status_code == 403, (r, k)

    def test_absensi_jenis(self, tok, ids):
        s = ids["s1"]
        assert get(tok["kmi"], f"/absensi/santri/{s}?jenis=kelas").status_code == 200
        assert get(tok["kmi"], f"/absensi/santri/{s}?jenis=asrama").status_code == 403
        assert get(tok["pengasuhan"], f"/absensi/santri/{s}?jenis=asrama").status_code == 200
        assert get(tok["pengasuhan"], f"/absensi/santri/{s}?jenis=kelas").status_code == 403
        for r in ["yayasan", "bahasa"]:
            for j in ["kelas", "asrama"]:
                assert get(tok[r], f"/absensi/santri/{s}?jenis={j}").status_code == 403


# ---------- (b) R roles cannot write ----------
class TestReadOnly:
    def test_basic_fields_only(self, tok):
        for r in ["pengasuhan", "yayasan", "bahasa"]:
            items = get(tok[r], "/santri").json()
            assert len(items) > 0
            keys = set(items[0].keys())
            assert not keys & {"nisn", "nik", "alamat", "nama_ayah", "nama_ibu", "no_hp_wali", "tanggal_lahir"}, (r, keys)
            assert keys <= {"id", "nis", "nama", "kelas", "asrama", "foto_url", "jenis_kelamin"}

    def test_basic_fields_exact_spec(self, tok):
        keys = set(get(tok["yayasan"], "/santri").json()[0].keys())
        assert keys == {"id", "nis", "nama", "kelas", "asrama", "foto_url"}, f"extra keys: {keys}"

    def test_r_roles_write_403(self, tok, ids):
        body = {"nis": "TESTX1", "nama": "TEST_x"}
        for r in ["pengasuhan", "yayasan", "bahasa"]:
            assert post(tok[r], "/santri", json=body).status_code == 403
            assert put(tok[r], f"/santri/{ids['other']}", json=body).status_code == 403
            assert delete(tok[r], f"/santri/{ids['other']}").status_code == 403
            assert post(tok[r], "/santri/upload", files={"file": ("a.xlsx", b"x")}).status_code == 403
            assert post(tok[r], f"/santri/{ids['other']}/foto", files={"file": ("a.png", b"x", "image/png")}).status_code == 403

    def test_wali_write_403(self, tok, ids):
        w, s = tok["wali"], ids["s1"]
        checks = [
            post(w, "/records/pelanggaran", json={"santri_id": s, "data": {"tanggal": "2026-01-01", "deskripsi": "x"}}),
            post(w, "/records/pelanggaran_bahasa", json={"santri_id": s, "data": {"tanggal": "2026-01-01", "deskripsi": "x"}}),
            put(w, "/records/pelanggaran/abc", json={"santri_id": s, "data": {}}),
            delete(w, "/records/pelanggaran/abc"),
            post(w, "/prestasi", data={"santri_id": s, "judul": "x", "kategori": "x", "tingkat": "x", "tanggal": "2026-01-01"}),
            post(w, "/tabungan/transaksi", json={"santri_id": s, "tipe": "setor", "nominal": 1000}),
            post(w, "/evaluasi-sikap", json={"santri_id": s, "periode": "x", "nilai": {"disiplin": 90}}),
            post(w, "/santri", json={"nis": "TESTW", "nama": "TEST"}),
            put(w, f"/santri/{s}", json={"nis": "20240001", "nama": "x"}),
            delete(w, f"/santri/{s}"),
            post(w, "/nilai/upload", files={"file": ("a.xlsx", b"x")}),
            post(w, "/users/wali", json={"nama": "x", "no_hp": "081200001111", "password": "12345678", "santri_ids": [s]}),
            post(w, "/absensi/batch?jenis=kelas", json={"tanggal": "2026-01-01", "semester": "x", "rows": []}),
        ]
        assert [c.status_code for c in checks] == [403] * len(checks)


# ---------- (c) Wali isolation ----------
class TestWaliIsolation:
    def test_santri_list(self, tok):
        items = get(tok["wali"], "/santri").json()
        assert sorted(i["nis"] for i in items) == ["20240001", "20240002"]
        assert [i["nis"] for i in get(tok["wali2"], "/santri").json()] == ["20240002"]

    def test_other_child_403(self, tok, ids):
        o = ids["other"]
        for p in [f"/nilai/santri/{o}", f"/rapor/{o}", f"/tabungan/santri/{o}", f"/tabungan/santri/{o}/pdf", f"/wali/anak/{o}/ringkasan",
                  f"/evaluasi-sikap/santri/{o}/pdf", f"/records/pelanggaran?santri_id={o}", f"/prestasi/santri/{o}",
                  f"/absensi/santri/{o}?jenis=kelas"]:
            assert get(tok["wali"], p).status_code == 403, p
        # wali2 cannot see 20240001
        assert get(tok["wali2"], f"/wali/anak/{ids['s1']}/ringkasan").status_code == 403

    def test_internal_403(self, tok):
        for p in ["/users", "/audit", "/dashboard/ringkasan", "/stats/nilai-per-mapel", "/evaluasi-sikap/status?periode=x",
                  "/records/pembangunan", "/santri/export-emis", "/pendaftaran"]:
            assert get(tok["wali"], p).status_code == 403, p

    def test_own_child_ok(self, tok, ids):
        for s in [ids["s1"], ids["s2"]]:
            r = get(tok["wali"], f"/wali/anak/{s}/ringkasan")
            assert r.status_code == 200
            d = r.json()
            assert {"santri", "akademik", "evaluasi_sikap", "pelanggaran", "prestasi", "bahasa", "tabsis"} <= set(d)
            for p in [f"/rapor/{s}", f"/evaluasi-sikap/santri/{s}/pdf", f"/tabungan/santri/{s}/pdf"]:
                rr = get(tok["wali"], p)
                assert rr.status_code == 200 and rr.content[:4] == b"%PDF", p

    def test_tanya_other_403(self, tok, ids):
        assert post(tok["wali"], "/tanya-kabar", json={"santri_id": ids["other"], "pesan": "TEST_halo"}).status_code == 403


# ---------- Modules CRUD + notifications + audit ----------
class TestModules:
    def test_pelanggaran_crud_notif(self, tok, ids):
        post(tok["wali"], "/notifikasi/baca")
        r = post(tok["pengasuhan"], "/records/pelanggaran", json={"santri_id": ids["s1"], "data": {"tanggal": "2026-12-01", "kategori": "ringan", "deskripsi": "TEST_pel"}})
        assert r.status_code == 200, r.text
        rid = r.json()["id"]
        n = get(tok["wali"], "/notifikasi").json()
        assert n["belum_dibaca"] >= 1 and any(i["jenis"] == "pelanggaran" for i in n["items"])
        own = get(tok["wali"], "/records/pelanggaran").json()
        assert any(x["id"] == rid for x in own)
        assert all(x["santri_id"] in (ids["s1"], ids["s2"]) for x in own)
        u = put(tok["pengasuhan"], f"/records/pelanggaran/{rid}", json={"santri_id": ids["s1"], "data": {"tanggal": "2026-12-01", "kategori": "sedang", "deskripsi": "TEST_pel2"}})
        assert u.status_code == 200 and u.json()["kategori"] == "sedang"
        assert post(tok["pengasuhan"], "/records/pelanggaran", json={"santri_id": ids["s1"], "data": {"tanggal": "2026-12-01", "kategori": "zzz", "deskripsi": "x"}}).status_code == 400
        assert delete(tok["pengasuhan"], f"/records/pelanggaran/{rid}").status_code == 200
        assert not any(x["id"] == rid for x in get(tok["wali"], "/records/pelanggaran").json())
        assert post(tok["wali"], "/notifikasi/baca").status_code == 200
        assert get(tok["wali"], "/notifikasi").json()["belum_dibaca"] == 0

    def test_aktivitas_bahasa_crud(self, tok, ids):
        o = ids["other"]
        r = post(tok["pengasuhan"], "/records/aktivitas", json={"santri_id": o, "data": {"tanggal": "2026-12-01", "kegiatan": "TEST_k"}})
        assert r.status_code == 200
        assert delete(tok["pengasuhan"], f"/records/aktivitas/{r.json()['id']}").status_code == 200
        for kind, data in [("pelanggaran_bahasa", {"tanggal": "2026-12-01", "bahasa": "arab", "deskripsi": "TEST_b"}),
                           ("evaluasi_bahasa", {"periode": "2026-12", "bahasa": "inggris", "nilai": 80}),
                           ("prestasi_bahasa", {"tanggal": "2026-12-01", "bahasa": "arab", "judul": "TEST_p"})]:
            r = post(tok["bahasa"], f"/records/{kind}", json={"santri_id": o, "data": data})
            assert r.status_code == 200, (kind, r.text)
            assert delete(tok["bahasa"], f"/records/{kind}/{r.json()['id']}").status_code == 200
        assert post(tok["bahasa"], "/records/evaluasi_bahasa", json={"santri_id": o, "data": {"periode": "x", "bahasa": "arab", "nilai": 150}}).status_code == 400

    def test_evaluasi_sikap(self, tok, ids):
        o = ids["other"]
        r = post(tok["pengasuhan"], "/evaluasi-sikap", json={"santri_id": o, "periode": "TEST_2026", "nilai": {"disiplin": 90, "ibadah": 72, "dedikasi": 60, "inisiatif": 40}, "catatan": "TEST"})
        assert r.status_code == 200, r.text
        d = r.json()["detail"]
        assert d["disiplin"]["predikat"] == "Sangat Baik" and d["disiplin"]["huruf"] == "A"
        assert d["ibadah"]["huruf"] == "B" and d["dedikasi"]["huruf"] == "C" and d["inisiatif"]["predikat"] == "Perlu Bimbingan"
        assert post(tok["pengasuhan"], "/evaluasi-sikap", json={"santri_id": o, "periode": "x", "nilai": {"bogus": 90}}).status_code == 400
        assert post(tok["pengasuhan"], "/evaluasi-sikap", json={"santri_id": o, "periode": "x", "nilai": {"disiplin": 0}}).status_code == 400
        assert post(tok["pengasuhan"], "/evaluasi-sikap", json={"santri_id": o, "periode": "x", "nilai": {"disiplin": 101}}).status_code == 400
        st = get(tok["pengasuhan"], "/evaluasi-sikap/status?periode=TEST_2026").json()
        me = next(x for x in st if x["id"] == o)
        assert me["sudah_dinilai"] is True and set(me) == {"id", "nama", "kelas", "sudah_dinilai"}
        assert len(get(tok["pengasuhan"], "/evaluasi-sikap/aspek").json()) == 3
        assert delete(tok["pengasuhan"], f"/evaluasi-sikap/{r.json()['id']}").status_code == 200

    def test_prestasi_with_cert(self, tok, ids):
        png = b"\x89PNG\r\n\x1a\n" + b"0" * 100
        r = post(tok["pengasuhan"], "/prestasi", data={"santri_id": ids["other"], "judul": "TEST_juara", "kategori": "olahraga", "tingkat": "pondok", "tanggal": "2026-12-01"},
                 files={"sertifikat": ("c.png", png, "image/png")})
        assert r.status_code == 200, r.text
        assert r.json()["sertifikat_url"]
        assert delete(tok["pengasuhan"], f"/prestasi/{r.json()['id']}").status_code == 200

    def test_tabsis_audit_notif(self, tok, ids):
        s = ids["s1"]
        post(tok["wali"], "/notifikasi/baca")
        saldo0 = get(tok["yayasan"], f"/tabungan/santri/{s}").json()["saldo"]
        r = post(tok["yayasan"], "/tabungan/transaksi", json={"santri_id": s, "tipe": "setor", "nominal": 1000, "catatan": "TEST_setor"})
        assert r.status_code == 200 and r.json()["saldo"] == saldo0 + 1000
        r2 = post(tok["yayasan"], "/tabungan/transaksi", json={"santri_id": s, "tipe": "tarik", "nominal": saldo0 + 999999999})
        assert r2.status_code == 400
        r3 = post(tok["yayasan"], "/tabungan/transaksi", json={"santri_id": s, "tipe": "tarik", "nominal": 1000, "catatan": "TEST_tarik_restore"})
        assert r3.status_code == 200 and r3.json()["saldo"] == saldo0
        n = get(tok["wali"], "/notifikasi").json()
        assert any(i["jenis"] == "tabsis" and not i["dibaca"] for i in n["items"])
        aud = get(tok["super_admin"], "/audit?module=tabsis").json()
        assert any(a["target"] == s and a["action"] == "setor" for a in aud)
        for r_ in ["kmi", "pengasuhan", "yayasan", "bahasa"]:
            assert get(tok[r_], "/audit").status_code == 403

    def test_pembangunan_yayasan(self, tok):
        r = post(tok["yayasan"], "/records/pembangunan", json={"data": {"nama": "TEST_gedung", "anggaran": 1000, "progres": 50, "status": "berjalan"}})
        assert r.status_code == 200
        r2 = post(tok["yayasan"], "/records/administrasi", json={"data": {"tanggal": "2026-12-01", "judul": "TEST_surat", "kategori": "surat_masuk"}})
        assert r2.status_code == 200
        assert delete(tok["yayasan"], f"/records/pembangunan/{r.json()['id']}").status_code == 200
        assert delete(tok["yayasan"], f"/records/administrasi/{r2.json()['id']}").status_code == 200

    def test_kmi_santri_update_audit_emis(self, tok, ids):
        o = ids["other"]
        r = put(tok["kmi"], f"/santri/{o}", json={"nis": ids["other_nis"], "nama": f"TEST_Isolated {ids['other_nis']}", "kelas": "8B", "asrama": "TEST"})
        assert r.status_code == 200 and r.json()["kelas"] == "8B"
        assert any(a["target"] == o and a["action"] == "update" for a in get(tok["super_admin"], "/audit?module=santri").json())
        e = get(tok["kmi"], "/santri/export-emis")
        assert e.status_code == 200 and e.content[:2] == b"PK"
        assert get(tok["kmi"], "/stats/nilai-per-mapel").status_code == 200

    def test_kmi_excel_import_and_nilai(self, tok, ids):
        import pandas as pd
        buf = io.BytesIO()
        pd.DataFrame([{"nis": ids["other_nis"], "nama": f"TEST_Isolated {ids['other_nis']}", "kelas": "8B"}]).to_excel(buf, index=False)
        r = post(tok["kmi"], "/santri/upload", files={"file": ("s.xlsx", buf.getvalue())})
        assert r.status_code == 200 and r.json()["updated"] == 1
        buf2 = io.BytesIO()
        pd.DataFrame([{"nis": ids["other_nis"], "semester": "TEST_Sem", "mata_pelajaran": "TEST_Mapel", "nilai_akhir": 80}]).to_excel(buf2, index=False)
        r2 = post(tok["kmi"], "/nilai/upload", files={"file": ("n.xlsx", buf2.getvalue())})
        assert r2.status_code == 200 and r2.json()["diproses"] == 1
        assert any(n["mata_pelajaran"] == "TEST_Mapel" for n in get(tok["kmi"], f"/nilai/santri/{ids['other']}").json()["nilai"])


# ---------- Tanya Kabar ----------
class TestTanyaKabar:
    def test_flow(self, tok, ids):
        r = post(tok["wali"], "/tanya-kabar", json={"santri_id": ids["s1"], "pesan": "TEST_ Bagaimana kabar anak saya?"})
        assert r.status_code == 200
        tid = r.json()["id"]
        assert post(tok["pengasuhan"], "/tanya-kabar", json={"santri_id": ids["s1"], "pesan": "TEST_x"}).status_code == 403
        assert any(t["id"] == tid for t in get(tok["pengasuhan"], "/tanya-kabar").json())
        assert not any(t["id"] == tid for t in get(tok["wali2"], "/tanya-kabar").json())
        b = post(tok["pengasuhan"], f"/tanya-kabar/{tid}/balas", json={"teks": "TEST_ Alhamdulillah sehat"})
        assert b.status_code == 200 and b.json()["status"] == "dibalas"
        assert post(tok["wali"], f"/tanya-kabar/{tid}/balas", json={"teks": "x"}).status_code == 403
        mine = next(t for t in get(tok["wali"], "/tanya-kabar").json() if t["id"] == tid)
        assert mine["balasan"][0]["teks"] == "TEST_ Alhamdulillah sehat"
        assert any(i["jenis"] == "tanya_kabar" for i in get(tok["wali"], "/notifikasi").json()["items"])


# ---------- Dashboards ----------
class TestDashboard:
    def test_sections(self, tok):
        k = get(tok["kmi"], "/dashboard/ringkasan").json()
        assert "akademik" in k and not {"total_saldo_tabsis", "transaksi_terbaru", "pelanggaran_terbaru", "pembangunan"} & set(k)
        p = get(tok["pengasuhan"], "/dashboard/ringkasan").json()
        assert {"pelanggaran_terbaru", "total_prestasi", "evaluasi_terisi", "tanya_kabar_baru"} <= set(p)
        assert not {"total_saldo_tabsis", "akademik", "pembangunan", "pelanggaran_bahasa_terbaru"} & set(p)
        y = get(tok["yayasan"], "/dashboard/ringkasan").json()
        assert {"total_saldo_tabsis", "transaksi_terbaru", "pembangunan"} <= set(y)
        assert not {"akademik", "pelanggaran_terbaru", "pelanggaran_bahasa_terbaru"} & set(y)
        b = get(tok["bahasa"], "/dashboard/ringkasan").json()
        assert {"pelanggaran_bahasa_terbaru", "tren_disiplin_bahasa"} <= set(b)
        assert not {"akademik", "total_saldo_tabsis", "pelanggaran_terbaru", "pembangunan"} & set(b)


# ---------- Account management ----------
class TestAccounts:
    def test_kmi_wali_lifecycle(self, tok, ids):
        users = get(tok["kmi"], "/users").json()
        assert users and all(u["role"] == "wali_santri" for u in users)
        assert post(tok["kmi"], "/users/staff", json={"nama": "TEST", "email": "test_x@pesantren.id", "role": "kmi", "password": "12345678"}).status_code == 403
        staff_id = next(u["id"] for u in get(tok["super_admin"], "/users").json() if u.get("email") == "qa.pengasuhan@pesantren.id")
        assert post(tok["kmi"], f"/users/{staff_id}/reset-password", json={"password_baru": "abcdefgh1"}).status_code == 404
        assert put(tok["kmi"], f"/users/{staff_id}/aktif", json={"aktif": False}).status_code == 404
        hp = "0819" + str(uuid.uuid4().int)[:8]
        r = post(tok["kmi"], "/users/wali", json={"nama": "TEST_Wali", "no_hp": hp, "password": "TestPass#123", "santri_ids": [ids["other"]]})
        assert r.status_code == 200, r.text
        wid = r.json()["id"]
        try:
            assert post(tok["kmi"], "/users/wali", json={"nama": "TEST_Wali", "no_hp": hp, "password": "short", "santri_ids": [ids["other"]]}).status_code == 400
            lg = login(hp, "TestPass#123")
            assert lg.status_code == 200
            wt = lg.json()["token"]
            assert [s["id"] for s in get(wt, "/santri").json()] == [ids["other"]]
            assert login(ids["other_nis"], "TestPass#123").status_code == 200
            assert get(wt, f"/wali/anak/{ids['s1']}/ringkasan").status_code == 403
            assert put(tok["kmi"], f"/users/{wid}/santri", json={"santri_ids": [ids["other"], ids["s2"]]}).status_code == 200
            assert len(get(wt, "/santri").json()) == 2
            assert post(tok["kmi"], f"/users/{wid}/reset-password", json={"password_baru": "NewPass#456"}).status_code == 200
            assert login(hp, "TestPass#123").status_code == 401
            assert login(hp, "NewPass#456").status_code == 200
            assert put(tok["kmi"], f"/users/{wid}/aktif", json={"aktif": False}).status_code == 200
            assert login(hp, "NewPass#456").status_code == 403
            assert get(wt, "/auth/me").status_code in (401, 403)
        finally:
            put(tok["super_admin"], f"/users/{wid}/santri", json={"santri_ids": [ids["other"]]})

    def test_super_admin_staff(self, tok):
        email = f"test_staf_{uuid.uuid4().hex[:6]}@pesantren.id"
        for role in ["kmi", "pengasuhan", "yayasan", "bahasa", "super_admin"]:
            pass
        r = post(tok["super_admin"], "/users/staff", json={"nama": "TEST_Staf", "email": email, "role": "bahasa", "password": "StafPass#1"})
        assert r.status_code == 200
        sid = r.json()["id"]
        assert post(tok["super_admin"], "/users/staff", json={"nama": "x", "email": "y_" + email, "role": "wali_santri", "password": "StafPass#1"}).status_code == 400
        t = login(email, "StafPass#1").json()["token"]
        assert get(t, "/records/pelanggaran_bahasa").status_code == 200
        assert put(tok["super_admin"], f"/users/{sid}/role", json={"role": "yayasan"}).status_code == 200
        assert get(t, "/records/pelanggaran_bahasa").status_code == 403
        assert get(t, "/records/pembangunan").status_code == 200
        assert put(tok["super_admin"], f"/users/{sid}/aktif", json={"aktif": False}).status_code == 200
        assert login(email, "StafPass#1").status_code == 403
        assert get(t, "/records/pembangunan").status_code == 401
