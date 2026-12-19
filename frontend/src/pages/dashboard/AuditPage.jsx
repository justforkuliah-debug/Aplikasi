import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { PageHeader } from "@/components/PageHeader";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";

const MODS = [["", "Semua"], ["tabsis", "Tabsis"], ["santri", "Data Santri"], ["pengguna", "Pengguna"], ["akun_wali", "Akun Wali"], ["evaluasi", "Evaluasi"], ["pelanggaran", "Pelanggaran"], ["bahasa", "Bahasa"], ["pembangunan", "Pembangunan"]];

export default function AuditPage() {
  const [mod, setMod] = useState("");
  const [items, setItems] = useState([]);
  useEffect(() => { api.get("/audit", { params: mod ? { module: mod } : {} }).then((r) => setItems(r.data)); }, [mod]);
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="Super Admin" title="Audit Log" desc="Siapa, kapan, dan mengubah data apa — terutama Keuangan/Tabsis dan Data Santri."/>
      <div className="flex gap-2 flex-wrap">{MODS.map(([k, l]) => (
        <button key={k} data-testid={`audit-filter-${k || "all"}`} onClick={() => setMod(k)} className={`px-3 py-1.5 rounded-full text-sm border ${mod === k ? "bg-emerald-700 text-white border-emerald-700" : "bg-white text-slate-600"}`}>{l}</button>
      ))}</div>
      <Card className="rounded-2xl"><CardContent className="p-6 overflow-x-auto">
        <table className="w-full text-sm" data-testid="audit-table">
          <thead><tr className="text-left text-slate-500 border-b"><th className="py-2 pr-3">Waktu</th><th className="py-2 pr-3">Pengguna</th><th className="py-2 pr-3">Modul</th><th className="py-2 pr-3">Aksi</th><th className="py-2 pr-3">Detail</th></tr></thead>
          <tbody>
            {items.length === 0 && <tr><td colSpan={5} className="py-8 text-center text-slate-500">Belum ada catatan.</td></tr>}
            {items.map((a) => (
              <tr key={a.id} className="border-b last:border-0">
                <td className="py-2 pr-3 whitespace-nowrap text-slate-500">{new Date(a.created_at).toLocaleString("id-ID", { dateStyle: "short", timeStyle: "short" })}</td>
                <td className="py-2 pr-3">{a.user_nama} <span className="text-xs text-slate-400">({a.role})</span></td>
                <td className="py-2 pr-3"><Badge variant="outline">{a.module}</Badge></td>
                <td className="py-2 pr-3">{a.action}</td>
                <td className="py-2 pr-3 text-slate-600">{a.detail}</td>
              </tr>))}
          </tbody>
        </table>
      </CardContent></Card>
    </div>
  );
}
