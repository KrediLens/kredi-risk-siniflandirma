import Link from "next/link";
import type { NavIcon, NavSection } from "@/lib/nav";

function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(href + "/");
}

/** Menü simgeleri süstür; bağlantının adı yazıyla verilir. */
function Icon({ name }: { name: NavIcon }) {
  const common = { width: 18, height: 18, viewBox: "0 0 18 18", fill: "none", stroke: "currentColor", strokeWidth: 1.5, "aria-hidden": true } as const;
  switch (name) {
    case "home":
      return (
        <svg {...common}>
          <rect x="2" y="2" width="6" height="6" rx="1.5" />
          <rect x="10" y="2" width="6" height="6" rx="1.5" />
          <rect x="2" y="10" width="6" height="6" rx="1.5" />
          <rect x="10" y="10" width="6" height="6" rx="1.5" />
        </svg>
      );
    case "new":
      return (
        <svg {...common}>
          <circle cx="9" cy="9" r="7" />
          <path d="M9 6v6M6 9h6" />
        </svg>
      );
    case "history":
      return (
        <svg {...common}>
          <path d="M4 2.5h7l3 3v10H4z" />
          <path d="M6.5 8.5h5M6.5 11.5h5" />
        </svg>
      );
    case "simulator":
      return (
        <svg {...common}>
          <path d="M3 5h12M3 9h12M3 13h12" />
          <circle cx="7" cy="5" r="1.7" className="fill-petrol-800" />
          <circle cx="12" cy="9" r="1.7" className="fill-petrol-800" />
          <circle cx="5" cy="13" r="1.7" className="fill-petrol-800" />
        </svg>
      );
    case "portfolio":
      return (
        <svg {...common}>
          <path d="M2.5 15.5h13" />
          <rect x="4" y="9" width="2.5" height="5" rx=".5" />
          <rect x="8" y="5" width="2.5" height="9" rx=".5" />
          <rect x="12" y="7" width="2.5" height="7" rx=".5" />
        </svg>
      );
    case "models":
      return (
        <svg {...common}>
          <path d="M2.5 14l4-5 3 3 6-7.5" />
          <path d="M11.5 4.5h4v4" />
        </svg>
      );
  }
}

/** Gezinme bağlantıları, bölüm başlıklarıyla. pathname null ise etkin sayfa vurgulanmaz (Suspense yedeği). */
export default function NavList({ sections, pathname }: { sections: NavSection[]; pathname: string | null }) {
  return (
    <div className="grid gap-1 lg:block">
      {sections.map((section) => (
        <div key={section.title} className="lg:mb-4">
          <p className="hidden px-3 pb-1.5 pt-2 text-xs font-medium text-white/70 lg:block">{section.title}</p>
          <ul className="grid grid-cols-[minmax(0,7fr)_minmax(0,8fr)] gap-1 sm:grid-cols-4 lg:grid-cols-1 lg:gap-0.5">
            {section.items.map((item) => {
              const current = pathname !== null && isActive(pathname, item.href);
              return (
                <li key={item.href}>
                  <Link
                    href={item.href}
                    aria-current={current ? "page" : undefined}
                    className={`relative flex min-h-11 items-center gap-2 rounded-lg px-2.5 text-sm font-medium leading-tight transition-colors lg:gap-3 lg:px-3 ${
                      current
                        ? "bg-aqua/15 text-white before:absolute before:-left-3.5 before:top-2.5 before:bottom-2.5 before:w-[3px] before:rounded-r before:bg-aqua lg:before:block before:hidden"
                        : "text-white/80 hover:bg-white/5 hover:text-white"
                    }`}
                  >
                    <Icon name={item.icon} />
                    {item.label}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </div>
  );
}
