/** Arka uç yanıt türleri (backend/app/schemas.py ile aynı alan adları). */

export interface HealthResponse {
  status: "ok" | "degraded";
  database: "ok" | "error";
  model_version: string;
  is_mock_model: boolean;
}

export type HomeOwnership = "MORTGAGE" | "RENT" | "OWN" | "OTHER";

export type Purpose =
  | "car"
  | "credit_card"
  | "debt_consolidation"
  | "educational"
  | "home_improvement"
  | "house"
  | "major_purchase"
  | "medical"
  | "moving"
  | "other"
  | "renewable_energy"
  | "small_business"
  | "vacation"
  | "wedding";

/** T5.2 ile eklenen 20 kredi raporu (büro) alanı; adlar ve sıra backend/app/schemas.py BureauFields ile aynıdır. */
export const BUREAU_FIELDS = [
  "acc_open_past_24mths",
  "bc_open_to_buy",
  "mths_since_recent_bc",
  "total_bc_limit",
  "revol_bal",
  "bc_util",
  "avg_cur_bal",
  "mo_sin_old_il_acct",
  "tot_hi_cred_lim",
  "mths_since_recent_inq",
  "mo_sin_old_rev_tl_op",
  "num_tl_op_past_12m",
  "total_acc",
  "num_il_tl",
  "mo_sin_rcnt_tl",
  "total_rev_hi_lim",
  "total_bal_ex_mort",
  "total_il_high_credit_limit",
  "percent_bc_gt_75",
  "mths_since_last_delinq",
] as const;

export type BureauField = (typeof BUREAU_FIELDS)[number];

/** Hepsi isteğe bağlıdır; null (ya da alanın hiç olmaması) = bilinmiyor. */
export type BureauValues = { [K in BureauField]?: number | null };

/** POST /predict gövdesi. Alanlar başvuru anında bilinen bilgilerdir. */
export interface LoanApplication extends BureauValues {
  loan_amnt: number;
  annual_inc: number;
  dti: number;
  emp_length: number | null;
  home_ownership: HomeOwnership;
  purpose: Purpose;
  fico_range_low: number;
  fico_range_high: number;
  open_acc: number;
  delinq_2yrs: number;
  revol_util: number | null;
  inq_last_6mths: number;
  earliest_cr_line: string; // YYYY-AA-GG
  application_date?: string | null;
}

export type RiskGroup = "Düşük" | "Orta" | "Yüksek";

export interface ExplanationFactor {
  feature: string;
  label: string;
  value: string;
  /** Log-odds katkısı; pozitif = riski artırır. Yüzde değildir. */
  contribution: number;
  direction: "increases_risk" | "decreases_risk";
}

export interface Explanation {
  method: "tree_shap" | "linear_logit" | "mock_linear";
  unit: "log_odds";
  base_value: number;
  /**
   * Taban değerin kalibre edilmiş olasılığı. Kalibrasyon log-odds'ta doğrusal olduğunda verilir; o zaman ara
   * olasılıklar tam hesaplanır (lib/waterfall.ts). Eski kayıtlarda ya da doğrusal olmayan kalibrasyonda null.
   */
  base_probability?: number | null;
  factors: ExplanationFactor[];
  summary: string[];
}

export interface PredictionResponse {
  /** Kayıt yazılmadıysa (save=false) boştur. */
  prediction_id: number | null;
  application_id: number | null;
  saved: boolean;
  probability_default: number;
  risk_group: RiskGroup;
  model_version: string;
  is_mock_model: boolean;
  thresholds: Record<string, number>;
  thresholds_provisional: boolean;
  explanation: Explanation | null;
  /** Eğitim verisinin olağan aralığı dışındaki girdiler; istek yine de değerlendirilir. */
  input_warnings?: InputWarning[];
  /** false ise aralık tablosu yüklenememiştir; denetim yapılmamıştır. */
  input_warnings_checked?: boolean;
  created_at: string;
}

// ---- Başvuru geçmişi (GET /applications, GET /applications/{id}) ----
export interface PredictionBrief {
  prediction_id: number;
  probability_default: number;
  risk_group: RiskGroup;
  model_version: string;
  is_mock_model: boolean;
  created_at: string;
}

export interface ApplicationListItem {
  id: number;
  created_at: string;
  loan_amnt: number;
  purpose: string;
  annual_inc: number;
  fico_range_low: number;
  fico_range_high: number;
  prediction: PredictionBrief | null;
}

