"use client";

import { useRouter } from "next/navigation";
import { Fragment, useRef, useState, useSyncExternalStore } from "react";
import { api, ApiError, fieldErrorsFrom } from "@/lib/api";
import {
  EMPTY_FORM,
  formatMoneyInput,
  MONEY_FIELDS,
  SAMPLES,
  toFormField,
  validateForm,
  type FormErrors,
  type FormField,
  type FormValues,
} from "@/lib/applicationForm";
import { BUREAU_SPECS, inputLabel, isInteger } from "@/lib/bureau";
import { clearDraft, parseDraft, readDraftRaw, readDraftVersion, saveDraft, subscribeDraftVersion } from "@/lib/formDraft";
import { empLengthLabel, HOME_OWNERSHIP_LABELS, PURPOSE_LABELS } from "@/lib/labels";
import { RISK_FILL } from "@/lib/risk";
import ErrorNotice from "./ErrorNotice";

const LABELS: Record<FormField, string> = {
  loan_amnt: "Kredi tutarı ($)",
  annual_inc: "Yıllık gelir ($)",
  dti: "Borç/gelir oranı (%)",
  emp_length: "Çalışma süresi",
  home_ownership: "Ev sahipliği durumu",
  purpose: "Kredi amacı",
  fico: "FICO puanı",
  open_acc: "Açık kredi hesabı sayısı",
  delinq_2yrs: "Son 2 yıldaki gecikme sayısı",
  revol_util: "Kart limiti kullanım oranı (%)",
  inq_last_6mths: "Son 6 aydaki kredi sorgusu sayısı",
  earliest_cr_line: "En eski kredi hesabının açılış tarihi",
  ...(Object.fromEntries(BUREAU_SPECS.map((s) => [s.field, inputLabel(s)])) as Record<(typeof BUREAU_SPECS)[number]["field"], string>),
};

const HINTS: Partial<Record<FormField, string>> = {
  loan_amnt: "Örnek: 10.000",
  annual_inc: "Başvuranın beyan ettiği yıllık gelir. Örnek: 60.000",
  dti: "Aylık borç ödemelerinin aylık gelire oranı.",
  fico: "300 ile 850 arasında.",
  revol_util: "Bilinmiyorsa boş bırakın.",
  emp_length: "Bilinmiyorsa “Bilinmiyor” seçin.",
  mths_since_last_delinq: "Kayıtlı gecikme yoksa boş bırakın.",
};

const hasBureauText = (v: FormValues) => BUREAU_SPECS.some((s) => v[s.field].trim() !== "");
const hasBureauError = (e: FormErrors) => BUREAU_SPECS.some((s) => e[s.field]);

const inputClass =
  "mt-1.5 block w-full rounded-lg border border-line bg-surface px-3.5 py-2 text-[15px] text-ink shadow-[inset_0_1px_2px_rgb(7_44_53/0.04)] transition-colors hover:border-petrol-500/50 focus:border-petrol-500 aria-[invalid=true]:border-risk-high";

/**
 * Bu sekmede daha önce girilen değerler varsa form onlarla açılır. Sunucuda ve ilk çizimde form boştur;
 * tarayıcıda saklanan taslak okununca form o değerlerle yeniden kurulur. Taslak silindiğinde (Temizle ya da
 * sonuç sayfasındaki "Yeni başvuru") sürüm değişir ve form boş olarak yeniden kurulur.
 */
export default function ApplicationForm() {
  const version = useSyncExternalStore(subscribeDraftVersion, readDraftVersion, () => null);
  return version === null ? (
    <FormBody key="bos" initial={EMPTY_FORM} />
  ) : (
    <FormBody key={`taslak-${version}`} initial={parseDraft(readDraftRaw())} />
  );
}

