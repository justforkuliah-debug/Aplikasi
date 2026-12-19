import { useEffect, useState } from "react";
import { api, formatErr } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { canWrite } from "@/lib/rbac";
import { PageHeader } from "@/components/PageHeader";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { toast } from "sonner";
import { UserPlus, KeyRound, Link2, Power, Trash2 } from "lucide-react";

const STAFF = [["kmi", "KMI"], ["pengasuhan", "Pengasuhan Santri"], ["yayasan", "Yayasan & Administrasi"], ["bahasa", "Bahasa"], ["super_admin", "Super Admin"]];

function SantriChecklist({ value, onChange }) {
  const [list, setList] = useState([]);
  useEffect(() => { api.get("/santri").then((r) => setList(r.data)); }, []);
  const toggle = (id) => onChange(value.includes(id) ? value.filter((x) => x !== id) : [...value, id]);
  return (
    <div className="max-h-48 overflow-y-auto border rounded-lg p-2 space-y-1" data-testid="santri-checklist">
      {list.map((s) => (
        <label key={s.id} className="flex items-center gap-2 text-sm px-2 py-1 rounded hover:bg-slate-50 cursor-pointer">
          <input type="checkbox" data-testid={`link-santri-${s.nis}`} checked={value.includes(s.id)} onChange={() => toggle(s.id)}/> {s.nama} <span className="text-slate-400">· {s.nis} · {s.kelas}</span>
        </label>
      ))}
    </div>
  );
}

