/** Gezinme menüsündeki sayfalar. Yeni sayfa eklendikçe bu listeye yazılır. */
export type NavIcon = "home" | "new" | "history" | "simulator" | "portfolio" | "models";

export interface NavItem {
  href: string;
  label: string;
  icon: NavIcon;
}

export interface NavSection {
  title: string;
  items: NavItem[];
}

export const NAV_SECTIONS: NavSection[] = [
  {
    title: "Çalışma alanı",
    items: [
      { href: "/", label: "Ana sayfa", icon: "home" },
      { href: "/basvuru", label: "Yeni başvuru", icon: "new" },
      { href: "/gecmis", label: "Başvuru geçmişi", icon: "history" },
      { href: "/simulator", label: "Simülatör", icon: "simulator" },
    ],
  },
  {
    title: "Analiz",
    items: [
      { href: "/portfoy", label: "Portföy paneli", icon: "portfolio" },
      { href: "/modeller", label: "Model karşılaştırma", icon: "models" },
    ],
  },
];

export const NAV_ITEMS: NavItem[] = NAV_SECTIONS.flatMap((s) => s.items);
