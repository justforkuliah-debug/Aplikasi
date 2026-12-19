import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import PublicLayout from "@/components/PublicLayout";
import { Card, CardContent } from "@/components/ui/card";
import { api } from "@/lib/api";

export default function Berita() {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => { api.get("/berita").then((r) => { setItems(r.data); setLoading(false); }); }, []);

  return (
    <PublicLayout>
      <section className="max-w-7xl mx-auto px-6 py-16">
        <div className="label-eyebrow mb-2">Kabar Pesantren</div>
        <h1 className="font-display text-4xl md:text-5xl font-bold text-slate-900">Berita & Pengumuman</h1>
        <p className="text-slate-600 mt-3 max-w-2xl">Ikuti perkembangan terbaru kegiatan, prestasi santri, dan pengumuman resmi dari Pondok Pesantren Al-Jauhar Tungkaran.</p>

        <div className="mt-12 grid md:grid-cols-2 lg:grid-cols-3 gap-6">
          {loading ? <div className="text-slate-500">Memuat...</div> : items.map((b) => (
            <Link to={`/berita/${b.id}`} key={b.id} data-testid={`berita-item-${b.id}`} className="group">
              <Card className="rounded-2xl overflow-hidden border-slate-200 hover:shadow-md transition h-full">
                <div className="aspect-[16/10] overflow-hidden bg-slate-100">
                  {b.gambar_url && <img src={b.gambar_url} alt={b.judul} className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-700" />}
                </div>
                <CardContent className="p-5">
                  <div className="text-xs text-emerald-700 font-semibold uppercase tracking-wide">{new Date(b.created_at).toLocaleDateString("id-ID", { day: "numeric", month: "long", year: "numeric" })}</div>
                  <div className="font-display font-semibold text-slate-900 mt-1 leading-snug group-hover:text-emerald-800">{b.judul}</div>
                  <p className="text-sm text-slate-600 mt-2 line-clamp-2">{b.ringkasan}</p>
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      </section>
    </PublicLayout>
  );
}
