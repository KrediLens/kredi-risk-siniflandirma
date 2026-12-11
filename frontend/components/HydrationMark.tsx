"use client";

import { useEffect } from "react";

/**
 * Sayfa etkileşime hazır olunca (React bağlandıktan sonra) <html data-hazir="1"> yazar. Kullanıcıya görünmez;
 * uçtan uca sınamalar tıklamadan önce bunu bekler (e2e/fixtures.ts). Yavaş tarayıcılarda düğmeye React
 * bağlanmadan tıklanıp tıklamanın boşa gitmesini önler.
 */
export default function HydrationMark() {
  useEffect(() => {
    document.documentElement.dataset.hazir = "1";
  }, []);
  return null;
}
