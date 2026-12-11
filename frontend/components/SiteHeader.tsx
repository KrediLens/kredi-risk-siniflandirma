import Link from "next/link";
import { Suspense } from "react";
import { NAV_SECTIONS } from "@/lib/nav";
import BrandMark from "./BrandMark";
import NavLinks from "./NavLinks";
import NavList from "./NavList";
import SidebarStatus from "./SidebarStatus";

/**
 * Yan menü: geniş ekranda solda sabit, dar ekranda sayfanın üstünde yatay menü.
 * Yazdırmada yalnızca marka adı kalır.
 */
export default function SiteHeader() {
  return (
    <header className="sidebar bg-gradient-to-b from-petrol-900 to-petrol-800 text-white print:bg-none print:text-ink">
      <div className="lg:sticky lg:top-0 lg:flex lg:h-screen lg:flex-col lg:px-3.5 lg:py-5 print:static print:h-auto">
        <div className="flex flex-wrap items-center gap-x-6 gap-y-2 px-4 py-3 lg:block lg:p-0">
          <Link
            href="/"
            className="flex min-h-11 items-center gap-3 rounded-lg px-1 lg:mb-4 lg:px-2.5"
          >
            <span className="print:hidden">
              <BrandMark />
            </span>
            <span>
              <span className="block text-lg font-semibold tracking-tight">
                KrediLens
              </span>
              <span className="hidden text-xs text-white/80 lg:block print:hidden">
                Kredi risk değerlendirme
              </span>
            </span>
          </Link>
          <nav aria-label="Ana gezinme" className="print:hidden">
            {/* usePathname dinamik rotalarda askıya alınabildiği için Suspense içinde; yedek görünüm etkin sayfa vurgusu olmadan aynı bağlantılardır. */}
            <Suspense
              fallback={<NavList sections={NAV_SECTIONS} pathname={null} />}
            >
              <NavLinks sections={NAV_SECTIONS} />
            </Suspense>
          </nav>
        </div>
        <div className="mt-auto hidden lg:block print:hidden">
          <SidebarStatus />
        </div>
      </div>
    </header>
  );
}
