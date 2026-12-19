import { useEffect, useState, useRef, useMemo } from "react";
import { api, API_BASE, formatErr } from "@/lib/api";
import { Card, CardContent } from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from "@/components/ui/table";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogTrigger } from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Checkbox } from "@/components/ui/checkbox";
import { Avatar, AvatarImage, AvatarFallback } from "@/components/ui/avatar";
import RichTextEditor from "@/components/RichTextEditor";
import KegiatanTab from "@/pages/dashboard/KegiatanTab";
import ProfilTab from "@/pages/dashboard/ProfilTab";
import { toast } from "sonner";
import { PageHeader } from "@/components/PageHeader";
import { Download, Upload, Plus, Users, Building2, FileText, Newspaper, Search, Camera, Send } from "lucide-react";

export default function KontenPage() {
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Super Admin" title="Konten Website" desc="Kelola jenjang, kalender, berita, pendaftaran, dan profil pondok."/>
      <Tabs defaultValue="berita" className="space-y-4">
        <TabsList className="bg-white border border-slate-200 p-1 rounded-xl flex-wrap h-auto">
          <TabsTrigger value="berita" data-testid="admin-tab-berita">Berita</TabsTrigger>
          <TabsTrigger value="kegiatan" data-testid="admin-tab-kegiatan">Kalender</TabsTrigger>
          <TabsTrigger value="pendaftaran" data-testid="admin-tab-pendaftaran">Pendaftaran</TabsTrigger>
          <TabsTrigger value="profil" data-testid="admin-tab-profil">Profil Pondok</TabsTrigger>
          <TabsTrigger value="lembaga" data-testid="admin-tab-lembaga">Jenjang</TabsTrigger>
        </TabsList>
        <TabsContent value="berita"><BeritaTab /></TabsContent>
        <TabsContent value="kegiatan"><KegiatanTab /></TabsContent>
        <TabsContent value="pendaftaran"><PendaftaranTab /></TabsContent>
        <TabsContent value="profil"><ProfilTab /></TabsContent>
        <TabsContent value="lembaga"><LembagaTab /></TabsContent>
      </Tabs>
    </div>
  );
}

function StatCard({ label, value, icon: Icon }) {
  return (
    <Card className="rounded-2xl border-slate-200">
      <CardContent className="p-5 flex items-center gap-3">
        <div className="w-11 h-11 rounded-xl bg-emerald-50 text-emerald-700 grid place-items-center"><Icon className="w-5 h-5"/></div>
        <div>
          <div className="text-xs text-slate-500">{label}</div>
          <div className="font-display text-2xl font-bold text-slate-900">{value}</div>
        </div>
      </CardContent>
    </Card>
  );
}

