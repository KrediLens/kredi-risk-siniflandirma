import type { Metadata } from "next";
import Link from "next/link";
import { PageBody, PageHero } from "@/components/PageHero";
import { btnPrimary } from "@/lib/ui";

export const metadata: Metadata = { title: "Sayfa bulunamadı" };

export default function NotFound() {
  return (
    <>
      <PageHero title="Sayfa bulunamadı" description={<p>Aradığınız adres yok ya da taşınmış olabilir.</p>} />
      <PageBody>
        <div className="card p-6">
          <Link href="/" className={btnPrimary}>
            Ana sayfaya dön
          </Link>
        </div>
      </PageBody>
    </>
  );
}
