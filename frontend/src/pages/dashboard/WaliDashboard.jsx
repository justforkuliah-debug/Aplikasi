import { useEffect, useState } from "react";
import { useAuth } from "@/context/AuthContext";
import { api, formatErr, downloadFile } from "@/lib/api";
import { rupiah } from "@/pages/dashboard/TabunganTab";
import { label, PredikatBadge } from "@/pages/dashboard/EvaluasiPage";
import { Thread } from "@/pages/dashboard/TanyaKabarPage";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Avatar, AvatarImage, AvatarFallback } from "@/components/ui/avatar";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { toast } from "sonner";
import { GraduationCap, HeartHandshake, ShieldAlert, Trophy, Languages, Wallet, MessageCircle, FileDown, Send } from "lucide-react";

const tgl = (t) => (t ? new Date(t).toLocaleDateString("id-ID", { dateStyle: "medium" }) : "-");

const Section = ({ icon: Icon, title, action, children, testid }) => (
  <Card className="rounded-2xl" data-testid={testid}><CardContent className="p-5">
    <div className="flex items-center justify-between gap-2 mb-3">
      <div className="flex items-center gap-2 font-semibold text-slate-900"><Icon className="w-4 h-4 text-emerald-700"/> {title}</div>
      {action}
    </div>
    {children}
  </CardContent></Card>
);
const Empty = ({ children = "Belum ada data." }) => <p className="text-sm text-slate-500">{children}</p>;
const PdfBtn = ({ path, name, testid }) => (
  <Button size="sm" variant="outline" data-testid={testid} onClick={() => downloadFile(path, name).catch((e) => toast.error(formatErr(e)))}><FileDown className="w-4 h-4 mr-1"/> PDF</Button>
);
const Absen = ({ s }) => (
  <div className="grid grid-cols-4 gap-2 text-center text-xs mt-3">
    {["hadir", "izin", "sakit", "alpa"].map((k) => <div key={k} className="rounded-lg bg-slate-50 py-2"><div className="font-bold text-slate-900 text-base">{s?.[k] ?? 0}</div><span className="capitalize text-slate-500">{k}</span></div>)}
  </div>
);

function TanyaKabar({ santri }) {
  const [open, setOpen] = useState(false);
  const [pesan, setPesan] = useState("");
  const [items, setItems] = useState([]);
  const load = () => api.get("/tanya-kabar").then((r) => setItems(r.data.filter((t) => t.santri_id === santri.id)));
  useEffect(() => { load(); }, [santri.id]); // eslint-disable-line react-hooks/exhaustive-deps
  const kirim = async () => {
    try { await api.post("/tanya-kabar", { santri_id: santri.id, pesan }); toast.success("Pesan terkirim ke Pengasuhan"); setPesan(""); setOpen(false); load(); }
    catch (e) { toast.error(formatErr(e)); }
  };
  return (
    <Section icon={MessageCircle} title="Tanya Kabar Santri" testid="wali-tanya-kabar"
      action={<Button size="sm" data-testid="tanya-kabar-btn" className="bg-emerald-700 hover:bg-emerald-800" onClick={() => setOpen(true)}>Tanya Kabar</Button>}>
      {items.length === 0 ? <Empty>Kirim pesan ke Pengasuhan untuk menanyakan kabar ananda.</Empty> : <div className="space-y-4">{items.slice(0, 3).map((t) => <Thread key={t.id} t={t}/>)}</div>}
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent><DialogHeader><DialogTitle>Tanya Kabar {santri.nama}</DialogTitle></DialogHeader>
          <Textarea data-testid="tanya-kabar-input" rows={4} maxLength={1000} placeholder="Assalamu'alaikum, bagaimana kabar ananda minggu ini? Mohon kirimkan foto bila berkenan." value={pesan} onChange={(e) => setPesan(e.target.value)}/>
          <Button data-testid="tanya-kabar-send" disabled={pesan.trim().length < 3} onClick={kirim} className="bg-emerald-700 hover:bg-emerald-800"><Send className="w-4 h-4 mr-1"/> Kirim ke Pengasuhan</Button>
        </DialogContent>
      </Dialog>
    </Section>
  );
}

