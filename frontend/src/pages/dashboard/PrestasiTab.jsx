import { useEffect, useState, useRef } from "react";
import { api, API_BASE, formatErr } from "@/lib/api";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogTrigger } from "@/components/ui/dialog";
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { toast } from "sonner";
import { Award, Plus, Trash2, ExternalLink } from "lucide-react";

const KATEGORI = ["akademik", "hafalan", "olahraga", "seni", "non-akademik"];
const TINGKAT = ["sekolah", "kabupaten", "provinsi", "nasional", "internasional"];

export default function PrestasiTab() {
  const [santri, setSantri] = useState([]);
  const [selectedSantri, setSelectedSantri] = useState("");
  const [items, setItems] = useState([]);
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ judul:"", kategori:"akademik", tingkat:"sekolah", tanggal:"", deskripsi:"" });
  const fileRef = useRef();

  useEffect(() => {
    api.get("/santri").then((r) => {
      setSantri(r.data);
      if (r.data[0]) setSelectedSantri(r.data[0].id);
    });
  }, []);

  useEffect(() => {
    if (!selectedSantri) return;
    api.get(`/prestasi/santri/${selectedSantri}`).then((r) => setItems(r.data));
  }, [selectedSantri]);

  const submit = async (e) => {
    e.preventDefault();
    const fd = new FormData();
    fd.append("santri_id", selectedSantri);
    Object.entries(f).forEach(([k, v]) => fd.append(k, v));
    if (fileRef.current?.files?.[0]) fd.append("sertifikat", fileRef.current.files[0]);
    try {
      await api.post("/prestasi", fd);
      toast.success("Prestasi ditambahkan");
      setOpen(false);
      setF({ judul:"", kategori:"akademik", tingkat:"sekolah", tanggal:"", deskripsi:"" });
      if (fileRef.current) fileRef.current.value = "";
      api.get(`/prestasi/santri/${selectedSantri}`).then((r) => setItems(r.data));
    } catch (err) { toast.error(formatErr(err)); }
  };

  const del = async (id) => {
    if (!window.confirm("Hapus prestasi ini?")) return;
    await api.delete(`/prestasi/${id}`);
    toast.success("Prestasi dihapus");
    setItems((prev) => prev.filter(p => p.id !== id));
  };

  return (
    <Card className="rounded-2xl">
      <CardContent className="p-6">
        <div className="flex items-center justify-between mb-5 flex-wrap gap-3">
          <div>
            <h3 className="font-display text-xl font-semibold text-slate-900">Prestasi Santri</h3>
            <p className="text-sm text-slate-500">Catat piagam & pencapaian santri dengan opsi upload sertifikat.</p>
          </div>
          <div className="flex gap-2 flex-wrap">
            <Select value={selectedSantri} onValueChange={setSelectedSantri}>
              <SelectTrigger data-testid="prestasi-select-santri" className="w-[240px]"><SelectValue placeholder="Pilih santri"/></SelectTrigger>
              <SelectContent>
                {santri.map((s) => <SelectItem key={s.id} value={s.id}>{s.nama} ({s.nis})</SelectItem>)}
              </SelectContent>
            </Select>
            <Dialog open={open} onOpenChange={setOpen}>
              <DialogTrigger asChild>
                <Button data-testid="prestasi-add" disabled={!selectedSantri} className="bg-emerald-700 hover:bg-emerald-800"><Plus className="w-4 h-4 mr-2"/> Tambah</Button>
              </DialogTrigger>
              <DialogContent>
                <DialogHeader>
                  <DialogTitle>Prestasi Baru</DialogTitle>
                  <DialogDescription>Lampirkan sertifikat (JPG/PNG, maks 3MB) jika ada.</DialogDescription>
                </DialogHeader>
                <form onSubmit={submit} className="space-y-3">
                  <div className="space-y-1"><Label>Judul</Label><Input data-testid="prestasi-judul" required value={f.judul} onChange={(e)=>setF({...f, judul:e.target.value})}/></div>
                  <div className="grid grid-cols-2 gap-3">
                    <div className="space-y-1"><Label>Kategori</Label>
                      <Select value={f.kategori} onValueChange={(v)=>setF({...f, kategori:v})}>
                        <SelectTrigger data-testid="prestasi-kategori"><SelectValue/></SelectTrigger>
                        <SelectContent>{KATEGORI.map(k => <SelectItem key={k} value={k}>{k}</SelectItem>)}</SelectContent>
                      </Select>
                    </div>
                    <div className="space-y-1"><Label>Tingkat</Label>
                      <Select value={f.tingkat} onValueChange={(v)=>setF({...f, tingkat:v})}>
                        <SelectTrigger><SelectValue/></SelectTrigger>
                        <SelectContent>{TINGKAT.map(k => <SelectItem key={k} value={k}>{k}</SelectItem>)}</SelectContent>
                      </Select>
                    </div>
                  </div>
                  <div className="space-y-1"><Label>Tanggal</Label>
                    <Input data-testid="prestasi-tanggal" type="date" required value={f.tanggal} onChange={(e)=>setF({...f, tanggal:e.target.value})}/></div>
                  <div className="space-y-1"><Label>Deskripsi</Label>
                    <Textarea value={f.deskripsi} onChange={(e)=>setF({...f, deskripsi:e.target.value})} rows={2}/></div>
                  <div className="space-y-1"><Label>Sertifikat (opsional)</Label>
                    <Input ref={fileRef} type="file" accept="image/*" data-testid="prestasi-sertifikat"/></div>
                  <Button data-testid="prestasi-submit" type="submit" className="w-full bg-emerald-700 hover:bg-emerald-800">Simpan</Button>
                </form>
              </DialogContent>
            </Dialog>
          </div>
        </div>

        <div className="space-y-3">
          {items.map((p) => (
            <div key={p.id} className="flex items-center gap-4 p-3 rounded-xl border border-slate-200">
              <div className="w-11 h-11 rounded-xl bg-amber-50 text-amber-700 grid place-items-center"><Award className="w-5 h-5"/></div>
              <div className="flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-medium text-slate-900">{p.judul}</span>
                  <Badge variant="outline" className="capitalize text-emerald-700 border-emerald-200 bg-emerald-50">{p.kategori}</Badge>
                  <Badge variant="outline" className="capitalize">{p.tingkat}</Badge>
                </div>
                <div className="text-xs text-slate-500 mt-0.5">{new Date(p.tanggal).toLocaleDateString("id-ID", { day:"numeric", month:"long", year:"numeric" })} · {p.deskripsi || "—"}</div>
              </div>
              {p.sertifikat_url && <a href={p.sertifikat_url} target="_blank" rel="noreferrer" className="text-emerald-700 text-sm inline-flex items-center gap-1"><ExternalLink className="w-3.5 h-3.5"/> Lihat</a>}
              <Button variant="outline" size="sm" onClick={() => del(p.id)} data-testid={`prestasi-del-${p.id}`}><Trash2 className="w-3.5 h-3.5"/></Button>
            </div>
          ))}
          {items.length === 0 && <div className="text-center text-slate-500 py-8">Belum ada prestasi untuk santri ini</div>}
        </div>
      </CardContent>
    </Card>
  );
}
