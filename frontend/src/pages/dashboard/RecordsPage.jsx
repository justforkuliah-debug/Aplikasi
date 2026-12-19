import { useEffect, useState } from "react";
import { api, formatErr } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { canWrite } from "@/lib/rbac";
import { PageHeader } from "@/components/PageHeader";
import { SantriSelect } from "@/components/SantriSelect";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { toast } from "sonner";
import { Plus, Pencil, Trash2 } from "lucide-react";

const today = () => new Date().toISOString().slice(0, 10);
const BAHASA = ["arab", "inggris"];
export const KINDS = {
  pelanggaran: { module: "pelanggaran", santri: true, fields: [["tanggal", "Tanggal", "date"], ["kategori", "Kategori", ["ringan", "sedang", "berat"]], ["deskripsi", "Pelanggaran", "textarea"], ["tindakan", "Tindakan / Pembinaan", "text"]] },
  aktivitas: { module: "evaluasi", santri: true, fields: [["tanggal", "Tanggal", "date"], ["kegiatan", "Aktivitas", "text"], ["catatan", "Catatan", "textarea"]] },
  pelanggaran_bahasa: { module: "bahasa", santri: true, fields: [["tanggal", "Tanggal", "date"], ["bahasa", "Bahasa", BAHASA], ["deskripsi", "Pelanggaran", "textarea"], ["tindakan", "Tindakan", "text"]] },
  evaluasi_bahasa: { module: "bahasa", santri: true, fields: [["periode", "Periode", "text"], ["bahasa", "Bahasa", BAHASA], ["nilai", "Nilai Disiplin (0–100)", "number"], ["catatan", "Catatan", "textarea"]] },
  prestasi_bahasa: { module: "bahasa", santri: true, fields: [["tanggal", "Tanggal", "date"], ["bahasa", "Bahasa", BAHASA], ["judul", "Prestasi", "text"], ["tingkat", "Tingkat", "text"]] },
  pembangunan: { module: "pembangunan", santri: false, fields: [["nama", "Nama Program", "text"], ["deskripsi", "Rencana / Deskripsi", "textarea"], ["anggaran", "Anggaran (Rp)", "number"], ["realisasi", "Realisasi (Rp)", "number"], ["progres", "Progres (%)", "number"], ["status", "Status", ["rencana", "berjalan", "selesai"]], ["target_selesai", "Target Selesai", "date"]] },
  administrasi: { module: "pembangunan", santri: false, fields: [["tanggal", "Tanggal", "date"], ["judul", "Judul", "text"], ["kategori", "Kategori", ["surat_masuk", "surat_keluar", "inventaris", "lainnya"]], ["keterangan", "Keterangan", "textarea"]] },
};

const fmt = (k, v) => (["anggaran", "realisasi"].includes(k) ? `Rp ${Number(v || 0).toLocaleString("id-ID")}` : k === "progres" ? `${v}%` : String(v ?? "").replace("_", " "));
const blank = (fields) => Object.fromEntries(fields.map(([n, , t]) => [n, t === "date" ? today() : Array.isArray(t) ? t[0] : ""]));

function Field({ f, value, onChange }) {
  const [name, label, type] = f;
  const id = `field-${name}`;
  if (Array.isArray(type)) return (
    <div className="space-y-1.5"><Label>{label}</Label>
      <select data-testid={id} value={value} onChange={(e) => onChange(e.target.value)} className="w-full h-10 rounded-md border border-slate-200 px-3 text-sm bg-white capitalize">
        {type.map((o) => <option key={o} value={o}>{o.replace("_", " ")}</option>)}
      </select></div>);
  if (type === "textarea") return <div className="space-y-1.5"><Label>{label}</Label><Textarea data-testid={id} rows={3} value={value} onChange={(e) => onChange(e.target.value)}/></div>;
  return <div className="space-y-1.5"><Label>{label}</Label><Input data-testid={id} type={type} value={value} onChange={(e) => onChange(e.target.value)}/></div>;
}

