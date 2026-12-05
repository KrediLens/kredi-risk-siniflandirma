import { distinctModelLabels } from "@/lib/models";
import type { ModelMetrics } from "@/lib/types";

const f3 = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 3, maximumFractionDigits: 3 });

/** Eksen sınırlarını 0,005'in katlarına yuvarlar; aralıkların tamamı görünür. */
function domain(values: number[]): [number, number] {
  const step = 0.005;
  const lo = Math.floor((Math.min(...values) - 1e-9) / step) * step;
  const hi = Math.ceil((Math.max(...values) + 1e-9) / step) * step;
  return [lo, hi === lo ? lo + step : hi];
}

/**
 * Modellerin ROC-AUC değeri ve %95 aralığı (nokta ve yatay çizgi).
 * Sütun yerine nokta kullanılır: farklar yüzde birler düzeyinde olduğundan eksen sıfırdan başlamaz ve
 * sıfırdan başlamayan bir eksende sütun boyu yanıltıcı olur. Tek seri olduğu için gösterge yoktur.
 */
export default function AucDotPlot({ models, setKey }: { models: ModelMetrics[]; setKey: string }) {
  const rows = models
    .map((m) => ({ m, value: m.metrics[setKey]?.roc_auc ?? null, ci: m.ci?.roc_auc ?? null }))
    .filter((r): r is { m: ModelMetrics; value: number; ci: typeof r.ci } => r.value !== null);
  if (rows.length === 0) return null;
  const labels = distinctModelLabels(models);

  const [lo, hi] = domain(rows.flatMap((r) => (r.ci ? [r.ci.ci_low, r.ci.ci_high, r.value] : [r.value])));
  const pos = (x: number) => `${((x - lo) / (hi - lo)) * 100}%`;
  const ticks = Array.from({ length: Math.round((hi - lo) / 0.005) + 1 }, (_, i) => lo + i * 0.005).filter(
    (_, i, all) => all.length <= 7 || i % 2 === 0,
  );

  return (
    <div className="text-sm">
      <ul className="space-y-1">
        {rows.map(({ m, value, ci }) => {
          const text = ci
            ? `${labels.get(m.name)}: ROC-AUC ${f3.format(value)}, %95 aralık ${f3.format(ci.ci_low)}–${f3.format(ci.ci_high)}`
            : `${labels.get(m.name)}: ROC-AUC ${f3.format(value)}`;
          return (
            <li
              key={m.name}
              title={text}
              className="grid grid-cols-[minmax(0,1fr)_3.5rem] items-center gap-x-3 rounded py-1.5 hover:bg-canvas sm:grid-cols-[minmax(0,15rem)_minmax(0,1fr)_3.5rem]"
            >
              {/* Dar ekranda ad kendi satırındadır; çubuk tam genişliği kullanır. */}
              <span className="col-span-2 sm:col-span-1 sm:truncate">{labels.get(m.name)}</span>
              <span aria-hidden="true" className="relative mx-2 h-6">
                {ticks.map((t) => (
                  <span key={t} className="absolute inset-y-0 w-px bg-[#e7e7e7]" style={{ left: pos(t) }} />
                ))}
                {ci && (
                  <span
                    className="absolute top-1/2 h-0.5 -translate-y-1/2 bg-[#257de0]"
                    style={{ left: pos(ci.ci_low), width: `calc(${pos(ci.ci_high)} - ${pos(ci.ci_low)})` }}
                  />
                )}
                <span
                  className="absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full bg-[#257de0] ring-2 ring-surface"
                  style={{ left: pos(value) }}
                />
              </span>
              <span className="text-right font-medium tabular-nums">{f3.format(value)}</span>
              <span className="sr-only">{text}</span>
            </li>
          );
        })}
      </ul>
      <div
        aria-hidden="true"
        className="grid grid-cols-[minmax(0,1fr)_3.5rem] gap-x-3 sm:grid-cols-[minmax(0,15rem)_minmax(0,1fr)_3.5rem]"
      >
        <span className="hidden sm:block" />
        <span className="relative mx-2 h-5 border-t border-[#c2c2c2] text-xs text-muted">
          {ticks.map((t, i) => (
            // Dar ekranda yalnızca iki uç etiketi sığar; ara etiketler gizlenir, çizgileri kalır.
            <span
              key={t}
              className={`absolute top-1 -translate-x-1/2 tabular-nums ${i === 0 || i === ticks.length - 1 ? "" : "hidden sm:block"}`}
              style={{ left: pos(t) }}
            >
              {f3.format(t)}
            </span>
          ))}
        </span>
        <span />
      </div>
      <p className="mt-2 text-xs text-muted">
        Nokta ROC-AUC değerini, yatay çizgi %95 güven aralığını gösterir. Eksen sıfırdan başlamaz.
      </p>
    </div>
  );
}
