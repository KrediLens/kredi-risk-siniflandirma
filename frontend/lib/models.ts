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

/**
 * Bir listedeki modeller için birbirinden ayırt edilebilir adlar.
 * Aynı aileden birden çok model varsa ve okunabilir ad tek başına ayırt etmiyorsa (ağırlıklandırma bilgisi
 * olmayan ya da aynı ada düşen modeller) dosyadaki model adı eklenir: "LightGBM (lgbm_unweighted)".
 */
export function distinctModelLabels(models: ModelMetrics[]): Map<string, string> {
  const familyCount = new Map<string, number>();
  const labelCount = new Map<string, number>();
  for (const m of models) {
    familyCount.set(m.family, (familyCount.get(m.family) ?? 0) + 1);
    labelCount.set(modelLabel(m), (labelCount.get(modelLabel(m)) ?? 0) + 1);
  }
  return new Map(
    models.map((m) => {
      const label = modelLabel(m);
      const ambiguous = (familyCount.get(m.family) ?? 0) > 1 && (!m.weighting || (labelCount.get(label) ?? 0) > 1);
      return [m.name, ambiguous ? `${familyLabel(m.family)} (${m.name})` : label];
    }),
  );
}
