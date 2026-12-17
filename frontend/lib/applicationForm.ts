/** Başvuru formunun alanları, başlangıç değerleri ve doğrulaması. Sınırlar backend/app/schemas.py ile aynıdır. */
import { BUREAU_SPECS, isInteger } from "./bureau";
import { BUREAU_FIELDS, type BureauField, type HomeOwnership, type LoanApplication, type Purpose, type StoredApplication } from "./types";

interface BaseFormValues {
  loan_amnt: string;
  annual_inc: string;
  dti: string;
  emp_length: string; // "" = bilinmiyor
  home_ownership: HomeOwnership | "";
  purpose: Purpose | "";
  fico: string;
  open_acc: string;
  delinq_2yrs: string;
  revol_util: string; // boş bırakılabilir
  inq_last_6mths: string;
  earliest_cr_line: string;
}

/** Kredi raporu alanlarının hepsi isteğe bağlıdır; "" = bilinmiyor. */
export type FormValues = BaseFormValues & Record<BureauField, string>;

export type FormField = keyof FormValues;
export type FormErrors = Partial<Record<FormField, string>>;

const EMPTY_BUREAU = Object.fromEntries(BUREAU_FIELDS.map((f) => [f, ""])) as Record<BureauField, string>;

export const EMPTY_FORM: FormValues = {
  loan_amnt: "",
  annual_inc: "",
  dti: "",
  emp_length: "",
  home_ownership: "",
  purpose: "",
  fico: "",
  open_acc: "",
  delinq_2yrs: "",
  revol_util: "",
  inq_last_6mths: "",
  earliest_cr_line: "",
  ...EMPTY_BUREAU,
};

/**
 * Arayüzü denemek için üç örnek başvuru; her biri dondurulmuş modelle (lgbm_bureau20_platt) kendi risk grubuna
 * düşer (2026-12-17'de ölçülen olasılıklar: %10,4 / %17,0 / %44,2). Değerler yapaydır, veriden alınmadı.
 * Düğme yalnızca formu doldurur; olasılığı ve grubu her seferinde model hesaplar.
 *
 * SAMPLE_FORM (Düşük) backend/README.md'deki örnek istektir ve bilerek değiştirilmedi: simülatörün varsayılanı,
 * uçtan uca sınamalar ve docs/sunum_akisi.md'deki gösterim sonuçları bu değerlere dayanır.
 */
export const SAMPLE_FORM: FormValues = {
  loan_amnt: "10.000",
  annual_inc: "60.000",
  dti: "15,5",
  emp_length: "5",
  home_ownership: "RENT",
  purpose: "debt_consolidation",
  fico: "692",
  open_acc: "10",
  delinq_2yrs: "0",
  revol_util: "55",
  inq_last_6mths: "1",
  earliest_cr_line: "2005-03-01",
  // Kredi raporu alanları: arayüzü denemek için seçilmiş yapay değerler (veriden alınmadı).
  acc_open_past_24mths: "4",
  bc_open_to_buy: "4.500",
  mths_since_recent_bc: "14",
  total_bc_limit: "12.000",
  revol_bal: "8.200",
  bc_util: "62,5",
  avg_cur_bal: "3.100",
  mo_sin_old_il_acct: "126",
  tot_hi_cred_lim: "46.000",
  mths_since_recent_inq: "5",
  mo_sin_old_rev_tl_op: "180",
  num_tl_op_past_12m: "2",
  total_acc: "22",
  num_il_tl: "8",
  mo_sin_rcnt_tl: "6",
  total_rev_hi_lim: "15.000",
  total_bal_ex_mort: "31.000",
  total_il_high_credit_limit: "31.000",
  percent_bc_gt_75: "33,3",
  mths_since_last_delinq: "", // boş = kayıtlı gecikme yok
};

