import { useEffect, useState } from "react";
import { api, formatErr } from "@/lib/api";
import { PageHeader } from "@/components/PageHeader";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { toast } from "sonner";
import { Send } from "lucide-react";

const when = (t) => new Date(t).toLocaleString("id-ID", { dateStyle: "medium", timeStyle: "short" });

export const Thread = ({ t }) => (
  <div className="space-y-2">
    <div className="rounded-xl bg-slate-100 p-3 text-sm"><div className="text-xs text-slate-500 mb-1">{t.wali_nama} · {when(t.created_at)}</div>{t.pesan}</div>
    {t.balasan.map((b, i) => (
      <div key={i} className="rounded-xl bg-emerald-50 border border-emerald-100 p-3 text-sm ml-6" data-testid={`balasan-${t.id}-${i}`}>
        <div className="text-xs text-emerald-700 mb-1">{b.oleh} (Pengasuhan) · {when(b.at)}</div>{b.teks}
      </div>
    ))}
  </div>
);

function Item({ t, onDone }) {
  const [teks, setTeks] = useState("");
  const balas = async () => {
    try { await api.post(`/tanya-kabar/${t.id}/balas`, { teks }); setTeks(""); toast.success("Balasan terkirim"); onDone(); }
    catch (e) { toast.error(formatErr(e)); }
  };
  return (
    <Card className="rounded-2xl" data-testid={`tanya-${t.id}`}><CardContent className="p-5 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div className="font-semibold text-slate-900">Tentang {t.santri_nama}</div>
        <Badge className={t.status === "baru" ? "bg-amber-100 text-amber-800" : "bg-emerald-100 text-emerald-800"}>{t.status === "baru" ? "Belum dibalas" : "Dibalas"}</Badge>
      </div>
      <Thread t={t}/>
      <div className="flex gap-2">
        <Textarea data-testid={`balas-input-${t.id}`} rows={2} placeholder="Tulis balasan untuk wali…" value={teks} onChange={(e) => setTeks(e.target.value)}/>
        <Button data-testid={`balas-btn-${t.id}`} disabled={!teks.trim()} onClick={balas} className="bg-emerald-700 hover:bg-emerald-800 self-end"><Send className="w-4 h-4"/></Button>
      </div>
    </CardContent></Card>
  );
}

export default function TanyaKabarPage() {
  const [items, setItems] = useState([]);
  const load = () => api.get("/tanya-kabar").then((r) => setItems(r.data));
  useEffect(() => { load(); }, []);
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Pengasuhan Santri" title="Tanya Kabar Santri" desc="Pesan dari wali santri yang menanyakan kabar anaknya. Balasan berupa teks dan langsung tampil di dashboard wali."/>
      {items.length === 0 && <p className="text-slate-500" data-testid="tanya-empty">Belum ada pesan masuk.</p>}
      <div className="grid lg:grid-cols-2 gap-4">{items.map((t) => <Item key={t.id} t={t} onDone={load}/>)}</div>
    </div>
  );
}