function AnakView({ d }) {
  const s = d.santri;
  const ev = d.evaluasi_sikap;
  return (
    <div className="space-y-4">
      <Card className="rounded-2xl bg-emerald-800 text-white border-0" data-testid="wali-profil"><CardContent className="p-5 flex items-center gap-4">
        <Avatar className="w-16 h-16 ring-2 ring-white/40"><AvatarImage src={s.foto_url}/><AvatarFallback className="text-emerald-800">{s.nama[0]}</AvatarFallback></Avatar>
        <div className="min-w-0">
          <div className="font-display text-xl font-bold truncate" data-testid="wali-anak-nama">{s.nama}</div>
          <div className="text-sm text-emerald-100">Kelas {s.kelas || "-"} · {s.asrama || "Asrama -"}</div>
          <div className="text-xs text-emerald-200 mt-0.5">NIS {s.nis}{s.jenjang ? ` · ${s.jenjang}` : ""}</div>
        </div>
      </CardContent></Card>

      <Section icon={GraduationCap} title={`Nilai & Rapor ${d.akademik.semester ? `· ${d.akademik.semester}` : ""}`} testid="wali-nilai"
        action={<PdfBtn path={`/rapor/${s.id}`} name={`rapor_${s.nis}.pdf`} testid="wali-rapor-pdf"/>}>
        {d.akademik.nilai.length === 0 ? <Empty>Nilai belum dirilis.</Empty> : (
          <ul className="divide-y text-sm">{d.akademik.nilai.map((n) => <li key={n.id} className="flex justify-between py-2"><span>{n.mata_pelajaran}</span><span className="font-semibold">{n.nilai_akhir}</span></li>)}</ul>)}
        <div className="text-xs text-slate-500 mt-3">Kehadiran kelas</div><Absen s={d.akademik.absensi_kelas}/>
      </Section>

      <Section icon={HeartHandshake} title={`Evaluasi Sikap & Kepribadian${ev ? ` · ${ev.periode}` : ""}`} testid="wali-evaluasi"
        action={ev && <PdfBtn path={`/evaluasi-sikap/santri/${s.id}/pdf`} name={`evaluasi_${s.nis}.pdf`} testid="wali-evaluasi-pdf"/>}>
        <p className="text-xs text-slate-500 mb-3">Bahan evaluasi bersama antara pondok dan wali, bukan untuk dibandingkan dengan santri lain.</p>
        {!ev ? <Empty>Evaluasi belum diisi.</Empty> : <div className="space-y-3">
          {Object.entries(d.aspek_sikap).map(([g, items]) => (
            <div key={g}><div className="text-xs font-semibold text-slate-700 mb-1">{g}</div>
              <div className="flex flex-wrap gap-2">{items.filter((a) => ev.nilai[a] !== undefined).map((a) => (
                <div key={a} className="rounded-lg border px-2.5 py-1.5 text-xs flex items-center gap-2" data-testid={`wali-aspek-${a}`}>{label(a)} <span className="font-semibold">{ev.nilai[a]}</span> <PredikatBadge n={ev.nilai[a]}/></div>
              ))}</div></div>
          ))}
          {ev.catatan && <div className="rounded-xl bg-amber-50 border border-amber-100 p-3 text-sm" data-testid="wali-evaluasi-catatan"><b>Catatan Pengasuhan:</b> {ev.catatan}</div>}
        </div>}
        <div className="text-xs text-slate-500 mt-4">Kehadiran asrama</div><Absen s={d.absensi_asrama}/>
        {d.aktivitas.length > 0 && <div className="mt-4"><div className="text-xs text-slate-500 mb-1">Aktivitas keseharian</div>
          <ul className="text-sm space-y-1">{d.aktivitas.map((a) => <li key={a.id}>{tgl(a.tanggal)} · {a.kegiatan}</li>)}</ul></div>}
      </Section>

      <div className="grid md:grid-cols-2 gap-4">
        <Section icon={ShieldAlert} title="Pelanggaran Terbaru" testid="wali-pelanggaran">
          {d.pelanggaran.length === 0 ? <Empty>Alhamdulillah, tidak ada catatan.</Empty> : <ul className="space-y-2 text-sm">{d.pelanggaran.map((p) => (
            <li key={p.id} data-testid={`wali-pelanggaran-${p.id}`}><div className="flex justify-between gap-2"><span>{p.deskripsi}</span><Badge variant="outline" className="capitalize">{p.kategori}</Badge></div><div className="text-xs text-slate-500">{tgl(p.tanggal)} · {p.tindakan}</div></li>))}</ul>}
        </Section>
        <Section icon={Trophy} title="Prestasi Terbaru" testid="wali-prestasi">
          {d.prestasi.length === 0 ? <Empty/> : <ul className="space-y-2 text-sm">{d.prestasi.map((p) => (
            <li key={p.id} data-testid={`wali-prestasi-${p.id}`}><div className="font-medium">{p.judul}</div><div className="text-xs text-slate-500 capitalize">{p.kategori} · {p.tingkat} · {tgl(p.tanggal)}
              {p.sertifikat_url && <> · <a href={p.sertifikat_url} target="_blank" rel="noreferrer" className="text-emerald-700 underline">sertifikat</a></>}</div></li>))}</ul>}
        </Section>
      </div>

      <Section icon={Languages} title="Perkembangan Disiplin Bahasa" testid="wali-bahasa">
        {d.bahasa.evaluasi.length === 0 && d.bahasa.pelanggaran.length === 0 && d.bahasa.prestasi.length === 0 ? <Empty/> : <div className="space-y-3 text-sm">
          {d.bahasa.evaluasi.length > 0 && <div className="flex flex-wrap gap-2">{d.bahasa.evaluasi.map((e) => <div key={e.id} className="rounded-lg border px-2.5 py-1.5 text-xs capitalize">{e.periode} · {e.bahasa}: <b>{e.nilai}</b> <PredikatBadge n={e.nilai}/></div>)}</div>}
          {d.bahasa.pelanggaran.map((p) => <div key={p.id} className="text-xs text-slate-600">⚠ {tgl(p.tanggal)} · <span className="capitalize">{p.bahasa}</span> · {p.deskripsi}</div>)}
          {d.bahasa.prestasi.map((p) => <div key={p.id} className="text-xs text-emerald-700">★ {p.judul} ({p.bahasa}, {p.tingkat})</div>)}
        </div>}
      </Section>

      <Section icon={Wallet} title="Tabungan Santri (Tabsis)" testid="wali-tabsis"
        action={<PdfBtn path={`/tabungan/santri/${s.id}/pdf`} name={`tabsis_${s.nis}.pdf`} testid="wali-tabsis-pdf"/>}>
        <div className="font-display text-3xl font-bold text-emerald-800" data-testid="wali-saldo">{rupiah(d.tabsis.saldo)}</div>
        <ul className="divide-y text-sm mt-3">{d.tabsis.transaksi.map((t) => (
          <li key={t.id} className="flex justify-between py-2" data-testid={`wali-transaksi-${t.id}`}><span>{tgl(t.tanggal)} · {t.catatan || t.tipe}</span>
            <span className={t.tipe === "setor" ? "text-emerald-700" : "text-rose-600"}>{t.tipe === "setor" ? "+" : "−"}{rupiah(t.nominal)}</span></li>))}</ul>
        {d.tabsis.transaksi.length === 0 && <Empty>Belum ada transaksi.</Empty>}
      </Section>

      <TanyaKabar santri={s}/>
    </div>
  );
}

