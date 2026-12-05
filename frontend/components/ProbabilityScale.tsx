import { formatPercent } from "@/lib/format";

/**
 * Olasılığın 0–%100 ölçeğindeki yeri ve iki eşik. Ölçek süs değildir: metin karşılığı sr-only olarak verilir,
 * sayılar ölçeğin dışında ayrıca yazılıdır.
 */
export default function ProbabilityScale({ probability, low, high }: { probability: number; low: number; high: number }) {
  const pct = (x: number) => `${Math.min(Math.max(x, 0), 1) * 100}%`;
  return (
    <div>
      <p className="sr-only">
        Olasılık {formatPercent(probability)}. Düşük risk sınırı {formatPercent(low)}, yüksek risk sınırı{" "}
        {formatPercent(high)}.
      </p>
      <div aria-hidden="true" className="relative mt-6 h-4 rounded-full border border-line bg-canvas">
        <div className="absolute inset-y-0 left-0 rounded-l-full bg-green-200" style={{ width: pct(low) }} />
        <div className="absolute inset-y-0 bg-amber-200" style={{ left: pct(low), width: pct(high - low) }} />
        <div className="absolute inset-y-0 right-0 rounded-r-full bg-red-200" style={{ left: pct(high) }} />
        <div
          className="absolute -top-2 h-8 w-1 -translate-x-1/2 rounded bg-ink"
          style={{ left: pct(probability) }}
        />
      </div>
      <div aria-hidden="true" className="mt-2 flex justify-between text-xs text-muted">
        <span>%0</span>
        <span>
          Eşikler: {formatPercent(low)} ve {formatPercent(high)}
        </span>
        <span>%100</span>
      </div>
    </div>
  );
}
