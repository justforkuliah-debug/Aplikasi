import { useState } from "react";
import PublicLayout from "@/components/PublicLayout";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { toast } from "sonner";
import { api, formatErr } from "@/lib/api";
import { CheckCircle2 } from "lucide-react";
import { KontakPondok } from "@/components/KontakPondok";

export default function Pendaftaran() {
  const [f, setF] = useState({
    nama_lengkap: "", nama_wali: "", no_hp_wali: "", asal_sekolah: "",
    jenjang: "SMP", tanggal_lahir: "", alamat: "", catatan: "",
  });
  const [done, setDone] = useState(false);
  const [loading, setLoading] = useState(false);
  const set = (k, v) => setF((s) => ({ ...s, [k]: v }));

  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      await api.post("/pendaftaran", f);
      setDone(true);
      toast.success("Pendaftaran terkirim");
    } catch (err) { toast.error(formatErr(err)); }
    finally { setLoading(false); }
  };

  if (done) {
    return (
      <PublicLayout>
        <div className="max-w-xl mx-auto px-6 py-20 text-center">
          <div className="w-16 h-16 rounded-full bg-emerald-100 grid place-items-center mx-auto"><CheckCircle2 className="w-8 h-8 text-emerald-700" /></div>
          <h1 className="font-display text-3xl font-bold text-slate-900 mt-6">Alhamdulillah!</h1>
          <p className="text-slate-600 mt-3">Pendaftaran Anda telah kami terima. Tim Pondok Pesantren Al-Jauhar Tungkaran akan menghubungi {f.no_hp_wali} dalam 1×24 jam.</p>
          <div className="mt-8 text-left inline-block"><KontakPondok/></div>
        </div>
      </PublicLayout>
    );
  }

  return (
    <PublicLayout>
      <div className="max-w-3xl mx-auto px-6 py-16">
        <div className="label-eyebrow mb-2">Formulir Online</div>
        <h1 className="font-display text-4xl md:text-5xl font-bold text-slate-900">Pendaftaran Santri Baru</h1>
        <p className="text-slate-600 mt-3">Isi data berikut dengan benar. Anda tidak perlu login untuk mendaftar.</p>
        <div className="mt-6 rounded-2xl bg-emerald-50 border border-emerald-100 p-5" data-testid="pendaftaran-kontak">
          <div className="text-sm font-semibold text-emerald-900 mb-2">Butuh bantuan? Hubungi pondok:</div>
          <KontakPondok/>
        </div>

        <Card className="mt-10 rounded-2xl">
          <CardContent className="p-6 md:p-8">
            <form onSubmit={submit} className="grid md:grid-cols-2 gap-5">
              <Field label="Nama Lengkap Calon Santri">
                <Input data-testid="pendaftaran-nama" required value={f.nama_lengkap} onChange={(e) => set("nama_lengkap", e.target.value)} />
              </Field>
              <Field label="Tanggal Lahir">
                <Input data-testid="pendaftaran-tgl-lahir" type="date" required value={f.tanggal_lahir} onChange={(e) => set("tanggal_lahir", e.target.value)} />
              </Field>
              <Field label="Asal Sekolah">
                <Input data-testid="pendaftaran-asal" required value={f.asal_sekolah} onChange={(e) => set("asal_sekolah", e.target.value)} />
              </Field>
              <Field label="Jenjang">
                <Select value={f.jenjang} onValueChange={(v) => set("jenjang", v)}>
                  <SelectTrigger data-testid="pendaftaran-jenjang"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="SD">SD</SelectItem>
                    <SelectItem value="SMP">SMP</SelectItem>
                    <SelectItem value="SMA">SMA / MA</SelectItem>
                  </SelectContent>
                </Select>
              </Field>
              <Field label="Nama Wali">
                <Input data-testid="pendaftaran-wali" required value={f.nama_wali} onChange={(e) => set("nama_wali", e.target.value)} />
              </Field>
              <Field label="No HP Wali (WA aktif)">
                <Input data-testid="pendaftaran-hp" required value={f.no_hp_wali} onChange={(e) => set("no_hp_wali", e.target.value)} />
              </Field>
              <div className="md:col-span-2">
                <Field label="Alamat Lengkap">
                  <Textarea data-testid="pendaftaran-alamat" required rows={3} value={f.alamat} onChange={(e) => set("alamat", e.target.value)} />
                </Field>
              </div>
              <div className="md:col-span-2">
                <Field label="Catatan (opsional)">
                  <Textarea data-testid="pendaftaran-catatan" rows={2} value={f.catatan} onChange={(e) => set("catatan", e.target.value)} />
                </Field>
              </div>
              <div className="md:col-span-2 flex justify-end">
                <Button data-testid="pendaftaran-submit" disabled={loading} type="submit" className="bg-emerald-700 hover:bg-emerald-800 rounded-full px-8 h-11">
                  {loading ? "Mengirim..." : "Kirim Pendaftaran"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      </div>
    </PublicLayout>
  );
}

function Field({ label, children }) {
  return (
    <div className="space-y-1.5">
      <Label className="text-sm text-slate-700">{label}</Label>
      {children}
    </div>
  );
}
