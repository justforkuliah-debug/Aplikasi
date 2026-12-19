import { useAuth } from "@/context/AuthContext";
import { Link, NavLink, Route, Routes, useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { LogOut, Home } from "lucide-react";
import { MENU, canRead } from "@/lib/rbac";
import { NoAccess } from "@/components/PageHeader";
import { NotifBell } from "@/components/NotifBell";
import RingkasanPage from "@/pages/dashboard/RingkasanPage";
import SantriPage from "@/pages/dashboard/SantriPage";
import AkademikPage from "@/pages/dashboard/AkademikPage";
import { PelanggaranPage, BahasaPage, PembangunanPage } from "@/pages/dashboard/RecordsPage";
import EvaluasiPage from "@/pages/dashboard/EvaluasiPage";
import TanyaKabarPage from "@/pages/dashboard/TanyaKabarPage";
import AkunPage from "@/pages/dashboard/AkunPage";
import AuditPage from "@/pages/dashboard/AuditPage";
import KontenPage from "@/pages/dashboard/KontenPage";
import PrestasiTab from "@/pages/dashboard/PrestasiTab";
import TabunganTab from "@/pages/dashboard/TabunganTab";
import WaliDashboard from "@/pages/dashboard/WaliDashboard";

const PAGES = {
  "": RingkasanPage, santri: SantriPage, akademik: AkademikPage, pelanggaran: PelanggaranPage, prestasi: PrestasiTab,
  evaluasi: EvaluasiPage, "tanya-kabar": TanyaKabarPage, bahasa: BahasaPage, tabsis: TabunganTab,
  pembangunan: PembangunanPage, akun: AkunPage, konten: KontenPage, audit: AuditPage,
};

const Guard = ({ module, children }) => {
  const { user } = useAuth();
  return canRead(user, module) ? children : <NoAccess />;
};

function Header({ user, onLogout }) {
  return (
    <header className="bg-white border-b border-slate-200 sticky top-0 z-30">
      <div className="px-4 md:px-6 h-16 flex items-center justify-between gap-3">
        <Link to="/" className="flex items-center gap-2 min-w-0">
          <img src="/logo.png" alt="Logo Al-Jauhar" className="w-10 h-10"/>
          <div className="leading-tight min-w-0">
            <div className="font-display font-bold text-slate-900">Al-Jauhar</div>
            <div className="text-[10px] uppercase tracking-[0.2em] text-emerald-700 font-semibold truncate" data-testid="role-label">{user.role_label}</div>
          </div>
        </Link>
        <div className="flex items-center gap-2">
          <div className="hidden md:block text-right mr-1">
            <div className="text-sm font-medium text-slate-800">{user.nama}</div>
            <div className="text-xs text-slate-500">{user.email || user.no_hp}</div>
          </div>
          <NotifBell/>
          <Link to="/" className="hidden sm:block"><Button variant="ghost" size="sm" data-testid="db-home"><Home className="w-4 h-4 mr-1"/> Beranda</Button></Link>
          <Button variant="outline" size="sm" data-testid="db-logout" onClick={onLogout}><LogOut className="w-4 h-4 sm:mr-1"/><span className="hidden sm:inline">Keluar</span></Button>
        </div>
      </div>
    </header>
  );
}

export default function DashboardLayout() {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  if (!user) return null;
  const onLogout = () => { logout(); nav("/"); };

  if (user.role === "wali_santri") {
    return (
      <div className="min-h-screen bg-slate-50">
        <Header user={user} onLogout={onLogout}/>
        <main className="max-w-3xl mx-auto px-4 py-6" data-testid="dashboard-content">
          <Routes>
            <Route path="" element={<WaliDashboard/>}/>
            <Route path="*" element={<NoAccess/>}/>
          </Routes>
        </main>
      </div>
    );
  }

  const menu = MENU.filter((m) => canRead(user, m.module));
  return (
    <div className="min-h-screen bg-slate-50">
      <Header user={user} onLogout={onLogout}/>
      <div className="flex">
        <aside className="hidden lg:block w-64 shrink-0 border-r border-slate-200 bg-white min-h-[calc(100vh-4rem)] sticky top-16 self-start p-3" data-testid="sidebar">
          {menu.map((m) => (
            <NavLink key={m.path} to={`/dashboard/${m.path}`} end data-testid={`menu-${m.path || "ringkasan"}`}
              className={({ isActive }) => `flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors ${isActive ? "bg-emerald-50 text-emerald-800" : "text-slate-600 hover:bg-slate-50"}`}>
              <m.icon className="w-4 h-4"/> {m.label}
            </NavLink>
          ))}
        </aside>
        <div className="flex-1 min-w-0">
          <nav className="lg:hidden flex gap-1 overflow-x-auto px-4 py-2 bg-white border-b border-slate-200" data-testid="mobile-menu">
            {menu.map((m) => (
              <NavLink key={m.path} to={`/dashboard/${m.path}`} end
                className={({ isActive }) => `whitespace-nowrap px-3 py-1.5 rounded-lg text-sm ${isActive ? "bg-emerald-50 text-emerald-800" : "text-slate-600"}`}>{m.label}</NavLink>
            ))}
          </nav>
          <main className="max-w-6xl mx-auto px-4 md:px-8 py-8" data-testid="dashboard-content">
            <Routes>
              {MENU.map((m) => {
                const Page = PAGES[m.path];
                return <Route key={m.path} path={m.path} element={<Guard module={m.module}><Page/></Guard>}/>;
              })}
              <Route path="*" element={<NoAccess/>}/>
            </Routes>
          </main>
        </div>
      </div>
    </div>
  );
}
