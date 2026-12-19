import { useState } from "react";
import { api, formatErr } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription } from "@/components/ui/dialog";
import { toast } from "sonner";
import { KeyRound, Copy } from "lucide-react";

export const KodeTautanButton = ({ santri }) => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);

  const generate = async () => {
    setLoading(true);
    try {
      const res = await api.post(`/santri/${santri.id}/kode-tautan`);
      setData(res.data);
    } catch (err) { toast.error(formatErr(err)); }
    finally { setLoading(false); }
  };

  const copy = async () => {
    try { await navigator.clipboard.writeText(data.kode_tautan); toast.success("Kode disalin"); }
    catch { toast.error("Gagal menyalin, salin manual"); }
  };

  return (
    <>
      <Button data-testid={`kode-tautan-btn-${santri.nis}`} variant="outline" size="sm" onClick={generate} disabled={loading}>
        <KeyRound className="w-3.5 h-3.5 mr-1"/> {loading ? "..." : "Kode Tautan"}
      </Button>
      <Dialog open={!!data} onOpenChange={(o) => !o && setData(null)}>
        <DialogContent data-testid="kode-tautan-dialog">
          <DialogHeader>
            <DialogTitle>Kode Tautan Wali · {santri.nama}</DialogTitle>
            <DialogDescription>Berikan kode ini hanya kepada wali yang sah. Kode sekali pakai, berlaku 30 hari, dan kode lama otomatis tidak berlaku.</DialogDescription>
          </DialogHeader>
          {data && (
            <div className="space-y-3">
              <div data-testid="kode-tautan-value" className="font-mono text-2xl font-bold tracking-widest text-center text-emerald-800 bg-emerald-50 rounded-xl py-4 select-all">{data.kode_tautan}</div>
              <div className="text-xs text-slate-500 text-center">Berlaku sampai {new Date(data.berlaku_sampai).toLocaleDateString("id-ID", { dateStyle: "long" })}</div>
              <Button data-testid="kode-tautan-copy" onClick={copy} className="w-full bg-emerald-700 hover:bg-emerald-800 rounded-full"><Copy className="w-4 h-4 mr-2"/> Salin Kode</Button>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </>
  );
};
