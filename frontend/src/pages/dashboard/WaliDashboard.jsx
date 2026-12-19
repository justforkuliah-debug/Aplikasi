import { useEffect, useState } from "react";
import { api, API_BASE, formatErr } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { Avatar, AvatarImage, AvatarFallback } from "@/components/ui/avatar";
import { KegiatanCard } from "@/pages/Kalender";
import { rupiah } from "@/pages/dashboard/TabunganTab";
import { toast } from "sonner";
import { Link2, GraduationCap, Sparkles, FileDown, Send, CalendarDays, Award, Wallet, ArrowDownCircle, ArrowUpCircle } from "lucide-react";

export default function WaliDashboard() {
  const { user, refresh } = useAuth();
  const [kode, setKode] = useState("");
  const [loading, setLoading] = useState(false);
  const [kegiatan, setKegiatan] = useState([]);
  const linked = user.linked_santri || [];
  const [linkedFresh, setLinkedFresh] = useState(linked);

  useEffect(() => {
    if (linked.length > 0) {
      api.get("/santri").then((r) => setLinkedFresh(r.data)).catch(() => setLinkedFresh(linked));
    }
    api.get("/kegiatan?upcoming_only=true").then((r) => setKegiatan(r.data.slice(0, 3))).catch(() => {});
    // eslint-disable-next-line
  }, [user.id]);

  const link = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const { data } = await api.post("/wali/link-santri", { kode_tautan: kode });
      toast.success(data.message);
      setKode("");
      await refresh();
      const fresh = await api.get("/santri");
      setLinkedFresh(fresh.data);
    } catch (err) { toast.error(formatErr(err)); }
    finally { setLoading(false); }
  };

  return (
    <div className="space-y-8">
      <div>
        <div className="label-eyebrow mb-2">Panel Wali Santri</div>
        <h1 className="font-display text-3xl md:text-4xl font-bold text-slate-900">Assalamu'alaikum, {user.nama}</h1>
        <p className="text-slate-600 mt-2">Pantau perkembangan dan nilai anak Anda di Pondok Pesantren Al-Jauhar Tungkaran.</p>
      </div>

      {/* Link santri */}
      <Card className="rounded-2xl border-emerald-100 bg-gradient-to-br from-white to-emerald-50/50">
        <CardContent className="p-6">
          <div className="flex items-start gap-4 flex-wrap">
            <div className="w-12 h-12 rounded-xl bg-emerald-700 text-white grid place-items-center flex-shrink-0"><Link2 className="w-5 h-5"/></div>
            <div className="flex-1 min-w-[200px]">
              <h3 className="font-display text-lg font-semibold text-slate-900">Tautkan Anak Anda</h3>
              <p className="text-sm text-slate-600 mt-1">Masukkan Kode Tautan sekali pakai (12 karakter, mis. <code className="bg-white px-1.5 py-0.5 rounded text-emerald-700 font-mono text-xs">ABCD-EFGH-JKLM</code>) yang diberikan pihak pesantren kepada Anda.</p>
            </div>
          </div>
          <form onSubmit={link} className="mt-5 flex gap-3 flex-wrap">
            <div className="flex-1 min-w-[200px] space-y-1.5">
              <Label className="text-xs text-slate-600">Kode Tautan</Label>
              <Input data-testid="wali-kode-input" placeholder="XXXX-XXXX-XXXX" value={kode} onChange={(e) => setKode(e.target.value)} className="font-mono uppercase" autoComplete="off"/>
            </div>
            <Button data-testid="wali-link-submit" type="submit" disabled={loading || !kode} className="bg-emerald-700 hover:bg-emerald-800 self-end h-10 rounded-full px-6">
              {loading ? "Memproses..." : "Tautkan"}
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* Kegiatan mendatang */}
      {kegiatan.length > 0 && (
        <div data-testid="wali-kegiatan-widget">
          <div className="flex items-center gap-2 mb-4">
            <CalendarDays className="w-5 h-5 text-emerald-700"/>
            <h2 className="font-display text-2xl font-bold text-slate-900">Kegiatan Mendatang</h2>
          </div>
          <div className="grid md:grid-cols-3 gap-4">
            {kegiatan.map((k) => <KegiatanCard key={k.id} k={k}/>)}
          </div>
        </div>
      )}

      {/* Daftar anak + nilai */}
      <div>
        <h2 className="font-display text-2xl font-bold text-slate-900 mb-4">Anak Terikat ({linkedFresh.length})</h2>
        {linkedFresh.length === 0 ? (
          <Card className="rounded-2xl">
            <CardContent className="p-10 text-center text-slate-500">
              <Sparkles className="w-8 h-8 mx-auto text-slate-400" />
              <p className="mt-3">Belum ada anak yang ditautkan. Gunakan formulir di atas untuk menambah.</p>
            </CardContent>
          </Card>
        ) : (
          <Tabs defaultValue={linkedFresh[0].id} className="space-y-4">
            <TabsList className="bg-white border border-slate-200 p-1 rounded-xl flex-wrap h-auto">
              {linkedFresh.map((s) => (
                <TabsTrigger key={s.id} value={s.id} data-testid={`wali-tab-anak-${s.nis}`}>{s.nama}</TabsTrigger>
              ))}
            </TabsList>
            {linkedFresh.map((s) => <TabsContent key={s.id} value={s.id}><AnakDetail santri={s}/></TabsContent>)}
          </Tabs>
        )}
      </div>
    </div>
  );
}

