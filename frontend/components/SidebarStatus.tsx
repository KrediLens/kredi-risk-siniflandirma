"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { HealthResponse } from "@/lib/types";

/** Yan menünün altındaki kısa servis durumu. Ayrıntılı durum ana sayfadadır. */
export default function SidebarStatus() {
  const [health, setHealth] = useState<HealthResponse | null | "error">(null);

  useEffect(() => {
    let cancelled = false;
    api
      .health()
      .then((h) => !cancelled && setHealth(h))
      .catch(() => !cancelled && setHealth("error"));
    return () => {
      cancelled = true;
    };
  }, []);

  const ok = health !== null && health !== "error" && health.status === "ok";
  const label =
    health === null ? "Denetleniyor…" : health === "error" ? "Servise bağlanılamadı" : ok ? "Model çalışıyor" : "Kısmen çalışıyor";

  return (
    <div className="rounded-xl border border-white/10 bg-white/5 p-3.5 text-xs">
      <p className="flex items-center gap-2 text-[13px] font-semibold text-white">
        <span
          aria-hidden="true"
          className={`size-2 rounded-full ${ok ? "bg-[#4cd08a] shadow-[0_0_0_3px_rgb(76_208_138/0.2)]" : health === null ? "bg-white/50" : "bg-[#fba531]"}`}
        />
        {label}
      </p>
      {health !== null && health !== "error" && (
        <dl className="mt-2.5 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
          <dt className="text-white/75">Sürüm</dt>
          <dd className="num truncate text-right text-white/95" title={health.model_version}>
            {health.model_version}
          </dd>
          <dt className="text-white/75">Veritabanı</dt>
          <dd className="text-right text-white/95">{health.database === "ok" ? "bağlı" : "bağlanamadı"}</dd>
          {health.is_mock_model && <dd className="col-span-2 mt-1 text-[#fba531]">Sahte model yüklü</dd>}
        </dl>
      )}
    </div>
  );
}
