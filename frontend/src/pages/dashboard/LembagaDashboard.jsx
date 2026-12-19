import { useEffect, useState, useRef, useMemo } from "react";
import { api, API_BASE, formatErr } from "@/lib/api";
import { Card, CardContent } from "@/components/ui/card";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { toast } from "sonner";
import { Download, Upload, Users, FileSpreadsheet, Search } from "lucide-react";
import StatistikNilai from "@/components/StatistikNilai";
import AbsensiTab from "@/pages/dashboard/AbsensiTab";
import PrestasiTab from "@/pages/dashboard/PrestasiTab";
import TabunganTab from "@/pages/dashboard/TabunganTab";
import { KodeTautanButton } from "@/components/KodeTautanButton";

export default function LembagaDashboard() {
  const [stats, setStats] = useState({});
  const [santri, setSantri] = useState([]);
  const [q, setQ] = useState("");
  const [kelas, setKelas] = useState("all");
  const fileRef = useRef();

  const load = () => Promise.all([
    api.get("/stats").then(r => setStats(r.data)),
    api.get("/santri").then(r => setSantri(r.data)),
  ]);
  useEffect(() => { load(); }, []);

  const kelasOptions = useMemo(() => Array.from(new Set(santri.map(s => s.kelas).filter(Boolean))), [santri]);
  const filtered = useMemo(() => {
    const term = q.trim().toLowerCase();
    return santri.filter((s) => {
      if (kelas !== "all" && s.kelas !== kelas) return false;
      if (!term) return true;
      return [s.nis, s.nama, s.kode_unik].join(" ").toLowerCase().includes(term);
    });
  }, [santri, q, kelas]);

  const downloadTemplate = () => {
    const token = localStorage.getItem("token");
    fetch(`${API_BASE}/nilai/template`, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => r.blob()).then((b) => {
        const url = URL.createObjectURL(b);
        const a = document.createElement("a"); a.href = url; a.download = "template_nilai.xlsx"; a.click();
      });
  };

  const upload = async (e) => {
    const f = e.target.files[0]; if (!f) return;
    const fd = new FormData(); fd.append("file", f);
    try {
      const { data } = await api.post("/nilai/upload", fd);
      toast.success(`Nilai diproses: ${data.diproses}`);
      if (data.ditolak_lembaga_lain > 0) toast.warning(`${data.ditolak_lembaga_lain} baris ditolak (NIS bukan milik lembaga Anda)`);
      load();
    } catch (err) { toast.error(formatErr(err)); }
    e.target.value = "";
  };

  return (
    <div className="space-y-8">
      <div>
        <div className="label-eyebrow mb-2">Panel Lembaga</div>
        <h1 className="font-display text-3xl md:text-4xl font-bold text-slate-900">Dashboard Lembaga</h1>
        <p className="text-slate-600 mt-2">Kelola nilai santri lembaga Anda. Data terisolasi—Anda tidak dapat mengakses santri lembaga lain.</p>
      </div>

      <div className="grid grid-cols-2 gap-4 max-w-md">
        <StatCard label="Santri Anda" value={stats.total_santri ?? "-"} icon={Users} />
        <StatCard label="Catatan Nilai" value={stats.total_nilai ?? "-"} icon={FileSpreadsheet} />
      </div>

      <Tabs defaultValue="nilai" className="space-y-4">
        <TabsList className="bg-white border border-slate-200 p-1 rounded-xl flex-wrap h-auto">
          <TabsTrigger value="nilai" data-testid="lembaga-tab-nilai">Input Nilai</TabsTrigger>
          <TabsTrigger value="absensi" data-testid="lembaga-tab-absensi">Absensi</TabsTrigger>
          <TabsTrigger value="prestasi" data-testid="lembaga-tab-prestasi">Prestasi</TabsTrigger>
          <TabsTrigger value="tabungan" data-testid="lembaga-tab-tabungan">Tabungan</TabsTrigger>
          <TabsTrigger value="statistik" data-testid="lembaga-tab-statistik">Statistik</TabsTrigger>
          <TabsTrigger value="santri" data-testid="lembaga-tab-santri">Santri Saya</TabsTrigger>
        </TabsList>

        <TabsContent value="nilai">
          <Card className="rounded-2xl">
            <CardContent className="p-6">
              <h3 className="font-display text-xl font-semibold text-slate-900 mb-2">Upload Nilai via Excel</h3>
              <p className="text-sm text-slate-500 mb-5">Unduh template berisi NIS santri lembaga Anda, isi nilai secara offline, lalu unggah kembali. FastAPI memvalidasi setiap NIS — baris yang bukan milik lembaga Anda akan ditolak otomatis.</p>
              <div className="rounded-2xl border-2 border-dashed border-emerald-200 bg-emerald-50/40 p-10 text-center">
                <div className="w-14 h-14 rounded-2xl bg-white grid place-items-center mx-auto border border-emerald-200"><FileSpreadsheet className="w-7 h-7 text-emerald-700"/></div>
                <p className="mt-4 text-sm text-slate-600">Format yang diterima: .xlsx</p>
                <div className="mt-6 flex gap-3 justify-center flex-wrap">
                  <Button data-testid="lembaga-template" variant="outline" onClick={downloadTemplate}><Download className="w-4 h-4 mr-2"/> Unduh Template</Button>
                  <Button data-testid="lembaga-upload-nilai" onClick={() => fileRef.current.click()} className="bg-emerald-700 hover:bg-emerald-800"><Upload className="w-4 h-4 mr-2"/> Unggah Excel</Button>
                  <input ref={fileRef} type="file" accept=".xlsx,.xls" hidden onChange={upload}/>
                </div>
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="absensi"><AbsensiTab /></TabsContent>
        <TabsContent value="prestasi"><PrestasiTab /></TabsContent>
        <TabsContent value="tabungan"><TabunganTab /></TabsContent>
        <TabsContent value="statistik"><StatistikNilai title="Rata-rata Nilai per Mata Pelajaran (Lembaga Anda)"/></TabsContent>

        <TabsContent value="santri">
          <Card className="rounded-2xl">
            <CardContent className="p-6">
              <h3 className="font-display text-xl font-semibold text-slate-900 mb-4">Daftar Santri Lembaga Anda</h3>
              <div className="flex gap-3 mb-4 flex-wrap">
                <div className="relative flex-1 min-w-[220px]">
                  <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                  <Input data-testid="lembaga-santri-search" placeholder="Cari NIS, nama, atau kode unik..." value={q} onChange={(e) => setQ(e.target.value)} className="pl-9" />
                </div>
                <Select value={kelas} onValueChange={setKelas}>
                  <SelectTrigger data-testid="lembaga-santri-filter-kelas" className="w-[180px]"><SelectValue placeholder="Semua Kelas"/></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="all">Semua Kelas</SelectItem>
                    {kelasOptions.map((k) => <SelectItem key={k} value={k}>{k}</SelectItem>)}
                  </SelectContent>
                </Select>
                <div className="text-xs text-slate-500 self-center">Menampilkan {filtered.length} dari {santri.length}</div>
              </div>
              <Table>
                <TableHeader><TableRow>
                  <TableHead>NIS</TableHead><TableHead>Nama</TableHead>
                  <TableHead>Kelas</TableHead><TableHead>JK</TableHead><TableHead>Aksi</TableHead>
                </TableRow></TableHeader>
                <TableBody>
                  {filtered.map((s) => (
                    <TableRow key={s.id}>
                      <TableCell className="font-mono text-sm">{s.nis}</TableCell>
                      <TableCell className="font-medium">{s.nama}</TableCell>
                      <TableCell>{s.kelas}</TableCell>
                      <TableCell><Badge variant="outline">{s.jenis_kelamin}</Badge></TableCell>
                      <TableCell><KodeTautanButton santri={s}/></TableCell>
                    </TableRow>
                  ))}
                  {filtered.length === 0 && <TableRow><TableCell colSpan={5} className="text-center text-slate-500 py-8">Tidak ada santri yang cocok</TableCell></TableRow>}
                </TableBody>
              </Table>
            </CardContent>
          </Card>
        </TabsContent>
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
