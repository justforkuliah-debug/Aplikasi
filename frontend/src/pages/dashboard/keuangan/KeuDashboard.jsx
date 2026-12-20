import { ResponsiveContainer, AreaChart, Area, BarChart, Bar, PieChart, Pie, Cell, XAxis, YAxis, CartesianGrid, Tooltip, Legend } from "recharts";
import { Progress } from "@/components/ui/progress";
import { Badge } from "@/components/ui/badge";
import { ArrowUpRight, ArrowDownRight, TrendingUp, TrendingDown, Scale, Landmark, PieChart as PieIcon, AlertTriangle, Wallet, Target } from "lucide-react";
import { Panel, Empty, LoadingGrid, rpFull, rpShort, tglId, C, PIE } from "./shared";

const tip = { formatter: (v) => rpFull(v), contentStyle: { borderRadius: 12, border: "1px solid #E2E8F0", fontSize: 12 } };
const axis = { tick: { fontSize: 11, fill: "#64748B" }, axisLine: false, tickLine: false };

function Kpi({ label, value, pct, icon: Icon, tone = "slate", sub, inverse, testid }) {
  const up = pct > 0, good = inverse ? !up : up;
  const toneCls = { green: "bg-emerald-50 text-emerald-700", red: "bg-orange-50 text-orange-600", gold: "bg-amber-50 text-amber-700", blue: "bg-blue-50 text-blue-700", slate: "bg-slate-100 text-slate-700" }[tone];
  return (
    <Panel testid={testid}>
      <div className="flex items-center justify-between"><span className="text-xs font-medium text-slate-500 uppercase tracking-wide">{label}</span>
        <span className={`w-9 h-9 rounded-xl grid place-items-center ${toneCls}`}><Icon className="w-4 h-4"/></span></div>
      <div className="text-2xl xl:text-[28px] font-bold text-slate-900 mt-2 tabular-nums" title={typeof value === "number" ? rpFull(value) : value} data-testid={`${testid}-value`}>{typeof value === "number" ? rpShort(value) : value}</div>
      <div className="flex items-center gap-2 mt-1 text-xs">
        {pct !== null && pct !== undefined && <span className={`inline-flex items-center font-semibold ${good ? "text-emerald-600" : "text-orange-600"}`}>{up ? <ArrowUpRight className="w-3.5 h-3.5"/> : <ArrowDownRight className="w-3.5 h-3.5"/>}{Math.abs(pct).toLocaleString("id-ID")}%</span>}
        <span className="text-slate-400">{sub}</span>
      </div>
    </Panel>
  );
}

function Donut({ data, title, testid }) {
  const total = data.reduce((a, b) => a + b.jumlah, 0);
  return (
    <Panel title={title} sub={`Total ${rpFull(total)}`} testid={testid}>
      {data.length === 0 ? <Empty/> : <div className="h-64"><ResponsiveContainer>
        <PieChart><Pie data={data} dataKey="jumlah" nameKey="kategori" innerRadius="58%" outerRadius="85%" paddingAngle={2} animationDuration={700}>
          {data.map((_, i) => <Cell key={i} fill={PIE[i % PIE.length]}/>)}</Pie>
          <Tooltip {...tip}/><Legend layout="vertical" align="right" verticalAlign="middle" iconType="circle" wrapperStyle={{ fontSize: 11, maxWidth: "45%" }}/></PieChart>
      </ResponsiveContainer></div>}
    </Panel>
  );
}

