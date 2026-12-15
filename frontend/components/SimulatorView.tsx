"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useEffect, useMemo, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { parseNumber } from "@/lib/applicationForm";
import { BUREAU_SPECS, formatBureau, hasBureauValue, inputLabel, isInteger, NO_DELINQ_FIELD, NO_DELINQ_TEXT, type BureauSpec } from "@/lib/bureau";
import { formatDay, formatPercent } from "@/lib/format";
import { empLengthLabel, HOME_OWNERSHIP_LABELS, PURPOSE_LABELS } from "@/lib/labels";
import {
  sameScenario,
  sampleScenario,
  scenarioFromStored,
  SLIDERS,
  toApplication,
  type NumericField,
  type Scenario,
  type SliderSpec,
} from "@/lib/simulator";
import type { ApplicationDetail, HomeOwnership, PredictionResponse, Purpose } from "@/lib/types";
import { useApiData } from "@/lib/useApiData";
import ErrorNotice from "./ErrorNotice";
import ExplanationSection from "./ExplanationSection";
import InputWarnings from "./InputWarnings";
import ModelWarnings from "./ModelWarnings";
import ProbabilityScale from "./ProbabilityScale";
import RiskBadge from "./RiskBadge";
import { ErrorState, LoadingState } from "./StateViews";

/** Kaydırıcı her adımda istek atmasın diye son değişiklikten sonra beklenen süre. */
const DEBOUNCE_MS = 300;

/** Başlangıç başvurusunu belirler: ?basvuru=<no> varsa kayıtlı başvuru, yoksa örnek başvuru. */
export default function SimulatorView() {
  const requested = useSearchParams().get("basvuru");
  const id = requested && /^\d+$/.test(requested) ? requested : null;
  const { data, error, loading, reload } = useApiData<ApplicationDetail>(id ? `/applications/${id}` : null);
  const sample = useMemo(() => sampleScenario(), []);

  if (id === null) {
    return (
      <SimulatorBody
        key="ornek"
        base={sample}
        source={requested ? `“${requested}” geçerli bir başvuru numarası değil; örnek başvuru kullanılıyor.` : "Örnek başvuru kullanılıyor."}
      />
    );
  }
  if (error?.status === 404) {
    return <SimulatorBody key="ornek" base={sample} source={`${id} numaralı başvuru bulunamadı; örnek başvuru kullanılıyor.`} />;
  }
  if (error) return <ErrorState error={error} onRetry={reload} title="Başvuru alınamadı" />;
  if (loading || !data) return <LoadingState label="Başvuru yükleniyor…" />;
  return <SimulatorBody key={data.id} base={scenarioFromStored(data.application)} source={null} applicationId={data.id} />;
}

