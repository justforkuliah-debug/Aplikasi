import { useState } from "react";
import { api, formatErr } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { toast } from "sonner";
import { Plus, Pencil, Trash2, Lock, Paperclip, FileEdit } from "lucide-react";
import { Panel, Empty, rpFull, tglId, useFetch } from "./shared";

const sel = "w-full h-10 rounded-md border border-slate-200 px-3 text-sm bg-white";
const today = () => new Date().toISOString().slice(0, 10);

function TxForm({ init, kategori, proyek, onClose, onSaved }) {
  const [f, setF] = useState(init);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const [file, setFile] = useState(null);
  const kats = kategori.filter((k) => k.tipe === f.tipe);
  const save = async (e) => {
    e.preventDefault();
    try {
      const body = { ...f, jumlah: Number(f.jumlah), proyek_id: f.proyek_id || null };
      const id = f.id || (await api.post("/keuangan/transaksi", body)).data.id;
      if (f.id) await api.put(`/keuangan/transaksi/${f.id}`, body);
      if (file) { const fd = new FormData(); fd.append("file", file); await api.post(`/keuangan/transaksi/${id}/lampiran`, fd); }
      toast.success("Transaksi disimpan"); onSaved();
    } catch (err) { toast.error(formatErr(err)); }
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-w-xl max-h-[92vh] overflow-y-auto"><DialogHeader><DialogTitle>{f.id ? "Ubah" : "Catat"} {f.tipe === "masuk" ? "Pemasukan" : "Pengeluaran"}</DialogTitle></DialogHeader>
        <form onSubmit={save} className="grid sm:grid-cols-2 gap-3">
          {!f.id && <div className="sm:col-span-2 flex gap-2">{["masuk", "keluar"].map((t) => (
            <button type="button" key={t} data-testid={`tx-tipe-${t}`} onClick={() => setF({ ...f, tipe: t, kategori_id: "" })}
              className={`flex-1 h-10 rounded-lg border text-sm font-medium ${f.tipe === t ? (t === "masuk" ? "bg-emerald-600 text-white border-emerald-600" : "bg-orange-600 text-white border-orange-600") : "bg-white text-slate-600"}`}>{t === "masuk" ? "Pemasukan" : "Pengeluaran"}</button>))}</div>}
          <div className="space-y-1"><Label className="text-xs">Tanggal</Label><Input data-testid="tx-tanggal" type="date" required value={f.tanggal} onChange={set("tanggal")}/></div>
          <div className="space-y-1"><Label className="text-xs">Kategori</Label><select data-testid="tx-kategori" required className={sel} value={f.kategori_id} onChange={set("kategori_id")}>
            <option value="">Pilih…</option>{kats.map((k) => <option key={k.id} value={k.id}>{k.nama}</option>)}</select></div>
          <div className="space-y-1"><Label className="text-xs">{f.tipe === "masuk" ? "Sumber" : "Penerima / Vendor"}</Label><Input data-testid="tx-pihak" value={f.pihak} onChange={set("pihak")}/></div>
          <div className="space-y-1"><Label className="text-xs">Jumlah (Rp)</Label><Input data-testid="tx-jumlah" type="number" min={1} required value={f.jumlah} onChange={set("jumlah")}/></div>
          <div className="space-y-1"><Label className="text-xs">Metode</Label><select data-testid="tx-metode" className={sel} value={f.metode} onChange={set("metode")}><option value="tunai">Tunai (Kas)</option><option value="transfer">Transfer (Bank)</option></select></div>
          <div className="space-y-1"><Label className="text-xs">Nomor Bukti</Label><Input data-testid="tx-bukti" value={f.nomor_bukti} onChange={set("nomor_bukti")}/></div>
          {f.tipe === "keluar" && <div className="space-y-1 sm:col-span-2"><Label className="text-xs">Kaitkan ke proyek pembangunan (opsional)</Label>
            <select data-testid="tx-proyek" className={sel} value={f.proyek_id || ""} onChange={set("proyek_id")}><option value="">— Tidak —</option>{proyek.map((p) => <option key={p.id} value={p.id}>{p.nama}</option>)}</select></div>}
          <div className="space-y-1 sm:col-span-2"><Label className="text-xs">Keterangan</Label><Input data-testid="tx-keterangan" value={f.keterangan} onChange={set("keterangan")}/></div>
          <div className="space-y-1 sm:col-span-2"><Label className="text-xs">Lampiran bukti (foto/PDF, maks. 5MB)</Label><Input data-testid="tx-lampiran" type="file" accept="image/jpeg,image/png,image/webp,application/pdf" onChange={(e) => setFile(e.target.files[0])}/></div>
          <Button data-testid="tx-save" className="sm:col-span-2 bg-emerald-700 hover:bg-emerald-800">Simpan</Button>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function Koreksi({ tx, onClose, onSaved }) {
  const [jumlah, setJumlah] = useState(tx.jumlah);
  const [ket, setKet] = useState("");
  const save = async () => {
    try { await api.post(`/keuangan/transaksi/${tx.id}/koreksi`, { jumlah_benar: Number(jumlah), keterangan: ket }); toast.success("Jurnal koreksi dicatat"); onSaved(); }
    catch (e) { toast.error(formatErr(e)); }
  };
  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}><DialogContent><DialogHeader><DialogTitle>Jurnal Koreksi</DialogTitle></DialogHeader>
      <p className="text-sm text-slate-600">Periode {tx.tanggal.slice(0, 7)} sudah ditutup. Koreksi dicatat sebagai transaksi selisih bertanggal hari ini.</p>
      <div className="text-sm">Tercatat: <b>{rpFull(tx.jumlah)}</b> · {tx.kategori_nama}</div>
      <div className="space-y-1"><Label className="text-xs">Jumlah yang benar</Label><Input data-testid="koreksi-jumlah" type="number" value={jumlah} onChange={(e) => setJumlah(e.target.value)}/></div>
      <div className="space-y-1"><Label className="text-xs">Alasan koreksi</Label><Input data-testid="koreksi-ket" value={ket} onChange={(e) => setKet(e.target.value)}/></div>
      <Button data-testid="koreksi-save" onClick={save} className="bg-emerald-700 hover:bg-emerald-800">Catat Koreksi</Button>
    </DialogContent></Dialog>
  );
}