export default function KeuDashboard({ d }) {
  if (!d) return <LoadingGrid/>;
  const k = d.kpi, a = d.arus_kas;
  const waterfall = [
    { name: "Saldo Awal", base: 0, val: a.saldo_awal, fill: C.blue },
    { name: "Pemasukan", base: a.saldo_awal, val: a.pemasukan, fill: C.masuk },
    { name: "Pengeluaran", base: a.saldo_awal + a.pemasukan - a.pengeluaran, val: a.pengeluaran, fill: C.keluar },
    { name: "Saldo Akhir", base: 0, val: a.saldo_akhir, fill: C.accent },
  ];
  const ang = d.anggaran.kategori.filter((x) => x.target > 0 && x.tipe === "keluar").map((x) => ({ ...x, nama: x.kategori.split(" ")[0] + (x.kategori.split(" ")[1] ? " " + x.kategori.split(" ")[1] : "") }));
  return (
    <div className="space-y-5" data-testid="keu-dashboard">
      {d.pengingat.length > 0 && <div className="flex flex-wrap gap-2" data-testid="keu-pengingat">{d.pengingat.map((p) => (
        <span key={p.key} className={`inline-flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-full border ${p.level === "danger" ? "bg-red-50 border-red-200 text-red-700" : p.level === "warning" ? "bg-amber-50 border-amber-200 text-amber-800" : "bg-blue-50 border-blue-200 text-blue-700"}`}><AlertTriangle className="w-3.5 h-3.5"/>{p.pesan}</span>))}</div>}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <Kpi testid="kpi-pemasukan" label="Total Pemasukan" value={k.pemasukan} pct={k.pemasukan_pct} icon={TrendingUp} tone="green" sub="vs periode sebelumnya"/>
        <Kpi testid="kpi-pengeluaran" label="Total Pengeluaran" value={k.pengeluaran} pct={k.pengeluaran_pct} icon={TrendingDown} tone="red" inverse sub="vs periode sebelumnya"/>
        <Kpi testid="kpi-surplus" label={k.surplus >= 0 ? "Surplus" : "Defisit"} value={k.surplus} pct={k.surplus_pct} icon={Scale} tone={k.surplus >= 0 ? "green" : "red"} sub="pemasukan − pengeluaran"/>
        <Kpi testid="kpi-saldo" label="Saldo Kas & Bank" value={k.saldo_total} icon={Landmark} tone="blue" sub={`Kas ${rpShort(k.saldo_kas)} · Bank ${rpShort(k.saldo_bank)}`}/>
        <Kpi testid="kpi-pemasukan-bulan" label={`Pemasukan ${tglId(k.bulan_label)}`} value={k.pemasukan_bulan} pct={k.pemasukan_bulan_pct} icon={Wallet} tone="green" sub="vs bulan lalu"/>
        <Kpi testid="kpi-pengeluaran-bulan" label={`Pengeluaran ${tglId(k.bulan_label)}`} value={k.pengeluaran_bulan} pct={k.pengeluaran_bulan_pct} icon={Wallet} tone="red" inverse sub="vs bulan lalu"/>
        <Kpi testid="kpi-penyerapan" label="Penyerapan Anggaran" value={k.penyerapan_anggaran === null ? "–" : `${k.penyerapan_anggaran.toLocaleString("id-ID")}%`} icon={PieIcon} tone="gold" sub={`TA ${d.range.ta}`}/>
        <Kpi testid="kpi-tunggakan" label="Tunggakan SPP" value={k.tunggakan} icon={AlertTriangle} tone="red" sub={`${k.tunggakan_jumlah} tagihan belum lunas`}/>
      </div>

      <div className="grid lg:grid-cols-3 gap-4">
        <Panel title="Tren Pemasukan vs Pengeluaran" sub="12 bulan terakhir" className="lg:col-span-2" testid="chart-tren">
          {d.tren_bulanan.length === 0 ? <Empty/> : <div className="h-72"><ResponsiveContainer>
            <AreaChart data={d.tren_bulanan.map((x) => ({ ...x, label: tglId(x.periode) }))}>
              <defs>{[["gm", C.masuk], ["gk", C.keluar]].map(([id, c]) => <linearGradient key={id} id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stopColor={c} stopOpacity={0.25}/><stop offset="100%" stopColor={c} stopOpacity={0}/></linearGradient>)}</defs>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#EEF2F7"/><XAxis dataKey="label" {...axis}/><YAxis {...axis} tickFormatter={rpShort} width={80}/>
              <Tooltip {...tip}/><Legend iconType="circle" wrapperStyle={{ fontSize: 12 }}/>
              <Area type="monotone" dataKey="masuk" name="Pemasukan" stroke={C.masuk} strokeWidth={2.5} fill="url(#gm)" animationDuration={800}/>
              <Area type="monotone" dataKey="keluar" name="Pengeluaran" stroke={C.keluar} strokeWidth={2.5} fill="url(#gk)" animationDuration={800}/>
            </AreaChart></ResponsiveContainer></div>}
        </Panel>
        <Panel title="Arus Kas" sub="Saldo awal → saldo akhir" testid="chart-arus-kas">
          <div className="h-72"><ResponsiveContainer>
            <BarChart data={waterfall}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#EEF2F7"/><XAxis dataKey="name" {...axis}/><YAxis {...axis} tickFormatter={rpShort} width={80}/>
              <Tooltip formatter={(v, n) => (n === "base" ? null : rpFull(v))} contentStyle={tip.contentStyle}/>
              <Bar dataKey="base" stackId="w" fill="transparent" legendType="none"/>
              <Bar dataKey="val" stackId="w" name="Jumlah" radius={[6, 6, 0, 0]} animationDuration={800}>{waterfall.map((w) => <Cell key={w.name} fill={w.fill}/>)}</Bar>
            </BarChart></ResponsiveContainer></div>
        </Panel>
      </div>

      <div className="grid lg:grid-cols-3 gap-4">
        <Panel title="Pemasukan & Pengeluaran per Triwulan" testid="chart-triwulan">
          {d.triwulan.length === 0 ? <Empty/> : <div className="h-64"><ResponsiveContainer>
            <BarChart data={d.triwulan}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#EEF2F7"/><XAxis dataKey="periode" {...axis}/><YAxis {...axis} tickFormatter={rpShort} width={76}/>
              <Tooltip {...tip}/><Legend iconType="circle" wrapperStyle={{ fontSize: 12 }}/>
              <Bar dataKey="masuk" name="Pemasukan" fill={C.masuk} radius={[6, 6, 0, 0]}/><Bar dataKey="keluar" name="Pengeluaran" fill={C.keluar} radius={[6, 6, 0, 0]}/>
            </BarChart></ResponsiveContainer></div>}
        </Panel>
        <Donut title="Komposisi Pemasukan" data={d.komposisi_masuk} testid="chart-komposisi-masuk"/>
        <Donut title="Komposisi Pengeluaran" data={d.komposisi_keluar} testid="chart-komposisi-keluar"/>
      </div>

      <div className="grid lg:grid-cols-3 gap-4">
        <Panel title="Anggaran vs Realisasi" sub={`Pengeluaran per kategori · TA ${d.range.ta}`} className="lg:col-span-2" testid="chart-anggaran">
          {ang.length === 0 ? <Empty text="Belum ada anggaran untuk tahun ajaran ini."/> : <div style={{ height: Math.max(220, ang.length * 38) }}><ResponsiveContainer>
            <BarChart data={ang} layout="vertical" margin={{ left: 10 }}><CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#EEF2F7"/>
              <XAxis type="number" {...axis} tickFormatter={rpShort}/><YAxis type="category" dataKey="nama" {...axis} width={110}/>
              <Tooltip {...tip}/><Legend iconType="circle" wrapperStyle={{ fontSize: 12 }}/>
              <Bar dataKey="target" name="Anggaran" fill="#CBD5E1" radius={[0, 6, 6, 0]} barSize={12}/><Bar dataKey="realisasi" name="Realisasi" fill={C.accent} radius={[0, 6, 6, 0]} barSize={12}/>
            </BarChart></ResponsiveContainer></div>}
        </Panel>
        <Panel title="Capaian Target & Proyek" testid="keu-progress">
          <div className="space-y-4">
            <div><div className="flex justify-between text-sm"><span className="flex items-center gap-1.5"><Target className="w-4 h-4 text-emerald-700"/>Target penerimaan</span><b>{k.capaian_penerimaan === null ? "–" : `${k.capaian_penerimaan}%`}</b></div>
              <Progress value={Math.min(100, k.capaian_penerimaan || 0)} className="h-2 mt-1.5"/><div className="text-xs text-slate-500 mt-1">{rpShort(k.realisasi_penerimaan)} dari {rpShort(k.target_penerimaan)}</div></div>
            {d.anggaran.proyek.map((p) => (
              <div key={p.id} data-testid={`proyek-${p.id}`}><div className="flex justify-between text-sm gap-2"><span className="truncate">{p.nama}</span><b>{p.progres}%</b></div>
                <Progress value={p.progres} className="h-2 mt-1.5"/><div className="text-xs text-slate-500 mt-1">Realisasi {rpShort(p.realisasi)} / {rpShort(p.anggaran)}{p.persen !== null && ` (${p.persen}%)`}</div></div>))}
            {d.anggaran.proyek.length === 0 && <Empty text="Belum ada proyek pembangunan."/>}
          </div>
        </Panel>
      </div>

      <div className="grid lg:grid-cols-2 gap-4">
        <TxTable title="5 Pengeluaran Terbesar" items={d.top_pengeluaran} testid="tabel-top-pengeluaran"/>
        <TxTable title="10 Transaksi Terbaru" items={d.terbaru} testid="tabel-terbaru"/>
      </div>
    </div>
  );
}

const TxTable = ({ title, items, testid }) => (
  <Panel title={title} testid={testid}>
    {items.length === 0 ? <Empty/> : <table className="w-full text-sm"><tbody>{items.map((t) => (
      <tr key={t.id} className="border-b last:border-0"><td className="py-2 pr-2 text-slate-500 whitespace-nowrap text-xs">{tglId(t.tanggal)}</td>
        <td className="py-2 pr-2"><div className="font-medium text-slate-800">{t.kategori_nama}</div><div className="text-xs text-slate-400 truncate max-w-[220px]">{t.pihak} · {t.nomor_bukti}</div></td>
        <td className="py-2 text-right whitespace-nowrap"><span className={`font-semibold tabular-nums ${t.tipe === "masuk" ? "text-emerald-700" : "text-orange-600"}`}>{t.tipe === "masuk" ? "+" : "−"}{rpFull(t.jumlah)}</span>
          <div><Badge variant="outline" className="text-[10px] capitalize">{t.metode}</Badge></div></td></tr>))}</tbody></table>}
  </Panel>
);