export interface ApplicationList {
  total: number;
  limit: number;
  offset: number;
  items: ApplicationListItem[];
}

/** Kaydedilmiş başvurunun girdileri; application_date her zaman doludur. */
export type StoredApplication = Omit<LoanApplication, "application_date"> & { application_date: string };

export interface StoredPrediction {
  prediction_id: number;
  probability_default: number;
  risk_group: RiskGroup;
  model_version: string;
  is_mock_model: boolean;
  thresholds: Record<string, number>;
  /** Kayıtla birlikte saklanmaz; arka uç bilemiyorsa null döner. */
  thresholds_provisional: boolean | null;
  explanation: Explanation | null;
  created_at: string;
}

export interface ApplicationDetail {
  id: number;
  created_at: string;
  request_id: string | null;
  application: StoredApplication;
  /** Eğitim verisinin olağan aralığı dışındaki girdiler; istek yine de değerlendirilir. */
  input_warnings?: InputWarning[];
  input_warnings_checked?: boolean;
  prediction: StoredPrediction | null;
}

export interface InputWarning {
  field: string;
  label: string;
  group: string | null;
  kind: "below" | "above" | "rare_category";
  value: number | string;
  unit: string | null;
  warn_below: number | null;
  warn_above: number | null;
  message: string;
}

// ---- Test kümesi sonuçları (GET /models/test-results) ----
export interface TestResults {
  source: string;
  run_at: string | null;
  evaluation_set: string | null;
  n: number | null;
  model: { version?: string | null; sha256?: string | null };
  active_model_version: string | null;
  model_matches_active: boolean | null;
  hypotheses: {
    H2?: { arms: { model: string; label: string; roc_auc: number; roc_auc_ci_low: number; roc_auc_ci_high: number }[]; note?: string };
    H3?: { roc_auc: number; ci_low: number; ci_high: number; target: number; met: boolean };
    H4?: {
      supported: boolean;
      reject_rate?: number;
      roc_auc_diff?: { diff: number; ci_low: number; ci_high: number };
      net_profit_diff_per_1000?: { diff: number; ci_low: number; ci_high: number };
    };
    H5?: { ratio: number; ci_low: number; ci_high: number; required: number; met: boolean };
    H8?: { model_minus_accept_all?: { diff: number; ci_low: number; ci_high: number } };
  };
  calibration: { ece: number; mean_pred_minus_observed: number } | null;
}

// ---- Portföy özeti (GET /stats/summary) ----
export interface GroupStats {
  risk_group: RiskGroup;
  count: number;
  share: number;
  mean_probability: number | null;
}

export interface DailyCounts {
  date: string;
  total: number;
  counts: Record<string, number>;
}

export interface StatsSummary {
  filters: { start: string | null; end: string | null; model_version: string | null; include_mock: boolean };
  total: number;
  mock_predictions: number;
  mean_probability: number | null;
  groups: GroupStats[];
  daily: DailyCounts[];
  by_model_version: Record<string, number>;
}

// ---- Model ölçütleri (GET /models/metrics) ----
export interface IntervalEstimate {
  value: number;
  ci_low: number;
  ci_high: number;
}

export interface DiffEstimate {
  diff: number;
  ci_low: number;
  ci_high: number;
}

export interface ModelMetrics {
  name: string;
  family: string;
  weighting: string | null;
  n_trees: number | null;
  metrics: Record<string, Record<string, number | null>>;
  ci: Record<string, IntervalEstimate> | null;
  diff_vs_lr: Record<string, DiffEstimate> | null;
  diff_vs_main: Record<string, DiffEstimate> | null;
  source_task: string | null;
  n_input_columns: number | null;
  is_active: boolean;
}

export interface ModelMetricsResponse {
  source: string;
  task: string | null;
  git_commit: string | null;
  evaluation_set: string;
  evaluation_set_description: string | null;
  test_set_opened: boolean;
  main_model_candidate: { name?: string; criterion?: string; note?: string } | null;
  /** T5.1 sonrası ölçüt dosyalarında seçilen ana model; eski dosyalarda null. */
  main_model: { name: string; previous: string | null; changed: boolean | null; rule: string | null; reason: string | null } | null;
  active_model_version: string | null;
  models: ModelMetrics[];
  notes: string[];
}
