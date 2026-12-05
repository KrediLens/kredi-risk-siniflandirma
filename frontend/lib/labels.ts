/** Seçenek ve alan adlarının Türkçe karşılıkları. */
import type { HomeOwnership, Purpose } from "./types";

export const HOME_OWNERSHIP_LABELS: Record<HomeOwnership, string> = {
  RENT: "Kiracı",
  MORTGAGE: "Ev sahibi (ipotekli)",
  OWN: "Ev sahibi (ipoteksiz)",
  OTHER: "Diğer",
};

export const PURPOSE_LABELS: Record<Purpose, string> = {
  debt_consolidation: "Borç birleştirme",
  credit_card: "Kredi kartı borcu",
  home_improvement: "Ev tadilatı",
  major_purchase: "Büyük alışveriş",
  car: "Araç",
  house: "Konut",
  medical: "Sağlık",
  small_business: "Küçük işletme",
  educational: "Eğitim",
  moving: "Taşınma",
  vacation: "Tatil",
  wedding: "Düğün",
  renewable_energy: "Yenilenebilir enerji",
  other: "Diğer",
};

export function empLengthLabel(value: number | null): string {
  if (value === null) return "Bilinmiyor";
  if (value === 0) return "1 yıldan az";
  if (value >= 10) return "10 yıl ve üzeri";
  return `${value} yıl`;
}
