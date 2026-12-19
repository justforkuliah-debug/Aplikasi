import { MapPin, Mail, MessageCircle } from "lucide-react";
import { useProfil, waLink } from "@/lib/useProfil";

export const KontakPondok = ({ className = "" }) => {
  const p = useProfil();
  if (!p) return null;
  return (
    <ul className={`space-y-2.5 text-sm text-slate-600 ${className}`} data-testid="kontak-pondok">
      {p.alamat && (
        <li className="flex gap-2"><MapPin className="w-4 h-4 mt-0.5 text-emerald-700 flex-shrink-0"/><span data-testid="kontak-alamat">{p.alamat}</span></li>
      )}
      {p.email && (
        <li className="flex gap-2"><Mail className="w-4 h-4 mt-0.5 text-emerald-700 flex-shrink-0"/>
          <a href={`mailto:${p.email}`} className="hover:text-emerald-700" data-testid="kontak-email">{p.email}</a></li>
      )}
      {p.whatsapp && (
        <li className="flex gap-2"><MessageCircle className="w-4 h-4 mt-0.5 text-emerald-700 flex-shrink-0"/>
          <a href={waLink(p.whatsapp)} target="_blank" rel="noreferrer" className="hover:text-emerald-700" data-testid="kontak-whatsapp">{p.whatsapp}</a></li>
      )}
    </ul>
  );
};
