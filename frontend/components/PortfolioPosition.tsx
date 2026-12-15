"use client";

import { formatInteger, formatPercent } from "@/lib/format";
import { RISK_FILL } from "@/lib/risk";
import type { ApplicationList, RiskGroup } from "@/lib/types";
import { useApiData } from "@/lib/useApiData";
import { CardHeader } from "./PageHero";

/**
 * Bu başvurunun, aynı modelle değerlendirilmiş son kayıtlı başvurular arasındaki yeri (en çok 200 kayıt).
 * Sahte modelle üretilmiş kayıtlar karşılaştırmaya girmez.
 */
/** Bir sütunda üst üste çizilen en çok nokta; fazlası grafiğin dışına taşardı. Sayılar alttaki kutularda tamdır. */
const MAX_STACK = 6;

export default function PortfolioPosition({
  id,
  probability,
  modelVersion,
  low,
  high,
}: {
  id: number;
  probability: number;
  modelVersion: string;
  low: number;
  high: number;
}) {
  const { data } = useApiData<ApplicationList>("/applications?limit=200");
  if (!data) return null;
  const others = data.items
    .filter((a) => a.id !== id && a.prediction && !a.prediction.is_mock_model && a.prediction.model_version === modelVersion)
    .map((a) => a.prediction!.probability_default);
  if (others.length < 5) return null;

  const riskier = others.filter((p) => p > probability).length;
  const safer = others.length - riskier;
  const max = Math.min(1, Math.max(0.4, ...others, probability) * 1.05);
  const x = (p: number) => `${(Math.min(p, max) / max) * 100}%`;
  const groupOf = (p: number): RiskGroup => (p < low ? "Düşük" : p < high ? "Orta" : "Yüksek");
  const counts = { Düşük: 0, Orta: 0, Yüksek: 0 } as Record<RiskGroup, number>;
  others.forEach((p) => counts[groupOf(p)]++);
  // Noktalar üst üste binmesin diye aynı yere düşenler yukarı doğru dizilir.
  const stacks = new Map<number, number>();
  const dots = others
    .slice()
    .sort((a, b) => a - b)
    .map((p) => {
      const bin = Math.round((Math.min(p, max) / max) * 60);
      const level = stacks.get(bin) ?? 0;
      stacks.set(bin, level + 1);
      return { p, level };
    })
    .filter((d) => d.level < MAX_STACK);

  return (
    <section aria-labelledby="portfoy-yer-baslik" className="card p-6 sm:p-7">
      <CardHeader
        id="portfoy-yer-baslik"
        title="Portföydeki yeri"
        description={`Aynı modelle değerlendirilen son ${formatInteger(others.length)} başvurudan ${formatInteger(riskier)} tanesi bu başvurudan daha riskli.`}
      />
      <div aria-hidden="true" data-testid="portfoy-yer-grafik" className="relative mt-12 h-24">
        {/* Grup bölgeleri */}
        <div className="absolute inset-x-0 bottom-5 top-0 flex overflow-hidden rounded-lg">
          <div style={{ width: x(low), background: "#e4f4ea" }} />
          <div style={{ width: `calc(${x(high)} - ${x(low)})`, background: "#fef1dc" }} />
          <div className="flex-1" style={{ background: "#fce8e8" }} />
        </div>
        {dots.map((d, i) => (
          <span
            key={i}
            data-testid="portfoy-yer-nokta"
            className="absolute size-2.5 -translate-x-1/2 rounded-full ring-1 ring-white"
            style={{ left: x(d.p), bottom: `calc(1.5rem + ${d.level * 11}px)`, background: RISK_FILL[groupOf(d.p)], opacity: 0.8 }}
          />
        ))}
        <div className="absolute bottom-5 top-[-0.75rem] w-0.5 -translate-x-1/2 bg-ink" style={{ left: x(probability) }}>
          <span className="num absolute -top-5 left-1/2 -translate-x-1/2 whitespace-nowrap rounded bg-ink px-1.5 text-xs font-semibold text-white">
            Bu başvuru
          </span>
        </div>
        <div className="num absolute inset-x-0 bottom-0 flex justify-between text-xs text-muted">
          <span>%0</span>
          <span>{`%${Math.round(max * 100)}`}</span>
        </div>
      </div>
      <dl className="mt-5 grid grid-cols-3 gap-3 text-center">
        {(["Düşük", "Orta", "Yüksek"] as RiskGroup[]).map((g) => (
          <div key={g} className="rounded-lg bg-soft px-2 py-3">
            <dt className="text-xs text-muted">{g} grubunda</dt>
            <dd className="num mt-0.5 text-lg font-semibold">{formatInteger(counts[g])}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-3 text-xs text-muted">
        Bu başvurunun olasılığı ({formatPercent(probability)}) karşılaştırılan başvuruların {formatInteger(safer)} tanesinden
        yüksek ya da eşit.
      </p>
    </section>
  );
}
