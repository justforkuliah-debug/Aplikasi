import { Link, useLocation } from "react-router-dom";
import { useAuth } from "@/context/AuthContext";
import { Button } from "@/components/ui/button";
import { BookOpen, Newspaper, ScrollText, LogIn, Calendar, Landmark } from "lucide-react";
import { KontakPondok } from "@/components/KontakPondok";

export default function PublicLayout({ children }) {
  const { user } = useAuth();
  const { pathname } = useLocation();
  const navItem = (to, label, Icon, prefix = "nav") => (
    <Link
      key={`${prefix}-${to}`}
      to={to}
      data-testid={`${prefix}-${label.toLowerCase()}`}
      className={`inline-flex items-center gap-2 px-3 py-2 rounded-lg text-sm font-medium whitespace-nowrap transition-colors ${
        pathname === to ? "text-emerald-800 bg-emerald-50" : "text-slate-600 hover:text-emerald-700 hover:bg-emerald-50/60"
      }`}
    >
      <Icon className="w-4 h-4" /> {label}
    </Link>
  );
  const links = [["/", "Beranda", BookOpen], ["/profil", "Profil", Landmark], ["/berita", "Berita", Newspaper], ["/kalender", "Kalender", Calendar], ["/pendaftaran", "Pendaftaran", ScrollText]];

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <header className="sticky top-0 z-40 bg-white/90 backdrop-blur border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2" data-testid="nav-home-logo">
            <img src="/logo.png" alt="Logo Al-Jauhar" className="w-10 h-10" />
            <div className="leading-tight">
              <div className="font-display text-lg font-bold text-slate-900">Al-Jauhar</div>
              <div className="text-[10px] uppercase tracking-[0.2em] text-emerald-700 font-semibold">Portal Pesantren</div>
            </div>
          </Link>
          <nav className="hidden md:flex items-center gap-1">
            {links.map(([to, label, Icon]) => navItem(to, label, Icon))}
          </nav>
          <div className="flex items-center gap-2">
            {user ? (
              <Link to="/dashboard"><Button data-testid="nav-dashboard-btn" className="bg-emerald-700 hover:bg-emerald-800 rounded-full">Dashboard</Button></Link>
            ) : (
              <>
                <Link to="/login"><Button data-testid="nav-login-btn" className="bg-emerald-700 hover:bg-emerald-800 rounded-full"><LogIn className="w-4 h-4 mr-1" /> Masuk Portal</Button></Link>
              </>
            )}
          </div>
        </div>
        <nav className="md:hidden flex gap-1 overflow-x-auto px-4 pb-2 -mt-1" data-testid="mobile-nav">
          {links.map(([to, label, Icon]) => navItem(to, label, Icon, "mobile-nav"))}
        </nav>
      </header>

      <main className="flex-1">{children}</main>

      <footer className="border-t border-slate-200 bg-white">
        <div className="max-w-7xl mx-auto px-6 py-10 grid md:grid-cols-3 gap-8">
          <div>
            <div className="font-display font-bold text-lg text-slate-900">Pondok Pesantren Al-Jauhar Tungkaran</div>
            <p className="text-sm text-slate-500 mt-2">Mendidik generasi Qurani yang berakhlak mulia, cerdas, dan mandiri.</p>
          </div>
          <div>
            <div className="label-eyebrow mb-3">Tautan</div>
            <ul className="space-y-2 text-sm">
              <li><Link to="/profil" className="text-slate-600 hover:text-emerald-700">Profil Pondok</Link></li>
              <li><Link to="/berita" className="text-slate-600 hover:text-emerald-700">Berita</Link></li>
              <li><Link to="/pendaftaran" className="text-slate-600 hover:text-emerald-700">Pendaftaran Online</Link></li>
              <li><Link to="/login" className="text-slate-600 hover:text-emerald-700">Portal Nilai</Link></li>
            </ul>
          </div>
          <div>
            <div className="label-eyebrow mb-3">Kontak</div>
            <KontakPondok />
          </div>
        </div>
        <div className="border-t border-slate-100 py-4 text-center text-xs text-slate-400">© 2026 Pondok Pesantren Al-Jauhar Tungkaran. Hak cipta dilindungi.</div>
      </footer>
    </div>
  );
}
