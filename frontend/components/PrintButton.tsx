"use client";

import { btnSecondary } from "@/lib/ui";

/** Tarayıcının yazdırma penceresini açar (PDF olarak kaydetme de buradan yapılır). */
export default function PrintButton({ className = btnSecondary }: { className?: string }) {
  return (
    <button type="button" onClick={() => window.print()} className={className}>
      Yazdır / PDF olarak kaydet
    </button>
  );
}
