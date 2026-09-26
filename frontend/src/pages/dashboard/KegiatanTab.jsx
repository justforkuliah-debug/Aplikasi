import { useEffect, useState } from "react";
import { api, formatErr } from "@/lib/api";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogTrigger } from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import { toast } from "sonner";
import { Plus, CalendarPlus, Trash2 } from "lucide-react";

const KATEGORI = [
  { value: "ujian", label: "Ujian", color: "bg-red-50 text-red-700 border-red-200" },
  { value: "libur", label: "Libur", color: "bg-blue-50 text-blue-700 border-blue-200" },
  { value: "khataman", label: "Khataman", color: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  { value: "rapat", label: "Rapat", color: "bg-amber-50 text-amber-700 border-amber-200" },
  { value: "lainnya", label: "Lainnya", color: "bg-slate-50 text-slate-700 border-slate-200" },
];

export default function KegiatanTab() {
  const [items, setItems] = useState([]);
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ judul:"", deskripsi:"", kategori:"ujian", tanggal_mulai:"", tanggal_selesai:"", lokasi:"" });
  const load = () => api.get("/kegiatan").then((r) => setItems(r.data));
  useEffect(() => { load(); }, []);

  const submit = async (e) => {
    e.preventDefault();
    try {
      const payload = { ...f };
      if (!payload.tanggal_selesai) delete payload.tanggal_selesai;
      await api.post("/kegiatan", payload);
      toast.success("Kegiatan ditambahkan");
      setOpen(false);
      setF({ judul:"", deskripsi:"", kategori:"ujian", tanggal_mulai:"", tanggal_selesai:"", lokasi:"" });
      load();
    } catch (err) { toast.error(formatErr(err)); }
  };
  const del = async (id) => {
    if (!window.confirm("Hapus kegiatan ini?")) return;
    await api.delete(`/kegiatan/${id}`); toast.success("Kegiatan dihapus"); load();
  };

  return (
    <Card className="rounded-2xl">
      <CardContent className="p-6">
        <div className="flex items-center justify-between mb-5 flex-wrap gap-2">
          <div>
            <h3 className="font-display text-xl font-semibold text-slate-900">Kalender Kegiatan</h3>
            <p className="text-sm text-slate-500">Kelola agenda pesantren yang tampil di halaman publik & dashboard wali.</p>
          </div>
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild>
              <Button data-testid="kegiatan-add" className="bg-emerald-700 hover:bg-emerald-800">
                <CalendarPlus className="w-4 h-4 mr-2"/> Tambah Kegiatan
              </Button>
            </DialogTrigger>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Kegiatan Baru</DialogTitle>
                <DialogDescription>Isi detail kegiatan; wali dan santri akan melihatnya di kalender publik.</DialogDescription>
              </DialogHeader>
              <form onSubmit={submit} className="space-y-3">
                <div className="space-y-1"><Label>Judul</Label>
                  <Input data-testid="kegiatan-judul" required value={f.judul} onChange={(e)=>setF({...f, judul:e.target.value})}/></div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1"><Label>Kategori</Label>
                    <Select value={f.kategori} onValueChange={(v)=>setF({...f, kategori:v})}>
                      <SelectTrigger data-testid="kegiatan-kategori"><SelectValue/></SelectTrigger>
                      <SelectContent>{KATEGORI.map(k => <SelectItem key={k.value} value={k.value}>{k.label}</SelectItem>)}</SelectContent>
                    </Select>
                  </div>
                  <div className="space-y-1"><Label>Lokasi</Label>
                    <Input value={f.lokasi} onChange={(e)=>setF({...f, lokasi:e.target.value})} placeholder="Aula Utama"/></div>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div className="space-y-1"><Label>Tanggal Mulai</Label>
                    <Input data-testid="kegiatan-tanggal-mulai" type="date" required value={f.tanggal_mulai} onChange={(e)=>setF({...f, tanggal_mulai:e.target.value})}/></div>
                  <div className="space-y-1"><Label>Tanggal Selesai (opsional)</Label>
                    <Input type="date" value={f.tanggal_selesai} onChange={(e)=>setF({...f, tanggal_selesai:e.target.value})}/></div>
                </div>
                <div className="space-y-1"><Label>Deskripsi</Label>
                  <Textarea value={f.deskripsi} onChange={(e)=>setF({...f, deskripsi:e.target.value})} rows={3}/></div>
                <Button data-testid="kegiatan-submit" type="submit" className="w-full bg-emerald-700 hover:bg-emerald-800">Simpan</Button>
              </form>
            </DialogContent>
          </Dialog>
        </div>

        <div className="space-y-3">
          {items.map((k) => {
            const style = KATEGORI.find(kk => kk.value === k.kategori)?.color || KATEGORI[4].color;
            return (
              <div key={k.id} className="flex items-center gap-4 p-3 rounded-xl border border-slate-200">
                <div className="w-16 h-16 rounded-xl bg-emerald-50 text-emerald-800 grid place-items-center">
                  <div className="text-center leading-tight">
                    <div className="text-[9px] uppercase text-emerald-600">{new Date(k.tanggal_mulai).toLocaleDateString("id-ID", { month: "short" })}</div>
                    <div className="font-display text-xl font-bold">{new Date(k.tanggal_mulai).getDate()}</div>
                  </div>
                </div>
                <div className="flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <Badge variant="outline" className={`capitalize ${style}`}>{k.kategori}</Badge>
                    <span className="font-medium text-slate-900">{k.judul}</span>
                  </div>
                  <div className="text-xs text-slate-500 mt-0.5">
                    {new Date(k.tanggal_mulai).toLocaleDateString("id-ID", { day:"numeric", month:"long", year:"numeric" })}
                    {k.tanggal_selesai && k.tanggal_selesai !== k.tanggal_mulai && ` – ${new Date(k.tanggal_selesai).toLocaleDateString("id-ID", { day:"numeric", month:"long", year:"numeric" })}`}
                    {k.lokasi && k.lokasi !== "-" && ` · ${k.lokasi}`}
                  </div>
                </div>
                <Button variant="outline" size="sm" onClick={() => del(k.id)} data-testid={`kegiatan-del-${k.id}`}>
                  <Trash2 className="w-3.5 h-3.5"/>
                </Button>
              </div>
            );
          })}
          {items.length === 0 && <div className="text-center text-slate-500 py-8">Belum ada kegiatan</div>}
        </div>
      </CardContent>
    </Card>
  );
}
