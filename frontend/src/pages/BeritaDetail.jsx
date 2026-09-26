import { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import PublicLayout from "@/components/PublicLayout";
import { api } from "@/lib/api";
import { ArrowLeft } from "lucide-react";

export default function BeritaDetail() {
  const { id } = useParams();
  const [b, setB] = useState(null);
  useEffect(() => { api.get(`/berita/${id}`).then((r) => setB(r.data)).catch(() => setB(false)); }, [id]);

  if (b === null) return <PublicLayout><div className="max-w-3xl mx-auto px-6 py-16 text-slate-500">Memuat...</div></PublicLayout>;
  if (b === false) return <PublicLayout><div className="max-w-3xl mx-auto px-6 py-16 text-slate-500">Berita tidak ditemukan.</div></PublicLayout>;

  return (
    <PublicLayout>
      <article className="max-w-3xl mx-auto px-6 py-12">
        <Link to="/berita" className="text-emerald-700 inline-flex items-center gap-1 text-sm font-medium" data-testid="berita-back">
          <ArrowLeft className="w-4 h-4" /> Kembali ke berita
        </Link>
        <div className="label-eyebrow mt-6 mb-3">{new Date(b.created_at).toLocaleDateString("id-ID", { day: "numeric", month: "long", year: "numeric" })} · {b.author}</div>
        <h1 className="font-display text-3xl md:text-5xl font-bold text-slate-900 leading-tight">{b.judul}</h1>
        {b.gambar_url && <img src={b.gambar_url} alt={b.judul} className="w-full aspect-[16/9] object-cover rounded-2xl mt-8" />}
        <p className="mt-8 text-lg text-slate-700 leading-relaxed font-medium">{b.ringkasan}</p>
        <div className="mt-6 prose prose-slate max-w-none prose-headings:font-display prose-a:text-emerald-700" dangerouslySetInnerHTML={{ __html: b.konten }} />
      </article>
    </PublicLayout>
  );
}
