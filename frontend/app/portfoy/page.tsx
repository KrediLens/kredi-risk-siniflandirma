import type { Metadata } from "next";
import PortfolioView from "@/components/PortfolioView";

export const metadata: Metadata = { title: "Portföy paneli" };

export default function PortfolioPage() {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight">Portföy paneli</h1>
        <p className="mt-2 max-w-3xl text-muted">Kaydedilen tahminlerin risk gruplarına ve günlere göre özeti.</p>
      </header>
      <PortfolioView />
    </div>
  );
}