export function RecordsTable({ kind, title }) {
  const { user } = useAuth();
  const cfg = KINDS[kind];
  const writable = canWrite(user, cfg.module);
  const [santriId, setSantriId] = useState("");
  const [items, setItems] = useState([]);
  const [edit, setEdit] = useState(null);
  const load = () => api.get(`/records/${kind}`, { params: santriId ? { santri_id: santriId } : {} }).then((r) => setItems(r.data)).catch((e) => toast.error(formatErr(e)));
  useEffect(() => { load(); }, [kind, santriId]); // eslint-disable-line react-hooks/exhaustive-deps
  const save = async () => {
    try {
      const body = { santri_id: edit.santri_id || santriId || null, data: edit.data };
      if (edit.id) await api.put(`/records/${kind}/${edit.id}`, body); else await api.post(`/records/${kind}`, body);
      toast.success("Data disimpan"); setEdit(null); load();
    } catch (e) { toast.error(formatErr(e)); }
  };
  const hapus = async (id) => {
    if (!window.confirm("Hapus data ini?")) return;
    try { await api.delete(`/records/${kind}/${id}`); toast.success("Data dihapus"); load(); } catch (e) { toast.error(formatErr(e)); }
  };
  return (
    <Card className="rounded-2xl"><CardContent className="p-6 space-y-4">
      <div className="flex flex-wrap items-end gap-3 justify-between">
        <h3 className="font-display text-lg font-semibold text-slate-900">{title}</h3>
        <div className="flex gap-2 flex-wrap items-end">
          {cfg.santri && <SantriSelect value={santriId} onChange={setSantriId} allowAll/>}
          {writable && <Button data-testid={`add-${kind}`} className="bg-emerald-700 hover:bg-emerald-800" disabled={cfg.santri && !santriId}
            onClick={() => setEdit({ data: blank(cfg.fields) })}><Plus className="w-4 h-4 mr-1"/> Tambah</Button>}
        </div>
      </div>
      {cfg.santri && writable && !santriId && <p className="text-xs text-slate-500">Pilih santri untuk menambah data.</p>}
      <div className="overflow-x-auto">
        <table className="w-full text-sm" data-testid={`table-${kind}`}>
          <thead><tr className="text-left text-slate-500 border-b">
            {cfg.santri && <th className="py-2 pr-3">Santri</th>}
            {cfg.fields.map(([n, l]) => <th key={n} className="py-2 pr-3">{l}</th>)}
            {writable && <th/>}
          </tr></thead>
          <tbody>
            {items.length === 0 && <tr><td colSpan={9} className="py-8 text-center text-slate-500">Belum ada data.</td></tr>}
            {items.map((it) => (
              <tr key={it.id} className="border-b last:border-0 align-top" data-testid={`row-${it.id}`}>
                {cfg.santri && <td className="py-2 pr-3 font-medium">{it.santri_nama}<div className="text-xs text-slate-400">{it.santri_kelas}</div></td>}
                {cfg.fields.map(([n, , t]) => <td key={n} className="py-2 pr-3 capitalize">{Array.isArray(t) ? <Badge variant="outline">{fmt(n, it[n])}</Badge> : fmt(n, it[n])}</td>)}
                {writable && <td className="py-2 whitespace-nowrap">
                  <Button size="icon" variant="ghost" data-testid={`edit-${it.id}`} onClick={() => setEdit({ id: it.id, santri_id: it.santri_id, data: Object.fromEntries(cfg.fields.map(([n]) => [n, it[n] ?? ""])) })}><Pencil className="w-4 h-4"/></Button>
                  <Button size="icon" variant="ghost" className="text-red-600" data-testid={`delete-${it.id}`} onClick={() => hapus(it.id)}><Trash2 className="w-4 h-4"/></Button>
                </td>}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <Dialog open={!!edit} onOpenChange={(o) => !o && setEdit(null)}>
        <DialogContent className="max-w-lg"><DialogHeader><DialogTitle>{edit?.id ? "Ubah" : "Tambah"} {title}</DialogTitle></DialogHeader>
          {edit && <div className="space-y-3">
            {cfg.fields.map((f) => <Field key={f[0]} f={f} value={edit.data[f[0]]} onChange={(v) => setEdit({ ...edit, data: { ...edit.data, [f[0]]: v } })}/>)}
            <Button data-testid="record-save" onClick={save} className="w-full bg-emerald-700 hover:bg-emerald-800">Simpan</Button>
          </div>}
        </DialogContent>
      </Dialog>
    </CardContent></Card>
  );
}

const TabbedPage = ({ eyebrow, title, desc, tabs }) => (
  <div className="space-y-6">
    <PageHeader eyebrow={eyebrow} title={title} desc={desc}/>
    <Tabs defaultValue={tabs[0][0]} className="space-y-4">
      <TabsList className="bg-white border border-slate-200 p-1 rounded-xl flex-wrap h-auto">
        {tabs.map(([k, l]) => <TabsTrigger key={k} value={k} data-testid={`tab-${k}`}>{l}</TabsTrigger>)}
      </TabsList>
      {tabs.map(([k, l]) => <TabsContent key={k} value={k}><RecordsTable kind={k} title={l}/></TabsContent>)}
    </Tabs>
  </div>
);

export const PelanggaranPage = () => (
  <div className="space-y-6">
    <PageHeader eyebrow="Pengasuhan Santri" title="Pelanggaran Santri" desc="Catatan pembinaan karakter santri di asrama. Wali santri melihat catatan anaknya sendiri."/>
    <RecordsTable kind="pelanggaran" title="Pelanggaran"/>
  </div>
);

export const BahasaPage = () => <TabbedPage eyebrow="Bagian Bahasa" title="Disiplin Bahasa" desc="Kedisiplinan berbahasa Arab & Inggris santri."
  tabs={[["pelanggaran_bahasa", "Pelanggaran Bahasa"], ["evaluasi_bahasa", "Evaluasi Disiplin"], ["prestasi_bahasa", "Prestasi Bahasa"]]}/>;

export const PembangunanPage = () => <TabbedPage eyebrow="Yayasan & Administrasi" title="Pembangunan & Administrasi" desc="Rencana, anggaran, dan progres pembangunan, serta arsip administrasi pondok."
  tabs={[["pembangunan", "Program Pembangunan"], ["administrasi", "Administrasi Pondok"]]}/>;