function LembagaTab() {
  const [items, setItems] = useState([]);
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ nama: "", kode: "", email: "", password: "", deskripsi: "" });
  const load = () => api.get("/lembaga").then((r) => setItems(r.data));
  useEffect(() => { load(); }, []);
  const submit = async (e) => {
    e.preventDefault();
    try { await api.post("/lembaga", f); toast.success("Jenjang dibuat"); setOpen(false); setF({ nama:"", kode:"", email:"", password:"", deskripsi:"" }); load(); }
    catch (err) { toast.error(formatErr(err)); }
  };

  return (
    <Card className="rounded-2xl">
      <CardContent className="p-6">
        <div className="flex items-center justify-between mb-5">
          <h3 className="font-display text-xl font-semibold text-slate-900">Daftar Lembaga</h3>
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild><Button data-testid="admin-add-lembaga" className="bg-emerald-700 hover:bg-emerald-800"><Plus className="w-4 h-4 mr-2"/> Tambah Lembaga</Button></DialogTrigger>
            <DialogContent>
              <DialogHeader><DialogTitle>Tambah Lembaga Baru</DialogTitle></DialogHeader>
              <form onSubmit={submit} className="space-y-3">
                <div className="space-y-1"><Label>Nama Lembaga</Label><Input data-testid="lembaga-nama" required value={f.nama} onChange={(e)=>setF({...f, nama:e.target.value})}/></div>
                <div className="space-y-1"><Label>Kode (mis: ALH-SMA)</Label><Input data-testid="lembaga-kode" required value={f.kode} onChange={(e)=>setF({...f, kode:e.target.value})}/></div>
                <div className="space-y-1"><Label>Deskripsi</Label><Textarea value={f.deskripsi} onChange={(e)=>setF({...f, deskripsi:e.target.value})}/></div>
                <Button data-testid="lembaga-submit" type="submit" className="w-full bg-emerald-700 hover:bg-emerald-800">Simpan</Button>
              </form>
            </DialogContent>
          </Dialog>
        </div>
        <Table>
          <TableHeader><TableRow><TableHead>Kode</TableHead><TableHead>Nama</TableHead><TableHead>Deskripsi</TableHead></TableRow></TableHeader>
          <TableBody>
            {items.map((l) => (
              <TableRow key={l.id}>
                <TableCell><Badge variant="outline">{l.kode}</Badge></TableCell>
                <TableCell className="font-medium">{l.nama}</TableCell>
                <TableCell className="text-slate-600">{l.deskripsi}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}

function BeritaTab() {
  const [items, setItems] = useState([]);
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ judul:"", ringkasan:"", konten:"", gambar_url:"", broadcast_wa: false });
  const load = () => api.get("/berita").then((r) => setItems(r.data));
  useEffect(() => { load(); }, []);
  const submit = async (e) => {
    e.preventDefault();
    try {
      const { data } = await api.post("/berita", f);
      if (f.broadcast_wa) {
        toast.success(`Berita dipublikasikan & broadcast: ${data.broadcast?.wa_terkirim || 0}/${data.broadcast?.total_wali || 0} pesan terkirim`);
      } else {
        toast.success("Berita dipublikasikan");
      }
      setOpen(false); setF({judul:"", ringkasan:"", konten:"", gambar_url:"", broadcast_wa: false}); load();
    }
    catch (err) { toast.error(formatErr(err)); }
  };
  const del = async (id) => { await api.delete(`/berita/${id}`); toast.success("Berita dihapus"); load(); };

  return (
    <Card className="rounded-2xl">
      <CardContent className="p-6">
        <div className="flex items-center justify-between mb-5">
          <h3 className="font-display text-xl font-semibold text-slate-900">Kelola Berita</h3>
          <Dialog open={open} onOpenChange={setOpen}>
            <DialogTrigger asChild><Button data-testid="admin-add-berita" className="bg-emerald-700 hover:bg-emerald-800"><Plus className="w-4 h-4 mr-2"/> Berita Baru</Button></DialogTrigger>
            <DialogContent className="max-w-3xl max-h-[90vh] overflow-y-auto">
              <DialogHeader>
                <DialogTitle>Posting Berita Baru</DialogTitle>
                <DialogDescription>Gunakan editor rich-text untuk memformat konten berita.</DialogDescription>
              </DialogHeader>
              <form onSubmit={submit} className="space-y-3">
                <div className="space-y-1"><Label>Judul</Label><Input data-testid="berita-judul" required value={f.judul} onChange={(e)=>setF({...f, judul:e.target.value})}/></div>
                <div className="space-y-1"><Label>Ringkasan</Label><Textarea required value={f.ringkasan} onChange={(e)=>setF({...f, ringkasan:e.target.value})}/></div>
                <div className="space-y-1"><Label>Konten</Label>
                  <RichTextEditor value={f.konten} onChange={(v)=>setF({...f, konten:v})} />
                </div>
                <div className="space-y-1"><Label>URL Gambar (opsional)</Label><Input value={f.gambar_url} onChange={(e)=>setF({...f, gambar_url:e.target.value})} placeholder="https://..."/></div>
                <label className="flex items-start gap-3 p-3 border border-slate-200 rounded-lg cursor-pointer hover:bg-emerald-50/40">
                  <Checkbox data-testid="berita-broadcast-cb" checked={f.broadcast_wa} onCheckedChange={(v)=>setF({...f, broadcast_wa: !!v})} className="mt-0.5"/>
                  <div>
                    <div className="text-sm font-medium text-slate-900">Kirim notifikasi WhatsApp ke seluruh wali</div>
                    <div className="text-xs text-slate-500">Judul & ringkasan akan dikirim otomatis ke semua wali santri.</div>
                  </div>
                </label>
                <Button data-testid="berita-submit" type="submit" className="w-full bg-emerald-700 hover:bg-emerald-800">Publikasikan</Button>
              </form>
            </DialogContent>
          </Dialog>
        </div>
        <div className="space-y-3">
          {items.map((b) => (
            <div key={b.id} className="flex items-center gap-4 p-3 rounded-xl border border-slate-200">
              <div className="w-16 h-16 rounded-lg bg-slate-100 overflow-hidden flex-shrink-0">
                {b.gambar_url && <img src={b.gambar_url} alt="" className="w-full h-full object-cover"/>}
              </div>
              <div className="flex-1">
                <div className="font-medium text-slate-900">{b.judul}</div>
                <div className="text-xs text-slate-500">{new Date(b.created_at).toLocaleDateString("id-ID", { day:"numeric", month:"long", year:"numeric" })}</div>
              </div>
              <Button variant="outline" size="sm" onClick={() => del(b.id)}>Hapus</Button>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

function PendaftaranTab() {
  const [items, setItems] = useState([]);
  useEffect(() => { api.get("/pendaftaran").then((r) => setItems(r.data)); }, []);
  return (
    <Card className="rounded-2xl">
      <CardContent className="p-6">
        <h3 className="font-display text-xl font-semibold text-slate-900 mb-5">Pendaftaran Online Masuk</h3>
        <Table>
          <TableHeader><TableRow>
            <TableHead>Tanggal</TableHead><TableHead>Nama Calon</TableHead><TableHead>Wali / HP</TableHead>
            <TableHead>Jenjang</TableHead><TableHead>Status</TableHead>
          </TableRow></TableHeader>
          <TableBody>
            {items.map((p) => (
              <TableRow key={p.id}>
                <TableCell className="text-sm text-slate-600">{new Date(p.created_at).toLocaleDateString("id-ID")}</TableCell>
                <TableCell className="font-medium">{p.nama_lengkap}</TableCell>
                <TableCell><div>{p.nama_wali}</div><div className="text-xs text-slate-500">{p.no_hp_wali}</div></TableCell>
                <TableCell><Badge>{p.jenjang}</Badge></TableCell>
                <TableCell><Badge variant="outline" className="text-emerald-700 border-emerald-200 bg-emerald-50">{p.status}</Badge></TableCell>
              </TableRow>
            ))}
            {items.length === 0 && <TableRow><TableCell colSpan={5} className="text-center text-slate-500 py-8">Belum ada pendaftaran masuk</TableCell></TableRow>}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  );
}
