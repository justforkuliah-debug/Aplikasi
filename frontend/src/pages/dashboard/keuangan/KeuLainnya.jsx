import { useEffect, useState } from "react";
import { api, formatErr } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { canWrite } from "@/lib/rbac";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Progress } from "@/components/ui/progress";
import { toast } from "sonner";
import { FileDown, FileSpreadsheet, Lock, Unlock, Plus, Trash2, Save } from "lucide-react";
import { Panel, Empty, rpFull, tglId, useFetch, exportFile, taOptions } from "./shared";

const sel = "h-10 rounded-md border border-slate-200 px-3 text-sm bg-white";

export function KeuAnggaran({ ta }) {
  const [d, reload] = useFetch("/keuangan/anggaran", { ta }, [ta]);
  const [t, setT] = useState({});
  useEffect(() => { if (d) setT(Object.fromEntries(d.kategori.map((k) => [k.kategori_id, k.target]))); }, [d]);
  const save = async () => {
    try { await api.put("/keuangan/anggaran", { ta, items: Object.entries(t).map(([kategori_id, target]) => ({ kategori_id, target: Number(target) || 0 })) }); toast.success("Anggaran disimpan"); reload(); }
    catch (e) { toast.error(formatErr(e)); }
  };
  if (!d) return null;
  return (
    <div className="space-y-4">
      <Panel title={`Anggaran Tahunan · TA ${ta}`} sub="Tetapkan target tiap kategori. Realisasi dihitung otomatis dari buku kas." testid="keu-anggaran"
        action={<Button data-testid="anggaran-save" onClick={save} className="bg-emerald-700 hover:bg-emerald-800"><Save className="w-4 h-4 mr-1"/> Simpan</Button>}>
        {["masuk", "keluar"].map((tipe) => (
          <div key={tipe} className="mb-5"><div className={`text-xs font-semibold uppercase mb-2 ${tipe === "masuk" ? "text-emerald-700" : "text-orange-600"}`}>{tipe === "masuk" ? "Target Penerimaan" : "Anggaran Pengeluaran"}</div>
            <div className="space-y-2">{d.kategori.filter((k) => k.tipe === tipe).map((k) => (
              <div key={k.kategori_id} className="grid grid-cols-12 gap-3 items-center text-sm" data-testid={`anggaran-row-${k.kategori_id}`}>
                <div className="col-span-12 md:col-span-4">{k.kategori}</div>
                <Input className="col-span-5 md:col-span-3" type="number" data-testid={`anggaran-input-${k.kategori_id}`} value={t[k.kategori_id] ?? 0} onChange={(e) => setT({ ...t, [k.kategori_id]: e.target.value })}/>
                <div className="col-span-7 md:col-span-5"><div className="flex justify-between text-xs"><span>{rpFull(k.realisasi)}</span><b className={k.persen >= 90 && tipe === "keluar" ? "text-red-600" : ""}>{k.persen === null ? "–" : `${k.persen}%`}</b></div>
                  <Progress value={Math.min(100, k.persen || 0)} className="h-1.5 mt-1"/></div>
              </div>))}</div></div>))}
      </Panel>
      <Panel title="Anggaran vs Realisasi Proyek Pembangunan" testid="anggaran-proyek">
        {d.proyek.length === 0 ? <Empty text="Belum ada proyek."/> : d.proyek.map((p) => (
          <div key={p.id} className="mb-3"><div className="flex justify-between text-sm"><span>{p.nama}</span><span>{rpFull(p.realisasi)} / {rpFull(p.anggaran)}</span></div><Progress value={Math.min(100, p.persen || 0)} className="h-2 mt-1"/></div>))}
      </Panel>
    </div>
  );
}

