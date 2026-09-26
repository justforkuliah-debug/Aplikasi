import { useState, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import PublicLayout from "@/components/PublicLayout";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { InputOTP, InputOTPGroup, InputOTPSlot } from "@/components/ui/input-otp";
import { api, formatErr } from "@/lib/api";
import { toast } from "sonner";
import { useAuth } from "@/context/AuthContext";
import { ShieldCheck } from "lucide-react";

export default function VerifyOtp() {
  const [params] = useSearchParams();
  const email = params.get("email") || "";
  const demo = params.get("demo") || "";
  const nav = useNavigate();
  const { login } = useAuth();
  const [otp, setOtp] = useState("");
  const [loading, setLoading] = useState(false);

  const submit = async (e) => {
    e?.preventDefault();
    if (otp.length !== 6) return;
    setLoading(true);
    try {
      const { data } = await api.post("/auth/verify-otp", { email, otp });
      await login(data.token);
      toast.success("Akun terverifikasi");
      nav("/dashboard");
    } catch (err) { toast.error(formatErr(err)); }
    finally { setLoading(false); }
  };

  useEffect(() => { if (otp.length === 6) submit(); /* auto submit */ // eslint-disable-next-line
  }, [otp]);

  const resend = async () => {
    try {
      const { data } = await api.post("/auth/resend-otp", { email });
      toast.success(`OTP baru: ${data.demo_otp}`);
    } catch (err) { toast.error(formatErr(err)); }
  };

  return (
    <PublicLayout>
      <div className="max-w-md mx-auto px-6 py-16">
        <div className="text-center mb-8">
          <div className="w-14 h-14 rounded-2xl bg-emerald-700 grid place-items-center mx-auto text-white"><ShieldCheck className="w-6 h-6"/></div>
          <h1 className="font-display text-3xl font-bold text-slate-900 mt-5">Verifikasi OTP</h1>
          <p className="text-sm text-slate-500 mt-2">Masukkan 6 digit kode yang dikirim ke<br/><span className="font-medium text-slate-700">{email}</span></p>
          {demo && <p className="mt-3 text-xs text-emerald-700 bg-emerald-50 inline-block px-3 py-1 rounded-full">Mode Demo · Kode OTP Anda: <b>{demo}</b></p>}
        </div>
        <Card className="rounded-2xl">
          <CardContent className="p-6">
            <form onSubmit={submit} className="space-y-5">
              <div className="flex justify-center">
                <InputOTP maxLength={6} value={otp} onChange={setOtp} data-testid="otp-input">
                  <InputOTPGroup>
                    {[0,1,2,3,4,5].map(i => <InputOTPSlot key={i} index={i} />)}
                  </InputOTPGroup>
                </InputOTP>
              </div>
              <Button data-testid="otp-submit" disabled={loading || otp.length !== 6} type="submit" className="w-full bg-emerald-700 hover:bg-emerald-800 rounded-full h-11">
                {loading ? "Memverifikasi..." : "Verifikasi"}
              </Button>
              <button type="button" onClick={resend} className="w-full text-sm text-emerald-700 font-medium" data-testid="otp-resend">
                Kirim ulang OTP
              </button>
            </form>
          </CardContent>
        </Card>
      </div>
    </PublicLayout>
  );
}
