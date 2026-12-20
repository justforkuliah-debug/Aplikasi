import { useEffect, useState } from "react";
import { api, formatErr, downloadFile } from "@/lib/api";
import { PageHeader } from "@/components/PageHeader";
import { SantriSelect } from "@/components/SantriSelect";
import { RecordsTable } from "@/pages/dashboard/RecordsPage";
import AbsensiTab from "@/pages/dashboard/AbsensiTab";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { toast } from "sonner";
import { FileDown, Save } from "lucide-react";

export const label = (k) => ({ bacaan_quran: "Bacaan Al-Qur'an", sopan_santun: "Sopan Santun", daya_tangkap: "Daya Tangkap", kondisi_kesehatan: "Kondisi Kesehatan" }[k] || k.charAt(0).toUpperCase() + k.slice(1).replace("_", " "));
export const predikat = (n) => (n >= 85 ? ["Sangat Baik", "A"] : n >= 70 ? ["Baik", "B"] : n >= 55 ? ["Cukup", "C"] : ["Perlu Bimbingan", "D"]);
const COLOR = { A: "bg-emerald-100 text-emerald-800", B: "bg-sky-100 text-sky-800", C: "bg-amber-100 text-amber-800", D: "bg-rose-100 text-rose-800" };
export const PredikatBadge = ({ n }) => { const [p, h] = predikat(Number(n)); return <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${COLOR[h]}`}>{h} · {p}</span>; };

function EvaluasiForm() {
  const [aspek, setAspek] = useState({});
  const [santriId, setSantriId] = useState("");
  const [periode, setPeriode] = useState("Ganjil 2026/2027");
  const [nilai, setNilai] = useState({});
  const [catatan, setCatatan] = useState("");
  const [riwayat, setRiwayat] = useState([]);
  useEffect(() => { api.get("/evaluasi-sikap/aspek").then((r) => setAspek(r.data)); }, []);
  useEffect(() => {
    if (!santriId) { setRiwayat([]); return; }
    let stale = false;
    const t = setTimeout(() => api.get(`/evaluasi-sikap/santri/${santriId}`).then((r) => {
      if (stale) return;
      setRiwayat(r.data);
      const cur = r.data.find((e) => e.periode === periode);
      if (cur) { setNilai(cur.nilai); setCatatan(cur.catatan || ""); }
    }), 400);
    return () => { stale = true; clearTimeout(t); };
  }, [santriId, periode]);
  const pickSantri = (id) => { setSantriId(id); setNilai({}); setCatatan(""); };
  const save = async () => {
    const clean = Object.fromEntries(Object.entries(nilai).filter(([, v]) => v !== "").map(([k, v]) => [k, Number(v)]));
    try {
      const { data } = await api.post("/evaluasi-sikap", { santri_id: santriId, periode, nilai: clean, catatan });
      toast.success("Evaluasi disimpan");
      setRiwayat((rw) => [data, ...rw.filter((e) => e.periode !== data.periode)]);
    }
    catch (e) { toast.error(formatErr(e)); }
  };
  return (
    <Card className="rounded-2xl"><CardContent className="p-6 space-y-5">
      <div className="flex flex-wrap gap-3 items-end">
        <SantriSelect value={santriId} onChange={pickSantri}/>
        <div className="space-y-1.5"><Label className="text-xs text-slate-500">Periode</Label><Input data-testid="evaluasi-periode" value={periode} onChange={(e) => setPeriode(e.target.value)}/></div>
        {santriId && <Button variant="outline" data-testid="evaluasi-pdf" onClick={() => downloadFile(`/evaluasi-sikap/santri/${santriId}/pdf`, "evaluasi_sikap.pdf")}><FileDown className="w-4 h-4 mr-1"/> PDF</Button>}
      </div>
      <p className="text-xs text-slate-500">Isi angka 1–100 dari hasil observasi wali kelas, pengasuhan, dan bagian terkait. Predikat muncul otomatis. Hasil ini bahan evaluasi bersama wali santri, bukan perbandingan antarsantri.</p>
      {santriId && Object.entries(aspek).map(([grup, items]) => (
        <div key={grup}>
          <div className="font-semibold text-slate-800 mb-2">{grup}</div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {items.map((a) => (
              <div key={a} className="rounded-xl border border-slate-200 p-3 flex items-center justify-between gap-2">
                <div className="min-w-0"><div className="text-sm font-medium">{label(a)}</div>{nilai[a] !== undefined && nilai[a] !== "" && <PredikatBadge n={nilai[a]}/>}</div>
                <Input data-testid={`aspek-${a}`} type="number" min={1} max={100} className="w-20" value={nilai[a] ?? ""} onChange={(e) => setNilai({ ...nilai, [a]: e.target.value })}/>
              </div>
            ))}
          </div>
        </div>
      ))}
      {santriId && <>
        <div className="space-y-1.5"><Label>Catatan untuk wali santri</Label><Textarea data-testid="evaluasi-catatan" rows={3} value={catatan} onChange={(e) => setCatatan(e.target.value)}/></div>
        <Button data-testid="evaluasi-save" onClick={save} className="bg-emerald-700 hover:bg-emerald-800"><Save className="w-4 h-4 mr-1"/> Simpan Evaluasi</Button>
        {riwayat.length > 0 && <div className="text-xs text-slate-500">Riwayat periode: {riwayat.map((r) => <Badge key={r.id} variant="outline" className="mr-1">{r.periode}</Badge>)}</div>}
      </>}
    </CardContent></Card>
  );
}

export default function EvaluasiPage() {
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Pengasuhan Santri" title="Evaluasi Sikap & Aktivitas" desc="Pembentukan karakter santri selama 24 jam di asrama."/>
      <Tabs defaultValue="sikap" className="space-y-4">
        <TabsList className="bg-white border border-slate-200 p-1 rounded-xl flex-wrap h-auto">
          <TabsTrigger value="sikap" data-testid="tab-sikap">Evaluasi Sikap</TabsTrigger>
          <TabsTrigger value="aktivitas" data-testid="tab-aktivitas">Aktivitas Keseharian</TabsTrigger>
          <TabsTrigger value="absensi" data-testid="tab-absensi-asrama">Absensi Asrama</TabsTrigger>
        </TabsList>
        <TabsContent value="sikap"><EvaluasiForm/></TabsContent>
        <TabsContent value="aktivitas"><RecordsTable kind="aktivitas" title="Aktivitas Keseharian"/></TabsContent>
        <TabsContent value="absensi"><AbsensiTab jenis="asrama"/></TabsContent>
      </Tabs>
    </div>
  );
}
