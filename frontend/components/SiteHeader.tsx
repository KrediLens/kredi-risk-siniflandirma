import Link from "next/link";
import { Suspense } from "react";
import { NAV_ITEMS } from "@/lib/nav";
import NavLinks from "./NavLinks";
import NavList from "./NavList";

export default function SiteHeader() {
  return (
    <header className="border-b border-line bg-surface print:border-0 print:bg-transparent">
      <div className="mx-auto flex max-w-5xl flex-wrap items-center gap-x-8 gap-y-2 px-4 py-3 sm:px-6 print:max-w-none print:px-0 print:pb-4 print:pt-0">
        <Link href="/" className="inline-flex min-h-11 items-center text-lg font-semibold text-brand-dark">
          KrediLens
        </Link>
        <nav aria-label="Ana gezinme" className="print:hidden">
          {/* usePathname dinamik rotalarda askıya alınabildiği için Suspense içinde; yedek görünüm etkin sayfa vurgusu olmadan aynı bağlantılardır. */}
          <Suspense fallback={<NavList items={NAV_ITEMS} pathname={null} />}>
            <NavLinks items={NAV_ITEMS} />
          </Suspense>
        </nav>
      </div>
    </header>
  );
}
