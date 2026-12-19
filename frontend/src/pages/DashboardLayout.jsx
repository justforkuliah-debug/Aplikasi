import { useAuth } from "@/context/AuthContext";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Moon, LogOut, Home } from "lucide-react";
import AdminDashboard from "@/pages/dashboard/AdminDashboard";
import LembagaDashboard from "@/pages/dashboard/LembagaDashboard";
import WaliDashboard from "@/pages/dashboard/WaliDashboard";

export default function DashboardLayout() {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  const location = useLocation();

  if (!user) return null;

  const roleLabel = { admin: "Admin Pusat", lembaga: "Lembaga", wali: "Wali Santri" }[user.role];

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-white border-b border-slate-200 sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2">
            <div className="w-9 h-9 rounded-xl bg-emerald-700 grid place-items-center text-white"><Moon className="w-5 h-5"/></div>
            <div className="leading-tight">
              <div className="font-display font-bold text-slate-900">Al-Jauhar</div>
              <div className="text-[10px] uppercase tracking-[0.2em] text-emerald-700 font-semibold">{roleLabel}</div>
            </div>
          </Link>
          <div className="flex items-center gap-3">
            <div className="hidden md:block text-right">
              <div className="text-sm font-medium text-slate-800">{user.nama}</div>
              <div className="text-xs text-slate-500">{user.email}</div>
            </div>
            <Link to="/"><Button variant="ghost" size="sm" data-testid="db-home"><Home className="w-4 h-4 mr-1"/> Beranda</Button></Link>
            <Button variant="outline" size="sm" data-testid="db-logout" onClick={() => { logout(); nav("/"); }}>
              <LogOut className="w-4 h-4 mr-1"/> Keluar
            </Button>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-8" data-testid="dashboard-content">
        {user.role === "admin" && <AdminDashboard />}
        {user.role === "lembaga" && <LembagaDashboard />}
        {user.role === "wali" && <WaliDashboard />}
      </main>
    </div>
  );
}
