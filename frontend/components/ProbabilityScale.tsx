import { formatPercent } from "@/lib/format";
import { RISK_FILL, RISK_FILL_ON_DARK } from "@/lib/risk";
import type { RiskGroup } from "@/lib/types";

/**
 * Olasılığın risk ölçeğindeki yeri. Ölçek %0'dan başlar; üst ucu en az %40'tır (olasılık daha yüksekse onu da
 * kapsar). Gruplar adlarıyla, eşikler sayılarıyla yazılır; renk tek başına bilgi taşımaz. Metin karşılığı sr-only.
 */
export default function ProbabilityScale({
  probability,
  low,
  high,
  tone = "light",
}: {
  probability: number;
  low: number;
  high: number;
  tone?: "light" | "dark";
}) {
  const max = Math.min(1, Math.max(0.4, Math.ceil((probability * 1.08) / 0.1) * 0.1, high * 1.35));
  const pct = (x: number) => `${(Math.min(Math.max(x, 0), max) / max) * 100}%`;
  const fill = tone === "dark" ? RISK_FILL_ON_DARK : RISK_FILL;
  const dark = tone === "dark";
  const segments: { group: RiskGroup; from: number; to: number }[] = [
    { group: "Düşük", from: 0, to: low },
    { group: "Orta", from: low, to: high },
    { group: "Yüksek", from: high, to: max },
  ];
  const sub = dark ? "text-white/80 print:text-muted" : "text-muted";

  return (
    <div className="pt-1">
      <p className="sr-only">
        Olasılık {formatPercent(probability)}. Düşük risk sınırı {formatPercent(low)}, yüksek risk sınırı{" "}
        {formatPercent(high)}.
      </p>
      <div aria-hidden="true">
        {/* Grup adları, kendi bölümlerinin ortasında */}
        <div className="relative h-5 text-xs font-medium">
          {segments.map((s) => (
            <span
              key={s.group}
              className={`absolute -translate-x-1/2 whitespace-nowrap ${dark ? "text-white/90 print:text-ink" : "text-ink"}`}
              style={{ left: `calc((${pct(s.from)} + ${pct(s.to)}) / 2)` }}
            >
              {s.group}
            </span>
          ))}
        </div>
        <div className="relative mt-9">
          {/* İşaret: olasılığın yeri ve değeri */}
          <div className="absolute bottom-full mb-1.5 -translate-x-1/2 transition-[left] duration-500" style={{ left: pct(probability) }}>
            <span
              className={`num block rounded-lg px-2 py-0.5 text-sm font-semibold ${
                dark ? "bg-white text-petrol-800" : "bg-ink text-white"
              }`}
            >
              <span data-deger={formatPercent(probability)} className="after:content-[attr(data-deger)]" />
            </span>
          </div>
          <div className={`flex h-3 overflow-hidden rounded-full ${dark ? "ring-1 ring-white/15" : ""}`}>
            {segments.map((s) => (
              <div key={s.group} style={{ width: `calc(${pct(s.to)} - ${pct(s.from)})`, background: fill[s.group] }} />
            ))}
          </div>
          <div
            className={`absolute -top-1.5 h-6 w-1 -translate-x-1/2 rounded-full transition-[left] duration-500 ${
              dark ? "bg-white shadow-[0_0_0_3px_rgb(7_44_53/0.45)]" : "bg-ink shadow-[0_0_0_3px_#fff]"
            }`}
            style={{ left: pct(probability) }}
          />
        </div>
        {/* Uçlar ve eşikler */}
        <div className={`num relative mt-2 h-4 text-xs ${sub}`}>
          <span className="absolute left-0">%0</span>
          <span className="absolute -translate-x-1/2" style={{ left: pct(low) }}>
            {formatPercent(low)}
          </span>
          <span className="absolute -translate-x-1/2" style={{ left: pct(high) }}>
            {formatPercent(high)}
          </span>
          <span className="absolute right-0">{max >= 1 ? "%100" : `%${Math.round(max * 100)}+`}</span>
        </div>
      </div>
    </div>
  );
}
