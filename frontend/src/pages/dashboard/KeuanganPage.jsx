import { useState } from "react";
import { PageHeader } from "@/components/PageHeader";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { Printer, RotateCcw } from "lucide-react";
import KeuDashboard from "./keuangan/KeuDashboard";
import { KeuTransaksi, KeuTagihan } from "./keuangan/KeuTransaksi";
import { KeuAnggaran, KeuLaporan, KeuPengaturan } from "./keuangan/KeuLainnya";
import { useFetch, currentTA, taOptions, exportFile } from "./keuangan/shared";

const sel = "h-10 rounded-md border border-slate-200 px-3 text-sm bg-white";

export default function KeuanganPage() {
  const [ta, setTa] = useState(currentTA());
  const [bulan, setBulan] = useState("");
  const [dari, setDari] = useState("");
  const [sampai, setSampai] = useState("");
  const filter = { ta, bulan, dari: dari && sampai ? dari : "", sampai: dari && sampai ? sampai : "" };
  const key = JSON.stringify(filter);
  const [dash] = useFetch("/keuangan/dashboard", filter, [key]);
  const [kategori, reloadKategori] = useFetch("/keuangan/kategori", {}, []);
  const y = parseInt(ta);
  const months = [...Array(12)].map((_, i) => { const m = ((6 + i) % 12) + 1; return `${m >= 7 ? y : y + 1}-${String(m).padStart(2, "0")}`; });
  return (
    <div className="space-y-6" data-testid="keuangan-page">
      <PageHeader eyebrow="Yayasan & Administrasi" title="Keuangan Pondok" desc="Pembukuan lembaga, laporan pertanggungjawaban, dan dashboard eksekutif.">
        <Button variant="outline" data-testid="cetak-eksekutif" onClick={() => exportFile("pdf", filter, "eksekutif")}><Printer className="w-4 h-4 mr-1"/> Cetak Ringkasan Eksekutif</Button>
      </PageHeader>
      <div className="flex flex-wrap gap-3 items-end bg-white border border-slate-200 rounded-2xl p-4" data-testid="keu-filter">
        <div className="space-y-1"><Label className="text-xs text-slate-500">Tahun ajaran</Label><select data-testid="filter-ta" className={sel} value={ta} onChange={(e) => { setTa(e.target.value); setBulan(""); }}>{taOptions().map((x) => <option key={x}>{x}</option>)}</select></div>
        <div className="space-y-1"><Label className="text-xs text-slate-500">Bulan</Label><select data-testid="filter-bulan" className={sel} value={bulan} onChange={(e) => setBulan(e.target.value)}>
          <option value="">Seluruh tahun</option>{months.map((m) => <option key={m} value={m}>{new Date(m + "-01").toLocaleDateString("id-ID", { month: "long", year: "numeric" })}</option>)}</select></div>
        <div className="space-y-1"><Label className="text-xs text-slate-500">Dari</Label><Input data-testid="filter-dari" type="date" value={dari} onChange={(e) => setDari(e.target.value)}/></div>
        <div className="space-y-1"><Label className="text-xs text-slate-500">Sampai</Label><Input data-testid="filter-sampai" type="date" value={sampai} onChange={(e) => setSampai(e.target.value)}/></div>
        <Button variant="ghost" data-testid="filter-reset" onClick={() => { setTa(currentTA()); setBulan(""); setDari(""); setSampai(""); }}><RotateCcw className="w-4 h-4 mr-1"/> Reset</Button>
        {dash && <span className="ml-auto text-xs text-slate-500" data-testid="filter-range">{new Date(dash.range.dari).toLocaleDateString("id-ID", { dateStyle: "medium" })} – {new Date(dash.range.sampai).toLocaleDateString("id-ID", { dateStyle: "medium" })}</span>}
      </div>
      <Tabs defaultValue="dashboard" className="space-y-4">
        <TabsList className="bg-white border border-slate-200 p-1 rounded-xl flex-wrap h-auto">
          {[["dashboard", "Dashboard"], ["transaksi", "Buku Kas"], ["tagihan", "Tagihan SPP"], ["anggaran", "Anggaran"], ["laporan", "Laporan"], ["pengaturan", "Pengaturan"]].map(([k, l]) =>
            <TabsTrigger key={k} value={k} data-testid={`keu-tab-${k}`}>{l}</TabsTrigger>)}
        </TabsList>
        <TabsContent value="dashboard"><KeuDashboard d={dash}/></TabsContent>
        <TabsContent value="transaksi"><KeuTransaksi filter={filter} kategori={kategori || []}/></TabsContent>
        <TabsContent value="tagihan"><KeuTagihan/></TabsContent>
        <TabsContent value="anggaran"><KeuAnggaran ta={ta}/></TabsContent>
        <TabsContent value="laporan"><KeuLaporan filter={filter} kategori={kategori || []}/></TabsContent>
        <TabsContent value="pengaturan"><KeuPengaturan kategori={kategori || []} reloadKategori={reloadKategori} ta={ta} setTa={setTa}/></TabsContent>
      </Tabs>
    </div>
  );
}
