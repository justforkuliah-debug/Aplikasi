import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Label } from "@/components/ui/label";

let cache = null;

export const SantriSelect = ({ value, onChange, allowAll = false, label = "Santri" }) => {
  const [list, setList] = useState(cache || []);
  useEffect(() => { if (!cache) api.get("/santri").then((r) => { cache = r.data; setList(r.data); }).catch(() => {}); }, []);
  return (
    <div className="space-y-1.5 min-w-[220px]">
      <Label className="text-xs text-slate-500">{label}</Label>
      <select data-testid="santri-select" value={value} onChange={(e) => onChange(e.target.value)} className="w-full h-10 rounded-md border border-slate-200 px-3 text-sm bg-white">
        {allowAll ? <option value="">Semua santri</option> : <option value="">Pilih santri…</option>}
        {list.map((s) => <option key={s.id} value={s.id}>{s.nama} · {s.kelas || "-"}</option>)}
      </select>
    </div>
  );
};

export const resetSantriCache = () => { cache = null; };
