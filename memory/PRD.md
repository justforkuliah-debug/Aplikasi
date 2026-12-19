# PRD — Portal Pondok Pesantren Al-Jauhar Tungkaran

## Original Problem Statement
Website Sekolah/Pesantren dinamis. Frontend React (Bahasa Indonesia, nuansa Islami modern hijau & putih), Backend FastAPI, Database MongoDB. Fase 1 (Aha Moment):
1. Autentikasi multi-role (Admin, Lembaga, Wali Santri) + RBAC + Registrasi Wali 2 tahap (OTP + kode unik santri).
2. Portal Nilai & manajemen data via Excel (lembaga upload nilai, admin upsert santri by NIS). Wali hanya melihat nilai anak terikat (validasi ganda backend).
3. Manajemen berita (admin CRUD, publik dapat baca) & formulir pendaftaran online tanpa login.
4. Akun seed demo: 1 Admin, 1 Lembaga, 1 Wali dengan 2 anak & nilai contoh.

## User Personas
- **Admin Pusat** – kontrol penuh (users, lembaga, santri via Excel, berita, pendaftaran).
- **Lembaga** – terisolasi per lembaga_id, upload nilai Excel, lihat santri lembaganya.
- **Wali Santri** – registrasi + OTP + tautkan anak via kode unik, lihat nilai anak.
- **Publik/Calon Wali** – baca berita, isi pendaftaran online tanpa login.

## Architecture
- Backend: FastAPI single file `server.py` (~600 baris), Motor + Bcrypt + PyJWT + pandas/openpyxl untuk Excel. Semua route prefix `/api`. JWT via header `Authorization: Bearer <token>`.
- Frontend: React 19 + React Router 7, TanStack Query provider, Tailwind + Shadcn UI, Sonner toast. Axios instance dengan interceptor token. Font Outfit + Plus Jakarta Sans.
- MongoDB collections: `users`, `otps`, `lembaga`, `santri` (indexed NIS + kode_unik), `nilai` (upserted by santri+semester+mapel), `berita`, `pendaftaran`.

## What's Been Implemented
### Iterasi 1 (26 Feb 2026)
- ✅ Landing page (hero + fitur + berita + CTA demo credentials)
- ✅ Public: /berita list + detail, /pendaftaran form
- ✅ Auth: register wali (mock OTP), login (role-based), verify-otp, resend-otp, /me
- ✅ Admin dashboard: 5 stat cards + Tab Santri (Template + Upsert Excel by NIS) + Tab Lembaga (create) + Tab Berita (CRUD) + Tab Pendaftaran
- ✅ Lembaga dashboard: Upload nilai Excel (validasi lembaga_id), list santri lembaga
- ✅ Wali dashboard: Link santri via kode unik + Tabs per anak (tabel nilai)
- ✅ RBAC + double-validation URL-tamper protection
- ✅ Seed idempotent (1 admin + 1 lembaga + 2 santri + 10 nilai + 3 berita + 1 wali auto-linked)
- ✅ 23/23 backend tests pass

### Iterasi 2 (26 Sep 2026)
- ✅ Twilio WhatsApp integration untuk OTP + notifikasi nilai — dengan **graceful fallback** ke `demo_otp` saat env kosong (via `send_whatsapp()` helper)
- ✅ Rapor PDF endpoint `/api/rapor/{santri_id}` (ReportLab) dengan header pesantren, tabel nilai per semester + rata-rata + predikat A/B/C/D; tombol "Unduh Rapor PDF" di WaliDashboard
- ✅ Notifikasi WA otomatis ke wali setelah lembaga upload nilai (response mengandung `notifikasi_wa_terkirim`)
- ✅ Editor rich-text TipTap (`@tiptap/react` + StarterKit + Link) di Admin BeritaTab — toolbar Bold/Italic/H2/H3/UL/OL/Quote/HR/Link/Undo/Redo; BeritaDetail render HTML via `dangerouslySetInnerHTML` + Tailwind Typography (`.prose`)
- ✅ Pencarian & filter santri client-side di Admin (search NIS/nama/kode/lembaga + filter jenjang + filter kelas) & Lembaga (search + filter kelas)
- ✅ Seed berita di-upsert dengan konten HTML kaya (h3 + ul + strong)
- ✅ 31/31 backend tests pass (+8 baru)

