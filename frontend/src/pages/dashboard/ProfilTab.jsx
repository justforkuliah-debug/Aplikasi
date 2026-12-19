import { useEffect, useRef, useState } from "react";
import { api, formatErr } from "@/lib/api";
import { refreshProfilCache } from "@/lib/useProfil";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import RichTextEditor from "@/components/RichTextEditor";
import { toast } from "sonner";
import { Save, Upload, Trash2 } from "lucide-react";

function ProfilForm() {
  const [f, setF] = useState(null);
  const [saving, setSaving] = useState(false);
  useEffect(() => { api.get("/profil").then((r) => setF({ ...r.data, misiText: r.data.misi.join("\n") })); }, []);
  if (!f) return null;
  const set = (k, v) => setF((p) => ({ ...p, [k]: v }));
  const save = async (e) => {
    e.preventDefault(); setSaving(true);
    try {
      const { data } = await api.put("/profil", { alamat: f.alamat, email: f.email, whatsapp: f.whatsapp, sejarah: f.sejarah, visi: f.visi, misi: f.misiText.split("\n") });
      refreshProfilCache(data);
      toast.success("Profil pondok disimpan");
    } catch (err) { toast.error(formatErr(err)); } finally { setSaving(false); }
  };
  return (
    <Card className="rounded-2xl"><CardContent className="p-6">
      <h3 className="font-display text-lg font-semibold text-slate-900 mb-4">Kontak & Profil</h3>
      <form onSubmit={save} className="space-y-4">
        <div className="space-y-1.5"><Label>Alamat</Label><Textarea data-testid="profil-alamat-input" rows={2} value={f.alamat} onChange={(e) => set("alamat", e.target.value)}/></div>
        <div className="grid md:grid-cols-2 gap-4">
          <div className="space-y-1.5"><Label>Email</Label><Input data-testid="profil-email-input" type="email" placeholder="info@..." value={f.email} onChange={(e) => set("email", e.target.value)}/></div>
          <div className="space-y-1.5"><Label>Nomor WhatsApp</Label><Input data-testid="profil-wa-input" placeholder="08xx-xxxx-xxxx" value={f.whatsapp} onChange={(e) => set("whatsapp", e.target.value)}/></div>
        </div>
        <div className="space-y-1.5"><Label>Sejarah</Label><RichTextEditor value={f.sejarah} onChange={(v) => set("sejarah", v)} placeholder="Tulis sejarah pondok..."/></div>
        <div className="space-y-1.5"><Label>Visi</Label><Textarea data-testid="profil-visi-input" rows={2} value={f.visi} onChange={(e) => set("visi", e.target.value)}/></div>
        <div className="space-y-1.5"><Label>Misi (satu poin per baris)</Label><Textarea data-testid="profil-misi-input" rows={5} value={f.misiText} onChange={(e) => set("misiText", e.target.value)}/></div>
        <Button data-testid="profil-save-btn" disabled={saving} className="bg-emerald-700 hover:bg-emerald-800"><Save className="w-4 h-4 mr-2"/>{saving ? "Menyimpan..." : "Simpan Profil"}</Button>
      </form>
    </CardContent></Card>
  );
}

function GaleriAdmin() {
  const [items, setItems] = useState([]);
  const [judul, setJudul] = useState("");
  const [busy, setBusy] = useState(false);
  const fileRef = useRef();
  const load = () => api.get("/galeri").then((r) => setItems(r.data));
  useEffect(() => { load(); }, []);
  const upload = async (e) => {
    const file = e.target.files?.[0]; e.target.value = "";
    if (!file) return;
    const fd = new FormData(); fd.append("foto", file); fd.append("judul", judul);
    setBusy(true);
    try { await api.post("/galeri", fd); setJudul(""); toast.success("Foto ditambahkan"); load(); }
    catch (err) { toast.error(formatErr(err)); } finally { setBusy(false); }
  };
  const hapus = async (id) => {
    if (!window.confirm("Hapus foto ini dari galeri?")) return;
    try { await api.delete(`/galeri/${id}`); toast.success("Foto dihapus"); load(); }
    catch (err) { toast.error(formatErr(err)); }
  };
  return (
    <Card className="rounded-2xl"><CardContent className="p-6">
      <h3 className="font-display text-lg font-semibold text-slate-900 mb-4">Galeri Foto ({items.length})</h3>
      <div className="flex gap-2 flex-wrap mb-5">
        <Input data-testid="galeri-judul-input" placeholder="Keterangan foto (opsional)" value={judul} onChange={(e) => setJudul(e.target.value)} className="flex-1 min-w-[200px]"/>
        <Button data-testid="galeri-upload-btn" type="button" disabled={busy} onClick={() => fileRef.current?.click()} className="bg-emerald-700 hover:bg-emerald-800"><Upload className="w-4 h-4 mr-2"/>{busy ? "Mengunggah..." : "Unggah Foto"}</Button>
        <input ref={fileRef} data-testid="galeri-file-input" type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={upload}/>
      </div>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {items.map((g) => (
          <div key={g.id} className="relative group rounded-xl overflow-hidden border border-slate-200" data-testid={`admin-galeri-${g.id}`}>
            <img src={g.image_url} alt={g.judul} className="w-full h-32 object-cover"/>
            {g.judul && <div className="text-xs p-2 text-slate-600 truncate">{g.judul}</div>}
            <button onClick={() => hapus(g.id)} data-testid={`galeri-delete-${g.id}`} className="absolute top-2 right-2 bg-white/90 rounded-full p-1.5 text-red-600 md:opacity-0 md:group-hover:opacity-100 transition-opacity"><Trash2 className="w-4 h-4"/></button>
          </div>
        ))}
      </div>
    </CardContent></Card>
  );
}

export default function ProfilTab() {
  return <div className="space-y-6"><ProfilForm/><GaleriAdmin/></div>;
}
