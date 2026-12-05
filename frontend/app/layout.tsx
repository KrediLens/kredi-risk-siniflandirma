import type { Metadata } from "next";
import "./globals.css";
import SiteHeader from "@/components/SiteHeader";

export const metadata: Metadata = {
  title: { default: "KrediLens", template: "%s · KrediLens" },
  description:
    "Kredi başvurularını başvuru anındaki bilgilerle Düşük / Orta / Yüksek risk grubuna ayıran ve gerekçesini açıklayan sistem.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="tr" className="h-full antialiased">
      <body className="flex min-h-full flex-col font-sans">
        <a
          href="#icerik"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-surface focus:px-3 focus:py-2 print:hidden"
        >
          İçeriğe geç
        </a>
        <SiteHeader />
        <main id="icerik" className="mx-auto w-full max-w-5xl flex-1 px-4 py-8 sm:px-6 print:max-w-none print:p-0">
          {children}
        </main>
        <footer className="border-t border-line bg-surface print:mt-6 print:bg-transparent">
          <p className="mx-auto max-w-5xl px-4 py-4 text-sm text-muted sm:px-6 print:max-w-none print:px-0 print:text-xs">
            KrediLens · Fırat Üniversitesi Bilgisayar Mühendisliği Tasarım Dersi projesi. Gösterilen sonuç bir
            risk değerlendirmesidir; onay ya da red kararı değildir.
          </p>
        </footer>
      </body>
    </html>
  );
}
