import { useEffect, useState } from "react";
import { api } from "@/lib/api";

let cache = null;

export function useProfil() {
  const [profil, setProfil] = useState(cache);
  useEffect(() => {
    if (cache) return;
    api.get("/profil").then((r) => { cache = r.data; setProfil(r.data); }).catch(() => {});
  }, []);
  return profil;
}

export const refreshProfilCache = (data) => { cache = data; };

export const waLink = (no) => {
  const digits = (no || "").replace(/\D/g, "");
  return `https://wa.me/${digits.startsWith("0") ? "62" + digits.slice(1) : digits}`;
};
