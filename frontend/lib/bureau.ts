/**
 * Kredi raporu (büro) alanlarının tanımları: form, simülatör ve sonuç sayfası aynı listeyi kullanır.
 * Etiketler backend/app/explain.py BUREAU_LABELS, sınırlar backend/app/schemas.py BureauFields ile aynıdır.
 */
import { formatDecimal, formatDollar, formatInteger } from "./format";
import { BUREAU_FIELDS, type BureauField, type BureauValues } from "./types";

export type BureauKind = "count" | "money" | "percent" | "months";

export interface BureauSpec {
  field: BureauField;
  /** Birimsiz ad (sonuç sayfası ve değişiklik listesi). */
  label: string;
  kind: BureauKind;
  /** Arka ucun kabul ettiği üst sınır; alt sınır hepsinde 0'dır. */
  max: number;
}

const spec = (field: BureauField, label: string, kind: BureauKind, max?: number): BureauSpec => ({
  field,
  label,
  kind,
  max: max ?? { count: 1000, money: 1e9, percent: 100, months: 1200 }[kind],
});

export const BUREAU_SPECS: BureauSpec[] = [
  spec("acc_open_past_24mths", "Son 24 ayda açılan hesap", "count"),
  spec("bc_open_to_buy", "Kredi kartlarında kullanılabilir limit", "money"),
  spec("mths_since_recent_bc", "En yeni kredi kartından bu yana geçen ay", "months"),
  spec("total_bc_limit", "Toplam kredi kartı limiti", "money"),
  spec("revol_bal", "Toplam döner kredi bakiyesi", "money"),
  spec("bc_util", "Kredi kartı kullanım oranı", "percent", 1000),
  spec("avg_cur_bal", "Hesap başına ortalama bakiye", "money"),
  spec("mo_sin_old_il_acct", "En eski taksitli hesabın yaşı", "months"),
  spec("tot_hi_cred_lim", "Toplam kredi limiti", "money"),
  spec("mths_since_recent_inq", "Son sorgudan bu yana geçen ay", "months"),
  spec("mo_sin_old_rev_tl_op", "En eski döner hesabın yaşı", "months"),
  spec("num_tl_op_past_12m", "Son 12 ayda açılan hesap", "count"),
  spec("total_acc", "Kredi dosyasındaki toplam hesap sayısı", "count"),
  spec("num_il_tl", "Taksitli hesap sayısı", "count"),
  spec("mo_sin_rcnt_tl", "En yeni hesabın yaşı", "months"),
  spec("total_rev_hi_lim", "Toplam döner kredi limiti", "money"),
  spec("total_bal_ex_mort", "Konut kredisi hariç toplam bakiye", "money"),
  spec("total_il_high_credit_limit", "Taksitli kredilerin toplam limiti", "money"),
  spec("percent_bc_gt_75", "Kullanımı %75'i aşan kart payı", "percent"),
  spec("mths_since_last_delinq", "Son gecikmeden bu yana geçen ay", "months"),
];

/** Boş bırakılınca "bilinmiyor" değil "kayıtlı gecikme yok" anlamına gelen alan (veri kümesindeki anlamı). */
export const NO_DELINQ_FIELD: BureauField = "mths_since_last_delinq";
export const NO_DELINQ_TEXT = "kayıtlı gecikme yok";

export const isInteger = (s: BureauSpec) => s.kind === "count" || s.kind === "months";

/** Giriş alanının etiketi: birim adın içinde yoksa parantezle eklenir. */
export function inputLabel(s: BureauSpec): string {
  if (s.kind === "money") return `${s.label} ($)`;
  if (s.kind === "percent") return `${s.label} (%)`;
  if (s.kind === "months" && !s.label.endsWith(" ay")) return `${s.label} (ay)`;
  return s.label;
}

/** Değeri birimiyle yazar; boş değer için alanın anlamına göre metin döner. */
export function formatBureau(s: BureauSpec, value: number | null | undefined): string {
  if (value === null || value === undefined) return s.field === NO_DELINQ_FIELD ? NO_DELINQ_TEXT : "bilinmiyor";
  if (s.kind === "money") return formatDollar(value);
  if (s.kind === "percent") return `%${formatDecimal(value)}`;
  if (s.kind === "months") return `${formatInteger(value)} ay`;
  return formatInteger(value);
}

/** Eksik alanları null yaparak 20 alanın hepsini içeren nesne döndürür. */
export function bureauValuesOf(source: BureauValues): Record<BureauField, number | null> {
  const out = {} as Record<BureauField, number | null>;
  for (const field of BUREAU_FIELDS) out[field] = source[field] ?? null;
  return out;
}

export const hasBureauValue = (source: BureauValues) => BUREAU_FIELDS.some((f) => (source[f] ?? null) !== null);
