import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import PublicLayout from "@/components/PublicLayout";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { api, formatErr } from "@/lib/api";
import { toast } from "sonner";
import { UserPlus } from "lucide-react";

export default function Register() {
  const nav = useNavigate();
  const [f, setF] = useState({ nama: "", email: "", no_hp: "", password: "" });
  const [loading, setLoading] = useState(false);
  const set = (k, v) => setF((s) => ({ ...s, [k]: v }));

  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const { data } = await api.post("/auth/register", f);
      if (data.otp_terkirim_via_wa) toast.success("Akun dibuat. Kode OTP dikirim ke WhatsApp Anda");
      else toast.warning(data.message);
      nav(`/verifikasi-otp?email=${encodeURIComponent(data.email)}`);
    } catch (err) { toast.error(formatErr(err)); }
    finally { setLoading(false); }
  };

  return (
    <PublicLayout>
      <div className="max-w-md mx-auto px-6 py-16">
        <div className="text-center mb-8">
          <div className="w-14 h-14 rounded-2xl bg-emerald-700 grid place-items-center mx-auto text-white"><UserPlus className="w-6 h-6"/></div>
          <h1 className="font-display text-3xl font-bold text-slate-900 mt-5">Daftar Akun Wali</h1>
          <p className="text-sm text-slate-500 mt-2">Tahap 1: Buat akun. Tahap 2: Tautkan dengan anak via kode tautan dari pesantren.</p>
        </div>
        <Card className="rounded-2xl">
          <CardContent className="p-6">
            <form onSubmit={submit} className="space-y-4">
              <div className="space-y-1.5"><Label>Nama Lengkap</Label>
                <Input data-testid="register-nama" required value={f.nama} onChange={(e) => set("nama", e.target.value)} /></div>
              <div className="space-y-1.5"><Label>Email</Label>
                <Input data-testid="register-email" type="email" required value={f.email} onChange={(e) => set("email", e.target.value)} /></div>
              <div className="space-y-1.5"><Label>No HP (WA aktif)</Label>
                <Input data-testid="register-hp" required value={f.no_hp} onChange={(e) => set("no_hp", e.target.value)} /></div>
              <div className="space-y-1.5"><Label>Kata Sandi</Label>
                <Input data-testid="register-password" type="password" required minLength={6} value={f.password} onChange={(e) => set("password", e.target.value)} /></div>
              <Button data-testid="register-submit" disabled={loading} type="submit" className="w-full bg-emerald-700 hover:bg-emerald-800 rounded-full h-11">
                {loading ? "Memproses..." : "Daftar & Kirim OTP"}
              </Button>
            </form>
            <p className="text-sm text-slate-500 text-center mt-5">
              Sudah punya akun? <Link to="/login" className="text-emerald-700 font-semibold">Masuk</Link>
            </p>
          </CardContent>
        </Card>
      </div>
    </PublicLayout>
  );
}
