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
import StatistikNilai from "@/components/StatistikNilai";
import KegiatanTab from "@/pages/dashboard/KegiatanTab";
import PrestasiTab from "@/pages/dashboard/PrestasiTab";
import TabunganTab from "@/pages/dashboard/TabunganTab";
import ProfilTab from "@/pages/dashboard/ProfilTab";
import { KodeTautanButton } from "@/components/KodeTautanButton";
import { toast } from "sonner";
import { Download, Upload, Plus, Users, Building2, FileText, Newspaper, Search, Camera, Send } from "lucide-react";

export default function AdminDashboard() {
  const [stats, setStats] = useState({});
  useEffect(() => { api.get("/stats").then((r) => setStats(r.data)); }, []);

  return (
    <div className="space-y-8">
      <div>
        <div className="label-eyebrow mb-2">Panel Admin</div>
        <h1 className="font-display text-3xl md:text-4xl font-bold text-slate-900">Dashboard Pusat</h1>
        <p className="text-slate-600 mt-2">Kelola seluruh sistem, lembaga, santri, dan berita pesantren.</p>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
        <StatCard label="Total Santri" value={stats.total_santri ?? "-"} icon={Users} />
        <StatCard label="Lembaga" value={stats.total_lembaga ?? "-"} icon={Building2} />
        <StatCard label="Wali Santri" value={stats.total_wali ?? "-"} icon={Users} />
        <StatCard label="Berita" value={stats.total_berita ?? "-"} icon={Newspaper} />
        <StatCard label="Pendaftaran" value={stats.total_pendaftaran ?? "-"} icon={FileText} />
      </div>

      <Tabs defaultValue="santri" className="space-y-4">
        <TabsList className="bg-white border border-slate-200 p-1 rounded-xl flex-wrap h-auto">
          <TabsTrigger value="santri" data-testid="admin-tab-santri">Data Santri</TabsTrigger>
          <TabsTrigger value="lembaga" data-testid="admin-tab-lembaga">Lembaga</TabsTrigger>
          <TabsTrigger value="statistik" data-testid="admin-tab-statistik">Statistik</TabsTrigger>
          <TabsTrigger value="prestasi" data-testid="admin-tab-prestasi">Prestasi</TabsTrigger>
          <TabsTrigger value="tabungan" data-testid="admin-tab-tabungan">Tabungan</TabsTrigger>
          <TabsTrigger value="kegiatan" data-testid="admin-tab-kegiatan">Kegiatan</TabsTrigger>
          <TabsTrigger value="berita" data-testid="admin-tab-berita">Berita</TabsTrigger>
          <TabsTrigger value="pendaftaran" data-testid="admin-tab-pendaftaran">Pendaftaran</TabsTrigger>
          <TabsTrigger value="profil" data-testid="admin-tab-profil">Profil Pondok</TabsTrigger>
        </TabsList>
        <TabsContent value="santri"><SantriTab /></TabsContent>
        <TabsContent value="lembaga"><LembagaTab /></TabsContent>
        <TabsContent value="statistik"><StatistikNilai title="Rata-rata Nilai per Mata Pelajaran (Seluruh Lembaga)"/></TabsContent>
        <TabsContent value="prestasi"><PrestasiTab /></TabsContent>
        <TabsContent value="tabungan"><TabunganTab /></TabsContent>
        <TabsContent value="kegiatan"><KegiatanTab /></TabsContent>
        <TabsContent value="berita"><BeritaTab /></TabsContent>
        <TabsContent value="pendaftaran"><PendaftaranTab /></TabsContent>
        <TabsContent value="profil"><ProfilTab /></TabsContent>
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

function SantriTab() {
  const [items, setItems] = useState([]);
  const [q, setQ] = useState("");
  const [jenjang, setJenjang] = useState("all");
  const [kelas, setKelas] = useState("all");
  const [broadcasting, setBroadcasting] = useState(false);
  const fileRef = useRef();
  const photoInput = useRef();
  const photoTargetId = useRef(null);

  const load = () => api.get("/santri").then((r) => setItems(r.data));
  useEffect(() => { load(); }, []);

  const jenjangOptions = useMemo(() => Array.from(new Set(items.map(s => s.jenjang).filter(Boolean))), [items]);
  const kelasOptions = useMemo(() => Array.from(new Set(items.map(s => s.kelas).filter(Boolean))), [items]);

  const filtered = useMemo(() => {
    const term = q.trim().toLowerCase();
    return items.filter((s) => {
      if (jenjang !== "all" && s.jenjang !== jenjang) return false;
      if (kelas !== "all" && s.kelas !== kelas) return false;
      if (!term) return true;
      return [s.nis, s.nama, s.kode_unik, s.lembaga_nama].join(" ").toLowerCase().includes(term);
    });
  }, [items, q, jenjang, kelas]);

  const downloadTemplate = () => {
    const token = localStorage.getItem("token");
    fetch(`${API_BASE}/santri/template`, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => r.blob()).then((b) => {
        const url = URL.createObjectURL(b);
        const a = document.createElement("a"); a.href = url; a.download = "template_santri.xlsx"; a.click();
      });
  };

  const upload = async (e) => {
    const f = e.target.files[0]; if (!f) return;
    const fd = new FormData(); fd.append("file", f);
    try {
      const { data } = await api.post("/santri/upload", fd);
      toast.success(`Berhasil: ${data.inserted} baru, ${data.updated} diperbarui`);
      if (data.errors?.length) toast.warning(`Catatan: ${data.errors.length} baris bermasalah`);
      load();
    } catch (err) { toast.error(formatErr(err)); }
    e.target.value = "";
  };

  const openPhoto = (id) => { photoTargetId.current = id; photoInput.current.click(); };
  const uploadPhoto = async (e) => {
    const f = e.target.files[0]; const id = photoTargetId.current;
    if (!f || !id) return;
    const fd = new FormData(); fd.append("file", f);
    try {
      const { data } = await api.post(`/santri/${id}/foto`, fd);
      toast.success("Foto santri berhasil diunggah");
      load();
    } catch (err) { toast.error(formatErr(err)); }
    e.target.value = "";
  };

  const broadcastRapor = async () => {
    if (!window.confirm("Kirim rapor PDF ke seluruh wali via WhatsApp?")) return;
    setBroadcasting(true);
    try {
      const { data } = await api.post("/rapor/broadcast");
      const suffix = data.wa_enabled ? `Terkirim ${data.wa_terkirim}/${data.total_pesan} pesan` : "Twilio belum aktif — rapor sudah tersimpan di cloud";
      toast.success(`Broadcast selesai · ${suffix}`);
    } catch (err) { toast.error(formatErr(err)); }
    finally { setBroadcasting(false); }
  };

  return (
    <Card className="rounded-2xl">
      <CardContent className="p-6">
        <div className="flex items-center justify-between mb-5 flex-wrap gap-2">
          <div>
            <h3 className="font-display text-xl font-semibold text-slate-900">Data Induk Santri</h3>
            <p className="text-sm text-slate-500">Upsert berbasis NIS – aman untuk pembaruan tanpa memutus akun Wali.</p>
          </div>
          <div className="flex gap-2 flex-wrap">
            <Button data-testid="admin-broadcast-rapor" variant="outline" onClick={broadcastRapor} disabled={broadcasting} className="border-emerald-200 text-emerald-800 hover:bg-emerald-50">
              <Send className="w-4 h-4 mr-2"/> {broadcasting ? "Mengirim..." : "Broadcast Rapor WA"}
            </Button>
            <Button data-testid="admin-template-santri" variant="outline" onClick={downloadTemplate}><Download className="w-4 h-4 mr-2"/> Template</Button>
            <Button data-testid="admin-upload-santri" onClick={() => fileRef.current.click()} className="bg-emerald-700 hover:bg-emerald-800"><Upload className="w-4 h-4 mr-2"/> Unggah Excel</Button>
            <input ref={fileRef} type="file" accept=".xlsx,.xls" hidden onChange={upload} />
            <input ref={photoInput} type="file" accept="image/*" hidden onChange={uploadPhoto} />
          </div>
        </div>
        <div className="flex gap-3 mb-4 flex-wrap">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <Input data-testid="admin-santri-search" placeholder="Cari NIS, nama, kode unik, lembaga..." value={q} onChange={(e) => setQ(e.target.value)} className="pl-9" />
          </div>
          <Select value={jenjang} onValueChange={setJenjang}>
            <SelectTrigger data-testid="admin-santri-filter-jenjang" className="w-[160px]"><SelectValue placeholder="Semua Jenjang"/></SelectTrigger>
            <SelectContent>
              <SelectItem value="all">Semua Jenjang</SelectItem>
              {jenjangOptions.map((j) => <SelectItem key={j} value={j}>{j}</SelectItem>)}
            </SelectContent>
          </Select>
          <Select value={kelas} onValueChange={setKelas}>
            <SelectTrigger data-testid="admin-santri-filter-kelas" className="w-[160px]"><SelectValue placeholder="Semua Kelas"/></SelectTrigger>
            <SelectContent>
              <SelectItem value="all">Semua Kelas</SelectItem>
              {kelasOptions.map((k) => <SelectItem key={k} value={k}>{k}</SelectItem>)}
            </SelectContent>
          </Select>
          <div className="text-xs text-slate-500 self-center">Menampilkan {filtered.length} dari {items.length}</div>
        </div>
        <Table>
          <TableHeader><TableRow>
            <TableHead>Foto</TableHead>
            <TableHead>NIS</TableHead><TableHead>Nama</TableHead><TableHead>Kode Unik</TableHead>
            <TableHead>Lembaga</TableHead><TableHead>Kelas</TableHead><TableHead>Aksi</TableHead>
          </TableRow></TableHeader>
          <TableBody>
            {filtered.map((s) => (
              <TableRow key={s.id} data-testid={`santri-row-${s.nis}`}>
                <TableCell>
                  <Avatar className="w-10 h-10">
                    <AvatarImage src={s.foto_url || undefined} alt={s.nama}/>
                    <AvatarFallback className="bg-emerald-100 text-emerald-800 text-xs">{s.nama?.split(" ").map(w=>w[0]).slice(0,2).join("")}</AvatarFallback>
                  </Avatar>
                </TableCell>
                <TableCell className="font-mono text-sm">{s.nis}</TableCell>
                <TableCell className="font-medium">{s.nama}</TableCell>
                <TableCell><Badge variant="outline" className="font-mono text-emerald-700 border-emerald-200 bg-emerald-50">{s.kode_unik}</Badge></TableCell>
                <TableCell>{s.lembaga_nama}</TableCell>
                <TableCell>{s.kelas}</TableCell>
                <TableCell>
                  <Button data-testid={`santri-photo-${s.nis}`} variant="outline" size="sm" onClick={() => openPhoto(s.id)}>
                    <Camera className="w-3.5 h-3.5 mr-1"/> Foto
                  </Button>
                  <span className="ml-2"><KodeTautanButton santri={s}/></span>
                </TableCell>
              </TableRow>
            ))}
            {filtered.length === 0 && <TableRow><TableCell colSpan={7} className="text-center text-slate-500 py-8">Tidak ada santri yang cocok</TableCell></TableRow>}
          </TableBody>
        </Table>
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
    try { await api.post("/lembaga", f); toast.success("Lembaga dibuat"); setOpen(false); setF({ nama:"", kode:"", email:"", password:"", deskripsi:"" }); load(); }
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
                <div className="space-y-1"><Label>Email Operator</Label><Input data-testid="lembaga-email" type="email" required value={f.email} onChange={(e)=>setF({...f, email:e.target.value})}/></div>
                <div className="space-y-1"><Label>Kata Sandi</Label><Input data-testid="lembaga-password" type="password" required minLength={6} value={f.password} onChange={(e)=>setF({...f, password:e.target.value})}/></div>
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
