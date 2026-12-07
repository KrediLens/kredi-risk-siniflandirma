import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Sayfa bulunamadı" };

export default function NotFound() {
  return (
    <div className="rounded-lg border border-line bg-surface p-6">
      <h1 className="text-xl font-semibold">Sayfa bulunamadı</h1>
      <p className="mt-2 max-w-2xl text-muted">Aradığınız adres yok ya da taşınmış olabilir.</p>
      <Link
        href="/"
        className="mt-4 inline-flex min-h-11 items-center rounded-md bg-brand px-4 py-2 font-semibold text-white hover:bg-brand-dark"
      >
        Ana sayfaya dön
      </Link>
    </div>
  );
}
