# PRD — Portal Pesantren Al-Hikmah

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

## What's Been Implemented (26 Feb 2026)
- ✅ Landing page (hero + fitur + berita + CTA demo credentials)
- ✅ Public: /berita list + detail, /pendaftaran form
- ✅ Auth: register wali (mock OTP), login (role-based), verify-otp, resend-otp, /me
- ✅ Admin dashboard: 5 stat cards + Tab Santri (Template + Upsert Excel by NIS) + Tab Lembaga (create) + Tab Berita (CRUD) + Tab Pendaftaran
- ✅ Lembaga dashboard: Upload nilai Excel (validasi lembaga_id, tolak baris NIS bukan miliknya), list santri lembaga
- ✅ Wali dashboard: Link santri via kode unik + Tabs per anak (data + tabel nilai per mata pelajaran)
- ✅ RBAC + double-validation (wali tidak bisa lihat nilai anak lain lewat manipulasi URL)
- ✅ Seed idempotent: 1 admin, 1 lembaga ALH-SMP, 2 santri (SANTRI001/002), 10 nilai (5 mapel × 2 anak), 3 berita, wali auto-linked.
- ✅ 23/23 backend tests + full frontend flow pass.

## Backlog (P1/P2)
- P1: Real OTP gateway (Twilio SMS / Resend email) — currently MOCKED (demo_otp di response)
- P1: Rate limiting login/register + password reset endpoint
- P1: Export nilai wali ke PDF rapor
- P2: Rich text editor untuk berita + kategori/tag
- P2: Notifikasi wali saat nilai baru dirilis (email/WhatsApp)
- P2: Admin dashboard: edit santri via form (bukan hanya Excel), edit berita
- P2: Upload gambar berita ke object storage (bukan URL manual)
- P2: JWT rotation + httpOnly cookie (saat ini localStorage — XSS risk)
- P2: Pagination + search di tabel santri/pendaftaran
- P2: Multi-lembaga per admin (jenjang SD/SMP/SMA)

## Known Notes
- OTP di-**MOCKED**: server mengembalikan `demo_otp` di response register/login untuk mode demo. Wajib diganti dengan gateway asli sebelum produksi.
- JWT disimpan di localStorage; untuk produksi disarankan httpOnly cookie.
