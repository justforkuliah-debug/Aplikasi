import { useEffect, useState } from "react";
import PublicLayout from "@/components/PublicLayout";
import { KontakPondok } from "@/components/KontakPondok";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { useProfil } from "@/lib/useProfil";
import { api } from "@/lib/api";
import { Target, ListChecks, Images } from "lucide-react";

function Galeri() {
  const [items, setItems] = useState([]);
  const [open, setOpen] = useState(null);
  useEffect(() => { api.get("/galeri").then((r) => setItems(r.data)).catch(() => {}); }, []);
  if (!items.length) return <p className="text-slate-500" data-testid="galeri-empty">Foto galeri akan segera hadir.</p>;
  return (
    <>
      <div className="columns-2 md:columns-3 gap-4 [&>*]:mb-4">
        {items.map((g) => (
          <button key={g.id} onClick={() => setOpen(g)} data-testid={`galeri-item-${g.id}`}
            className="block w-full overflow-hidden rounded-xl group relative break-inside-avoid">
            <img src={g.image_url} alt={g.judul || "Galeri pondok"} loading="lazy" className="w-full h-auto group-hover:scale-105 transition-transform duration-500"/>
            {g.judul && <span className="absolute inset-x-0 bottom-0 bg-gradient-to-t from-black/70 to-transparent text-white text-sm text-left p-3 opacity-0 group-hover:opacity-100 transition-opacity">{g.judul}</span>}
          </button>
        ))}
      </div>
      <Dialog open={!!open} onOpenChange={(v) => !v && setOpen(null)}>
        <DialogContent className="max-w-4xl p-2" data-testid="galeri-lightbox">
          <DialogTitle className="sr-only">{open?.judul || "Foto galeri"}</DialogTitle>
          {open && <img src={open.image_url} alt={open.judul} className="w-full rounded-lg"/>}
          {open?.judul && <p className="text-center text-sm text-slate-600 pb-2">{open.judul}</p>}
        </DialogContent>
      </Dialog>
    </>
  );
}

export default function ProfilPondok() {
  const p = useProfil();
  return (
    <PublicLayout>
      <section className="bg-emerald-900 text-white">
        <div className="max-w-6xl mx-auto px-6 py-16 flex items-center gap-6 animate-fade-up">
          <img src="/logo.png" alt="Logo Al-Jauhar" className="w-20 h-20 md:w-24 md:h-24"/>
          <div>
            <div className="text-xs uppercase tracking-[0.25em] text-emerald-300 font-semibold">Profil Pondok</div>
            <h1 className="font-display text-4xl sm:text-5xl font-bold mt-2" data-testid="profil-title">Pondok Pesantren Al-Jauhar Tungkaran</h1>
          </div>
        </div>
      </section>
      {p && (
        <div className="max-w-6xl mx-auto px-6 py-16 grid lg:grid-cols-12 gap-12">
          <article className="lg:col-span-7">
            <div className="label-eyebrow mb-3">Sejarah</div>
            <div className="prose prose-slate max-w-none" data-testid="profil-sejarah" dangerouslySetInnerHTML={{ __html: p.sejarah }}/>
          </article>
          <aside className="lg:col-span-5 space-y-6">
            <div className="rounded-2xl bg-white border border-slate-200 p-6">
              <div className="flex items-center gap-2 mb-3"><Target className="w-5 h-5 text-emerald-700"/><h2 className="font-display font-semibold text-lg text-slate-900">Visi</h2></div>
              <p className="text-slate-700 leading-relaxed" data-testid="profil-visi">{p.visi}</p>
            </div>
            <div className="rounded-2xl bg-white border border-slate-200 p-6">
              <div className="flex items-center gap-2 mb-3"><ListChecks className="w-5 h-5 text-emerald-700"/><h2 className="font-display font-semibold text-lg text-slate-900">Misi</h2></div>
              <ol className="space-y-2" data-testid="profil-misi">
                {p.misi.map((m, i) => (
                  <li key={i} className="flex gap-3 text-slate-700"><span className="font-display font-bold text-amber-600">{i + 1}.</span>{m}</li>
                ))}
              </ol>
            </div>
            <div className="rounded-2xl bg-emerald-50 border border-emerald-100 p-6">
              <h2 className="font-display font-semibold text-lg text-slate-900 mb-3">Kontak</h2>
              <KontakPondok/>
            </div>
          </aside>
          <section className="lg:col-span-12">
            <div className="flex items-center gap-2 mb-6"><Images className="w-5 h-5 text-emerald-700"/><h2 className="font-display text-2xl font-bold text-slate-900">Galeri Pondok</h2></div>
            <Galeri/>
          </section>
        </div>
      )}
    </PublicLayout>
  );
}
