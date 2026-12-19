import { useEffect, useMemo, useRef, useState } from "react";
import { api, formatErr, downloadFile } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { canWrite } from "@/lib/rbac";
import { PageHeader } from "@/components/PageHeader";
import { resetSantriCache } from "@/components/SantriSelect";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Avatar, AvatarImage, AvatarFallback } from "@/components/ui/avatar";
import { toast } from "sonner";
import { Plus, Pencil, Trash2, Upload, Download, Camera, Search } from "lucide-react";

const FIELDS = [["nis", "NIS"], ["nisn", "NISN"], ["nik", "NIK"], ["nama", "Nama Lengkap"], ["jenis_kelamin", "Jenis Kelamin (L/P)"],
  ["tempat_lahir", "Tempat Lahir"], ["tanggal_lahir", "Tanggal Lahir"], ["jenjang", "Jenjang"], ["kelas", "Kelas"], ["asrama", "Asrama"],
  ["nama_ayah", "Nama Ayah"], ["nama_ibu", "Nama Ibu"], ["no_hp_wali", "No. HP Wali"], ["alamat", "Alamat"]];
const empty = Object.fromEntries(FIELDS.map(([k]) => [k, k === "jenis_kelamin" ? "L" : ""]));

function SantriForm({ initial, onClose, onSaved }) {
  const [f, setF] = useState(initial.data);
  const save = async (e) => {
    e.preventDefault();
    try {
      if (initial.id) await api.put(`/santri/${initial.id}`, f); else await api.post("/santri", f);
      toast.success("Data santri disimpan"); onSaved();
    } catch (err) { toast.error(formatErr(err)); }
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto"><DialogHeader><DialogTitle>{initial.id ? "Ubah" : "Tambah"} Data Santri (EMIS)</DialogTitle></DialogHeader>
        <form onSubmit={save} className="grid sm:grid-cols-2 gap-3">
          {FIELDS.map(([k, l]) => (
            <div key={k} className={`space-y-1 ${k === "alamat" ? "sm:col-span-2" : ""}`}><Label className="text-xs">{l}</Label>
              <Input data-testid={`santri-${k}`} type={k === "tanggal_lahir" ? "date" : "text"} required={["nis", "nama"].includes(k)} value={f[k] || ""} onChange={(e) => setF({ ...f, [k]: e.target.value })}/></div>
          ))}
          <Button data-testid="santri-save" className="sm:col-span-2 bg-emerald-700 hover:bg-emerald-800">Simpan</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export default function SantriPage() {
  const { user } = useAuth();
  const writable = canWrite(user, "santri");
  const [items, setItems] = useState([]);
  const [q, setQ] = useState("");
  const [edit, setEdit] = useState(null);
  const fileRef = useRef(); const fotoRef = useRef(); const [fotoFor, setFotoFor] = useState(null);
  const load = () => api.get("/santri").then((r) => { setItems(r.data); resetSantriCache(); });
  useEffect(() => { load(); }, []);
  const shown = useMemo(() => items.filter((s) => `${s.nama} ${s.nis} ${s.kelas} ${s.asrama}`.toLowerCase().includes(q.toLowerCase())), [items, q]);
  const cols = writable ? ["nis", "nisn", "nama", "kelas", "asrama", "jenjang"] : ["nis", "nama", "kelas", "asrama"];

  const uploadExcel = async (e) => {
    const file = e.target.files[0]; e.target.value = ""; if (!file) return;
    const fd = new FormData(); fd.append("file", file);
    try { const { data } = await api.post("/santri/upload", fd); toast.success(`${data.inserted} baru, ${data.updated} diperbarui`); load(); } catch (err) { toast.error(formatErr(err)); }
  };
  const uploadFoto = async (e) => {
    const file = e.target.files[0]; e.target.value = ""; if (!file || !fotoFor) return;
    const fd = new FormData(); fd.append("file", file);
    try { await api.post(`/santri/${fotoFor}/foto`, fd); toast.success("Foto diperbarui"); load(); } catch (err) { toast.error(formatErr(err)); }
  };
  const hapus = async (s) => {
    if (!window.confirm(`Hapus ${s.nama}?`)) return;
    try { await api.delete(`/santri/${s.id}`); toast.success("Santri dihapus"); load(); } catch (err) { toast.error(formatErr(err)); }
  };

  return (
    <div className="space-y-6">
      <PageHeader eyebrow={writable ? "KMI" : "Hanya lihat"} title="Data Santri"
        desc={writable ? "Biodata induk & data EMIS. Perubahan tercatat di audit log." : "Identitas dasar santri (nama, kelas, asrama, foto, nomor induk). Data dikelola oleh KMI."}>
        {writable && <>
          <Button variant="outline" data-testid="santri-template" onClick={() => downloadFile("/santri/template", "template_santri.xlsx")}><Download className="w-4 h-4 mr-1"/> Template</Button>
          <Button variant="outline" data-testid="santri-upload" onClick={() => fileRef.current.click()}><Upload className="w-4 h-4 mr-1"/> Impor Excel</Button>
          <Button data-testid="santri-add" className="bg-emerald-700 hover:bg-emerald-800" onClick={() => setEdit({ data: empty })}><Plus className="w-4 h-4 mr-1"/> Tambah Santri</Button>
          <input ref={fileRef} type="file" accept=".xlsx,.xls" hidden onChange={uploadExcel}/>
          <input ref={fotoRef} type="file" accept="image/*" hidden onChange={uploadFoto}/>
        </>}
      </PageHeader>
      <Card className="rounded-2xl"><CardContent className="p-6 space-y-4">
        <div className="relative max-w-sm"><Search className="w-4 h-4 absolute left-3 top-3 text-slate-400"/><Input data-testid="santri-search" className="pl-9" placeholder="Cari nama, NIS, kelas, asrama…" value={q} onChange={(e) => setQ(e.target.value)}/></div>
        <div className="overflow-x-auto"><table className="w-full text-sm" data-testid="santri-table">
          <thead><tr className="text-left text-slate-500 border-b"><th className="py-2 pr-3">Foto</th>{cols.map((c) => <th key={c} className="py-2 pr-3 uppercase text-xs">{c}</th>)}{writable && <th/>}</tr></thead>
          <tbody>{shown.map((s) => (
            <tr key={s.id} className="border-b last:border-0" data-testid={`santri-row-${s.nis}`}>
              <td className="py-2 pr-3"><Avatar className="w-9 h-9"><AvatarImage src={s.foto_url}/><AvatarFallback>{s.nama?.[0]}</AvatarFallback></Avatar></td>
              {cols.map((c) => <td key={c} className="py-2 pr-3">{s[c] || "-"}</td>)}
              {writable && <td className="py-2 whitespace-nowrap">
                <Button size="icon" variant="ghost" data-testid={`santri-foto-${s.nis}`} onClick={() => { setFotoFor(s.id); fotoRef.current.click(); }}><Camera className="w-4 h-4"/></Button>
                <Button size="icon" variant="ghost" data-testid={`santri-edit-${s.nis}`} onClick={() => setEdit({ id: s.id, data: { ...empty, ...Object.fromEntries(FIELDS.map(([k]) => [k, s[k] || (k === "jenis_kelamin" ? "L" : "")])) } })}><Pencil className="w-4 h-4"/></Button>
                <Button size="icon" variant="ghost" className="text-red-600" data-testid={`santri-delete-${s.nis}`} onClick={() => hapus(s)}><Trash2 className="w-4 h-4"/></Button>
              </td>}
            </tr>))}
          </tbody></table></div>
      </CardContent></Card>
      {edit && <SantriForm initial={edit} onClose={() => setEdit(null)} onSaved={() => { setEdit(null); load(); }}/>}
    </div>
  );
}
