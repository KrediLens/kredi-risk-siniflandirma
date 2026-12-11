import type { Explanation, ExplanationFactor } from "./types";

const logit = (p: number) => Math.log(p / (1 - p));
const sigmoid = (z: number) => 1 / (1 + Math.exp(-z));

export interface WaterfallStep {
  key: string;
  label: string;
  value: string | null;
  /** Bu adımdan önceki ve sonraki olasılık (0–1). */
  from: number;
  to: number;
  factors: ExplanationFactor[];
}

/**
 * Taban olasılıktan son olasılığa adım adım şelale. Katkılar log-odds birimindedir; kalibrasyon log-odds'ta
 * doğrusal olduğu için (Platt) olasılık uzayına ölçek k = (logit(p) − logit(p₀)) / Σkatkı ile geçilir ve her ara
 * olasılık tam hesaplanır. Son adım her zaman modelin olasılığına ulaşır. İlk `top` etken ayrı adım, kalanı tek
 * adımdır. Taban olasılık yoksa ya da toplam katkı sıfırsa null döner (o zaman yalnızca göreli çubuklar gösterilir).
 */
export function buildWaterfall(explanation: Explanation, probability: number, top: number): WaterfallStep[] | null {
  const base = explanation.base_probability;
  if (base == null || !(base > 0 && base < 1) || !(probability > 0 && probability < 1)) return null;
  const total = explanation.factors.reduce((s, f) => s + f.contribution, 0);
  if (Math.abs(total) < 1e-9) return null;
  const k = (logit(probability) - logit(base)) / total;
  // Ölçek pozitif olmalı: negatifse katkıların yönü olasılıkla çelişir; şelale çizilmez.
  if (!(k > 0) || !Number.isFinite(k)) return null;

  const groups: { key: string; label: string; value: string | null; factors: ExplanationFactor[] }[] = explanation.factors
    .slice(0, top)
    .map((f) => ({ key: f.feature, label: f.label, value: f.value, factors: [f] }));
  const rest = explanation.factors.slice(top);
  if (rest.length > 0) groups.push({ key: "diger", label: `Diğer ${rest.length} etken`, value: null, factors: rest });

  let z = logit(base);
  return groups.map((g, i) => {
    const from = sigmoid(z);
    z += k * g.factors.reduce((s, f) => s + f.contribution, 0);
    // Son adım yuvarlama birikmesin diye doğrudan modelin olasılığına bağlanır.
    const to = i === groups.length - 1 ? probability : sigmoid(z);
    return { ...g, from, to };
  });
}
