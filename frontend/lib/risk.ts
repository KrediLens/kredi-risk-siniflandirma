import type { RiskGroup } from "./types";

export const RISK_GROUPS: RiskGroup[] = ["Düşük", "Orta", "Yüksek"];

/**
 * Grafiklerdeki risk grubu dolguları: Düşük yeşil, Orta kehribar, Yüksek kırmızı. Uygulamanın her yerinde
 * (rozet, ölçek, şelale, portföy) aynı üçlü kullanılır. Renk tek başına bilgi taşımaz: grafikler her zaman
 * grup adı, simge ya da tabloyla birlikte verilir.
 */
export const RISK_FILL: Record<RiskGroup, string> = {
  Düşük: "#1f8a4c",
  Orta: "#d97706",
  Yüksek: "#d02f2f",
};

/** Koyu (petrol) zemin üzerindeki aynı üç renk; karşılama bandındaki ölçekte kullanılır. */
export const RISK_FILL_ON_DARK: Record<RiskGroup, string> = {
  Düşük: "#4cd08a",
  Orta: "#fba531",
  Yüksek: "#ff5c5c",
};

export const RISK_ICON: Record<RiskGroup, string> = { Düşük: "✓", Orta: "!", Yüksek: "▲" };