export function KeuTransaksi({ filter, kategori }) {
  const [tipe, setTipe] = useState("");
  const [items, reload] = useFetch("/keuangan/transaksi", { ...filter, tipe }, [JSON.stringify(filter), tipe]);
  const [proyek] = useFetch("/records/pembangunan", {}, []);
  const [form, setForm] = useState(null);
  const [kor, setKor] = useState(null);
  const blank = { tipe: "masuk", tanggal: today(), kategori_id: "", pihak: "", jumlah: "", metode: "tunai", nomor_bukti: "", keterangan: "", proyek_id: "" };
  const hapus = async (t) => {
    if (!window.confirm(`Hapus transaksi ${t.kategori_nama} ${rpFull(t.jumlah)}?`)) return;
    try { await api.delete(`/keuangan/transaksi/${t.id}`); toast.success("Transaksi dihapus"); reload(); } catch (e) { toast.error(formatErr(e)); }
  };
  const totals = (items || []).reduce((a, t) => ({ ...a, [t.tipe]: a[t.tipe] + t.jumlah }), { masuk: 0, keluar: 0 });
  return (
    <Panel title="Buku Kas" sub="Pemasukan & pengeluaran pondok" testid="keu-transaksi"
      action={<Button data-testid="tx-add" className="bg-emerald-700 hover:bg-emerald-800" onClick={() => setForm(blank)}><Plus className="w-4 h-4 mr-1"/> Catat Transaksi</Button>}>
      <div className="flex flex-wrap gap-2 mb-4 items-center">
        {[["", "Semua"], ["masuk", "Pemasukan"], ["keluar", "Pengeluaran"]].map(([k, l]) => <button key={k} data-testid={`tx-filter-${k || "all"}`} onClick={() => setTipe(k)}
          className={`px-3 py-1.5 rounded-full text-sm border ${tipe === k ? "bg-slate-900 text-white border-slate-900" : "bg-white text-slate-600"}`}>{l}</button>)}
        <span className="ml-auto text-sm text-slate-500">Masuk <b className="text-emerald-700">{rpFull(totals.masuk)}</b> · Keluar <b className="text-orange-600">{rpFull(totals.keluar)}</b></span>
      </div>
      {!items ? <div className="py-10 text-center text-slate-400">Memuat…</div> : items.length === 0 ? <Empty/> : <div className="overflow-x-auto"><table className="w-full text-sm" data-testid="tx-table">
        <thead><tr className="text-left text-xs uppercase text-slate-500 border-b"><th className="py-2 pr-3">Tanggal</th><th className="py-2 pr-3">Kategori</th><th className="py-2 pr-3">Pihak</th><th className="py-2 pr-3">Bukti</th><th className="py-2 pr-3">Metode</th><th className="py-2 pr-3 text-right">Jumlah</th><th/></tr></thead>
        <tbody>{items.map((t) => (
          <tr key={t.id} className="border-b last:border-0 hover:bg-slate-50/60" data-testid={`tx-row-${t.id}`}>
            <td className="py-2 pr-3 whitespace-nowrap">{tglId(t.tanggal)}{t.terkunci && <Lock className="inline w-3 h-3 ml-1 text-slate-400" data-testid={`tx-locked-${t.id}`}/>}</td>
            <td className="py-2 pr-3">{t.kategori_nama}{t.koreksi_dari && <Badge className="ml-1 bg-amber-100 text-amber-800 text-[10px]">koreksi</Badge>}<div className="text-xs text-slate-400 max-w-[260px] truncate">{t.keterangan}</div></td>
            <td className="py-2 pr-3">{t.pihak}</td>
            <td className="py-2 pr-3 whitespace-nowrap">{t.nomor_bukti}{t.lampiran_url && <a href={t.lampiran_url} target="_blank" rel="noreferrer" data-testid={`tx-lampiran-${t.id}`} className="ml-1 text-emerald-700"><Paperclip className="inline w-3.5 h-3.5"/></a>}</td>
            <td className="py-2 pr-3 capitalize">{t.metode}</td>
            <td className={`py-2 pr-3 text-right font-semibold tabular-nums whitespace-nowrap ${t.tipe === "masuk" ? "text-emerald-700" : "text-orange-600"}`}>{t.tipe === "masuk" ? "+" : "−"}{rpFull(t.jumlah)}</td>
            <td className="py-2 whitespace-nowrap">{t.terkunci
              ? <Button size="sm" variant="ghost" data-testid={`tx-koreksi-${t.id}`} onClick={() => setKor(t)}><FileEdit className="w-4 h-4 mr-1"/>Koreksi</Button>
              : <><Button size="icon" variant="ghost" data-testid={`tx-edit-${t.id}`} onClick={() => setForm({ ...blank, ...t, proyek_id: t.proyek_id || "" })}><Pencil className="w-4 h-4"/></Button>
                <Button size="icon" variant="ghost" className="text-red-600" data-testid={`tx-delete-${t.id}`} onClick={() => hapus(t)}><Trash2 className="w-4 h-4"/></Button></>}</td>
          </tr>))}</tbody></table></div>}
      {form && <TxForm init={form} kategori={kategori} proyek={proyek || []} onClose={() => setForm(null)} onSaved={() => { setForm(null); reload(); }}/>}
      {kor && <Koreksi tx={kor} onClose={() => setKor(null)} onSaved={() => { setKor(null); reload(); }}/>}
    </Panel>
  );
}

