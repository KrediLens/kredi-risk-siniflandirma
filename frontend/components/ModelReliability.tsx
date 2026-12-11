"use client";

import { formatInteger } from "@/lib/format";
import type { InputWarning, TestResults } from "@/lib/types";
import { useApiData } from "@/lib/useApiData";
import { CardHeader } from "./PageHero";

const dec = (n: number, d = 3) => n.toLocaleString("tr-TR", { minimumFractionDigits: d, maximumFractionDigits: d });
const signed = (n: number, d = 3) => `${n >= 0 ? "+" : "−"}${dec(Math.abs(n), d)}`;

/**
 * Modelin 2015 test kümesindeki başarısı (GET /models/test-results) ve bu başvurunun girdi uyarıları.
 * Test sonuçları yalnızca sonucu üreten model değerlendirilen modelse gösterilir.
 */
export default function ModelReliability({ modelVersion, warnings }: { modelVersion: string; warnings: InputWarning[] }) {
  const { data } = useApiData<TestResults>("/models/test-results");
  const matches = data !== undefined && data !== null && data.model?.version === modelVersion;
  const h3 = matches ? data.hypotheses.H3 : undefined;
  const h4 = matches ? data.hypotheses.H4?.roc_auc_diff : undefined;
  const ece = matches ? data.calibration?.ece : undefined;

  return (
    <section aria-labelledby="guven-baslik" className="card flex flex-col p-6 sm:p-7">
      <CardHeader
        id="guven-baslik"
        title="Model güvenilirliği"
        description={
          matches && data.n
            ? `Model, eğitimde hiç görmediği ${formatInteger(data.n)} kredilik 2015 test kümesinde ölçüldü.`
            : "Bu sonucu üreten modelin test kümesi sonucu bulunamadı."
        }
      />

      {h3 && (
        <div className="mt-5">
          <div className="flex items-baseline justify-between gap-3">
            <span className="text-sm text-muted">Ayırt etme gücü (ROC-AUC)</span>
            <span className="num text-2xl font-semibold">{dec(h3.roc_auc)}</span>
          </div>
          {/* 0,5 rastgele tahmin, 1 kusursuz ayrım; güven aralığı ve dönem hedefi işaretli */}
          <div aria-hidden="true" className="relative mt-3 h-2 rounded-full bg-soft">
            <div className="absolute inset-y-0 left-0 rounded-full bg-petrol-500" style={{ width: `${((h3.roc_auc - 0.5) / 0.5) * 100}%` }} />
            <div className="absolute -inset-y-1.5 w-px bg-ink" style={{ left: `${((h3.target - 0.5) / 0.5) * 100}%` }} />
          </div>
          <div aria-hidden="true" className="num mt-1.5 flex justify-between text-xs text-muted">
            <span>0,5 rastgele</span>
            <span>hedef {dec(h3.target, 2)}</span>
            <span>1,0</span>
          </div>
          <p className="mt-2 text-xs text-muted">
            %95 güven aralığı {dec(h3.ci_low)}–{dec(h3.ci_high)}. {h3.met ? "Dönem hedefi karşılandı." : "Dönem hedefi karşılanmadı."}
          </p>
        </div>
      )}

      {(ece !== undefined || h4) && (
        <dl className="mt-5 grid grid-cols-2 gap-3">
          {ece !== undefined && (
            <div className="rounded-lg bg-soft px-3.5 py-3">
              <dt className="text-xs text-muted">Kalibrasyon hatası (ECE)</dt>
              <dd className="num mt-0.5 text-lg font-semibold">{dec(ece, 4)}</dd>
            </div>
          )}
          {h4 && (
            <div className="rounded-lg bg-soft px-3.5 py-3">
              <dt className="text-xs text-muted">Kurum notuna göre fark</dt>
              <dd className="num mt-0.5 text-lg font-semibold">{signed(h4.diff)}</dd>
            </div>
          )}
        </dl>
      )}

      <div className="mt-5 border-t border-line/70 pt-4">
        <h3 className="text-sm font-semibold">Girdi denetimi</h3>
        {warnings.length === 0 ? (
          <p className="mt-1 text-sm text-muted">
            <span aria-hidden="true" className="text-risk-low">✓ </span>
            Tüm girdiler eğitim verisindeki olağan aralıkta.
          </p>
        ) : (
          <ul className="mt-2 space-y-2">
            {warnings.map((w) => (
              <li key={w.field} className="rounded-lg border border-risk-mid/30 bg-risk-mid-bg px-3.5 py-2.5 text-sm text-[#7a4203]">
                <span aria-hidden="true" className="font-semibold">! </span>
                {w.message}
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