### Iterasi 3 (26 Sep 2026)
- ✅ Emergent Object Storage integrasi (`EMERGENT_LLM_KEY`) — helper `init_storage/put_object/get_object`, endpoint publik `/api/media/{token}` dengan expiry
- ✅ Upload Foto Santri (admin) via `/api/santri/{id}/foto` — tampil di Wali dashboard Avatar dan disematkan di Rapor PDF
- ✅ Password Reset flow: `/api/auth/forgot-password` (OTP via WA/fallback) + `/api/auth/reset-password` + halaman `/reset-password` (2 langkah)
- ✅ Rapor kirim ke WA: Wali `/api/rapor/{id}/kirim-wa` + Admin broadcast `/api/rapor/broadcast` (upload PDF ke storage + Twilio media_url)
- ✅ Berita broadcast: checkbox opsional per berita saat admin publish, kirim WA ke seluruh wali
- ✅ 48/48 backend tests pass (+17 baru); frontend full flow lulus

### Iterasi 4 (26 Sep 2026)
- ✅ Statistik Kelas: endpoint `/api/stats/nilai-per-mapel` (role-aware aggregation) + Recharts BarChart di Admin (semua lembaga) & Lembaga (miliknya)
- ✅ Absensi Santri: collection `absensi`, endpoint `/api/absensi/batch` (upsert per santri+tanggal) + `/api/absensi/santri/{id}` (records + summary H/I/S/A per semester); tab Absensi harian di Lembaga; Rekap Kehadiran card di Wali dashboard; disematkan otomatis di Rapor PDF
- ✅ Kalender Kegiatan: collection `kegiatan` (5 kategori), CRUD admin, halaman publik `/kalender`, widget "Kegiatan Mendatang" di Wali dashboard, link nav baru
- ✅ 62/62 backend tests pass (+14 baru), full frontend flow lulus

### Iterasi 5 (19 Dec 2026)
- ✅ Absensi Excel: `/api/absensi/template` + `/api/absensi/upload` (upsert santri+tanggal, error per baris tampil di toast, grid refresh). Excel dibaca sebagai teks (`_read_excel_str`) untuk santri/nilai/absensi → NIS tidak jadi float, baris kosong dilewati, tanggal kosong ditolak
- ✅ Prestasi Santri: collection `prestasi`, sertifikat JPG/PNG via Emergent Object Storage (`/api/media/{token}`), tab Prestasi di Admin & Lembaga, kartu Prestasi hanya di dashboard Wali (tanpa profil publik), tercantum di Rapor PDF
- ✅ Buku Tabungan: collection `tabungan` (setor/tarik, cek saldo), tab Tabungan di Admin & Lembaga; Wali hanya lihat saldo & riwayat (tanpa top-up online)
- ✅ 81 backend tests pass (1 skip), semua flow frontend lulus (iteration_5)
- Belum dikerjakan (temuan minor): loading state kartu Wali, tarik saldo non-atomik, sertifikat tak terhapus dari storage saat prestasi dihapus, try/catch hapus prestasi, format angka id-ID di pesan error saldo

