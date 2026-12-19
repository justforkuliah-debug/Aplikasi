import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import PublicLayout from "@/components/PublicLayout";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { api, formatErr } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { toast } from "sonner";
import { LogIn } from "lucide-react";

export default function Login() {
  const nav = useNavigate();
  const { login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const { data } = await api.post("/auth/login", { email, password });
      if (data.requires_otp) {
        if (data.otp_terkirim_via_wa) toast.info("Kode OTP telah dikirim ke WhatsApp Anda");
        else toast.warning(data.message);
        nav(`/verifikasi-otp?email=${encodeURIComponent(data.email)}`);
        return;
      }
      await login(data.token);
      toast.success("Selamat datang kembali");
      nav("/dashboard");
    } catch (err) { toast.error(formatErr(err)); }
    finally { setLoading(false); }
  };

  return (
    <PublicLayout>
      <div className="max-w-md mx-auto px-6 py-16">
        <div className="text-center mb-8">
          <div className="w-14 h-14 rounded-2xl bg-emerald-700 grid place-items-center mx-auto text-white"><LogIn className="w-6 h-6"/></div>
          <h1 className="font-display text-3xl font-bold text-slate-900 mt-5">Masuk ke Portal</h1>
          <p className="text-sm text-slate-500 mt-2">Admin, Lembaga, atau Wali Santri</p>
        </div>
        <Card className="rounded-2xl">
          <CardContent className="p-6">
            <form onSubmit={submit} className="space-y-4">
              <div className="space-y-1.5">
                <Label>Email</Label>
                <Input data-testid="login-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="anda@email.com" />
              </div>
              <div className="space-y-1.5">
                <Label>Kata Sandi</Label>
                <Input data-testid="login-password" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" />
              </div>
              <Button data-testid="login-submit" disabled={loading} type="submit" className="w-full bg-emerald-700 hover:bg-emerald-800 rounded-full h-11">
                {loading ? "Memproses..." : "Masuk"}
              </Button>
              <Link to="/reset-password" data-testid="login-forgot" className="block text-center text-sm text-emerald-700 font-medium hover:underline">Lupa kata sandi?</Link>
            </form>
            <p className="text-sm text-slate-500 text-center mt-5">
              Belum punya akun wali?{" "}
              <Link to="/register" className="text-emerald-700 font-semibold">Daftar di sini</Link>
            </p>
          </CardContent>
        </Card>
      </div>
    </PublicLayout>
  );
}
