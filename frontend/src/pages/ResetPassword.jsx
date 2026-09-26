import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import PublicLayout from "@/components/PublicLayout";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Button } from "@/components/ui/button";
import { InputOTP, InputOTPGroup, InputOTPSlot } from "@/components/ui/input-otp";
import { api, formatErr } from "@/lib/api";
import { toast } from "sonner";
import { KeyRound, ArrowLeft } from "lucide-react";

export default function ResetPassword() {
  const nav = useNavigate();
  const [step, setStep] = useState(1);
  const [email, setEmail] = useState("");
  const [demoOtp, setDemoOtp] = useState("");
  const [otp, setOtp] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);

  const requestOtp = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      const { data } = await api.post("/auth/forgot-password", { email });
      if (data.demo_otp) setDemoOtp(data.demo_otp);
      toast.success(data.message);
      setStep(2);
    } catch (err) { toast.error(formatErr(err)); }
    finally { setLoading(false); }
  };

  const submitReset = async (e) => {
    e.preventDefault();
    if (otp.length !== 6) return;
    setLoading(true);
    try {
      await api.post("/auth/reset-password", { email, otp, password_baru: password });
      toast.success("Kata sandi berhasil diubah. Silakan login.");
      nav("/login");
    } catch (err) { toast.error(formatErr(err)); }
    finally { setLoading(false); }
  };

  return (
    <PublicLayout>
      <div className="max-w-md mx-auto px-6 py-16">
        <div className="text-center mb-8">
          <div className="w-14 h-14 rounded-2xl bg-emerald-700 grid place-items-center mx-auto text-white"><KeyRound className="w-6 h-6"/></div>
          <h1 className="font-display text-3xl font-bold text-slate-900 mt-5">Reset Kata Sandi</h1>
          <p className="text-sm text-slate-500 mt-2">Masukkan email terdaftar—OTP akan dikirim ke WhatsApp.</p>
        </div>
        <Card className="rounded-2xl">
          <CardContent className="p-6">
            {step === 1 && (
              <form onSubmit={requestOtp} className="space-y-4">
                <div className="space-y-1.5">
                  <Label>Email</Label>
                  <Input data-testid="reset-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="anda@email.com" />
                </div>
                <Button data-testid="reset-request-otp" disabled={loading} type="submit" className="w-full bg-emerald-700 hover:bg-emerald-800 rounded-full h-11">
                  {loading ? "Mengirim..." : "Kirim Kode OTP"}
                </Button>
              </form>
            )}
            {step === 2 && (
              <form onSubmit={submitReset} className="space-y-4">
                {demoOtp && <p className="text-xs text-emerald-700 bg-emerald-50 px-3 py-2 rounded-lg text-center">Mode Demo · OTP: <b>{demoOtp}</b></p>}
                <div className="space-y-1.5 text-center">
                  <Label className="block text-center">Kode OTP</Label>
                  <div className="flex justify-center">
                    <InputOTP maxLength={6} value={otp} onChange={setOtp} data-testid="reset-otp-input">
                      <InputOTPGroup>
                        {[0,1,2,3,4,5].map(i => <InputOTPSlot key={i} index={i}/>)}
                      </InputOTPGroup>
                    </InputOTP>
                  </div>
                </div>
                <div className="space-y-1.5">
                  <Label>Kata Sandi Baru</Label>
                  <Input data-testid="reset-password-new" type="password" required minLength={6} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="min. 6 karakter" />
                </div>
                <Button data-testid="reset-submit" disabled={loading || otp.length !== 6} type="submit" className="w-full bg-emerald-700 hover:bg-emerald-800 rounded-full h-11">
                  {loading ? "Memproses..." : "Ubah Kata Sandi"}
                </Button>
              </form>
            )}
            <Link to="/login" className="mt-5 inline-flex items-center gap-1 text-sm text-slate-500 hover:text-emerald-700" data-testid="reset-back-login">
              <ArrowLeft className="w-3.5 h-3.5"/> Kembali ke Masuk
            </Link>
          </CardContent>
        </Card>
      </div>
    </PublicLayout>
  );
}