### Iterasi 6 — Security Fix (19 Dec 2026)
- ✅ Akun bawaan (admin123/lembaga123/wali123) otomatis dikunci; seed hanya membuat/rotasi akun bila ADMIN_PASSWORD/LEMBAGA_PASSWORD/WALI_PASSWORD kuat (>=12 karakter) — `_ensure_seed_account`
- ✅ OTP tidak pernah dikembalikan di response (demo_otp dihapus di backend & UI); maks 5 percobaan salah per OTP; jeda 60 dtk & maks 5 permintaan OTP/jam per email (`otp_requests`, TTL 1 jam); reset password min 8 karakter
- ✅ JWT_SECRET bawaan ditolak → secret acak tersimpan di `app_config` (token lama tidak berlaku)
- ✅ Tautan wali-anak: kode tautan sekali pakai 12 karakter (XXXX-XXXX-XXXX, 30 hari, disimpan sebagai hash di `link_codes`), dibuat admin/lembaga via tombol "Kode Tautan"; `kode_unik` tidak lagi bisa dipakai
- ✅ Kartu "Akses Demo" berisi kata sandi dihapus dari Landing
- ✅ 109 tes backend lulus (iteration_6)
- Belum: lockout login setelah gagal berulang, min. panjang password saat daftar, resend-otp membocorkan email terdaftar, counter percobaan OTP non-atomik, sanitasi HTML berita, token di localStorage, CORS '*', TTL media panjang

## Backlog (P1/P2)
- P1: Isi env `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_NUMBER` untuk aktifkan pengiriman WA nyata (kode sudah siap, hanya perlu credential).
- P1: Password reset flow, rate limiting login/register.
- P1: Gate `demo_otp` di response di balik flag DEBUG sebelum produksi.
- P2: Upload gambar berita via Emergent Object Storage (masih URL manual).
- P2: Notifikasi berita ke wali via WA saat admin publish berita.
- P2: Kirim rapor PDF sebagai attachment WA/Email.
- P2: `send_whatsapp` pindah ke FastAPI BackgroundTasks (kurangi latency HTTP).
- P2: Pagination + server-side search di tabel santri/pendaftaran (saat ini client-side).
- P2: JWT rotation + httpOnly cookie (saat ini localStorage).
- P2: Refaktor `server.py` (785 baris) ke modular routers.

## Known Notes
- OTP di-**MOCKED**: server mengembalikan `demo_otp` di response register/login untuk mode demo. Wajib diganti dengan gateway asli sebelum produksi.
- JWT disimpan di localStorage; untuk produksi disarankan httpOnly cookie.

### Iterasi 7 (19 Dec 2026)
- ✅ Nama pondok diganti: "Pondok Pesantren Al-Jauhar Tungkaran" (singkat: "Al-Jauhar") di semua halaman, judul tab, rapor PDF, pesan WA. Data lama (lembaga, berita, kegiatan, nama user) diperbarui sekali via `migrate_brand_name` (flag `app_config.brand_aljauhar_v1`). APP_PREFIX storage tetap `pesantren-alhikmah` agar foto/sertifikat lama tetap bisa diakses.
- ✅ Akun seed yang terkunci (`seed_locked`) dibuka otomatis saat kata sandi kuat diisi. ADMIN_PASSWORD sudah kuat → admin aktif. LEMBAGA_PASSWORD masih terlalu pendek (3 karakter) → akun lembaga tetap terkunci.
- Kontak footer kini placeholder "Tungkaran · 0812-0000-0000" (alamat/email asli belum diberikan)

### Iterasi 8 (19 Dec 2026)
- ✅ Profil Pondok: halaman publik `/profil` (sejarah HTML, visi, misi, kontak, galeri + lightbox); data di `app_config._id=profil_pondok` (GET publik / PUT admin), default alamat Jl. Padang Anyar RT.006 RW.000, Desa Tungkaran, Martapura, Banjar, Kalsel; email & WA kosong sampai diisi admin
- ✅ Galeri: koleksi `galeri`, upload admin via Object Storage (JPG/PNG/WEBP ≤5MB), hapus → token media dikadaluarsakan (URL 410)
- ✅ Kontak (KontakPondok) di footer semua halaman publik & halaman Pendaftaran; tab "Profil Pondok" di Admin
- ✅ Logo sementara (frontend/public/logo.png, favicon.png, logo192.png; backend/assets/logo.png di Rapor PDF), header publik & dashboard
- ✅ Menu navigasi mobile (scroll horizontal) di header publik
- ✅ iteration_7: backend 11/11 + regresi 28/28, frontend 100%
- Belum: sanitasi HTML sejarah/berita, validasi format email profil, cek isi file (magic bytes) upload galeri, cache profil publik baru segar setelah reload