export function KeuLaporan({ filter, kategori }) {
  const [mode, setMode] = useState("bulanan");
  const [kat, setKat] = useState("");
  const [metode, setMetode] = useState("");
  const f = { ...filter, mode, kategori_id: kat, metode };
  const [r] = useFetch("/keuangan/laporan", f, [JSON.stringify(f)]);
  return (
    <div className="space-y-4" data-testid="keu-laporan">
      <Panel>
        <div className="flex flex-wrap gap-3 items-end">
          <div className="space-y-1"><Label className="text-xs">Rekap</Label><select data-testid="laporan-mode" className={sel} value={mode} onChange={(e) => setMode(e.target.value)}>
            {["harian", "bulanan", "triwulan", "semester", "tahunan"].map((m) => <option key={m} value={m} className="capitalize">{m}</option>)}</select></div>
          <div className="space-y-1"><Label className="text-xs">Kategori</Label><select data-testid="laporan-kategori" className={sel} value={kat} onChange={(e) => setKat(e.target.value)}>
            <option value="">Semua kategori</option>{kategori.map((k) => <option key={k.id} value={k.id}>{k.tipe === "masuk" ? "▲" : "▼"} {k.nama}</option>)}</select></div>
          <div className="space-y-1"><Label className="text-xs">Metode</Label><select data-testid="laporan-metode" className={sel} value={metode} onChange={(e) => setMetode(e.target.value)}>
            <option value="">Semua</option><option value="tunai">Tunai</option><option value="transfer">Transfer</option></select></div>
          <div className="ml-auto flex gap-2 flex-wrap">
            <Button variant="outline" data-testid="laporan-excel" onClick={() => exportFile("xlsx", f)}><FileSpreadsheet className="w-4 h-4 mr-1"/> Excel</Button>
            <Button data-testid="laporan-pdf" className="bg-emerald-700 hover:bg-emerald-800" onClick={() => exportFile("pdf", f)}><FileDown className="w-4 h-4 mr-1"/> PDF Pertanggungjawaban</Button>
          </div>
        </div>
      </Panel>
      {r && <>
        <div className="grid grid-cols-2 md:grid-cols-5 gap-3" data-testid="laporan-arus-kas">
          {[["Saldo awal", r.saldo_awal, "text-slate-900"], ["Pemasukan", r.pemasukan, "text-emerald-700"], ["Pengeluaran", r.pengeluaran, "text-orange-600"], [r.surplus >= 0 ? "Surplus" : "Defisit", r.surplus, r.surplus >= 0 ? "text-emerald-700" : "text-red-600"], ["Saldo akhir", r.saldo_akhir, "text-blue-700"]].map(([l, v, c]) => (
            <Panel key={l}><div className="text-xs text-slate-500">{l}</div><div className={`text-lg font-bold tabular-nums ${c}`} data-testid={`laporan-${l.toLowerCase().replace(" ", "-")}`}>{rpFull(v)}</div></Panel>))}
        </div>
        <Panel title={`Rekap ${mode} · Surplus/Defisit`} sub={`${tglId(r.dari)} – ${tglId(r.sampai)}`} testid="laporan-rekap">
          {r.rekap.length === 0 ? <Empty/> : <div className="overflow-x-auto"><table className="w-full text-sm"><thead><tr className="text-left text-xs uppercase text-slate-500 border-b"><th className="py-2">Periode</th><th className="py-2 text-right">Pemasukan</th><th className="py-2 text-right">Pengeluaran</th><th className="py-2 text-right">Surplus/Defisit</th></tr></thead>
            <tbody>{r.rekap.map((x) => <tr key={x.periode} className="border-b last:border-0"><td className="py-2">{x.periode.length === 7 ? tglId(x.periode) : x.periode}</td><td className="py-2 text-right text-emerald-700">{rpFull(x.masuk)}</td><td className="py-2 text-right text-orange-600">{rpFull(x.keluar)}</td><td className={`py-2 text-right font-semibold ${x.surplus >= 0 ? "text-slate-900" : "text-red-600"}`}>{rpFull(x.surplus)}</td></tr>)}
              <tr className="font-bold bg-slate-50"><td className="py-2">Total</td><td className="py-2 text-right">{rpFull(r.pemasukan)}</td><td className="py-2 text-right">{rpFull(r.pengeluaran)}</td><td className="py-2 text-right">{rpFull(r.surplus)}</td></tr></tbody></table></div>}
        </Panel>
      </>}
    </div>
  );
}