export function KeuTagihan() {
  const [items, reload] = useFetch("/keuangan/tagihan", {}, []);
  const [tung, reloadT] = useFetch("/keuangan/tunggakan", {}, []);
  const [santri] = useFetch("/santri", {}, []);
  const [form, setForm] = useState(null);
  const [bayar, setBayar] = useState(null);
  const refresh = () => { reload(); reloadT(); };
  const buat = async () => {
    try { const { data } = await api.post("/keuangan/tagihan", { ...form, nominal: Number(form.nominal) }); toast.success(data.message); setForm(null); refresh(); } catch (e) { toast.error(formatErr(e)); }
  };
  const doBayar = async () => {
    try { await api.post(`/keuangan/tagihan/${bayar.id}/bayar`, { ...bayar.f, jumlah: Number(bayar.f.jumlah) }); toast.success("Pembayaran tercatat di buku kas"); setBayar(null); refresh(); } catch (e) { toast.error(formatErr(e)); }
  };
  const hapus = async (t) => { if (!window.confirm("Hapus tagihan ini?")) return; try { await api.delete(`/keuangan/tagihan/${t.id}`); refresh(); } catch (e) { toast.error(formatErr(e)); } };
  const tone = { lunas: "bg-emerald-100 text-emerald-800", sebagian: "bg-amber-100 text-amber-800", belum: "bg-orange-100 text-orange-700" };
  return (
    <div className="space-y-4">
      <div className="grid md:grid-cols-2 gap-4">
        {[["per_kelas", "Tunggakan per Kelas"], ["per_asrama", "Tunggakan per Asrama"]].map(([k, l]) => (
          <Panel key={k} title={l} sub={tung ? `Total ${rpFull(tung.total)}` : ""} testid={`tunggakan-${k}`}>
            {!tung || tung[k].length === 0 ? <Empty text="Tidak ada tunggakan."/> : <table className="w-full text-sm"><tbody>{tung[k].map((g) => (
              <tr key={g.grup} className="border-b last:border-0"><td className="py-2">{g.grup}</td><td className="py-2 text-slate-500">{g.jumlah_santri} santri · {g.jumlah_tagihan} tagihan</td><td className="py-2 text-right font-semibold text-orange-600">{rpFull(g.total)}</td></tr>))}</tbody></table>}
          </Panel>))}
      </div>
      <Panel title="Tagihan SPP/Syahriyah" sub="Diisi manual per santri. Pembayaran otomatis masuk buku kas." testid="keu-tagihan"
        action={<Button data-testid="tagihan-add" className="bg-emerald-700 hover:bg-emerald-800" onClick={() => setForm({ santri_ids: [], bulan: today().slice(0, 7), nominal: "", keterangan: "SPP/Syahriyah" })}><Plus className="w-4 h-4 mr-1"/> Buat Tagihan</Button>}>
        {!items ? null : items.length === 0 ? <Empty text="Belum ada tagihan."/> : <div className="overflow-x-auto"><table className="w-full text-sm" data-testid="tagihan-table">
          <thead><tr className="text-left text-xs uppercase text-slate-500 border-b"><th className="py-2 pr-3">Santri</th><th className="py-2 pr-3">Kelas/Asrama</th><th className="py-2 pr-3">Bulan</th><th className="py-2 pr-3 text-right">Nominal</th><th className="py-2 pr-3 text-right">Dibayar</th><th className="py-2 pr-3">Status</th><th/></tr></thead>
          <tbody>{items.map((t) => (
            <tr key={t.id} className="border-b last:border-0" data-testid={`tagihan-row-${t.id}`}>
              <td className="py-2 pr-3 font-medium">{t.santri_nama}<div className="text-xs text-slate-400">{t.nis} · {t.keterangan}</div></td><td className="py-2 pr-3">{t.kelas} · {t.asrama}</td>
              <td className="py-2 pr-3">{tglId(t.bulan)}</td><td className="py-2 pr-3 text-right">{rpFull(t.nominal)}</td><td className="py-2 pr-3 text-right">{rpFull(t.dibayar)}</td>
              <td className="py-2 pr-3"><span className={`text-xs px-2 py-0.5 rounded-full capitalize ${tone[t.status]}`}>{t.status}</span></td>
              <td className="py-2 whitespace-nowrap">{t.status !== "lunas" && <Button size="sm" variant="outline" data-testid={`tagihan-bayar-${t.id}`} onClick={() => setBayar({ id: t.id, t, f: { jumlah: t.nominal - t.dibayar, metode: "tunai", tanggal: today(), nomor_bukti: "" } })}>Bayar</Button>}
                {!t.dibayar && <Button size="icon" variant="ghost" className="text-red-600" data-testid={`tagihan-delete-${t.id}`} onClick={() => hapus(t)}><Trash2 className="w-4 h-4"/></Button>}</td>
            </tr>))}</tbody></table></div>}
      </Panel>
      {form && <Dialog open onOpenChange={(o) => !o && setForm(null)}><DialogContent className="max-w-lg"><DialogHeader><DialogTitle>Buat Tagihan</DialogTitle></DialogHeader>
        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-1"><Label className="text-xs">Bulan</Label><Input data-testid="tagihan-bulan" type="month" value={form.bulan} onChange={(e) => setForm({ ...form, bulan: e.target.value })}/></div>
          <div className="space-y-1"><Label className="text-xs">Nominal (Rp)</Label><Input data-testid="tagihan-nominal" type="number" value={form.nominal} onChange={(e) => setForm({ ...form, nominal: e.target.value })}/></div>
          <div className="space-y-1 col-span-2"><Label className="text-xs">Keterangan</Label><Input data-testid="tagihan-ket" value={form.keterangan} onChange={(e) => setForm({ ...form, keterangan: e.target.value })}/></div>
        </div>
        <div className="flex justify-between items-center"><Label className="text-xs">Santri ({form.santri_ids.length} dipilih)</Label>
          <button className="text-xs text-emerald-700" data-testid="tagihan-pilih-semua" onClick={() => setForm({ ...form, santri_ids: (santri || []).map((s) => s.id) })}>Pilih semua</button></div>
        <div className="max-h-48 overflow-y-auto border rounded-lg p-2">{(santri || []).map((s) => (
          <label key={s.id} className="flex items-center gap-2 text-sm px-2 py-1"><input type="checkbox" data-testid={`tagihan-santri-${s.nis}`} checked={form.santri_ids.includes(s.id)}
            onChange={() => setForm({ ...form, santri_ids: form.santri_ids.includes(s.id) ? form.santri_ids.filter((x) => x !== s.id) : [...form.santri_ids, s.id] })}/>{s.nama} <span className="text-slate-400">· {s.kelas}</span></label>))}</div>
        <Button data-testid="tagihan-save" onClick={buat} className="bg-emerald-700 hover:bg-emerald-800">Simpan Tagihan</Button>
      </DialogContent></Dialog>}
      {bayar && <Dialog open onOpenChange={(o) => !o && setBayar(null)}><DialogContent><DialogHeader><DialogTitle>Pembayaran · {bayar.t.santri_nama}</DialogTitle></DialogHeader>
        <div className="grid grid-cols-2 gap-3">
          <div className="space-y-1"><Label className="text-xs">Jumlah</Label><Input data-testid="bayar-jumlah" type="number" value={bayar.f.jumlah} onChange={(e) => setBayar({ ...bayar, f: { ...bayar.f, jumlah: e.target.value } })}/></div>
          <div className="space-y-1"><Label className="text-xs">Tanggal</Label><Input type="date" value={bayar.f.tanggal} onChange={(e) => setBayar({ ...bayar, f: { ...bayar.f, tanggal: e.target.value } })}/></div>
          <div className="space-y-1"><Label className="text-xs">Metode</Label><select className={sel} value={bayar.f.metode} onChange={(e) => setBayar({ ...bayar, f: { ...bayar.f, metode: e.target.value } })}><option value="tunai">Tunai</option><option value="transfer">Transfer</option></select></div>
          <div className="space-y-1"><Label className="text-xs">No. Bukti</Label><Input value={bayar.f.nomor_bukti} onChange={(e) => setBayar({ ...bayar, f: { ...bayar.f, nomor_bukti: e.target.value } })}/></div>
        </div>
        <Button data-testid="bayar-save" onClick={doBayar} className="bg-emerald-700 hover:bg-emerald-800">Catat Pembayaran</Button>
      </DialogContent></Dialog>}
    </div>
  );
}
