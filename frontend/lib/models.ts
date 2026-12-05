import type { ModelMetrics } from "./types";

const FAMILY: Record<string, string> = { lr: "Lojistik regresyon", xgb: "XGBoost", lgbm: "LightGBM" };
const WEIGHTING: Record<string, string> = {
  unweighted: "ağırlıksız",
  weighted: "sınıf ağırlıklı",
  balanced: "dengeli ağırlık",
};

export const familyLabel = (family: string) => FAMILY[family] ?? family;
export const weightingLabel = (weighting: string | null) => (weighting ? (WEIGHTING[weighting] ?? weighting) : "—");

/** "LightGBM (ağırlıksız)" gibi okunabilir model adı. */
export function modelLabel(m: ModelMetrics): string {
  return m.weighting ? `${familyLabel(m.family)} (${weightingLabel(m.weighting)})` : familyLabel(m.family);
}