export function KeuPengaturan({ kategori, reloadKategori, ta, setTa }) {
  const { user } = useAuth();
  const isSuper = canWrite(user, "pengguna");
  const [p, setP] = useState(null);
  const [per, reloadPer] = useFetch("/keuangan/periode", { ta }, [ta]);
  const [baru, setBaru] = useState({ tipe: "masuk", nama: "" });
  useEffect(() => { api.get("/keuangan/pengaturan").then((r) => setP(r.data)); }, []);
  const run = async (fn, msg) => { try { await fn(); toast.success(msg); } catch (e) { toast.error(formatErr(e)); } };
  const periode = (bulan, aksi) => run(() => api.post(`/keuangan/periode/${bulan}/${aksi}`), aksi === "tutup" ? "Periode ditutup" : "Periode dibuka").then(reloadPer);
  return (
    <div className="grid lg:grid-cols-2 gap-4">
      <Panel title="Periode Pembukuan" sub="Transaksi di periode tertutup tidak bisa diubah, hanya dikoreksi." testid="keu-periode"
        action={<div className="flex gap-2"><select className={sel} value={ta} onChange={(e) => setTa(e.target.value)}>{taOptions().map((x) => <option key={x}>{x}</option>)}</select>
          <Button size="sm" variant="outline" data-testid="periode-tutup-tahun" onClick={() => periode(`ta-${ta.slice(0, 4)}`, "tutup")}><Lock className="w-4 h-4 mr-1"/>Tutup Tahun</Button></div>}>
        {per && <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">{per.bulan.map((b) => (
          <div key={b.bulan} className={`rounded-xl border p-3 text-sm ${b.status === "tutup" ? "bg-slate-50" : ""}`} data-testid={`periode-${b.bulan}`}>
            <div className="font-medium">{tglId(b.bulan)}</div><div className="text-xs text-slate-500">{b.jumlah_transaksi} transaksi</div>
            <Button size="sm" variant="ghost" className="mt-1 h-7 px-2 text-xs" data-testid={`periode-${b.status === "tutup" ? "buka" : "tutup"}-${b.bulan}`} onClick={() => periode(b.bulan, b.status === "tutup" ? "buka" : "tutup")}>
              {b.status === "tutup" ? <><Lock className="w-3 h-3 mr-1"/>Tertutup · buka</> : <><Unlock className="w-3 h-3 mr-1"/>Terbuka · tutup</>}</Button>
          </div>))}</div>}
      </Panel>
      <Panel title="Kategori Transaksi" testid="keu-kategori">
        <div className="flex gap-2 mb-3"><select className={sel} value={baru.tipe} onChange={(e) => setBaru({ ...baru, tipe: e.target.value })}><option value="masuk">Pemasukan</option><option value="keluar">Pengeluaran</option></select>
          <Input data-testid="kategori-baru" placeholder="Nama kategori baru" value={baru.nama} onChange={(e) => setBaru({ ...baru, nama: e.target.value })}/>
          <Button data-testid="kategori-add" onClick={() => run(() => api.post("/keuangan/kategori", baru), "Kategori ditambah").then(() => { setBaru({ ...baru, nama: "" }); reloadKategori(); })}><Plus className="w-4 h-4"/></Button></div>
        <div className="max-h-80 overflow-y-auto space-y-1">{kategori.map((k) => (
          <div key={k.id} className="flex items-center gap-2 text-sm" data-testid={`kategori-${k.id}`}><span className={`w-2 h-2 rounded-full ${k.tipe === "masuk" ? "bg-emerald-600" : "bg-orange-600"}`}/>
            <Input className="h-8" defaultValue={k.nama} onBlur={(e) => e.target.value !== k.nama && run(() => api.put(`/keuangan/kategori/${k.id}`, { tipe: k.tipe, nama: e.target.value }), "Kategori diubah").then(reloadKategori)}/>
            <Button size="icon" variant="ghost" className="text-red-600 h-8 w-8" onClick={() => run(() => api.delete(`/keuangan/kategori/${k.id}`), "Kategori dinonaktifkan").then(reloadKategori)}><Trash2 className="w-4 h-4"/></Button></div>))}</div>
      </Panel>
      {p && <Panel title="Saldo Awal & Penandatangan Laporan" testid="keu-pengaturan" className="lg:col-span-2">
        <div className="grid sm:grid-cols-2 gap-3">
          <div className="space-y-1"><Label className="text-xs">Saldo awal kas (tunai)</Label><Input data-testid="saldo-awal-kas" type="number" value={p.saldo_awal_kas} onChange={(e) => setP({ ...p, saldo_awal_kas: e.target.value })}/></div>
          <div className="space-y-1"><Label className="text-xs">Saldo awal bank</Label><Input data-testid="saldo-awal-bank" type="number" value={p.saldo_awal_bank} onChange={(e) => setP({ ...p, saldo_awal_bank: e.target.value })}/></div>
          {p.penandatangan.map((s, i) => (
            <div key={i} className="grid grid-cols-2 gap-2 sm:col-span-1"><Input data-testid={`ttd-jabatan-${i}`} value={s.jabatan} onChange={(e) => setP({ ...p, penandatangan: p.penandatangan.map((x, j) => (j === i ? { ...x, jabatan: e.target.value } : x)) })}/>
              <Input data-testid={`ttd-nama-${i}`} value={s.nama} onChange={(e) => setP({ ...p, penandatangan: p.penandatangan.map((x, j) => (j === i ? { ...x, nama: e.target.value } : x)) })}/></div>))}
        </div>
        <div className="flex gap-2 mt-4 flex-wrap">
          <Button data-testid="pengaturan-save" className="bg-emerald-700 hover:bg-emerald-800" onClick={() => run(() => api.put("/keuangan/pengaturan", { ...p, saldo_awal_kas: Number(p.saldo_awal_kas), saldo_awal_bank: Number(p.saldo_awal_bank) }), "Pengaturan disimpan")}><Save className="w-4 h-4 mr-1"/> Simpan</Button>
          {isSuper && <Button variant="outline" className="text-red-600" data-testid="hapus-data-contoh" onClick={() => window.confirm("Hapus semua data contoh keuangan?") && run(() => api.delete("/keuangan/data-contoh"), "Data contoh dihapus")}><Trash2 className="w-4 h-4 mr-1"/> Hapus Data Contoh</Button>}
        </div>
      </Panel>}
    </div>
  );
}
