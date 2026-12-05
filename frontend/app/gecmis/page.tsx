import type { Metadata } from "next";
import HistoryView from "@/components/HistoryView";

export const metadata: Metadata = { title: "Başvuru geçmişi" };

export default function HistoryPage() {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Başvuru geçmişi</h1>
        <p className="mt-2 max-w-3xl text-muted">
          Değerlendirilen başvurular, en yeniden eskiye. Bir satırı açarak sonucu ve gerekçesini görebilirsiniz.
        </p>
      </header>
      <HistoryView />
    </div>
  );
}
