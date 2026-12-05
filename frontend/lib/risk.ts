import type { RiskGroup } from "./types";

export const RISK_GROUPS: RiskGroup[] = ["Düşük", "Orta", "Yüksek"];

/**
 * Grafiklerdeki risk grubu dolguları. Üçlü, renk körlüğü benzetimiyle doğrulanmıştır; sarı beyaz zeminde
 * 3:1 karşıtlığın altında kaldığı için grafikler her zaman gösterge ve tabloyla birlikte verilir.
 */
export const RISK_FILL: Record<RiskGroup, string> = {
  Düşük: "#006c10",
  Orta: "#e0a000",
  Yüksek: "#dc3c3d",
};

export const RISK_ICON: Record<RiskGroup, string> = { Düşük: "✓", Orta: "!", Yüksek: "▲" };
