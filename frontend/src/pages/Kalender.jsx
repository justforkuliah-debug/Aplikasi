import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/lib/api";
import PublicLayout from "@/components/PublicLayout";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Calendar, MapPin } from "lucide-react";

const KATEGORI_STYLE = {
  ujian: "bg-red-50 text-red-700 border-red-200",
  libur: "bg-blue-50 text-blue-700 border-blue-200",
  khataman: "bg-emerald-50 text-emerald-700 border-emerald-200",
  rapat: "bg-amber-50 text-amber-700 border-amber-200",
  lainnya: "bg-slate-50 text-slate-700 border-slate-200",
};

export function KegiatanCard({ k }) {
  const mulai = new Date(k.tanggal_mulai);
  const selesai = k.tanggal_selesai && k.tanggal_selesai !== k.tanggal_mulai ? new Date(k.tanggal_selesai) : null;
  const fmt = (d) => d.toLocaleDateString("id-ID", { day: "numeric", month: "long", year: "numeric" });
  const style = KATEGORI_STYLE[k.kategori] || KATEGORI_STYLE.lainnya;
  return (
    <Card className="rounded-2xl border-slate-200 hover:shadow-md transition" data-testid={`kegiatan-card-${k.id}`}>
      <CardContent className="p-5">
        <div className="flex items-start gap-4">
          <div className="w-14 h-14 rounded-xl bg-emerald-50 text-emerald-800 grid place-items-center flex-shrink-0">
            <div className="text-center leading-tight">
              <div className="text-[9px] uppercase tracking-wider text-emerald-600">{mulai.toLocaleDateString("id-ID", { month: "short" })}</div>
              <div className="font-display text-xl font-bold">{mulai.getDate()}</div>
            </div>
          </div>
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 mb-1 flex-wrap">
              <Badge variant="outline" className={`capitalize ${style}`}>{k.kategori}</Badge>
              <span className="text-xs text-slate-500">{fmt(mulai)}{selesai ? ` – ${fmt(selesai)}` : ""}</span>
            </div>
            <div className="font-display font-semibold text-slate-900 leading-snug">{k.judul}</div>
            {k.deskripsi && <p className="text-sm text-slate-600 mt-1 leading-relaxed">{k.deskripsi}</p>}
            {k.lokasi && k.lokasi !== "-" && (
              <div className="mt-2 inline-flex items-center gap-1 text-xs text-slate-500">
                <MapPin className="w-3.5 h-3.5"/> {k.lokasi}
              </div>
            )}
          </div>
        </div>
      </CardContent>
    </Card>
  );
}

export default function Kalender() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    api.get("/kegiatan").then((r) => setItems(r.data)).finally(() => setLoading(false));
  }, []);
  const upcoming = items.filter(i => new Date(i.tanggal_selesai || i.tanggal_mulai) >= new Date(new Date().toDateString()));
  const past = items.filter(i => new Date(i.tanggal_selesai || i.tanggal_mulai) < new Date(new Date().toDateString()));

  return (
    <PublicLayout>
      <section className="max-w-6xl mx-auto px-6 py-16">
        <div className="flex items-center gap-3 mb-2">
          <Calendar className="w-5 h-5 text-emerald-700"/>
          <div className="label-eyebrow">Kalender Kegiatan</div>
        </div>
        <h1 className="font-display text-4xl md:text-5xl font-bold text-slate-900">Agenda Pesantren</h1>
        <p className="text-slate-600 mt-3 max-w-2xl">Ikuti agenda ujian, khataman, libur, dan kegiatan penting lain di Pondok Pesantren Al-Jauhar Tungkaran.</p>

        <div className="mt-10">
          <h2 className="font-display text-2xl font-semibold text-slate-900 mb-4">Kegiatan Mendatang</h2>
          {loading ? <div className="text-slate-500">Memuat...</div> : (
            <div className="grid md:grid-cols-2 gap-4">
              {upcoming.map((k) => <KegiatanCard key={k.id} k={k}/>)}
              {upcoming.length === 0 && <div className="text-slate-500">Belum ada kegiatan yang dijadwalkan.</div>}
            </div>
          )}
        </div>

        {past.length > 0 && (
          <div className="mt-12">
            <h2 className="font-display text-xl font-semibold text-slate-700 mb-4">Sudah Berlangsung</h2>
            <div className="grid md:grid-cols-2 gap-4 opacity-70">
              {past.map((k) => <KegiatanCard key={k.id} k={k}/>)}
            </div>
          </div>
        )}

        <div className="mt-12 text-center">
          <Link to="/" className="text-emerald-700 font-medium hover:underline">Kembali ke Beranda</Link>
        </div>
      </section>
    </PublicLayout>
  );
}
