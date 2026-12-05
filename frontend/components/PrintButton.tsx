"use client";

/** Tarayıcının yazdırma penceresini açar (PDF olarak kaydetme de buradan yapılır). */
export default function PrintButton() {
  return (
    <button
      type="button"
      onClick={() => window.print()}
      className="rounded-md border border-line bg-surface px-4 py-2 text-sm font-medium hover:bg-canvas"
    >
      Yazdır / PDF olarak kaydet
    </button>
  );
}
