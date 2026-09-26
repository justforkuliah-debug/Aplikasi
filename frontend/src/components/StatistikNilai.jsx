import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { Card, CardContent } from "@/components/ui/card";
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, LabelList } from "recharts";
import { TrendingUp } from "lucide-react";

export default function StatistikNilai({ title = "Rata-rata Nilai per Mata Pelajaran" }) {
  const [data, setData] = useState([]);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    api.get("/stats/nilai-per-mapel")
      .then((r) => setData(r.data))
      .catch(() => setData([]))
      .finally(() => setLoading(false));
  }, []);

  return (
    <Card className="rounded-2xl" data-testid="statistik-nilai-card">
      <CardContent className="p-6">
        <div className="flex items-center gap-3 mb-5">
          <div className="w-10 h-10 rounded-xl bg-emerald-50 text-emerald-700 grid place-items-center"><TrendingUp className="w-5 h-5"/></div>
          <div>
            <h3 className="font-display text-xl font-semibold text-slate-900">{title}</h3>
            <p className="text-sm text-slate-500">Agregasi dari seluruh catatan nilai</p>
          </div>
        </div>
        {loading ? (
          <div className="h-72 flex items-center justify-center text-slate-500">Memuat statistik...</div>
        ) : data.length === 0 ? (
          <div className="h-72 flex items-center justify-center text-slate-500">Belum ada data nilai.</div>
        ) : (
          <div className="h-80" data-testid="statistik-chart">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data} margin={{ top: 20, right: 20, bottom: 40, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" vertical={false}/>
                <XAxis dataKey="mata_pelajaran" tick={{ fontSize: 11, fill: "#64748B" }} angle={-15} textAnchor="end" height={50}/>
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#64748B" }}/>
                <Tooltip
                  contentStyle={{ borderRadius: 12, border: "1px solid #E2E8F0", fontSize: 12 }}
                  formatter={(v, n) => [v, n === "rata_rata" ? "Rata-rata" : n]}
                />
                <Bar dataKey="rata_rata" fill="#065F46" radius={[8, 8, 0, 0]} name="Rata-rata">
                  <LabelList dataKey="rata_rata" position="top" style={{ fontSize: 11, fill: "#065F46" }}/>
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
