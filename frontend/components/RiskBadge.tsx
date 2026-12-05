import type { RiskGroup } from "@/lib/types";

/** Risk grubu renge ek olarak simge ve yazıyla verilir; renk tek başına bilgi taşımaz. */
const STYLES: Record<RiskGroup, { icon: string; className: string }> = {
  Düşük: { icon: "✓", className: "border-risk-low text-risk-low bg-green-50" },
  Orta: { icon: "!", className: "border-risk-mid text-risk-mid bg-amber-50" },
  Yüksek: { icon: "▲", className: "border-risk-high text-risk-high bg-red-50" },
};

export default function RiskBadge({ group, size = "md" }: { group: RiskGroup; size?: "md" | "lg" }) {
  const style = STYLES[group];
  const sizing = size === "lg" ? "px-4 py-2 text-xl" : "px-2.5 py-0.5 text-sm";
  return (
    <span className={`inline-flex items-center gap-2 rounded-md border-2 font-semibold ${sizing} ${style.className}`}>
      <span aria-hidden="true">{style.icon}</span>
      {group} risk
    </span>
  );
}
