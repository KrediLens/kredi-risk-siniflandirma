/** Gezinme çubuğundaki sayfalar. Yeni sayfa eklendikçe bu listeye yazılır. */
export interface NavItem {
  href: string;
  label: string;
}

export const NAV_ITEMS: NavItem[] = [
  { href: "/", label: "Ana sayfa" },
  { href: "/basvuru", label: "Yeni başvuru" },
  { href: "/gecmis", label: "Başvuru geçmişi" },
  { href: "/simulator", label: "Simülatör" },
  { href: "/portfoy", label: "Portföy paneli" },
  { href: "/modeller", label: "Model karşılaştırma" },
];
