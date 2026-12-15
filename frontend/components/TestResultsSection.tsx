"use client";

import { formatDateTime } from "@/lib/format";
import type { TestResults } from "@/lib/types";
import { CardHeader } from "./PageHero";
import ScrollRegion from "./ScrollRegion";

const fmt = (n: number, d: number) => n.toLocaleString("tr-TR", { minimumFractionDigits: d, maximumFractionDigits: d });
const signed = (n: number, d: number) => `${n > 0 ? "+" : n < 0 ? "−" : ""}${fmt(Math.abs(n), d)}`;
const range = (lo: number, hi: number, d: number, sign = false) =>
  sign ? `${signed(lo, d)} – ${signed(hi, d)}` : `${fmt(lo, d)} – ${fmt(hi, d)}`;

function Verdict({ ok, yes, no }: { ok: boolean; yes: string; no: string }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-xs font-semibold ${
        ok ? "border-risk-low/40 bg-risk-low-bg text-risk-low" : "border-risk-high/40 bg-risk-high-bg text-risk-high"
      }`}
    >
      <span aria-hidden="true">{ok ? "✓" : "✕"}</span>
      {ok ? yes : no}
    </span>
  );
}

/**
 * Dönem sonunda bir kez açılan 2015 test kümesinin sonuçları (GET /models/test-results). Sayılar dosyadan
 * olduğu gibi okunur; doğrulama tablosundan farklı olarak model seçimine hiç girmemiş veridir.
 */
export default function TestResultsSection({ data }: { data: TestResults }) {
  const h = data.hypotheses;
  const rows: { key: string; label: string; claim: string; value: string; ci: string; verdict: React.ReactNode }[] = [];
  if (h.H3)
    rows.push({
      key: "H3",
      label: "H3",
      claim: `Ana modelin ROC-AUC'si en az ${fmt(h.H3.target, 2)}`,
      value: fmt(h.H3.roc_auc, 4),
      ci: range(h.H3.ci_low, h.H3.ci_high, 4),
      verdict: <Verdict ok={h.H3.met} yes="Karşılandı" no="Karşılanmadı" />,
    });
  if (h.H4?.roc_auc_diff)
    rows.push({
      key: "H4-auc",
      label: "H4",
      claim: "Aynı red oranında kurum notundan yüksek ROC-AUC",
      value: signed(h.H4.roc_auc_diff.diff, 4),
      ci: range(h.H4.roc_auc_diff.ci_low, h.H4.roc_auc_diff.ci_high, 4, true),
      verdict: <Verdict ok={h.H4.supported} yes="Desteklendi" no="Desteklenmedi" />,
    });
  if (h.H4?.net_profit_diff_per_1000)
    rows.push({
      key: "H4-kar",
      label: "H4",
      claim: "Kurum notuna göre net kâr farkı (1.000 $ başına)",
      value: `${signed(h.H4.net_profit_diff_per_1000.diff, 2)} $`,
      ci: `${range(h.H4.net_profit_diff_per_1000.ci_low, h.H4.net_profit_diff_per_1000.ci_high, 2, true)} $`,
      verdict: <Verdict ok={h.H4.supported} yes="Desteklendi" no="Desteklenmedi" />,
    });
  if (h.H5)
    rows.push({
      key: "H5",
      label: "H5",
      claim: `Yüksek grubun batık oranı Düşük grubunkinin en az ${fmt(h.H5.required, 0)} katı`,
      value: `${fmt(h.H5.ratio, 2)} kat`,
      ci: range(h.H5.ci_low, h.H5.ci_high, 2),
      verdict: <Verdict ok={h.H5.met} yes="Sağlandı" no="Sağlanmadı" />,
    });
  if (h.H8?.model_minus_accept_all)
    rows.push({
      key: "H8",
      label: "H8",
      claim: "Tümünü kabule göre net kâr farkı (1.000 $ başına)",
      value: `${signed(h.H8.model_minus_accept_all.diff, 2)} $`,
      ci: `${range(h.H8.model_minus_accept_all.ci_low, h.H8.model_minus_accept_all.ci_high, 2, true)} $`,
      verdict: <Verdict ok={h.H8.model_minus_accept_all.ci_low > 0} yes="Pozitif" no="Belirsiz" />,
    });

  return (
    <section aria-labelledby="test-baslik" className="card p-6 sm:p-7" data-testid="test-sonuclari">
      <CardHeader
        id="test-baslik"
        title="Test kümesi sonuçları (2015)"
        description={
          <>
            Model seçimine hiç girmemiş {data.n ? `${data.n.toLocaleString("tr-TR")} kredilik ` : ""}2015 kümesinde,
            dondurulmuş model ve eşiklerle bir kez ölçüldü
            {data.run_at ? ` (${formatDateTime(data.run_at)})` : ""}. Bunlar projenin son sonuçlarıdır.
          </>
        }
      />

      <ScrollRegion label="Hipotez sonuçları tablosu" className="mt-5">
        <table className="w-full min-w-[30rem] text-sm">
          <thead>
            <tr className="border-b border-line text-left text-muted">
              <th scope="col" className="py-2 pr-4 font-medium">Hipotez</th>
              <th scope="col" className="py-2 pr-4 text-right font-medium">Değer</th>
              <th scope="col" className="py-2 pr-4 text-right font-medium">%95 aralık</th>
              <th scope="col" className="py-2 text-right font-medium">Sonuç</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.key} className="border-b border-line/70">
                <th scope="row" className="py-2.5 pr-4 text-left font-normal">
                  <span className="num mr-2 font-semibold text-petrol-600">{r.label}</span>
                  {r.claim}
                </th>
                <td className="num whitespace-nowrap py-2.5 pr-4 text-right font-semibold">{r.value}</td>
                <td className="num whitespace-nowrap py-2.5 pr-4 text-right text-muted">{r.ci}</td>
                <td className="py-2.5 text-right">{r.verdict}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </ScrollRegion>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        {h.H2 && (
          <div>
            <h3 className="text-sm font-semibold">Model kolları: test ROC-AUC</h3>
            <ul className="mt-2 divide-y divide-line/70">
              {h.H2.arms.map((a) => (
                <li key={a.model} className="flex items-baseline justify-between gap-x-4 py-2 text-sm">
                  <span className="min-w-0">{a.label}</span>
                  <span className="num shrink-0 whitespace-nowrap">
                    <span className="font-semibold">{fmt(a.roc_auc, 4)}</span>
                    <span className="ml-2 text-xs text-muted">{range(a.roc_auc_ci_low, a.roc_auc_ci_high, 4)}</span>
                  </span>
                </li>
              ))}
            </ul>
            {h.H2.note && <p className="mt-1 text-xs text-muted">{h.H2.note}</p>}
          </div>
        )}
        {data.calibration && (
          <dl className="grid grid-cols-2 content-start gap-3">
            <div className="rounded-lg bg-soft px-3.5 py-3">
              <dt className="text-xs text-muted">Kalibrasyon hatası (ECE)</dt>
              <dd className="num mt-0.5 text-lg font-semibold">{fmt(data.calibration.ece, 4)}</dd>
            </div>
            <div className="rounded-lg bg-soft px-3.5 py-3">
              <dt className="text-xs text-muted">Ortalama tahmin − gözlenen</dt>
              <dd className="num mt-0.5 text-lg font-semibold">
                {signed(data.calibration.mean_pred_minus_observed * 100, 2)} puan
              </dd>
            </div>
          </dl>
        )}
      </div>
    </section>
  );
}