function FormBody({ initial }: { initial: FormValues }) {
  const router = useRouter();
  const [values, setValues] = useState<FormValues>(initial);
  const [errors, setErrors] = useState<FormErrors>({});
  const [submitError, setSubmitError] = useState<ApiError | null>(null);
  const [submitting, setSubmitting] = useState(false);
  // Kredi raporu bölümü kapalı açılır; içinde değer ya da hata varsa açık gelir.
  const [bureauOpen, setBureauOpen] = useState(() => hasBureauText(initial));
  const summaryRef = useRef<HTMLDivElement>(null);

  /** Değerleri hem ekrana hem oturum taslağına yazar. */
  const replaceValues = (next: FormValues) => {
    setValues(next);
    saveDraft(next);
  };

  const set = (field: FormField, value: string) => {
    replaceValues({ ...values, [field]: value });
    if (errors[field]) setErrors((prev) => ({ ...prev, [field]: undefined }));
  };

  const showErrors = (next: FormErrors) => {
    setErrors(next);
    // Hatalı alan kapalı bölümde kalmasın: özetteki bağlantı alana gidebilsin.
    if (hasBureauError(next)) setBureauOpen(true);
    // Hata özeti ekran okuyucuya duyurulsun ve klavye odağı oraya gelsin.
    requestAnimationFrame(() => summaryRef.current?.focus());
  };

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setSubmitError(null);
    const checked = validateForm(values);
    if ("errors" in checked) {
      showErrors(checked.errors);
      return;
    }
    setSubmitting(true);
    try {
      const result = await api.predict(checked.application);
      if (result.application_id === null) throw new ApiError("Başvuru kaydedilemedi; sonuç açılamıyor.", 0, null);
      router.push(`/sonuc/${result.application_id}`);
    } catch (e) {
      const error = e instanceof ApiError ? e : new ApiError("Beklenmeyen bir hata oluştu.", 0, null);
      const serverErrors: FormErrors = {};
      if (error.status === 422) {
        for (const [apiField, message] of Object.entries(fieldErrorsFrom(error))) {
          const field = toFormField(apiField);
          if (field) serverErrors[field] = message;
        }
      }
      if (Object.keys(serverErrors).length > 0) showErrors(serverErrors);
      else setSubmitError(error);
      setSubmitting(false);
    }
  }

  const errorEntries = (Object.keys(LABELS) as FormField[]).filter((f) => errors[f]);

  /** Etiket, ipucu ve hata iletisiyle sarılmış alan. */
  const field = (name: FormField, control: (props: Record<string, unknown>) => React.ReactNode, required = true) => {
    const hintId = HINTS[name] ? `${name}-ipucu` : undefined;
    const errorId = errors[name] ? `${name}-hata` : undefined;
    return (
      <div>
        <label htmlFor={name} className="block text-sm font-medium">
          {LABELS[name]}
          {!required && <span className="font-normal text-muted"> (isteğe bağlı)</span>}
        </label>
        {control({
          id: name,
          name,
          "aria-invalid": errors[name] ? true : undefined,
          "aria-describedby": [hintId, errorId].filter(Boolean).join(" ") || undefined,
          className: inputClass,
        })}
        {hintId && (
          <p id={hintId} className="mt-1 text-xs text-muted">
            {HINTS[name]}
          </p>
        )}
        {errorId && (
          <p id={errorId} className="mt-1 text-sm text-risk-high">
            {errors[name]}
          </p>
        )}
      </div>
    );
  };

  const numeric = (name: FormField, mode: "numeric" | "decimal", required = true) =>
    field(
      name,
      (props) => (
        <input
          {...props}
          type="text"
          inputMode={mode}
          autoComplete="off"
          value={values[name]}
          onChange={(e) => set(name, e.target.value)}
          // Tutar alanları odaktan çıkınca binlik ayırıcıyla yazılır; yazarken imleç yerinden oynamaz.
          onBlur={
            MONEY_FIELDS.has(name)
              ? (e) => {
                  const formatted = formatMoneyInput(e.target.value);
                  if (formatted !== e.target.value) set(name, formatted);
                }
              : undefined
          }
        />
      ),
      required,
    );

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-6">
      {errorEntries.length > 0 && (
        <div
          ref={summaryRef}
          tabIndex={-1}
          role="alert"
          className="rounded-lg border border-risk-high/50 bg-risk-high-bg px-4 py-3 text-sm text-risk-high"
        >
          <p className="font-semibold">Form gönderilemedi: {errorEntries.length} alan düzeltilmeli</p>
          <ul className="mt-1 list-disc pl-5">
            {errorEntries.map((f) => (
              <li key={f}>
                <a href={`#${f}`} className="inline-flex min-h-11 items-center underline">
                  {LABELS[f]}
                </a>
                : {errors[f]}
              </li>
            ))}
          </ul>
        </div>
      )}
      {submitError && <ErrorNotice error={submitError} title="Başvuru değerlendirilemedi" />}

      <fieldset className="card p-6 sm:p-7">
        <legend className="float-left mb-5 w-full text-[17px] font-semibold tracking-tight">Kredi</legend>
        <div className="clear-both grid gap-x-6 gap-y-5 sm:grid-cols-2">
          {numeric("loan_amnt", "decimal")}
          {field("purpose", (props) => (
            <select {...props} value={values.purpose} onChange={(e) => set("purpose", e.target.value)}>
              <option value="">Seçin…</option>
              {Object.entries(PURPOSE_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          ))}
        </div>
      </fieldset>

      <fieldset className="card p-6 sm:p-7">
        <legend className="float-left mb-5 w-full text-[17px] font-semibold tracking-tight">Başvuran</legend>
        <div className="clear-both grid gap-x-6 gap-y-5 sm:grid-cols-2">
          {numeric("annual_inc", "decimal")}
          {numeric("dti", "decimal")}
          {field(
            "emp_length",
            (props) => (
              <select {...props} value={values.emp_length} onChange={(e) => set("emp_length", e.target.value)}>
                <option value="">{empLengthLabel(null)}</option>
                {Array.from({ length: 11 }, (_, years) => (
                  <option key={years} value={years}>
                    {empLengthLabel(years)}
                  </option>
                ))}
              </select>
            ),
            false,
          )}
          {field("home_ownership", (props) => (
            <select {...props} value={values.home_ownership} onChange={(e) => set("home_ownership", e.target.value)}>
              <option value="">Seçin…</option>
              {Object.entries(HOME_OWNERSHIP_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          ))}
        </div>
      </fieldset>

      <fieldset className="card p-6 sm:p-7">
        <legend className="float-left mb-5 w-full text-[17px] font-semibold tracking-tight">Kredi geçmişi</legend>
        <div className="clear-both grid gap-x-6 gap-y-5 sm:grid-cols-2">
          {numeric("fico", "numeric")}
          {field("earliest_cr_line", (props) => (
            <input
              {...props}
              type="date"
              value={values.earliest_cr_line}
              onChange={(e) => set("earliest_cr_line", e.target.value)}
            />
          ))}
          {numeric("open_acc", "numeric")}
          {numeric("revol_util", "decimal", false)}
          {numeric("delinq_2yrs", "numeric")}
          {numeric("inq_last_6mths", "numeric")}
        </div>
      </fieldset>

      <details
        open={bureauOpen}
        onToggle={(e) => setBureauOpen(e.currentTarget.open)}
        className="card p-6 sm:p-7"
      >
        <summary className="cursor-pointer text-[17px] font-semibold tracking-tight">
          Kredi raporu bilgileri <span className="font-normal text-muted">(isteğe bağlı, {BUREAU_SPECS.length} alan)</span>
        </summary>
        <p id="kredi-raporu-aciklama" className="mt-2 text-sm text-muted">
          Başvuranın kredi raporundan alınan ek bilgiler. Hepsi isteğe bağlıdır; bilinmeyen alanı boş bırakın.
        </p>
        <div role="group" aria-label="Kredi raporu bilgileri" aria-describedby="kredi-raporu-aciklama" className="mt-4 grid gap-4 sm:grid-cols-2">
          {BUREAU_SPECS.map((s) => (
            <Fragment key={s.field}>{numeric(s.field, isInteger(s) ? "numeric" : "decimal")}</Fragment>
          ))}
        </div>
      </details>

      <div role="group" aria-labelledby="ornek-baslik" className="rounded-xl border border-line bg-soft/60 px-4 py-3">
        <p id="ornek-baslik" className="text-sm font-medium">Örnek değerlerle doldur</p>
        <p className="mt-0.5 text-[13px] text-muted">Düğme yalnızca formu doldurur; sonucu model hesaplar.</p>
        <div className="mt-2.5 flex flex-wrap gap-2">
          {SAMPLES.map((sample) => (
            <button
              key={sample.group}
              type="button"
              onClick={() => {
                replaceValues(sample.values);
                setErrors({});
                setBureauOpen(true);
              }}
              className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-line bg-surface px-4 text-sm font-medium hover:bg-soft"
            >
              <span aria-hidden="true" className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: RISK_FILL[sample.group] }} />
              {sample.label}
            </button>
          ))}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="submit"
          disabled={submitting}
          className="inline-flex min-h-11 items-center rounded-lg bg-brand px-6 text-[15px] font-semibold text-white shadow-[0_6px_16px_-8px_rgb(18_96_111/0.7)] hover:bg-brand-dark disabled:opacity-60"
        >
          {submitting ? "Değerlendiriliyor…" : "Başvuruyu değerlendir"}
        </button>
        <button
          type="button"
          onClick={() => {
            // Taslağın silinmesi formu boş olarak yeniden kurar (hata iletileri de gider).
            clearDraft();
          }}
          className="rounded-lg px-3 py-2.5 text-sm font-medium text-muted hover:text-ink"
        >
          Temizle
        </button>
      </div>
    </form>
  );
}
