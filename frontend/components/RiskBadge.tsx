import { RISK_ICON } from "@/lib/risk";
import type { RiskGroup } from "@/lib/types";

/** Risk grubu renge ek olarak simge ve yazıyla verilir; renk tek başına bilgi taşımaz. */
const STYLES: Record<RiskGroup, string> = {
  Düşük: "border-risk-low/40 text-risk-low bg-risk-low-bg",
  Orta: "border-risk-mid/40 text-risk-mid bg-risk-mid-bg",
  Yüksek: "border-risk-high/40 text-risk-high bg-risk-high-bg",
};

export default function RiskBadge({ group, size = "md" }: { group: RiskGroup; size?: "md" | "lg" }) {
  const sizing = size === "lg" ? "px-4 py-1.5 text-lg" : "px-2.5 py-0.5 text-sm";
  return (
    <span className={`inline-flex items-center gap-2 whitespace-nowrap rounded-full border font-semibold ${sizing} ${STYLES[group]}`}>
      <span aria-hidden="true">{RISK_ICON[group]}</span>
      {group} risk
    </span>
  );
}
