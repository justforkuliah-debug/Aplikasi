import { Link, useLocation } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { Moon, BookOpen, Newspaper, ScrollText, LogIn, Calendar } from "lucide-react";

export default function PublicLayout({ children }) {
  const { user } = useAuth();
  const { pathname } = useLocation();
  const navItem = (to, label, Icon) => (
    <Link
      to={to}
      data-testid={`nav-${label.toLowerCase()}`}
      className={`inline-flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium transition ${
        pathname === to ? "text-emerald-800 bg-emerald-50" : "text-slate-600 hover:text-emerald-700 hover:bg-emerald-50/60"
      }`}
    >
      <Icon className="w-4 h-4" /> {label}
    </Link>
  );

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="sticky top-0 z-40 bg-white/90 backdrop-blur border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2" data-testid="nav-home-logo">
            <div className="w-9 h-9 rounded-xl bg-emerald-700 grid place-items-center text-white">
              <Moon className="w-5 h-5" />
            </div>
            <div className="leading-tight">
              <div className="font-display text-lg font-bold text-slate-900">Al-Hikmah</div>
              <div className="text-[10px] uppercase tracking-[0.2em] text-emerald-700 font-semibold">Portal Pesantren</div>
            </div>
          </Link>
          <nav className="hidden md:flex items-center gap-1">
            {navItem("/", "Beranda", BookOpen)}
            {navItem("/berita", "Berita", Newspaper)}
            {navItem("/kalender", "Kalender", Calendar)}
            {navItem("/pendaftaran", "Pendaftaran", ScrollText)}
          </nav>
          <div className="flex items-center gap-2">
            {user ? (
              <Link to="/dashboard"><Button data-testid="nav-dashboard-btn" className="bg-emerald-700 hover:bg-emerald-800 rounded-full">Dashboard</Button></Link>
            ) : (
              <>
                <Link to="/login" className="hidden sm:block"><Button variant="ghost" data-testid="nav-login-btn"><LogIn className="w-4 h-4 mr-1" /> Masuk</Button></Link>
                <Link to="/register"><Button data-testid="nav-register-btn" className="bg-emerald-700 hover:bg-emerald-800 rounded-full">Daftar Wali</Button></Link>
              </>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1">{children}</main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="max-w-7xl mx-auto px-6 py-10 grid md:grid-cols-3 gap-8">
          <div>
            <div className="font-display font-bold text-lg text-slate-900">Pondok Pesantren Al-Hikmah</div>
            <p className="text-sm text-slate-500 mt-2">Mendidik generasi Qurani yang berakhlak mulia, cerdas, dan mandiri.</p>
          </div>
          <div>
            <div className="label-eyebrow mb-3">Tautan</div>
            <ul className="space-y-2 text-sm">
              <li><Link to="/berita" className="text-slate-600 hover:text-emerald-700">Berita</Link></li>
              <li><Link to="/pendaftaran" className="text-slate-600 hover:text-emerald-700">Pendaftaran Online</Link></li>
              <li><Link to="/login" className="text-slate-600 hover:text-emerald-700">Portal Nilai</Link></li>
            </ul>
          </div>
          <div>
            <div className="label-eyebrow mb-3">Kontak</div>
            <p className="text-sm text-slate-600">Jl. Pesantren No. 1, Bandung<br />info@al-hikmah.id · 0812-0000-0000</p>
          </div>
        </div>
        <div className="border-t border-slate-100 py-4 text-center text-xs text-slate-400">© 2026 Pondok Pesantren Al-Hikmah. Hak cipta dilindungi.</div>
      </footer>
    </div>
  );
}
