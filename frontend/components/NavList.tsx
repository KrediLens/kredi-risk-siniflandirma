import Link from "next/link";
import type { NavItem } from "@/lib/nav";

const base = "inline-flex min-h-11 items-center rounded px-2 py-1 text-sm font-medium";
const idle = "text-muted hover:bg-canvas hover:text-ink";
const active = "bg-canvas text-brand-dark";

function isActive(pathname: string, href: string) {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(href + "/");
}

/** Gezinme bağlantıları. pathname null ise etkin sayfa vurgulanmaz (Suspense yedeği). */
export default function NavList({ items, pathname }: { items: NavItem[]; pathname: string | null }) {
  return (
    <ul className="flex flex-wrap gap-1">
      {items.map((item) => {
        const current = pathname !== null && isActive(pathname, item.href);
        return (
          <li key={item.href}>
            <Link
              href={item.href}
              aria-current={current ? "page" : undefined}
              className={`${base} ${current ? active : idle}`}
            >
              {item.label}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