export const SAMPLE_MID: FormValues = {
  ...SAMPLE_FORM,
  loan_amnt: "15.000",
  annual_inc: "55.000",
  dti: "19,5",
  fico: "682",
  revol_util: "64",
  acc_open_past_24mths: "5",
  bc_open_to_buy: "3.200",
  bc_util: "70",
  percent_bc_gt_75: "50",
};

export const SAMPLE_HIGH: FormValues = {
  ...SAMPLE_FORM,
  loan_amnt: "18.000",
  annual_inc: "48.000",
  dti: "27",
  emp_length: "1",
  fico: "672",
  revol_util: "86",
  inq_last_6mths: "2",
  acc_open_past_24mths: "9",
  bc_open_to_buy: "700",
  mths_since_recent_bc: "3",
  bc_util: "91",
  avg_cur_bal: "2.000",
  mths_since_recent_inq: "1",
  num_tl_op_past_12m: "4",
  mo_sin_rcnt_tl: "2",
  percent_bc_gt_75: "75",
};

/** Formdaki örnek düğmeleri; sıra Düşük, Orta, Yüksek. */
export const SAMPLES: { group: "Düşük" | "Orta" | "Yüksek"; label: string; values: FormValues }[] = [
  { group: "Düşük", label: "Düşük risk örneği", values: SAMPLE_FORM },
  { group: "Orta", label: "Orta risk örneği", values: SAMPLE_MID },
  { group: "Yüksek", label: "Yüksek risk örneği", values: SAMPLE_HIGH },
];

/**
 * "15,5" ve "15.5" yazımlarının ikisini de kabul eder; sayı değilse NaN döner.
 * grouping açıkken (tutar alanları) nokta binlik ayırıcı da olabilir: "10.000" → 10000, "1.250.000,50" → 1250000.5.
 */
export function parseNumber(text: string, grouping = false): number {
  let cleaned = text.trim();
  if (grouping && /^\d{1,3}(\.\d{3})+(,\d+)?$/.test(cleaned)) cleaned = cleaned.replace(/\./g, "");
  cleaned = cleaned.replace(",", ".");
  return /^-?\d+(\.\d+)?$/.test(cleaned) ? Number(cleaned) : NaN;
}

/** Tutar alanları: nokta binlik ayırıcı olarak yazılır ve okunur. */
export const MONEY_FIELDS: ReadonlySet<FormField> = new Set<FormField>([
  "loan_amnt",
  "annual_inc",
  ...BUREAU_SPECS.filter((s) => s.kind === "money").map((s) => s.field),
]);

const grouped = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 2 });

/** Geçerli bir tutarı binlik ayırıcıyla yazar ("10000" → "10.000"); geçersiz metne dokunmaz. */
export function formatMoneyInput(text: string): string {
  const n = parseNumber(text, true);
  return Number.isNaN(n) ? text : grouped.format(n);
}

function numberField(
  text: string,
  opts: { min: number; max: number; integer?: boolean; exclusiveMin?: boolean; grouping?: boolean },
): { value: number } | { error: string } {
  if (text.trim() === "") return { error: "Bu alan zorunludur." };
  const n = parseNumber(text, opts.grouping);
  if (Number.isNaN(n)) return { error: "Geçerli bir sayı girin." };
  if (opts.integer && !Number.isInteger(n)) return { error: "Tam sayı girin." };
  if (opts.exclusiveMin ? n <= opts.min : n < opts.min) {
    return { error: opts.exclusiveMin ? `${opts.min} değerinden büyük olmalıdır.` : `En az ${opts.min} olmalıdır.` };
  }
  if (n > opts.max) return { error: `En çok ${opts.max.toLocaleString("tr-TR")} olabilir.` };
  return { value: n };
}

