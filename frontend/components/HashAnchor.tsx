"use client";

import { useEffect } from "react";

/**
 * Adres bu kimliğe (#id) işaret ediyorsa hedefi görünür tutar.
 * Tarayıcı hedefe sayfa açılırken bir kez kayar; üstteki içerik sonradan yüklenip uzayınca hedef ekranın dışına
 * itilir. Bu bileşen, sayfa boyu değiştikçe hedefe yeniden kayar; kullanıcı sayfayı kendisi kaydırınca ya da
 * birkaç saniye sonra bırakır.
 */
export default function HashAnchor({ id }: { id: string }) {
  useEffect(() => {
    if (window.location.hash !== `#${id}`) return;
    const target = document.getElementById(id);
    if (!target) return;
    const scroll = () => target.scrollIntoView({ block: "start" });
    const observer = new ResizeObserver(scroll);
    const events = ["wheel", "touchstart", "keydown", "pointerdown"] as const;
    const stop = () => {
      observer.disconnect();
      window.clearTimeout(timer);
      events.forEach((e) => window.removeEventListener(e, stop));
    };
    const timer = window.setTimeout(stop, 8000);
    events.forEach((e) => window.addEventListener(e, stop, { passive: true }));
    observer.observe(document.body);
    scroll();
    return stop;
  }, [id]);
  return null;
}