function SimulatorBody({ base, source, applicationId }: { base: Scenario; source: string | null; applicationId?: number }) {
  const [scenario, setScenario] = useState<Scenario>(base);
  const [baseline, setBaseline] = useState<PredictionResponse | null>(null);
  const [current, setCurrent] = useState<{ scenario: Scenario; result: PredictionResponse } | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [bureauOpen, setBureauOpen] = useState(() => hasBureauValue(base));
  const [resets, setResets] = useState(0);
  const unchanged = sameScenario(scenario, base);

  // Başlangıç başvurusunun sonucu (karşılaştırmanın sabit ucu).
  useEffect(() => {
    const controller = new AbortController();
    api
      .simulate(toApplication(base), controller.signal)
      .then((result) => setBaseline(result))
      .catch((e: unknown) => {
        if (!controller.signal.aborted) setError(e instanceof ApiError ? e : new ApiError("Beklenmeyen bir hata oluştu.", 0, null));
      });
    return () => controller.abort();
  }, [base, attempt]);

  // Değişen senaryo: son değişiklikten DEBOUNCE_MS sonra istenir; yeni değişiklik öncekini iptal eder.
  useEffect(() => {
    if (unchanged) return;
    const controller = new AbortController();
    const timer = setTimeout(() => {
      api
        .simulate(toApplication(scenario), controller.signal)
        .then((result) => {
          setCurrent({ scenario, result });
          setError(null);
        })
        .catch((e: unknown) => {
          if (!controller.signal.aborted) setError(e instanceof ApiError ? e : new ApiError("Beklenmeyen bir hata oluştu.", 0, null));
        });
    }, DEBOUNCE_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [scenario, unchanged, attempt]);

  const set = <K extends keyof Scenario>(key: K, value: Scenario[K]) => setScenario((s) => ({ ...s, [key]: value }));
  // Gösterilen sonuç: değişiklik yoksa başlangıç; varsa bu senaryoya ait son yanıt (yoksa eski yanıt "güncelleniyor" olarak durur).
  const shown = unchanged ? baseline : (current?.result ?? baseline);
  const pending = !unchanged && current?.scenario !== scenario && !error;

  const changes = SLIDERS.filter((s) => scenario[s.field] !== base[s.field]).map(
    (s) => `${s.label.replace(/ \([^)]*\)$/, "")}: ${describe(s, base[s.field])} → ${describe(s, scenario[s.field])}`,
  );
  for (const s of BUREAU_SPECS) {
    if (scenario[s.field] !== base[s.field]) changes.push(`${s.label}: ${formatBureau(s, base[s.field])} → ${formatBureau(s, scenario[s.field])}`);
  }
  if (scenario.purpose !== base.purpose) changes.push(`Kredi amacı: ${PURPOSE_LABELS[base.purpose]} → ${PURPOSE_LABELS[scenario.purpose]}`);
  if (scenario.home_ownership !== base.home_ownership)
    changes.push(`Ev sahipliği: ${HOME_OWNERSHIP_LABELS[base.home_ownership]} → ${HOME_OWNERSHIP_LABELS[scenario.home_ownership]}`);
  if (scenario.emp_length !== base.emp_length)
    changes.push(`Çalışma süresi: ${empLengthLabel(base.emp_length)} → ${empLengthLabel(scenario.emp_length)}`);

  const select = "mt-1 block w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm";

  return (
    <div className="space-y-6">
      {source && (
        <p role="note" className="rounded-lg border border-line bg-surface px-4 py-3 text-sm text-muted">
          {source} Kendi başvurunuzla başlamak için{" "}
          <Link href="/gecmis" className="font-medium text-brand underline">
            başvuru geçmişinden
          </Link>{" "}
          bir sonucu açıp “Simülatörde aç” bağlantısını kullanın.
        </p>
      )}
      {applicationId !== undefined && (
        <p className="card px-5 py-3.5 text-sm text-muted">
          Başlangıç:{" "}
          <Link href={`/sonuc/${applicationId}`} className="font-medium text-brand underline">
            {applicationId} numaralı başvuru
          </Link>
          {base.application_date && <> · başvuru tarihi {formatDay(base.application_date)}</>}
        </p>
      )}
      {shown && <ModelWarnings isMock={shown.is_mock_model} provisional={shown.thresholds_provisional} />}

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)] lg:items-start">
        <form
          aria-label="Senaryo değerleri"
          onSubmit={(e) => e.preventDefault()}
          className="card space-y-5 p-6 sm:p-7"
        >
          {SLIDERS.map((spec) => (
            <SliderField
              key={spec.field}
              spec={spec}
              value={scenario[spec.field]}
              baseValue={base[spec.field]}
              onChange={(v) => set(spec.field, v as Scenario[NumericField])}
            />
          ))}
          <div className="grid gap-4 sm:grid-cols-3">
            <label className="text-sm font-medium">
              Kredi amacı
              <select className={select} value={scenario.purpose} onChange={(e) => set("purpose", e.target.value as Purpose)}>
                {Object.entries(PURPOSE_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-sm font-medium">
              Ev sahipliği durumu
              <select
                className={select}
                value={scenario.home_ownership}
                onChange={(e) => set("home_ownership", e.target.value as HomeOwnership)}
              >
                {Object.entries(HOME_OWNERSHIP_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <label className="text-sm font-medium">
              Çalışma süresi
              <select
                className={select}
                value={scenario.emp_length ?? ""}
                onChange={(e) => set("emp_length", e.target.value === "" ? null : Number(e.target.value))}
              >
                <option value="">{empLengthLabel(null)}</option>
                {Array.from({ length: 11 }, (_, years) => (
                  <option key={years} value={years}>
                    {empLengthLabel(years)}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <details open={bureauOpen} onToggle={(e) => setBureauOpen(e.currentTarget.open)} className="rounded-lg border border-line p-4">
            <summary className="cursor-pointer text-sm font-semibold">
              Kredi raporu bilgileri <span className="font-normal text-muted">({BUREAU_SPECS.length} alan)</span>
            </summary>
            <p id="sim-kredi-raporu-aciklama" className="mt-2 text-xs text-muted">
              Boş kutu “bilinmiyor” demektir. Değer yazıp Enter’a basın ya da kutudan çıkın.
            </p>
            <div role="group" aria-label="Kredi raporu bilgileri" aria-describedby="sim-kredi-raporu-aciklama" className="mt-3 grid gap-4 sm:grid-cols-2">
              {BUREAU_SPECS.map((spec) => (
                <BureauBox
                  // Başlangıca dönüldüğünde kutudaki yarım kalmış metin de silinsin.
                  key={`${spec.field}-${resets}`}
                  spec={spec}
                  value={scenario[spec.field]}
                  baseValue={base[spec.field]}
                  onChange={(v) => set(spec.field, v)}
                />
              ))}
            </div>
          </details>
          <p className="text-xs text-muted">
            En eski kredi hesabının açılış tarihi ({formatDay(base.earliest_cr_line)}) simülatörde değiştirilmez.
          </p>
          <button
            type="button"
            disabled={unchanged}
            onClick={() => {
              setScenario(base);
              setError(null);
              setResets((n) => n + 1);
            }}
            className="rounded-lg border border-line bg-surface px-4 py-2 text-sm font-medium hover:bg-soft disabled:cursor-not-allowed disabled:opacity-50"
          >
            Başlangıç değerlerine dön
          </button>
        </form>

        <section
          aria-labelledby="senaryo-sonuc"
          className="space-y-4 card p-5 lg:sticky lg:top-4"
        >
          <h2 id="senaryo-sonuc" className="text-base font-semibold">
            Senaryonun sonucu
          </h2>
          {error && (
            <div className="space-y-2">
              <ErrorNotice error={error} title="Senaryo hesaplanamadı" />
              <button
                type="button"
                onClick={() => {
                  setError(null);
                  setAttempt((n) => n + 1);
                }}
                className="rounded-lg border border-line bg-surface px-3 py-1.5 text-sm font-medium hover:bg-soft"
              >
                Yeniden dene
              </button>
            </div>
          )}
          {!shown && !error && <p className="text-sm text-muted">Hesaplanıyor…</p>}
          {shown && (
            // Ekran okuyucu yalnızca sonuç yerleşince duyurur. Güncellenirken metin soluklaştırılmaz
            // (kontrast düşerdi); durum aşağıdaki "Güncelleniyor…" satırıyla bildirilir.
            <div aria-live="polite" aria-busy={pending} data-testid="senaryo-sonucu">
              <RiskBadge group={shown.risk_group} size="lg" />
              <p className="mt-3">
                <span className="block text-sm text-muted">Geri ödenmeme olasılığı</span>
                <span className="text-3xl font-semibold tabular-nums">{formatPercent(shown.probability_default)}</span>
              </p>
              {baseline && (
                <p className="mt-2 text-sm" data-testid="karsilastirma">
                  {unchanged ? (
                    <span className="text-muted">Başlangıç değerleri; henüz değişiklik yok.</span>
                  ) : (
                    <Comparison baseline={baseline} current={shown} />
                  )}
                </p>
              )}
              {typeof shown.thresholds.low === "number" && typeof shown.thresholds.high === "number" && (
                <div className="mt-4">
                  <ProbabilityScale probability={shown.probability_default} low={shown.thresholds.low} high={shown.thresholds.high} />
                </div>
              )}
            </div>
          )}
          <p className="text-xs text-muted" role="status">
            {pending ? "Güncelleniyor…" : " "}
          </p>
          {shown && ((shown.input_warnings?.length ?? 0) > 0 || shown.input_warnings_checked === false) && (
            // Yalnızca söylenecek bir şey varken gösterilir; "hepsi olağan" satırı her adımda yinelenmez.
            <div data-testid="girdi-denetimi">
              <h3 className="text-sm font-semibold">Girdi denetimi</h3>
              <InputWarnings warnings={shown.input_warnings ?? []} checked={shown.input_warnings_checked} />
            </div>
          )}
          {changes.length > 0 && (
            <div>
              <h3 className="text-sm font-semibold">Değiştirilenler</h3>
              <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm">
                {changes.map((c) => (
                  <li key={c}>{c}</li>
                ))}
              </ul>
            </div>
          )}
          <p className="text-xs text-muted">
            Bu bir “ne olurdu” hesabıdır; tavsiye ya da karar değildir ve hiçbir şey kaydedilmez.
          </p>
        </section>
      </div>

      {shown && !pending && <ExplanationSection explanation={shown.explanation} probability={shown.probability_default} />}
    </div>
  );
}

function describe(spec: SliderSpec, value: number | null): string {
  return value === null ? "bilinmiyor" : spec.format(value);
}

/** Başlangıca göre fark: yüzde puan olarak ve risk grubu değiştiyse ayrıca yazıyla. */
function Comparison({ baseline, current }: { baseline: PredictionResponse; current: PredictionResponse }) {
  const points = (current.probability_default - baseline.probability_default) * 100;
  const magnitude = new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 1, maximumFractionDigits: 1 }).format(Math.abs(points));
  const direction = Math.abs(points) < 0.05 ? "değişmedi" : points > 0 ? `${magnitude} puan arttı` : `${magnitude} puan azaldı`;
  return (
    <>
      Başlangıç: <span className="font-medium tabular-nums">{formatPercent(baseline.probability_default)}</span> (
      {baseline.risk_group}). Olasılık <span className="font-medium">{direction}</span>
      {current.risk_group !== baseline.risk_group ? (
        <>
          ; risk grubu <span className="font-medium">{baseline.risk_group} → {current.risk_group}</span> oldu.
        </>
      ) : (
        <>; risk grubu aynı kaldı.</>
      )}
    </>
  );
}

/** Kredi raporu alanı: boş bırakılabilen sayı kutusu. Geçersiz metin kutuda kalır ve senaryoya yansımaz. */
function BureauBox({
  spec,
  value,
  baseValue,
  onChange,
}: {
  spec: BureauSpec;
  value: number | null;
  baseValue: number | null;
  onChange: (value: number | null) => void;
}) {
  const money = spec.kind === "money";
  const text = (n: number | null) => (n === null ? "" : money ? formatBureau(spec, n).replace(/ \$$/, "") : String(n).replace(".", ","));
  const [draft, setDraft] = useState<string | null>(null);
  const [invalid, setInvalid] = useState(false);
  const id = `sim-${spec.field}`;
  const integer = isInteger(spec);

  const commit = (raw: string) => {
    const empty = raw.trim() === "";
    const n = empty ? NaN : parseNumber(raw, true);
    const ok = empty || (!Number.isNaN(n) && (!integer || Number.isInteger(n)) && n >= 0 && n <= spec.max);
    setInvalid(!ok);
    if (!ok) return;
    setDraft(null);
    onChange(empty ? null : n);
  };

  return (
    <div>
      <label htmlFor={id} className="block text-sm font-medium">
        {inputLabel(spec)}
      </label>
      <input
        id={id}
        type="text"
        inputMode={integer ? "numeric" : "decimal"}
        autoComplete="off"
        aria-invalid={invalid || undefined}
        aria-describedby={invalid ? `${id}-hata` : undefined}
        placeholder={spec.field === NO_DELINQ_FIELD ? NO_DELINQ_TEXT : "bilinmiyor"}
        value={draft ?? text(value)}
        onChange={(e) => setDraft(e.target.value)}
        onBlur={(e) => draft !== null && commit(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === "Enter") {
            e.preventDefault();
            commit(e.currentTarget.value);
          }
        }}
        className="mt-1 block w-full rounded-lg border border-line bg-surface px-2 py-1.5 text-sm tabular-nums aria-[invalid=true]:border-risk-high"
      />
      {invalid ? (
        <p id={`${id}-hata`} className="mt-1 text-sm text-risk-high">
          {integer ? "Tam sayı girin: " : "Sayı girin: "}0 ile {spec.max.toLocaleString("tr-TR")} arasında.
        </p>
      ) : (
        value !== baseValue && <p className="mt-1 text-xs text-muted">Başlangıç: {formatBureau(spec, baseValue)}</p>
      )}
    </div>
  );
}

/** Kaydırıcı ve sayı kutusu aynı değeri gösterir; kutu, kaydırıcının aralığı dışındaki değerleri de kabul eder. */
function SliderField({
  spec,
  value,
  baseValue,
  onChange,
}: {
  spec: SliderSpec;
  value: number | null;
  baseValue: number | null;
  onChange: (value: number | null) => void;
}) {
  const text = (n: number | null) => (n === null ? "" : String(n).replace(".", ","));
  const [draft, setDraft] = useState<string | null>(null); // yazılırken geçici metin
  const [invalid, setInvalid] = useState(false);
  const optional = spec.field === "revol_util";
  const sliderMax = Math.max(spec.max, value ?? spec.max, baseValue ?? spec.max);
  const id = `sim-${spec.field}`;

  // Geçersiz metin kutuda kalır (kullanıcı düzeltebilsin) ve senaryoya yansımaz; geçerliyse senaryo güncellenir.
  const commit = (raw: string) => {
    const empty = raw.trim() === "";
    const n = empty ? NaN : parseNumber(raw, true);
    const ok = empty ? optional : !Number.isNaN(n) && (!spec.integer || Number.isInteger(n)) && n >= spec.hardMin && n <= spec.hardMax;
    setInvalid(!ok);
    if (!ok) return;
    setDraft(null);
    onChange(empty ? null : n);
  };

  return (
    <div>
      <div className="flex flex-wrap items-baseline justify-between gap-x-4">
        <label htmlFor={id} className="text-sm font-medium">
          {spec.label}
        </label>
        <span className="text-xs text-muted">
          {value !== baseValue ? `Başlangıç: ${describe(spec, baseValue)}` : " "}
        </span>
      </div>
      <div className="mt-1 flex items-center gap-3">
        <input
          id={id}
          type="range"
          min={spec.min}
          max={sliderMax}
          step={spec.step}
          value={value ?? spec.min}
          onChange={(e) => {
            setDraft(null);
            setInvalid(false);
            onChange(Number(e.target.value));
          }}
          aria-valuetext={value === null ? "bilinmiyor" : spec.format(value)}
          className="h-6 min-w-0 flex-1 accent-brand"
        />
        <input
          type="text"
          inputMode={spec.integer ? "numeric" : "decimal"}
          autoComplete="off"
          aria-label={`${spec.label}, sayı olarak`}
          aria-invalid={invalid || undefined}
          aria-describedby={invalid ? `${id}-hata` : undefined}
          placeholder={optional ? "bilinmiyor" : undefined}
          value={draft ?? text(value)}
          onChange={(e) => setDraft(e.target.value)}
          onBlur={(e) => draft !== null && commit(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") {
              e.preventDefault();
              commit(e.currentTarget.value);
            }
          }}
          className="w-28 rounded-lg border border-line bg-surface px-2 py-1.5 text-right text-sm tabular-nums aria-[invalid=true]:border-risk-high"
        />
      </div>
      {invalid && (
        <p id={`${id}-hata`} className="mt-1 text-sm text-risk-high">
          {spec.integer ? "Tam sayı girin: " : "Sayı girin: "}
          {spec.format(spec.hardMin)} ile {spec.format(spec.hardMax)} arasında.
        </p>
      )}
    </div>
  );
}
