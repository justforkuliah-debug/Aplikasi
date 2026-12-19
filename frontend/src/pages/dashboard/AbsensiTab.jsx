import { useEffect, useState, useMemo, useRef } from "react";
import { api, API_BASE, formatErr } from "@/lib/api";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { toast } from "sonner";
import { CheckCircle2, Save, Download, Upload as UploadIcon } from "lucide-react";

const STATUSES = [
  { value: "hadir", label: "Hadir", color: "bg-emerald-100 text-emerald-800 border-emerald-200" },
  { value: "izin", label: "Izin", color: "bg-blue-100 text-blue-800 border-blue-200" },
  { value: "sakit", label: "Sakit", color: "bg-amber-100 text-amber-800 border-amber-200" },
  { value: "alpa", label: "Alpa", color: "bg-red-100 text-red-800 border-red-200" },
];

export default function AbsensiTab({ jenis = "kelas" }) {
  const [santri, setSantri] = useState([]);
  const [tanggal, setTanggal] = useState(new Date().toISOString().slice(0, 10));
  const [semester, setSemester] = useState("Ganjil 2024/2025");
  const [rows, setRows] = useState({});
  const [saving, setSaving] = useState(false);
  const excelInput = useRef();

  const downloadTemplate = () => {
    const token = localStorage.getItem("token");
    fetch(`${API_BASE}/absensi/template?jenis=${jenis}`, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => r.blob()).then((b) => {
        const url = URL.createObjectURL(b);
        const a = document.createElement("a"); a.href = url; a.download = "template_absensi.xlsx"; a.click();
      });
  };
  const uploadExcel = async (e) => {
    const f = e.target.files[0]; if (!f) return;
    const fd = new FormData(); fd.append("file", f);
    try {
      const { data } = await api.post("/absensi/upload", fd, { params: { jenis } });
      toast.success(`Absensi Excel diproses: ${data.diproses} baris`);
      if (data.errors?.length) toast.warning(`${data.dilewati} baris dilewati`, { description: data.errors.slice(0, 5).join(" · ") + (data.errors.length > 5 ? ` · +${data.errors.length - 5} lainnya` : ""), duration: 10000 });
      setReloadKey((k) => k + 1);
    } catch (err) { toast.error(formatErr(err)); }
    e.target.value = "";
  };

  const [reloadKey, setReloadKey] = useState(0);
  useEffect(() => {
    api.get("/santri").then((r) => {
      setSantri(r.data);
      const initial = {};
      r.data.forEach((s) => { initial[s.id] = { status: "hadir", catatan: "" }; });
      setRows(initial);
    });
  }, []);

  // Load existing absensi for the date
  useEffect(() => {
    if (!tanggal) return;
    api.get(`/absensi/lembaga/tanggal/${tanggal}`, { params: { jenis } }).then((r) => {
      const map = {};
      r.data.forEach((a) => { map[a.santri_id] = { status: a.status, catatan: a.catatan || "" }; });
      setRows((prev) => {
        const merged = { ...prev };
        Object.keys(map).forEach((k) => { merged[k] = map[k]; });
        return merged;
      });
    }).catch(() => {});
  }, [tanggal, reloadKey, jenis]);

  const setStatus = (id, status) => setRows((prev) => ({ ...prev, [id]: { ...prev[id], status } }));
  const setCatatan = (id, catatan) => setRows((prev) => ({ ...prev, [id]: { ...prev[id], catatan } }));

  const counts = useMemo(() => {
    const c = { hadir: 0, izin: 0, sakit: 0, alpa: 0 };
    Object.values(rows).forEach((r) => { if (r?.status && c[r.status] !== undefined) c[r.status] += 1; });
    return c;
  }, [rows]);

  const submit = async () => {
    setSaving(true);
    try {
      const payload = {
        tanggal, semester,
        rows: santri.map((s) => ({ santri_id: s.id, status: rows[s.id]?.status || "hadir", catatan: rows[s.id]?.catatan || "" })),
      };
      const { data } = await api.post("/absensi/batch", payload, { params: { jenis } });
      toast.success(`Absensi tersimpan · ${data.diproses} baris`);
    } catch (err) { toast.error(formatErr(err)); }
    finally { setSaving(false); }
  };

  return (
    <Card className="rounded-2xl">
      <CardContent className="p-6">
        <div className="flex items-center justify-between mb-5 flex-wrap gap-3">
          <div>
            <h3 className="font-display text-xl font-semibold text-slate-900">Absensi Harian</h3>
            <p className="text-sm text-slate-500">Catat kehadiran santri lembaga Anda. Data ini akan direkap otomatis di rapor.</p>
          </div>
          <div className="flex gap-2 flex-wrap">
            <Button data-testid="absensi-template" variant="outline" onClick={downloadTemplate}><Download className="w-4 h-4 mr-2"/> Template Excel</Button>
            <Button data-testid="absensi-upload-excel" variant="outline" onClick={() => excelInput.current.click()}><UploadIcon className="w-4 h-4 mr-2"/> Unggah Excel</Button>
            <input ref={excelInput} type="file" accept=".xlsx,.xls" hidden onChange={uploadExcel}/>
            <Button data-testid="absensi-simpan" onClick={submit} disabled={saving} className="bg-emerald-700 hover:bg-emerald-800">
              <Save className="w-4 h-4 mr-2"/> {saving ? "Menyimpan..." : "Simpan Absensi"}
            </Button>
          </div>
        </div>

        <div className="grid md:grid-cols-3 gap-3 mb-5">
          <div className="space-y-1"><Label>Tanggal</Label>
            <Input data-testid="absensi-tanggal" type="date" value={tanggal} onChange={(e) => setTanggal(e.target.value)}/>
          </div>
          <div className="space-y-1"><Label>Semester</Label>
            <Input data-testid="absensi-semester" value={semester} onChange={(e) => setSemester(e.target.value)}/>
          </div>
          <div className="grid grid-cols-4 gap-2 self-end">
            {STATUSES.map((s) => (
              <div key={s.value} className={`text-center rounded-lg px-2 py-1.5 text-xs font-semibold border ${s.color}`}>
                <div className="text-lg font-bold" data-testid={`absensi-count-${s.value}`}>{counts[s.value]}</div>
                <div className="text-[10px] uppercase tracking-wider">{s.label}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="space-y-2">
          {santri.map((s) => (
            <div key={s.id} data-testid={`absensi-row-${s.nis}`} className="flex items-center gap-3 p-3 rounded-xl border border-slate-200 hover:border-emerald-200 transition">
              <div className="flex-1 min-w-[180px]">
                <div className="font-medium text-slate-900">{s.nama}</div>
                <div className="text-xs text-slate-500 font-mono">{s.nis} · {s.kelas}</div>
              </div>
              <Select value={rows[s.id]?.status || "hadir"} onValueChange={(v) => setStatus(s.id, v)}>
                <SelectTrigger data-testid={`absensi-status-${s.nis}`} className="w-[140px]"><SelectValue/></SelectTrigger>
                <SelectContent>
                  {STATUSES.map((st) => <SelectItem key={st.value} value={st.value}>{st.label}</SelectItem>)}
                </SelectContent>
              </Select>
              <Input placeholder="Catatan (opsional)" value={rows[s.id]?.catatan || ""} onChange={(e) => setCatatan(s.id, e.target.value)} className="max-w-[220px]"/>
            </div>
          ))}
          {santri.length === 0 && <div className="text-center text-slate-500 py-8">Belum ada santri terdaftar</div>}
        </div>
        {santri.length > 0 && (
          <div className="mt-5 flex items-center gap-2 text-sm text-emerald-700">
            <CheckCircle2 className="w-4 h-4"/> Setelan default: semua Hadir. Ubah status yang perlu.
          </div>
        )}
      </CardContent>
    </Card>
  );
}