function CreateDialog({ mode, onClose, onSaved }) {
  const [f, setF] = useState({ nama: "", email: "", no_hp: "", password: "", role: "kmi", santri_ids: [] });
  const save = async (e) => {
    e.preventDefault();
    try {
      if (mode === "wali") await api.post("/users/wali", { nama: f.nama, no_hp: f.no_hp, email: f.email || null, password: f.password, santri_ids: f.santri_ids });
      else await api.post("/users/staff", { nama: f.nama, email: f.email, role: f.role, password: f.password });
      toast.success("Akun dibuat"); onSaved();
    } catch (err) { toast.error(formatErr(err)); }
  };
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-lg"><DialogHeader><DialogTitle>{mode === "wali" ? "Buat Akun Wali Santri" : "Buat Akun Staf Lembaga"}</DialogTitle></DialogHeader>
        <form onSubmit={save} className="space-y-3">
          <div className="space-y-1"><Label>Nama</Label><Input data-testid="akun-nama" required value={f.nama} onChange={set("nama")}/></div>
          {mode === "wali" && <div className="space-y-1"><Label>Nomor HP (untuk login)</Label><Input data-testid="akun-hp" required value={f.no_hp} onChange={set("no_hp")} placeholder="08xxxxxxxxxx"/></div>}
          <div className="space-y-1"><Label>Email {mode === "wali" && "(opsional)"}</Label><Input data-testid="akun-email" type="email" required={mode !== "wali"} value={f.email} onChange={set("email")}/></div>
          {mode === "staf" && <div className="space-y-1"><Label>Role</Label>
            <select data-testid="akun-role" value={f.role} onChange={set("role")} className="w-full h-10 rounded-md border px-3 text-sm">{STAFF.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></div>}
          <div className="space-y-1"><Label>Kata Sandi Awal (min. 8)</Label><Input data-testid="akun-password" type="text" required minLength={8} value={f.password} onChange={set("password")}/></div>
          {mode === "wali" && <div className="space-y-1"><Label>Hubungkan dengan santri</Label><SantriChecklist value={f.santri_ids} onChange={(v) => setF({ ...f, santri_ids: v })}/></div>}
          <Button data-testid="akun-save" className="w-full bg-emerald-700 hover:bg-emerald-800">Simpan</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function ActionDialog({ target, kind, onClose, onSaved }) {
  const [pw, setPw] = useState("");
  const [ids, setIds] = useState((target.santri || []).map((s) => s.id));
  const save = async () => {
    try {
      if (kind === "pw") await api.post(`/users/${target.id}/reset-password`, { password_baru: pw });
      else await api.put(`/users/${target.id}/santri`, { santri_ids: ids });
      toast.success("Tersimpan"); onSaved();
    } catch (err) { toast.error(formatErr(err)); }
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent><DialogHeader><DialogTitle>{kind === "pw" ? "Reset Kata Sandi" : "Atur Relasi Santri"} · {target.nama}</DialogTitle></DialogHeader>
        {kind === "pw" ? <Input data-testid="reset-pw-input" placeholder="Kata sandi baru (min. 8)" value={pw} onChange={(e) => setPw(e.target.value)}/> : <SantriChecklist value={ids} onChange={setIds}/>}
        <Button data-testid="action-save" onClick={save} className="bg-emerald-700 hover:bg-emerald-800">Simpan</Button>
      </DialogContent>
    </Dialog>
  );
}

export default function AkunPage() {
  const { user } = useAuth();
  const isSuper = canWrite(user, "pengguna");
  const [items, setItems] = useState([]);
  const [create, setCreate] = useState(null);
  const [action, setAction] = useState(null);
  const load = () => api.get("/users").then((r) => setItems(r.data));
  useEffect(() => { load(); }, []);
  const toggle = async (u) => {
    try { await api.put(`/users/${u.id}/aktif`, { aktif: u.aktif === false }); load(); } catch (e) { toast.error(formatErr(e)); }
  };
  const hapus = async (u) => {
    if (!window.confirm(`Hapus akun ${u.nama}? Tindakan ini tidak bisa dibatalkan.`)) return;
    try { await api.delete(`/users/${u.id}`); toast.success("Akun dihapus"); load(); } catch (e) { toast.error(formatErr(e)); }
  };
  const changeRole = async (u, role) => {
    try { await api.put(`/users/${u.id}/role`, { role }); toast.success("Role diperbarui"); load(); } catch (e) { toast.error(formatErr(e)); }
  };
  return (
    <div className="space-y-6">
      <PageHeader eyebrow={isSuper ? "Super Admin" : "KMI"} title={isSuper ? "Akun & Hak Akses" : "Akun Wali Santri"} desc="Akun wali dibuat oleh pondok dan dihubungkan ke anaknya. Wali masuk dengan nomor HP atau NIS anak.">
        <Button data-testid="akun-add-wali" className="bg-emerald-700 hover:bg-emerald-800" onClick={() => setCreate("wali")}><UserPlus className="w-4 h-4 mr-1"/> Akun Wali</Button>
        {isSuper && <Button data-testid="akun-add-staf" variant="outline" onClick={() => setCreate("staf")}><UserPlus className="w-4 h-4 mr-1"/> Akun Staf</Button>}
      </PageHeader>
      <Card className="rounded-2xl"><CardContent className="p-6 overflow-x-auto">
        <table className="w-full text-sm" data-testid="akun-table">
          <thead><tr className="text-left text-slate-500 border-b"><th className="py-2 pr-3">Nama</th><th className="py-2 pr-3">Login</th><th className="py-2 pr-3">Role</th><th className="py-2 pr-3">Santri</th><th className="py-2 pr-3">Status</th><th/></tr></thead>
          <tbody>{items.map((u) => (
            <tr key={u.id} className="border-b last:border-0" data-testid={`akun-row-${u.id}`}>
              <td className="py-2 pr-3 font-medium">{u.nama}</td>
              <td className="py-2 pr-3 text-slate-600">{u.email || u.no_hp}</td>
              <td className="py-2 pr-3">{isSuper && u.role !== "wali_santri" && u.id !== user.id
                ? <select data-testid={`akun-role-${u.id}`} value={u.role} onChange={(e) => changeRole(u, e.target.value)} className="h-8 rounded border px-2 text-xs">{STAFF.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select>
                : <Badge variant="outline">{u.role_label}</Badge>}</td>
              <td className="py-2 pr-3 text-xs">{(u.santri || []).map((s) => s.nama).join(", ") || "-"}</td>
              <td className="py-2 pr-3">{u.aktif === false ? <Badge className="bg-slate-200 text-slate-700">Nonaktif</Badge> : <Badge className="bg-emerald-100 text-emerald-800">Aktif</Badge>}</td>
              <td className="py-2 whitespace-nowrap">
                {u.role === "wali_santri" && <Button size="icon" variant="ghost" title="Relasi santri" data-testid={`akun-link-${u.id}`} onClick={() => setAction({ target: u, kind: "link" })}><Link2 className="w-4 h-4"/></Button>}
                <Button size="icon" variant="ghost" title="Reset kata sandi" data-testid={`akun-reset-${u.id}`} onClick={() => setAction({ target: u, kind: "pw" })}><KeyRound className="w-4 h-4"/></Button>
                {u.id !== user.id && <Button size="icon" variant="ghost" title="Aktif/nonaktif" data-testid={`akun-toggle-${u.id}`} onClick={() => toggle(u)}><Power className="w-4 h-4"/></Button>}
                {isSuper && u.id !== user.id && <Button size="icon" variant="ghost" className="text-red-600" title="Hapus akun" data-testid={`akun-delete-${u.id}`} onClick={() => hapus(u)}><Trash2 className="w-4 h-4"/></Button>}
              </td>
            </tr>))}
          </tbody>
        </table>
      </CardContent></Card>
      {create && <CreateDialog mode={create} onClose={() => setCreate(null)} onSaved={() => { setCreate(null); load(); }}/>}
      {action && <ActionDialog {...action} onClose={() => setAction(null)} onSaved={() => { setAction(null); load(); }}/>}
    </div>
  );
}
