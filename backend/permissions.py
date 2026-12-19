"""Matriks hak akses terpusat. Ubah di sini untuk mengubah hak akses seluruh aplikasi.

F  = akses penuh (lihat, tambah, ubah, hapus)
R  = hanya lihat
R* = hanya lihat, terbatas pada santri yang terhubung dengan akun wali
X  = tidak ada akses (default bila tidak tercantum)
super_admin selalu F.
"""

ROLES = ["super_admin", "kmi", "pengasuhan", "yayasan", "bahasa", "wali_santri"]
STAFF_ROLES = ["super_admin", "kmi", "pengasuhan", "yayasan", "bahasa"]

ROLE_LABELS = {
    "super_admin": "Super Admin",
    "kmi": "KMI",
    "pengasuhan": "Pengasuhan Santri",
    "yayasan": "Yayasan & Administrasi",
    "bahasa": "Bahasa",
    "wali_santri": "Wali Santri",
}

PERMISSIONS = {
    # Data Santri (biodata induk / EMIS)
    "santri":      {"kmi": "F", "pengasuhan": "R", "yayasan": "R", "bahasa": "R", "wali_santri": "R*"},
    # Nilai, Rapor, Absensi kelas, Statistik nilai, EMIS
    "akademik":    {"kmi": "F", "wali_santri": "R*"},
    "pelanggaran": {"pengasuhan": "F", "wali_santri": "R*"},
    "prestasi":    {"pengasuhan": "F", "wali_santri": "R*"},
    # Evaluasi sikap & kepribadian, aktivitas keseharian, absensi asrama
    "evaluasi":    {"pengasuhan": "F", "wali_santri": "R*"},
    # Pelanggaran, evaluasi, dan prestasi bahasa
    "bahasa":      {"bahasa": "F", "wali_santri": "R*"},
    # Keuangan santri / Tabsis
    "tabsis":      {"yayasan": "F", "wali_santri": "R*"},
    # Pembangunan, program masa depan, administrasi pondok
    "pembangunan": {"yayasan": "F"},
    # Pesan "Tanya Kabar Santri" (wali hanya boleh mengirim pesan untuk anaknya sendiri)
    "tanya_kabar": {"pengasuhan": "F", "wali_santri": "R*"},
    # Akun wali santri (dibuat oleh KMI atau super_admin)
    "akun_wali":   {"kmi": "F"},
    # Akun staf & hak akses, konten publik, audit log
    "pengguna":    {},
    "konten":      {},
    "audit":       {},
}

# Field identitas dasar yang boleh dilihat role R pada Data Santri
SANTRI_BASIC_FIELDS = ["id", "nis", "nama", "kelas", "asrama", "foto_url", "jenis_kelamin"]


def level(role: str, module: str) -> str:
    if module not in PERMISSIONS:
        return "X"
    if role == "super_admin":
        return "F"
    return PERMISSIONS[module].get(role, "X")


def can_read(role: str, module: str) -> bool:
    return level(role, module) != "X"


def can_write(role: str, module: str) -> bool:
    return level(role, module) == "F"


def matrix_for(role: str) -> dict:
    return {m: level(role, m) for m in PERMISSIONS}