function PrestasiCard({ nis, prestasi }) {
  return (
    <Card className="rounded-2xl" data-testid={`wali-prestasi-${nis}`}>
      <CardContent className="p-6">
        <div className="flex items-center gap-2 mb-4">
          <Award className="w-5 h-5 text-amber-600"/>
          <h4 className="font-display text-lg font-semibold text-slate-900">Prestasi ({prestasi.length})</h4>
        </div>
        {prestasi.length === 0 ? (
          <div className="text-slate-500 py-4 text-center" data-testid={`wali-prestasi-empty-${nis}`}>Belum ada prestasi tercatat.</div>
        ) : (
          <div className="space-y-3 max-h-80 overflow-y-auto pr-1">
            {prestasi.map((p) => (
              <div key={p.id} className="flex gap-3 rounded-xl border border-slate-200 p-3" data-testid={`wali-prestasi-item-${p.id}`}>
                {p.sertifikat_url ? (
                  <a href={p.sertifikat_url} target="_blank" rel="noreferrer" data-testid={`wali-sertifikat-${p.id}`} className="flex-shrink-0">
                    <img src={p.sertifikat_url} alt={`Sertifikat ${p.judul}`} className="w-16 h-16 rounded-lg object-cover border border-slate-200 hover:opacity-80 transition-opacity"/>
                  </a>
                ) : (
                  <div className="w-16 h-16 rounded-lg bg-amber-50 grid place-items-center flex-shrink-0"><Award className="w-6 h-6 text-amber-500"/></div>
                )}
                <div className="min-w-0">
                  <div className="font-medium text-slate-900">{p.judul}</div>
                  <div className="mt-1 flex flex-wrap gap-1.5">
                    <Badge variant="outline" className="capitalize text-emerald-700 border-emerald-200 bg-emerald-50">{p.kategori}</Badge>
                    <Badge variant="outline" className="capitalize">{p.tingkat}</Badge>
                    <span className="text-xs text-slate-500 self-center">{p.tanggal}</span>
                  </div>
                  {p.deskripsi && <p className="text-sm text-slate-600 mt-1">{p.deskripsi}</p>}
                </div>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function TabunganCard({ nis, tabungan }) {
  return (
    <Card className="rounded-2xl" data-testid={`wali-tabungan-${nis}`}>
      <CardContent className="p-6">
        <div className="flex items-center gap-2 mb-4">
          <Wallet className="w-5 h-5 text-emerald-700"/>
          <h4 className="font-display text-lg font-semibold text-slate-900">Buku Tabungan</h4>
        </div>
        <div className="rounded-xl bg-emerald-800 text-white p-4 mb-4">
          <div className="text-xs uppercase tracking-wider text-emerald-200">Saldo Saat Ini</div>
          <div className="font-display text-2xl font-bold mt-1" data-testid={`wali-saldo-${nis}`}>{rupiah(tabungan.saldo)}</div>
        </div>
        {tabungan.transaksi.length === 0 ? (
          <div className="text-slate-500 py-4 text-center" data-testid={`wali-tabungan-empty-${nis}`}>Belum ada transaksi.</div>
        ) : (
          <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
            {tabungan.transaksi.map((t) => (
              <div key={t.id} className="flex items-center gap-3 rounded-lg border border-slate-100 px-3 py-2" data-testid={`wali-transaksi-${t.id}`}>
                {t.tipe === "setor" ? <ArrowDownCircle className="w-5 h-5 text-emerald-600"/> : <ArrowUpCircle className="w-5 h-5 text-red-600"/>}
                <div className="flex-1 min-w-0">
                  <div className="text-sm font-medium text-slate-800 capitalize">{t.tipe}{t.catatan ? ` · ${t.catatan}` : ""}</div>
                  <div className="text-xs text-slate-500">{new Date(t.tanggal).toLocaleString("id-ID", { dateStyle: "medium", timeStyle: "short" })}</div>
                </div>
                <div className={`text-sm font-semibold ${t.tipe === "setor" ? "text-emerald-700" : "text-red-700"}`}>
                  {t.tipe === "setor" ? "+" : "−"}{rupiah(t.nominal)}
                </div>
              </div>
            ))}
          </div>
        )}
        <p className="text-xs text-slate-400 mt-3">Setoran dan penarikan dicatat oleh pihak pesantren.</p>
      </CardContent>
    </Card>
  );
}

function AnakDetail({ santri }) {
  const [data, setData] = useState(null);
  const [absensi, setAbsensi] = useState(null);
  const [prestasi, setPrestasi] = useState([]);
  const [tabungan, setTabungan] = useState({ saldo: 0, transaksi: [] });
  const [downloading, setDownloading] = useState(false);
  const [sending, setSending] = useState(false);
  useEffect(() => {
    api.get(`/nilai/santri/${santri.id}`).then((r) => setData(r.data));
    api.get(`/absensi/santri/${santri.id}`).then((r) => setAbsensi(r.data)).catch(() => setAbsensi({records:[], summary:{}}));
    api.get(`/prestasi/santri/${santri.id}`).then((r) => setPrestasi(r.data)).catch(() => setPrestasi([]));
    api.get(`/tabungan/santri/${santri.id}`).then((r) => setTabungan(r.data)).catch(() => setTabungan({saldo:0, transaksi:[]}));
  }, [santri.id]);

  const downloadRapor = async () => {
    setDownloading(true);
    try {
      const token = localStorage.getItem("token");
      const res = await fetch(`${API_BASE}/rapor/${santri.id}`, { headers: { Authorization: `Bearer ${token}` } });
      if (!res.ok) throw new Error("Gagal mengunduh rapor");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a"); a.href = url; a.download = `rapor_${santri.nis}.pdf`; a.click();
      URL.revokeObjectURL(url);
      toast.success("Rapor berhasil diunduh");
    } catch (err) { toast.error(err.message || "Gagal mengunduh rapor"); }
    finally { setDownloading(false); }
  };

  const kirimWa = async () => {
    setSending(true);
    try {
      const { data } = await api.post(`/rapor/${santri.id}/kirim-wa`);
      if (data.wa_terkirim) toast.success("Rapor terkirim ke WhatsApp Anda");
      else toast.info("Twilio belum aktif. Rapor tersimpan di cloud — silakan unduh manual.");
    } catch (err) { toast.error(formatErr(err)); }
    finally { setSending(false); }
  };

  return (
    <div className="space-y-4">
      <Card className="rounded-2xl">
        <CardContent className="p-6">
          <div className="flex items-start gap-4 flex-wrap">
            <Avatar className="w-16 h-16 rounded-2xl">
              <AvatarImage src={santri.foto_url || undefined} alt={santri.nama} className="object-cover"/>
              <AvatarFallback className="rounded-2xl bg-emerald-700 text-white"><GraduationCap className="w-6 h-6"/></AvatarFallback>
            </Avatar>
            <div className="flex-1 min-w-[200px]">
              <h3 className="font-display text-2xl font-bold text-slate-900">{santri.nama}</h3>
              <div className="mt-2 flex flex-wrap gap-2">
                <Badge variant="outline">NIS {santri.nis}</Badge>
                <Badge variant="outline" className="text-emerald-700 border-emerald-200 bg-emerald-50">{santri.kode_unik}</Badge>
                <Badge>{santri.jenjang} · {santri.kelas}</Badge>
                <Badge variant="outline">{santri.lembaga_nama}</Badge>
              </div>
            </div>
            <div className="flex gap-2 flex-wrap">
              <Button data-testid={`wali-rapor-${santri.nis}`} onClick={downloadRapor} disabled={downloading} variant="outline" className="rounded-full border-emerald-200 text-emerald-800 hover:bg-emerald-50">
                <FileDown className="w-4 h-4 mr-2"/> {downloading ? "Menyiapkan..." : "Unduh PDF"}
              </Button>
              <Button data-testid={`wali-rapor-wa-${santri.nis}`} onClick={kirimWa} disabled={sending} className="bg-emerald-700 hover:bg-emerald-800 rounded-full">
                <Send className="w-4 h-4 mr-2"/> {sending ? "Mengirim..." : "Kirim ke WhatsApp"}
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      <Card className="rounded-2xl">
        <CardContent className="p-6">
          <h4 className="font-display text-lg font-semibold text-slate-900 mb-4">Rekap Kehadiran</h4>
          {!absensi ? <div className="text-slate-500 py-4 text-center">Memuat...</div> :
           Object.keys(absensi.summary || {}).length === 0 ? (
            <div className="text-slate-500 py-4 text-center">Belum ada catatan absensi.</div>
          ) : (
            <div className="grid sm:grid-cols-2 gap-3">
              {Object.entries(absensi.summary).map(([sem, s]) => (
                <div key={sem} className="rounded-xl border border-slate-200 p-4" data-testid={`wali-absensi-summary-${sem.replace(/\s+/g,'-')}`}>
                  <div className="text-xs uppercase tracking-wider text-emerald-700 font-semibold mb-2">{sem}</div>
                  <div className="grid grid-cols-4 gap-2 text-center">
                    <div><div className="text-lg font-bold text-emerald-800">{s.hadir}</div><div className="text-[10px] text-slate-500 uppercase">Hadir</div></div>
                    <div><div className="text-lg font-bold text-blue-700">{s.izin}</div><div className="text-[10px] text-slate-500 uppercase">Izin</div></div>
                    <div><div className="text-lg font-bold text-amber-700">{s.sakit}</div><div className="text-[10px] text-slate-500 uppercase">Sakit</div></div>
                    <div><div className="text-lg font-bold text-red-700">{s.alpa}</div><div className="text-[10px] text-slate-500 uppercase">Alpa</div></div>
                  </div>
                  <div className="mt-2 text-xs text-slate-500 text-center">Total: {s.total} hari</div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      <div className="grid lg:grid-cols-2 gap-4">
        <PrestasiCard nis={santri.nis} prestasi={prestasi}/>
        <TabunganCard nis={santri.nis} tabungan={tabungan}/>
      </div>

      <Card className="rounded-2xl">
        <CardContent className="p-6">
          <h4 className="font-display text-lg font-semibold text-slate-900 mb-4">Nilai Akademik</h4>
          {!data ? <div className="text-slate-500 py-6 text-center">Memuat...</div> : data.nilai.length === 0 ? (
            <div className="text-slate-500 py-6 text-center">Belum ada nilai dirilis untuk santri ini.</div>
          ) : (
            <Table>
              <TableHeader><TableRow>
                <TableHead>Semester</TableHead><TableHead>Mata Pelajaran</TableHead>
                <TableHead className="text-right">Tugas</TableHead>
                <TableHead className="text-right">UTS</TableHead>
                <TableHead className="text-right">UAS</TableHead>
                <TableHead className="text-right">Akhir</TableHead>
              </TableRow></TableHeader>
              <TableBody>
                {data.nilai.map((n) => (
                  <TableRow key={n.id} data-testid={`nilai-row-${n.mata_pelajaran}`}>
                    <TableCell className="text-sm text-slate-600">{n.semester}</TableCell>
                    <TableCell className="font-medium">{n.mata_pelajaran}</TableCell>
                    <TableCell className="text-right">{n.nilai_tugas}</TableCell>
                    <TableCell className="text-right">{n.nilai_uts}</TableCell>
                    <TableCell className="text-right">{n.nilai_uas}</TableCell>
                    <TableCell className="text-right"><Badge className="bg-emerald-700">{n.nilai_akhir}</Badge></TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
