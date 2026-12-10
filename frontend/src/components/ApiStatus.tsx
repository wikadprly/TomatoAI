"use client";

import { useEffect, useState } from "react";
import { MODEL_SIZE_MB, loadTomatoModel } from "@/lib/localModel";

type Status = "checking" | "ready" | "error";

/**
 * Indikator status model TensorFlow.js.
 *
 * Model MobileNetV2 diunduh sekali per sesi lalu dijalankan sepenuhnya di
 * browser; indikator ini memberi tahu pengguna apakah model sudah siap dipakai.
 */
export default function ApiStatus() {
  const [status, setStatus] = useState<Status>("checking");

  useEffect(() => {
    let cancelled = false;

    loadTomatoModel()
      .then(() => {
        if (!cancelled) setStatus("ready");
      })
      .catch(() => {
        if (!cancelled) setStatus("error");
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const config: Record<Status, { label: string; className: string; dot: string }> = {
    checking: {
      label: `Memuat model MobileNetV2 (±${MODEL_SIZE_MB.toString().replace(".", ",")} MB) di browser…`,
      className: "border-neutral-200 bg-white text-neutral-600",
      dot: "bg-neutral-400 animate-pulse",
    },
    ready: {
      label:
        "Model MobileNetV2 siap — klasifikasi berjalan sepenuhnya di browser (TensorFlow.js).",
      className: "border-mentah-border bg-mentah-bg text-mentah-text",
      dot: "bg-mentah",
    },
    error: {
      label:
        "Model gagal dimuat di browser — muat ulang halaman, atau pakai analisis warna lokal (bukan AI).",
      className: "border-amber-200 bg-amber-50 text-amber-900",
      dot: "bg-amber-500",
    },
  };

  const current = config[status];

  return (
    <p
      role="status"
      aria-live="polite"
      className={`flex items-start gap-2 rounded-xl border p-3 text-xs ${current.className}`}
    >
      <span
        aria-hidden="true"
        className={`mt-0.5 h-2 w-2 shrink-0 rounded-full ${current.dot}`}
      />
      <span>{current.label}</span>
    </p>
  );
}
