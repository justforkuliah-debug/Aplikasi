import { useRef } from "react";
import { api, formatErr, downloadFile } from "@/lib/api";
import { PageHeader } from "@/components/PageHeader";
import StatistikNilai from "@/components/StatistikNilai";
import AbsensiTab from "@/pages/dashboard/AbsensiTab";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import { toast } from "sonner";
import { Download, Upload, FileSpreadsheet, Database } from "lucide-react";

function NilaiUpload() {
  const ref = useRef();
  const upload = async (e) => {
    const f = e.target.files[0]; e.target.value = ""; if (!f) return;
    const fd = new FormData(); fd.append("file", f);
    try {
      const { data } = await api.post("/nilai/upload", fd);
      toast.success(`Nilai diproses: ${data.diproses}. Wali mendapat notifikasi rapor baru.`);
      if (data.errors?.length) toast.warning(data.errors.slice(0, 4).join(" · "));
    } catch (err) { toast.error(formatErr(err)); }
  };
  return (
    <Card className="rounded-2xl"><CardContent className="p-6">
      <h3 className="font-display text-xl font-semibold text-slate-900 mb-2">Upload Nilai via Excel</h3>
      <p className="text-sm text-slate-500 mb-5">Unduh template, isi nilai, lalu unggah. Setiap NIS divalidasi; rapor PDF santri otomatis diperbarui.</p>
      <div className="rounded-2xl border-2 border-dashed border-emerald-200 bg-emerald-50/40 p-10 text-center">
        <FileSpreadsheet className="w-10 h-10 text-emerald-700 mx-auto"/>
        <div className="mt-6 flex gap-3 justify-center flex-wrap">
          <Button data-testid="nilai-template" variant="outline" onClick={() => downloadFile("/nilai/template", "template_nilai.xlsx")}><Download className="w-4 h-4 mr-2"/> Unduh Template</Button>
          <Button data-testid="nilai-upload" onClick={() => ref.current.click()} className="bg-emerald-700 hover:bg-emerald-800"><Upload className="w-4 h-4 mr-2"/> Unggah Excel</Button>
          <input ref={ref} type="file" accept=".xlsx,.xls" hidden onChange={upload}/>
        </div>
      </div>
    </CardContent></Card>
  );
}

export default function AkademikPage() {
  return (
    <div className="space-y-6">
      <PageHeader eyebrow="KMI" title="Nilai, Rapor & EMIS" desc="Input nilai, absensi kelas, statistik per mata pelajaran, dan ekspor data EMIS.">
        <Button variant="outline" data-testid="export-emis" onClick={() => downloadFile("/santri/export-emis", "data_emis_santri.xlsx").catch((e) => toast.error(formatErr(e)))}><Database className="w-4 h-4 mr-1"/> Ekspor Data EMIS</Button>
      </PageHeader>
      <Tabs defaultValue="nilai" className="space-y-4">
        <TabsList className="bg-white border border-slate-200 p-1 rounded-xl flex-wrap h-auto">
          <TabsTrigger value="nilai" data-testid="tab-nilai">Input Nilai</TabsTrigger>
          <TabsTrigger value="absensi" data-testid="tab-absensi-kelas">Absensi Kelas</TabsTrigger>
          <TabsTrigger value="statistik" data-testid="tab-statistik">Statistik Mapel</TabsTrigger>
        </TabsList>
        <TabsContent value="nilai"><NilaiUpload/></TabsContent>
        <TabsContent value="absensi"><AbsensiTab jenis="kelas"/></TabsContent>
        <TabsContent value="statistik"><StatistikNilai title="Rata-rata Nilai per Mata Pelajaran"/></TabsContent>
      </Tabs>
    </div>
  );
}