export default function WaliDashboard() {
  const { user } = useAuth();
  const anak = user.linked_santri || [];
  const [sid, setSid] = useState(anak[0]?.id || "");
  const [data, setData] = useState(null);
  useEffect(() => {
    if (!sid) return;
    setData(null);
    api.get(`/wali/anak/${sid}/ringkasan`).then((r) => setData(r.data)).catch((e) => toast.error(formatErr(e)));
  }, [sid]);
  if (anak.length === 0) return <Card className="rounded-2xl"><CardContent className="p-8 text-center text-slate-600" data-testid="wali-no-anak">Akun Anda belum terhubung dengan santri. Silakan hubungi KMI pondok.</CardContent></Card>;
  return (
    <div className="space-y-4">
      <div className="flex gap-2 overflow-x-auto pb-1" data-testid="wali-anak-picker">
        {anak.map((a) => (
          <button key={a.id} data-testid={`wali-anak-${a.nis}`} onClick={() => setSid(a.id)}
            className={`flex items-center gap-2 pl-1 pr-4 py-1 rounded-full border whitespace-nowrap transition-colors ${sid === a.id ? "bg-emerald-700 text-white border-emerald-700" : "bg-white text-slate-700"}`}>
            <Avatar className="w-8 h-8"><AvatarImage src={a.foto_url}/><AvatarFallback className="text-xs text-emerald-800">{a.nama[0]}</AvatarFallback></Avatar>{a.nama.split(" ")[0]}
          </button>
        ))}
      </div>
      {data ? <AnakView d={data}/> : <div className="text-slate-500 py-10 text-center" data-testid="wali-loading">Memuat data ananda…</div>}
    </div>
  );
}
