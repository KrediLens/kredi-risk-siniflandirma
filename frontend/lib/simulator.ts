/** Senaryo simülatörünün alan tanımları ve yardımcıları. */
import { SAMPLE_FORM, validateForm } from "./applicationForm";
import { bureauValuesOf } from "./bureau";
import { formatDecimal, formatDollar, formatInteger } from "./format";
import { BUREAU_FIELDS, type BureauField, type LoanApplication, type StoredApplication } from "./types";

export type NumericField =
  | "loan_amnt"
  | "annual_inc"
  | "dti"
  | "fico"
  | "revol_util"
  | "open_acc"
  | "delinq_2yrs"
  | "inq_last_6mths";

/**
 * Simülatörün üzerinde çalıştığı değerler. FICO tek puandır (form ile aynı); revol_util boş olabilir.
 * Kredi raporu alanlarının 20'si de her zaman bulunur (null = bilinmiyor) ki senaryolar alan alan karşılaştırılabilsin.
 */
export interface Scenario extends Record<BureauField, number | null> {
  loan_amnt: number;
  annual_inc: number;
  dti: number;
  fico: number;
  revol_util: number | null;
  open_acc: number;
  delinq_2yrs: number;
  inq_last_6mths: number;
  emp_length: number | null;
  home_ownership: LoanApplication["home_ownership"];
  purpose: LoanApplication["purpose"];
  earliest_cr_line: string;
  /** Kayıtlı başvurudan gelindiyse hesap yaşı aynı kalsın diye korunur. */
  application_date: string | null;
}

export interface SliderSpec {
  field: NumericField;
  label: string;
  /** Kaydırıcının aralığı; doğrulama sınırı değil, gezilecek makul aralıktır. Sayı kutusu arka ucun sınırlarına kadar kabul eder. */
  min: number;
  max: number;
  step: number;
  /** Arka uç şemasının kabul ettiği sınırlar (backend/app/schemas.py). */
  hardMin: number;
  hardMax: number;
  integer: boolean;
  format: (n: number) => string;
}

const percent = (n: number) => `%${formatDecimal(n)}`;

export const SLIDERS: SliderSpec[] = [
  { field: "fico", label: "FICO puanı", min: 300, max: 850, step: 1, hardMin: 300, hardMax: 850, integer: true, format: formatInteger },
  { field: "dti", label: "Borç/gelir oranı (%)", min: 0, max: 60, step: 0.5, hardMin: 0, hardMax: 1000, integer: false, format: percent },
  { field: "revol_util", label: "Kart limiti kullanım oranı (%)", min: 0, max: 150, step: 1, hardMin: 0, hardMax: 1000, integer: false, format: percent },
  { field: "loan_amnt", label: "Kredi tutarı ($)", min: 500, max: 40_000, step: 500, hardMin: 1, hardMax: 1_000_000, integer: false, format: formatDollar },
  { field: "annual_inc", label: "Yıllık gelir ($)", min: 0, max: 300_000, step: 1000, hardMin: 0, hardMax: 100_000_000, integer: false, format: formatDollar },
  { field: "open_acc", label: "Açık kredi hesabı sayısı", min: 0, max: 40, step: 1, hardMin: 0, hardMax: 200, integer: true, format: formatInteger },
  { field: "delinq_2yrs", label: "Son 2 yıldaki gecikme sayısı", min: 0, max: 10, step: 1, hardMin: 0, hardMax: 100, integer: true, format: formatInteger },
  { field: "inq_last_6mths", label: "Son 6 aydaki kredi sorgusu sayısı", min: 0, max: 10, step: 1, hardMin: 0, hardMax: 100, integer: true, format: formatInteger },
];

export function scenarioFromStored(a: StoredApplication): Scenario {
  return {
    loan_amnt: a.loan_amnt,
    annual_inc: a.annual_inc,
    dti: a.dti,
    fico: Math.round((a.fico_range_low + a.fico_range_high) / 2),
    revol_util: a.revol_util,
    open_acc: a.open_acc,
    delinq_2yrs: a.delinq_2yrs,
    inq_last_6mths: a.inq_last_6mths,
    emp_length: a.emp_length,
    home_ownership: a.home_ownership,
    purpose: a.purpose,
    earliest_cr_line: a.earliest_cr_line,
    application_date: a.application_date,
    ...bureauValuesOf(a),
  };
}

/** Kayıtlı başvuru verilmediğinde kullanılan örnek (formdaki "Örnek değerlerle doldur" ile aynı). */
export function sampleScenario(): Scenario {
  const checked = validateForm(SAMPLE_FORM);
  if ("errors" in checked) throw new Error("Örnek başvuru geçersiz");
  return { ...scenarioFromStored({ ...checked.application, application_date: "" }), application_date: null };
}

export function toApplication(s: Scenario): LoanApplication {
  return {
    loan_amnt: s.loan_amnt,
    annual_inc: s.annual_inc,
    dti: s.dti,
    emp_length: s.emp_length,
    home_ownership: s.home_ownership,
    purpose: s.purpose,
    fico_range_low: s.fico,
    fico_range_high: s.fico,
    open_acc: s.open_acc,
    delinq_2yrs: s.delinq_2yrs,
    revol_util: s.revol_util,
    inq_last_6mths: s.inq_last_6mths,
    earliest_cr_line: s.earliest_cr_line,
    ...Object.fromEntries(BUREAU_FIELDS.map((f) => [f, s[f]])),
    ...(s.application_date ? { application_date: s.application_date } : {}),
  };
}

export const sameScenario = (a: Scenario, b: Scenario) =>
  (Object.keys(a) as (keyof Scenario)[]).every((k) => a[k] === b[k]);
