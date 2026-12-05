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

/** POST /predict gövdesi. Alanlar başvuru anında bilinen bilgilerdir. */
export interface LoanApplication {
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
  factors: ExplanationFactor[];
  summary: string[];
}

export interface PredictionResponse {
  prediction_id: number;
  probability_default: number;
  risk_group: RiskGroup;
  model_version: string;
  is_mock_model: boolean;
  thresholds: Record<string, number>;
  thresholds_provisional: boolean;
  explanation: Explanation | null;
  created_at: string;
}