export function todayIso(): string {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

/** Formu doğrular; hata yoksa API'ye gönderilecek başvuruyu döndürür. */
export function validateForm(v: FormValues): { application: LoanApplication } | { errors: FormErrors } {
  const errors: FormErrors = {};
  const num = (field: FormField, opts: Parameters<typeof numberField>[1]): number => {
    const r = numberField(v[field], opts);
    if ("error" in r) {
      errors[field] = r.error;
      return NaN;
    }
    return r.value;
  };

  const loan_amnt = num("loan_amnt", { min: 0, max: 1_000_000, exclusiveMin: true, grouping: true });
  const annual_inc = num("annual_inc", { min: 0, max: 100_000_000, grouping: true });
  const dti = num("dti", { min: 0, max: 1000 });
  const fico = num("fico", { min: 300, max: 850, integer: true });
  const open_acc = num("open_acc", { min: 0, max: 200, integer: true });
  const delinq_2yrs = num("delinq_2yrs", { min: 0, max: 100, integer: true });
  const inq_last_6mths = num("inq_last_6mths", { min: 0, max: 100, integer: true });
  const revol_util = v.revol_util.trim() === "" ? null : num("revol_util", { min: 0, max: 1000 });

  // Kredi raporu alanları: boş = bilinmiyor (null gider); doluysa arka ucun sınırlarıyla denetlenir.
  const bureau = {} as Record<BureauField, number | null>;
  for (const s of BUREAU_SPECS) {
    bureau[s.field] =
      v[s.field].trim() === "" ? null : num(s.field, { min: 0, max: s.max, integer: isInteger(s), grouping: s.kind === "money" });
  }

  if (v.home_ownership === "") errors.home_ownership = "Bir seçenek seçin.";
  if (v.purpose === "") errors.purpose = "Bir seçenek seçin.";
  if (v.earliest_cr_line === "") errors.earliest_cr_line = "Bu alan zorunludur.";
  else if (v.earliest_cr_line > todayIso()) errors.earliest_cr_line = "Gelecekte bir tarih olamaz.";

  if (Object.keys(errors).length > 0) return { errors };
  return {
    application: {
      loan_amnt,
      annual_inc,
      dti,
      emp_length: v.emp_length === "" ? null : Number(v.emp_length),
      home_ownership: v.home_ownership as HomeOwnership,
      purpose: v.purpose as Purpose,
      // Arka uç FICO'yu aralık olarak alır ve ortalamasını kullanır; tek puan iki uca da yazılır.
      fico_range_low: fico,
      fico_range_high: fico,
      open_acc,
      delinq_2yrs,
      revol_util,
      inq_last_6mths,
      earliest_cr_line: v.earliest_cr_line,
      ...bureau,
    },
  };
}

/** Kayıtlı bir başvuruyu form değerlerine çevirir ("Bilgileri düzenle" için). */
export function formValuesFrom(a: StoredApplication): FormValues {
  const text = (n: number) => String(n).replace(".", ",");
  const bureau = {} as Record<BureauField, string>;
  for (const s of BUREAU_SPECS) {
    const value = a[s.field] ?? null;
    bureau[s.field] = value === null ? "" : s.kind === "money" ? grouped.format(value) : text(value);
  }
  return {
    loan_amnt: grouped.format(a.loan_amnt),
    annual_inc: grouped.format(a.annual_inc),
    dti: text(a.dti),
    emp_length: a.emp_length === null ? "" : String(a.emp_length),
    home_ownership: a.home_ownership,
    purpose: a.purpose,
    // Form tek puan alır; arka uç aralığın ortalamasını kullandığı için ortalama aynı sonucu verir.
    fico: String(Math.round((a.fico_range_low + a.fico_range_high) / 2)),
    open_acc: String(a.open_acc),
    delinq_2yrs: String(a.delinq_2yrs),
    revol_util: a.revol_util === null ? "" : text(a.revol_util),
    inq_last_6mths: String(a.inq_last_6mths),
    earliest_cr_line: a.earliest_cr_line,
    ...bureau,
  };
}

/** Arka ucun alan adlarını form alanlarına eşler (422 yanıtları için). */
export function toFormField(apiField: string): FormField | null {
  if (apiField === "fico_range_low" || apiField === "fico_range_high") return "fico";
  return apiField in EMPTY_FORM ? (apiField as FormField) : null;
}
