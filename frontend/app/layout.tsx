import type { Metadata } from "next";
import { IBM_Plex_Sans, IBM_Plex_Sans_Condensed } from "next/font/google";
import "./globals.css";
import HydrationMark from "@/components/HydrationMark";
import SiteHeader from "@/components/SiteHeader";

// Yazı tipleri derleme sırasında indirilir ve uygulamayla birlikte sunulur; tarayıcı Google'a istek atmaz.
const plex = IBM_Plex_Sans({
  subsets: ["latin", "latin-ext"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-plex",
  display: "swap",
});
const plexCondensed = IBM_Plex_Sans_Condensed({
  subsets: ["latin", "latin-ext"],
  weight: ["400", "500", "600"],
  variable: "--font-plex-cond",
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "KrediLens", template: "%s · KrediLens" },
  description:
    "Kredi başvurularını başvuru anındaki bilgilerle Düşük / Orta / Yüksek risk grubuna ayıran ve gerekçesini açıklayan sistem.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="tr" className={`${plex.variable} ${plexCondensed.variable} h-full antialiased`}>
      <body className="min-h-full font-sans">
        <HydrationMark />
        <a
          href="#icerik"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-surface focus:px-3 focus:py-2 print:hidden"
        >
          İçeriğe geç
        </a>
        <div className="min-h-screen lg:grid lg:grid-cols-[248px_minmax(0,1fr)] print:block">
          <SiteHeader />
          <div className="flex min-w-0 flex-col">
            <main id="icerik" className="w-full flex-1 px-4 py-8 sm:px-8 lg:px-10 print:max-w-none print:p-0">
              {children}
            </main>
            <footer className="px-4 pb-8 sm:px-8 lg:px-10 print:mt-6 print:px-0">
              <p className="border-t border-line pt-4 text-sm text-muted print:text-xs">
                KrediLens · Fırat Üniversitesi Bilgisayar Mühendisliği Tasarım Dersi projesi. Gösterilen sonuç bir
                risk değerlendirmesidir; onay ya da red kararı değildir.
              </p>
            </footer>
          </div>
        </div>
      </body>
    </html>
  );
}
