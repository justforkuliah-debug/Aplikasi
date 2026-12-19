import { LayoutDashboard, Users, GraduationCap, ShieldAlert, Trophy, HeartHandshake, Languages, Wallet, Building, MessageCircle, UserCog, Globe, History } from "lucide-react";

export const level = (user, module) => (user?.permissions || {})[module] || "X";
export const canRead = (user, module) => level(user, module) !== "X";
export const canWrite = (user, module) => level(user, module) === "F";

export const MENU = [
  { path: "", label: "Ringkasan", icon: LayoutDashboard, module: "santri" },
  { path: "santri", label: "Data Santri", icon: Users, module: "santri" },
  { path: "akademik", label: "Nilai, Rapor & EMIS", icon: GraduationCap, module: "akademik" },
  { path: "pelanggaran", label: "Pelanggaran Santri", icon: ShieldAlert, module: "pelanggaran" },
  { path: "prestasi", label: "Prestasi Ekstrakurikuler", icon: Trophy, module: "prestasi" },
  { path: "evaluasi", label: "Evaluasi Sikap & Aktivitas", icon: HeartHandshake, module: "evaluasi" },
  { path: "tanya-kabar", label: "Tanya Kabar", icon: MessageCircle, module: "tanya_kabar" },
  { path: "bahasa", label: "Disiplin Bahasa", icon: Languages, module: "bahasa" },
  { path: "tabsis", label: "Keuangan / Tabsis", icon: Wallet, module: "tabsis" },
  { path: "pembangunan", label: "Pembangunan & Administrasi", icon: Building, module: "pembangunan" },
  { path: "akun", label: "Akun & Hak Akses", icon: UserCog, module: "akun_wali" },
  { path: "konten", label: "Konten Website", icon: Globe, module: "konten" },
  { path: "audit", label: "Audit Log", icon: History, module: "audit" },
];
