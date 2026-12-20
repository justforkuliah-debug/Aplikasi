import { useEffect, useState } from "react";
import { api, downloadFile, formatErr } from "@/lib/api";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { toast } from "sonner";

export const rpFull = (n) => "Rp " + Math.round(n || 0).toLocaleString("id-ID");
export const rpShort = (n) => {
  const a = Math.abs(n || 0), s = n < 0 ? "-" : "";
  if (a >= 1e9) return `${s}Rp ${(a / 1e9).toLocaleString("id-ID", { maximumFractionDigits: 2 })} M`;
  if (a >= 1e6) return `${s}Rp ${(a / 1e6).toLocaleString("id-ID", { maximumFractionDigits: 2 })} jt`;
  if (a >= 1e3) return `${s}Rp ${(a / 1e3).toLocaleString("id-ID", { maximumFractionDigits: 0 })} rb`;
  return rpFull(n);
};
export const tglId = (d) => (d ? new Date(d.length === 7 ? d + "-01" : d).toLocaleDateString("id-ID", d.length === 7 ? { month: "short", year: "numeric" } : { day: "numeric", month: "short", year: "numeric" }) : "-");
export const C = { masuk: "#059669", keluar: "#EA580C", accent: "#B7892E", blue: "#2563EB", slate: "#64748B" };
export const PIE = ["#059669", "#10B981", "#34D399", "#B7892E", "#2563EB", "#0EA5E9", "#7C3AED", "#EA580C", "#F59E0B", "#64748B"];

export const currentTA = () => { const d = new Date(); const y = d.getFullYear(); return d.getMonth() >= 6 ? `${y}/${y + 1}` : `${y - 1}/${y}`; };
export const taOptions = () => { const y = parseInt(currentTA()); return [y + 1, y, y - 1, y - 2].map((x) => `${x}/${x + 1}`); };

export const toParams = (f) => Object.fromEntries(Object.entries(f).filter(([, v]) => v));
export const qs = (f) => new URLSearchParams(toParams(f)).toString();

export function useFetch(path, params, deps) {
  const [data, setData] = useState(null);
  const [tick, setTick] = useState(0);
  useEffect(() => {
    let stale = false;
    setData(null);
    api.get(path, { params: toParams(params || {}) }).then((r) => !stale && setData(r.data)).catch((e) => toast.error(formatErr(e)));
    return () => { stale = true; };
  }, [...deps, tick]); // eslint-disable-line react-hooks/exhaustive-deps
  return [data, () => setTick((t) => t + 1)];
}

export const Panel = ({ title, sub, action, children, className = "", testid }) => (
  <Card className={`rounded-2xl border-slate-200 shadow-[0_1px_2px_rgba(15,23,42,0.04),0_8px_24px_-12px_rgba(15,23,42,0.08)] ${className}`} data-testid={testid}>
    <CardContent className="p-5">
      {(title || action) && <div className="flex items-start justify-between gap-3 mb-4">
        <div><div className="font-semibold text-slate-900">{title}</div>{sub && <div className="text-xs text-slate-500 mt-0.5">{sub}</div>}</div>{action}
      </div>}
      {children}
    </CardContent>
  </Card>
);

export const Empty = ({ text = "Belum ada data pada periode ini." }) => <div className="py-10 text-center text-sm text-slate-400" data-testid="keu-empty">{text}</div>;
export const LoadingGrid = () => (
  <div className="space-y-4" data-testid="keu-skeleton">
    <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">{[...Array(8)].map((_, i) => <Skeleton key={i} className="h-28 rounded-2xl"/>)}</div>
    <div className="grid lg:grid-cols-2 gap-4"><Skeleton className="h-72 rounded-2xl"/><Skeleton className="h-72 rounded-2xl"/></div>
  </div>
);

export const exportFile = (fmt, filter, jenis = "lengkap") =>
  downloadFile(`/keuangan/laporan/export?${qs({ ...filter, format: fmt, jenis })}`, `laporan_keuangan.${fmt === "xlsx" ? "xlsx" : "pdf"}`).catch((e) => toast.error(formatErr(e)));
