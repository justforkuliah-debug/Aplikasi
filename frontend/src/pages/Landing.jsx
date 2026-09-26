import { Link } from "react-router-dom";
import PublicLayout from "@/components/PublicLayout";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ArrowRight, GraduationCap, FileSpreadsheet, Users, ShieldCheck, BookMarked, Sparkles } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

const HERO_BG = "https://images.unsplash.com/photo-1512970648279-ff3398568f77?w=1600&q=80";

export default function Landing() {
  const [berita, setBerita] = useState([]);
  useEffect(() => { api.get("/berita").then((r) => setBerita(r.data.slice(0, 3))).catch(() => {}); }, []);

  const fitur = [
    { icon: ShieldCheck, judul: "Akun Wali Aman", desc: "Registrasi dengan verifikasi OTP dan kode unik santri agar nilai anak terlindungi." },
    { icon: FileSpreadsheet, judul: "Input Nilai via Excel", desc: "Pihak lembaga unduh template, isi offline, lalu unggah—FastAPI memvalidasi otomatis." },
    { icon: Users, judul: "RBAC Multi-Lembaga", desc: "Setiap lembaga hanya mengakses data miliknya. Admin pusat punya kontrol penuh." },
    { icon: BookMarked, judul: "Portal Nilai Anak", desc: "Wali pantau nilai per mata pelajaran dan semester secara real-time." },
  ];

  return (
    <PublicLayout>
      {/* HERO */}
      <section className="relative overflow-hidden">
        <div className="absolute inset-0 -z-10">
          <img src={HERO_BG} alt="" className="w-full h-full object-cover" />
          <div className="absolute inset-0 bg-gradient-to-br from-white via-white/95 to-emerald-50/95" />
        </div>
        <div className="max-w-7xl mx-auto px-6 pt-20 pb-28 grid lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-7 animate-fade-up">
            <div className="label-eyebrow mb-4">Assalamu'alaikum Warahmatullah</div>
            <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl font-bold text-slate-900 leading-tight">
              Portal Digital <span className="text-emerald-700">Pondok Pesantren</span> untuk Wali, Lembaga & Admin
            </h1>
            <p className="mt-6 text-base md:text-lg text-slate-600 max-w-2xl leading-relaxed">
              Pantau nilai santri, kelola data lembaga, dan ikuti pengumuman penting—semua dalam satu portal Islami modern, cepat, dan aman.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link to="/pendaftaran"><Button data-testid="hero-cta-daftar" size="lg" className="bg-emerald-700 hover:bg-emerald-800 rounded-full px-7 h-12">
                Daftar Santri Baru <ArrowRight className="w-4 h-4 ml-2" />
              </Button></Link>
              <Link to="/login"><Button data-testid="hero-cta-login" size="lg" variant="outline" className="rounded-full px-7 h-12 border-emerald-200 text-emerald-800 hover:bg-emerald-50">
                Masuk Portal Nilai
              </Button></Link>
            </div>
            <div className="mt-10 grid grid-cols-3 max-w-md gap-6">
              <Stat k="320+" v="Santri Aktif" />
              <Stat k="12" v="Lembaga" />
              <Stat k="15" v="Tahun Berkhidmat" />
            </div>
          </div>
          <div className="lg:col-span-5 animate-fade-up">
            <Card className="rounded-2xl border-emerald-100 shadow-lg shadow-emerald-50">
              <CardContent className="p-6">
                <div className="flex items-center gap-3 mb-4">
                  <div className="w-10 h-10 rounded-xl bg-emerald-100 grid place-items-center"><Sparkles className="w-5 h-5 text-emerald-700"/></div>
                  <div>
                    <div className="font-display font-semibold text-slate-900">Akses Demo</div>
                    <div className="text-xs text-slate-500">Coba sekarang dengan akun bawaan</div>
                  </div>
                </div>
                <DemoRow role="Admin" email="admin@pesantren.id" password="admin123" />
                <DemoRow role="Lembaga" email="lembaga@pesantren.id" password="lembaga123" />
                <DemoRow role="Wali Santri" email="wali@pesantren.id" password="wali123" />
                <p className="text-xs text-slate-500 mt-3">* Akun Wali sudah terikat dengan 2 anak (kode unik SANTRI001 & SANTRI002) berikut nilai contoh.</p>
              </CardContent>
            </Card>
          </div>
        </div>
      </section>

      {/* FITUR */}
      <section className="relative py-20 bg-white">
        <div className="absolute inset-0 pattern-overlay -z-0" />
        <div className="relative max-w-7xl mx-auto px-6">
          <div className="max-w-2xl">
            <div className="label-eyebrow mb-3">Fitur Inti</div>
            <h2 className="font-display text-3xl md:text-4xl font-bold text-slate-900">Satu sistem untuk semua peran</h2>
            <p className="mt-3 text-slate-600">Dirancang khusus untuk pondok pesantren modern dengan banyak lembaga, ratusan santri, dan ribuan wali.</p>
          </div>
          <div className="mt-12 grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {fitur.map((f, i) => (
              <Card key={i} className="rounded-2xl border-slate-200 hover:border-emerald-200 hover:-translate-y-0.5 transition shadow-sm">
                <CardContent className="p-6">
                  <div className="w-11 h-11 rounded-xl bg-emerald-50 text-emerald-700 grid place-items-center mb-4">
                    <f.icon className="w-5 h-5" />
                  </div>
                  <div className="font-display font-semibold text-slate-900">{f.judul}</div>
                  <p className="text-sm text-slate-600 mt-2 leading-relaxed">{f.desc}</p>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      </section>

      {/* BERITA */}
      <section className="py-20 bg-slate-50">
        <div className="max-w-7xl mx-auto px-6">
          <div className="flex items-end justify-between mb-10 flex-wrap gap-4">
            <div>
              <div className="label-eyebrow mb-2">Kabar Pesantren</div>
              <h2 className="font-display text-3xl md:text-4xl font-bold text-slate-900">Berita Terbaru</h2>
            </div>
            <Link to="/berita" className="text-emerald-700 font-medium inline-flex items-center gap-1 hover:gap-2 transition-all">
              Lihat semua <ArrowRight className="w-4 h-4" />
            </Link>
          </div>
          <div className="grid md:grid-cols-3 gap-6">
            {berita.map((b) => (
              <Link to={`/berita/${b.id}`} key={b.id} data-testid={`berita-card-${b.id}`} className="group">
                <Card className="rounded-2xl overflow-hidden border-slate-200 hover:shadow-md transition h-full">
                  <div className="aspect-[16/10] overflow-hidden bg-slate-100">
                    {b.gambar_url && <img src={b.gambar_url} alt={b.judul} className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-700" />}
                  </div>
                  <CardContent className="p-5">
                    <div className="text-xs text-emerald-700 font-semibold uppercase tracking-wide">{new Date(b.created_at).toLocaleDateString("id-ID", { day: "numeric", month: "long", year: "numeric" })}</div>
                    <div className="font-display font-semibold text-slate-900 mt-1 leading-snug group-hover:text-emerald-800">{b.judul}</div>
                    <p className="text-sm text-slate-600 mt-2 line-clamp-2">{b.ringkasan}</p>
                  </CardContent>
                </Card>
              </Link>
            ))}
            {berita.length === 0 && <div className="col-span-3 text-center text-slate-500 py-12">Belum ada berita.</div>}
          </div>
        </div>
      </section>

      {/* CTA */}
      <section className="py-20">
        <div className="max-w-5xl mx-auto px-6">
          <div className="rounded-3xl bg-emerald-700 text-white p-10 md:p-14 grid md:grid-cols-2 gap-8 items-center relative overflow-hidden">
            <div>
              <div className="text-xs uppercase tracking-[0.2em] text-emerald-200 font-semibold">Pendaftaran Santri Baru</div>
              <h3 className="font-display text-3xl md:text-4xl font-bold mt-3">Bergabung di Pondok Pesantren Al-Hikmah</h3>
              <p className="text-emerald-100 mt-3">Formulir online, tanpa antri. Tim kami akan menghubungi Anda untuk proses selanjutnya.</p>
            </div>
            <div className="flex md:justify-end">
              <Link to="/pendaftaran"><Button data-testid="cta-pendaftaran-btn" size="lg" className="bg-white text-emerald-800 hover:bg-emerald-50 rounded-full h-12 px-8">
                Isi Formulir <ArrowRight className="w-4 h-4 ml-2" />
              </Button></Link>
            </div>
          </div>
        </div>
      </section>
    </PublicLayout>
  );
}

function Stat({ k, v }) {
  return (
    <div>
      <div className="font-display text-2xl font-bold text-emerald-800">{k}</div>
      <div className="text-xs text-slate-500 mt-1">{v}</div>
    </div>
  );
}

function DemoRow({ role, email, password }) {
  return (
    <div className="flex items-center justify-between gap-3 py-2 border-b border-slate-100 last:border-0">
      <div>
        <div className="text-xs uppercase tracking-wide text-emerald-700 font-semibold">{role}</div>
        <div className="text-sm text-slate-700 font-mono">{email}</div>
      </div>
      <code className="text-xs bg-slate-100 px-2 py-1 rounded text-slate-700">{password}</code>
    </div>
  );
}
