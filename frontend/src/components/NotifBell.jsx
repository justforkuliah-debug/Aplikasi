import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Bell } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";

export const NotifBell = () => {
  const [data, setData] = useState({ items: [], belum_dibaca: 0 });
  const load = () => api.get("/notifikasi").then((r) => setData(r.data)).catch(() => {});
  useEffect(() => { load(); const t = setInterval(load, 60000); return () => clearInterval(t); }, []);
  const onOpen = (open) => { if (open && data.belum_dibaca) api.post("/notifikasi/baca").then(() => setData((d) => ({ ...d, belum_dibaca: 0 }))); };
  return (
    <Popover onOpenChange={onOpen}>
      <PopoverTrigger asChild>
        <Button variant="ghost" size="sm" className="relative" data-testid="notif-bell">
          <Bell className="w-5 h-5"/>
          {data.belum_dibaca > 0 && <span className="absolute -top-0.5 -right-0.5 min-w-[18px] h-[18px] px-1 rounded-full bg-red-600 text-white text-[10px] grid place-items-center" data-testid="notif-count">{data.belum_dibaca}</span>}
        </Button>
      </PopoverTrigger>
      <PopoverContent align="end" className="w-80 p-0" data-testid="notif-panel">
        <div className="px-4 py-3 border-b font-semibold text-sm">Notifikasi</div>
        <div className="max-h-96 overflow-y-auto">
          {data.items.length === 0 && <div className="p-6 text-center text-sm text-slate-500">Belum ada notifikasi.</div>}
          {data.items.map((n) => (
            <div key={n.id} className={`px-4 py-3 border-b last:border-0 ${n.dibaca ? "" : "bg-emerald-50/60"}`} data-testid={`notif-${n.id}`}>
              <div className="text-sm font-medium text-slate-900">{n.judul}</div>
              <div className="text-xs text-slate-600 mt-0.5">{n.pesan}</div>
              <div className="text-[10px] text-slate-400 mt-1">{new Date(n.created_at).toLocaleString("id-ID", { dateStyle: "medium", timeStyle: "short" })}</div>
            </div>
          ))}
        </div>
      </PopoverContent>
    </Popover>
  );
};
