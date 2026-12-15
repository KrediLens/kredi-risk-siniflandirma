"use client";

import { distinctModelLabels, familyLabel, weightingLabel } from "@/lib/models";
import type { ModelMetrics, ModelMetricsResponse, TestResults } from "@/lib/types";
import { useApiData } from "@/lib/useApiData";
import AucDotPlot from "./AucDotPlot";
import ScrollRegion from "./ScrollRegion";
import { EmptyState, ErrorState, LoadingState } from "./StateViews";
import TestResultsSection from "./TestResultsSection";

const f3 = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 3, maximumFractionDigits: 3 });
const f4 = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 4, maximumFractionDigits: 4 });
const signed3 = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 3, maximumFractionDigits: 3, signDisplay: "exceptZero" });
const int = new Intl.NumberFormat("tr-TR");
const num = (fmt: Intl.NumberFormat, x: number | null | undefined) => (typeof x === "number" ? fmt.format(x) : "—");

function Tag({ children }: { children: React.ReactNode }) {
  return (
    <span className="mr-1.5 inline-block whitespace-nowrap rounded border border-brand/40 bg-soft px-1.5 py-0.5 text-xs font-medium text-brand-dark">
      {children}
    </span>
  );
}

export default function ModelsView() {
  const { data, error, reload } = useApiData<ModelMetricsResponse>("/models/metrics");
  // Test sonuçları ayrı uç noktadan gelir; dosya yoksa (503) bölüm gösterilmez, sayfa doğrulama ölçütleriyle kalır.
  const test = useApiData<TestResults>("/models/test-results").data;

  if (error) {
    return (
      <ErrorState
        error={error}
        onRetry={reload}
        title={error.status === 503 ? "Model ölçütleri şu an sunulamıyor" : "Model ölçütleri alınamadı"}
      />
    );
  }
  if (!data) return <LoadingState label="Model ölçütleri yükleniyor…" shape="table" />;
  if (data.models.length === 0) {
    return <EmptyState title="Ölçüt dosyasında model yok">Kaynak: {data.source}</EmptyState>;
  }

  const setKey = data.evaluation_set;
  const candidate = data.main_model_candidate?.name;
  const main = data.main_model;
  const byName = (name: string | null | undefined) => data.models.find((m) => m.name === name);
  const mainModel = byName(main?.name);
  const previousModel = main?.changed ? byName(main.previous) : undefined;
  const mainDiff = mainModel?.diff_vs_main?.roc_auc;
  const labels = distinctModelLabels(data.models);
  const n = data.models[0]?.metrics[setKey]?.n;

  return (
    <div className="space-y-6">
      <p role="note" className="rounded-lg border border-line bg-surface px-4 py-3 text-sm">
        Ölçütler <strong>doğrulama kümesinde</strong> hesaplanmıştır
        {data.evaluation_set_description && <>: {data.evaluation_set_description}</>}
        {typeof n === "number" && <>; {int.format(n)} kredi</>}.{" "}
        {test
          ? "Bu tablo model seçimi içindir; projenin son sonuçları aşağıdaki test kümesi bölümündedir."
          : data.test_set_opened
            ? "Test kümesi açılmıştır."
            : "Test kümesi henüz açılmadı; bu değerler son sonuç değildir."}
      </p>

      {test && <TestResultsSection data={test} />}

      <section aria-labelledby="auc-baslik" className="card p-6">
        <h2 id="auc-baslik" className="text-base font-semibold">
          Doğrulama kümesinde ayırt etme gücü: ROC-AUC ve %95 güven aralığı
        </h2>
        <div className="mt-4">
          <AucDotPlot models={data.models} setKey={setKey} />
        </div>
      </section>

      <section aria-labelledby="tablo-baslik" className="card p-6">
        <h2 id="tablo-baslik" className="text-base font-semibold">
          Doğrulama kümesi ölçüt tablosu
        </h2>
        <ScrollRegion label="Model ölçütleri tablosu" className="mt-3">
          <table className="w-full min-w-[52rem] text-sm">
            <thead>
              <tr className="border-b border-line text-left text-muted">
                <th scope="col" className="py-2 pr-4 font-medium">Model</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Ağaç</th>
                <th scope="col" className="whitespace-nowrap py-2 pr-4 text-right font-medium">ROC-AUC</th>
                <th scope="col" className="whitespace-nowrap py-2 pr-4 text-right font-medium">%95 aralık</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">KS</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">Brier</th>
                <th scope="col" className="py-2 pr-4 text-right font-medium">ECE</th>
                <th scope="col" className="py-2 text-right font-medium">Lojistik regresyona göre ROC-AUC farkı</th>
              </tr>
            </thead>
            <tbody>
              {data.models.map((m: ModelMetrics) => {
                const s = m.metrics[setKey] ?? {};
                const ci = m.ci?.roc_auc;
                const diff = m.diff_vs_lr?.roc_auc;
                return (
                  <tr key={m.name} className="border-b border-line/60 align-top">
                    <th scope="row" className="py-2 pr-4 text-left font-medium">
                      <span className="mr-2">{familyLabel(m.family)}</span>
                      {m.name === candidate && <Tag>Ana model adayı</Tag>}
                      {m.name === main?.name && <Tag>Ana model</Tag>}
                      {m.is_active && <Tag>API’de yüklü</Tag>}
                      <span className="block text-xs font-normal text-muted">
                        {m.weighting && <>{weightingLabel(m.weighting)} · </>}
                        {m.name}
                        {typeof m.n_input_columns === "number" && <> · {m.n_input_columns} girdi</>}
                        {m.source_task && <> · {m.source_task}</>}
                      </span>
                    </th>
                    <td className="whitespace-nowrap py-2 pr-4 text-right tabular-nums">{num(int, m.n_trees)}</td>
                    <td className="whitespace-nowrap py-2 pr-4 text-right tabular-nums">{num(f3, s.roc_auc)}</td>
                    <td className="whitespace-nowrap py-2 pr-4 text-right tabular-nums">
                      {ci ? `${f3.format(ci.ci_low)} – ${f3.format(ci.ci_high)}` : "—"}
                    </td>
                    <td className="whitespace-nowrap py-2 pr-4 text-right tabular-nums">{num(f3, s.ks)}</td>
                    <td className="whitespace-nowrap py-2 pr-4 text-right tabular-nums">{num(f4, s.brier)}</td>
                    <td className="whitespace-nowrap py-2 pr-4 text-right tabular-nums">{num(f4, s.ece)}</td>
                    <td className="whitespace-nowrap py-2 text-right tabular-nums">
                      {diff ? `${signed3.format(diff.diff)} (${signed3.format(diff.ci_low)} – ${signed3.format(diff.ci_high)})` : "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </ScrollRegion>
        <p className="mt-3 text-xs text-muted">
          ROC-AUC ve KS için yüksek, Brier ve ECE için düşük değer daha iyidir. Fark sütunundaki ayraç, eşli yeniden
          örneklemeyle bulunan %95 aralıktır; aralık sıfırı içermiyorsa fark anlamlıdır.
        </p>
      </section>

      <section aria-labelledby="not-baslik" className="card p-6 text-sm">
        <h2 id="not-baslik" className="text-base font-semibold">
          Notlar ve kaynak
        </h2>
        {data.main_model_candidate?.name && (
          <p className="mt-3">
            <strong>Ana model adayı:</strong>{" "}
            {labels.get((data.models.find((m) => m.name === candidate) ?? data.models[0]).name)}
            {data.main_model_candidate.criterion && <>; ölçüt: {data.main_model_candidate.criterion}</>}.
            {data.main_model_candidate.note && <> {data.main_model_candidate.note}</>}
          </p>
        )}
        {main && mainModel && (
          <p className="mt-3" data-testid="ana-model">
            <strong>Ana model:</strong> {labels.get(mainModel.name)}
            {previousModel && (
              <>
                ; önceki ana model {labels.get(previousModel.name)}
                {mainDiff && (
                  <>
                    , ROC-AUC farkı {signed3.format(mainDiff.diff)} (%95 aralık {signed3.format(mainDiff.ci_low)} –{" "}
                    {signed3.format(mainDiff.ci_high)})
                  </>
                )}
              </>
            )}
            {main.changed === false && <>; ana model değişmedi</>}.{main.rule && <> Kural: {main.rule}</>}
            {main.reason && <> {main.reason}</>}
          </p>
        )}
        {data.notes.length > 0 && (
          <ul className="mt-3 list-disc space-y-1 pl-5 text-muted">
            {data.notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        )}
        <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-xs text-muted">
          <dt>Kaynak dosya</dt>
          <dd className="break-all">{data.source}</dd>
          {data.git_commit && (
            <>
              <dt>Üretildiği commit</dt>
              <dd className="break-all">{data.git_commit.slice(0, 10)}</dd>
            </>
          )}
          {data.active_model_version && (
            <>
              <dt>API’de yüklü model</dt>
              <dd className="break-all">{data.active_model_version}</dd>
            </>
          )}
        </dl>
      </section>
    </div>
  );
}
