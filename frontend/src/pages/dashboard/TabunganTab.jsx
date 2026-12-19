import { useEffect, useState } from "react";
import { api, formatErr } from "@/lib/api";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableHeader, TableBody, TableRow, TableHead, TableCell } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { toast } from "sonner";
import { Wallet, ArrowDownCircle, ArrowUpCircle } from "lucide-react";

export const rupiah = (n) => new Intl.NumberFormat("id-ID", { style: "currency", currency: "IDR", maximumFractionDigits: 0 }).format(n || 0);

export default function TabunganTab() {
  const [santri, setSantri] = useState([]);
  const [selectedSantri, setSelectedSantri] = useState("");
  const [data, setData] = useState({ saldo: 0, transaksi: [] });
  const [tipe, setTipe] = useState("setor");
  const [nominal, setNominal] = useState("");
  const [catatan, setCatatan] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    api.get("/santri").then((r) => { setSantri(r.data); if (r.data[0]) setSelectedSantri(r.data[0].id); });
  }, []);

  const load = () => {
    if (!selectedSantri) return;
    api.get(`/tabungan/santri/${selectedSantri}`).then((r) => setData(r.data));
  };
  useEffect(() => { load(); /* eslint-disable-next-line */ }, [selectedSantri]);

  const submit = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      const { data: res } = await api.post("/tabungan/transaksi", {
        santri_id: selectedSantri, tipe, nominal: Number(nominal), catatan,
      });
      toast.success(`Transaksi tercatat · Saldo: ${rupiah(res.saldo)}`);
      setNominal(""); setCatatan("");
      load();
    } catch (err) { toast.error(formatErr(err)); }
    finally { setSaving(false); }
  };

  const selected = santri.find(s => s.id === selectedSantri);

  return (
    <div className="space-y-4">
      <Card className="rounded-2xl border-emerald-100 bg-gradient-to-br from-white to-emerald-50/60">
        <CardContent className="p-6">
          <div className="flex items-start gap-4 flex-wrap">
            <div className="w-12 h-12 rounded-xl bg-emerald-700 text-white grid place-items-center flex-shrink-0"><Wallet className="w-5 h-5"/></div>
            <div className="flex-1 min-w-[200px]">
              <h3 className="font-display text-xl font-semibold text-slate-900">Buku Tabungan Santri</h3>
              <p className="text-sm text-slate-500">Catat setor & tarik. Wali dapat memantau saldo dari dashboard mereka.</p>
            </div>
            <Select value={selectedSantri} onValueChange={setSelectedSantri}>
              <SelectTrigger data-testid="tabungan-select-santri" className="w-[240px]"><SelectValue placeholder="Pilih santri"/></SelectTrigger>
              <SelectContent>
                {santri.map((s) => <SelectItem key={s.id} value={s.id}>{s.nama} ({s.nis})</SelectItem>)}
              </SelectContent>
            </Select>
          </div>
          <div className="mt-5 flex items-center justify-between flex-wrap gap-4 p-4 rounded-xl bg-white border border-emerald-200">
            <div>
              <div className="text-xs uppercase tracking-wider text-emerald-700 font-semibold">Saldo {selected?.nama || "-"}</div>
              <div className="font-display text-3xl font-bold text-emerald-800 mt-1" data-testid="tabungan-saldo">{rupiah(data.saldo)}</div>
            </div>
            <form onSubmit={submit} className="flex gap-2 items-end flex-wrap">
              <div className="space-y-1">
                <Label className="text-xs">Tipe</Label>
                <Select value={tipe} onValueChange={setTipe}>
                  <SelectTrigger data-testid="tabungan-tipe" className="w-[120px]"><SelectValue/></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="setor">Setor</SelectItem>
                    <SelectItem value="tarik">Tarik</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Nominal (Rp)</Label>
                <Input data-testid="tabungan-nominal" type="number" min="1" required value={nominal} onChange={(e) => setNominal(e.target.value)} className="w-[160px]"/>
              </div>
              <div className="space-y-1">
                <Label className="text-xs">Catatan</Label>
                <Input value={catatan} onChange={(e) => setCatatan(e.target.value)} className="w-[180px]" placeholder="opsional"/>
              </div>
              <Button data-testid="tabungan-submit" type="submit" disabled={saving || !selectedSantri} className="bg-emerald-700 hover:bg-emerald-800 h-10">
                {saving ? "Menyimpan..." : "Catat"}
              </Button>
            </form>
          </div>
        </CardContent>
      </Card>

      <Card className="rounded-2xl">
        <CardContent className="p-6">
          <h4 className="font-display text-lg font-semibold text-slate-900 mb-4">Riwayat Transaksi</h4>
          <Table>
            <TableHeader><TableRow>
              <TableHead>Tanggal</TableHead><TableHead>Tipe</TableHead>
              <TableHead className="text-right">Nominal</TableHead><TableHead>Catatan</TableHead>
            </TableRow></TableHeader>
            <TableBody>
              {data.transaksi.map((t) => (
                <TableRow key={t.id} data-testid={`tabungan-row-${t.id}`}>
                  <TableCell className="text-sm text-slate-600">{new Date(t.tanggal).toLocaleDateString("id-ID", { day:"numeric", month:"long", year:"numeric" })}</TableCell>
                  <TableCell>
                    {t.tipe === "setor" ? (
                      <Badge className="bg-emerald-100 text-emerald-800 border-emerald-200"><ArrowDownCircle className="w-3 h-3 mr-1"/> Setor</Badge>
                    ) : (
                      <Badge className="bg-amber-100 text-amber-800 border-amber-200"><ArrowUpCircle className="w-3 h-3 mr-1"/> Tarik</Badge>
                    )}
                  </TableCell>
                  <TableCell className={`text-right font-mono font-semibold ${t.tipe === "setor" ? "text-emerald-800" : "text-amber-800"}`}>
                    {t.tipe === "setor" ? "+" : "−"} {rupiah(t.nominal)}
                  </TableCell>
                  <TableCell className="text-sm text-slate-600">{t.catatan || "—"}</TableCell>
                </TableRow>
              ))}
              {data.transaksi.length === 0 && <TableRow><TableCell colSpan={4} className="text-center text-slate-500 py-8">Belum ada transaksi</TableCell></TableRow>}
            </TableBody>
          </Table>
        </CardContent>
      </Card>
    </div>
  );
}

