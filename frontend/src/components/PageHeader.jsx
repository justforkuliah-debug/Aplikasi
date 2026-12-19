import { Link } from "react-router-dom";
import { ShieldOff } from "lucide-react";
import { Button } from "@/components/ui/button";

export const PageHeader = ({ eyebrow, title, desc, children }) => (
  <div className="flex flex-wrap items-end justify-between gap-4">
    <div>
      {eyebrow && <div className="label-eyebrow mb-2">{eyebrow}</div>}
      <h1 className="font-display text-3xl md:text-4xl font-bold text-slate-900" data-testid="page-title">{title}</h1>
      {desc && <p className="text-slate-600 mt-2 max-w-2xl">{desc}</p>}
    </div>
    {children && <div className="flex gap-2 flex-wrap">{children}</div>}
  </div>
);

export const NoAccess = () => (
  <div className="max-w-md mx-auto text-center py-20" data-testid="no-access">
    <div className="w-16 h-16 rounded-2xl bg-red-50 grid place-items-center mx-auto"><ShieldOff className="w-8 h-8 text-red-600"/></div>
    <h1 className="font-display text-2xl font-bold text-slate-900 mt-6">Anda tidak memiliki akses ke halaman ini</h1>
    <p className="text-slate-600 mt-2">Halaman ini hanya untuk lembaga yang berwenang. Hubungi Super Admin bila Anda memerlukan akses.</p>
    <Link to="/dashboard"><Button className="mt-6 bg-emerald-700 hover:bg-emerald-800" data-testid="no-access-back">Kembali ke Ringkasan</Button></Link>
  </div>
);
