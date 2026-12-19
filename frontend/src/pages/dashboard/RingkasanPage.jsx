import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { PageHeader } from "@/components/PageHeader";
import { rupiah } from "@/pages/dashboard/TabunganTab";
import { Card, CardContent } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { Users, GraduationCap, ShieldAlert, Trophy, HeartHandshake, MessageCircle, Wallet, Languages } from "lucide-react";

const Stat = ({ label, value, icon: Icon, to, testid }) => {
  const body = (
    <Card className="rounded-2xl hover:border-emerald-300 transition-colors"><CardContent className="p-5">
      <Icon className="w-5 h-5 text-emerald-700"/>
      <div className="text-2xl font-bold text-slate-900 mt-3" data-testid={testid}>{value}</div>
      <div className="text-xs text-slate-500">{label}</div>
    </CardContent></Card>
  );
  return to ? <Link to={to}>{body}</Link> : body;
};

const List = ({ title, items, render, testid }) => (
  <Card className="rounded-2xl" data-testid={testid}><CardContent className="p-5">
    <div className="font-semibold text-slate-900 mb-3">{title}</div>
    {items?.length ? <ul className="space-y-2 text-sm">{items.map((x, i) => <li key={x.id || i} className="flex justify-between gap-3 border-b last:border-0 pb-2">{render(x)}</li>)}</ul>
      : <p className="text-sm text-slate-500">Belum ada data.</p>}
  </CardContent></Card>
);

export default function RingkasanPage() {
  const { user } = useAuth();
  const [d, setD] = useState(null);
  useEffect(() => { api.get("/dashboard/ringkasan").then((r) => setD(r.data)); }, []);
  if (!d) return <div className="text-slate-500">Memuat ringkasan…</div>;
  return (
    <div className="space-y-8">
      <PageHeader eyebrow={user.role_label} title={`Assalamu'alaikum, ${user.nama}`} desc="Ringkasan modul yang menjadi tanggung jawab Anda."/>
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Stat label="Total Santri" value={d.total_santri} icon={Users} to="/dashboard/santri" testid="stat-santri"/>
        {d.akademik && <Stat label={`Progres input nilai · ${d.akademik.semester_terbaru || "-"}`} value={`${d.akademik.progres_nilai}%`} icon={GraduationCap} to="/dashboard/akademik" testid="stat-progres-nilai"/>}
        {d.akademik && <Stat label="Rapor siap diunduh" value={d.akademik.rapor_siap} icon={GraduationCap} testid="stat-rapor"/>}
        {"total_pelanggaran" in d && <Stat label="Catatan pelanggaran" value={d.total_pelanggaran} icon={ShieldAlert} to="/dashboard/pelanggaran" testid="stat-pelanggaran"/>}
        {"total_prestasi" in d && <Stat label="Prestasi ekstrakurikuler" value={d.total_prestasi} icon={Trophy} to="/dashboard/prestasi" testid="stat-prestasi"/>}
        {"evaluasi_terisi" in d && <Stat label="Evaluasi sikap terisi" value={d.evaluasi_terisi} icon={HeartHandshake} to="/dashboard/evaluasi" testid="stat-evaluasi"/>}
        {"tanya_kabar_baru" in d && <Stat label="Tanya Kabar belum dibalas" value={d.tanya_kabar_baru} icon={MessageCircle} to="/dashboard/tanya-kabar" testid="stat-tanya"/>}
        {"total_saldo_tabsis" in d && <Stat label="Total saldo Tabsis" value={rupiah(d.total_saldo_tabsis)} icon={Wallet} to="/dashboard/tabsis" testid="stat-saldo"/>}
        {d.pelanggaran_per_bahasa && <Stat label="Pelanggaran bahasa (Arab / Inggris)" value={`${d.pelanggaran_per_bahasa.arab || 0} / ${d.pelanggaran_per_bahasa.inggris || 0}`} icon={Languages} to="/dashboard/bahasa" testid="stat-bahasa"/>}
      </div>
      <div className="grid lg:grid-cols-2 gap-4">
        {d.pelanggaran_terbaru && <List title="Pelanggaran terbaru" testid="list-pelanggaran" items={d.pelanggaran_terbaru} render={(x) => <><span>{x.santri_nama} · {x.deskripsi}</span><span className="text-slate-400 capitalize">{x.kategori}</span></>}/>}
        {d.transaksi_terbaru && <List title="Transaksi Tabsis terbaru" testid="list-transaksi" items={d.transaksi_terbaru} render={(x) => <><span>{x.santri_nama} · {x.tipe}</span><span className={x.tipe === "setor" ? "text-emerald-700" : "text-rose-600"}>{rupiah(x.nominal)}</span></>}/>}
        {d.pembangunan && <List title="Progres pembangunan" testid="list-pembangunan" items={d.pembangunan} render={(x) => <div className="w-full"><div className="flex justify-between"><span>{x.nama}</span><span>{x.progres}%</span></div><Progress value={Number(x.progres)} className="h-2 mt-1"/></div>}/>}
        {d.pelanggaran_bahasa_terbaru && <List title="Pelanggaran bahasa terbaru" testid="list-pelanggaran-bahasa" items={d.pelanggaran_bahasa_terbaru} render={(x) => <><span>{x.santri_nama} · {x.deskripsi}</span><span className="text-slate-400 capitalize">{x.bahasa}</span></>}/>}
        {d.tren_disiplin_bahasa && <List title="Perkembangan disiplin bahasa (rata-rata pondok)" testid="list-tren-bahasa" items={d.tren_disiplin_bahasa} render={(x) => <><span>{x.periode} · <span className="capitalize">{x.bahasa}</span></span><span>{x.rata_rata}</span></>}/>}
      </div>
    </div>
  );
}
