import type { GuardInfo } from "@/lib/types";

const METRIC_LABELS: Record<string, string> = {
  area_ratio: "Luas objek",
  circularity: "Kebulatan",
  fill_ratio: "Kepadatan",
  solidity: "Soliditas",
  aspect_ratio: "Rasio aspek",
  confidence: "Keyakinan model",
  margin: "Selisih keyakinan",
};

function formatMetric(finding: GuardInfo["findings"][number]): string | null {
  if (!finding.metric) return null;
  const label = METRIC_LABELS[finding.metric] ?? finding.metric;
  if (typeof finding.value !== "number") return label;

  const threshold =
    typeof finding.threshold === "number"
      ? ` (ambang ${finding.threshold.toFixed(2)})`
      : "";
  return `${label}: ${finding.value.toFixed(2)}${threshold}`;
}

/**
 * Peringatan jujur untuk hasil yang dikirim dengan catatan dari guard.
 *
 * Dua kondisi berbeda:
 * - `findings` terisi: model menjawab, tetapi gambarnya tidak lolos validasi
 *   bentuk (latar ramai, beberapa objek, mask gagal). Hasil belum tervalidasi.
 * - `margin_warning`: kelas teratas hanya unggul tipis dari peringkat kedua.
 */
export default function GuardNotice({ guard }: { guard: GuardInfo }) {
  const hasFindings = guard.findings.length > 0;
  if (!hasFindings && !guard.margin_warning) return null;

  // Banyak temuan berbagi saran yang sama; tampilkan sekali saja.
  const hints = [...new Set(guard.findings.flatMap((finding) => finding.hints))];

  return (
    <div
      role="status"
      className="space-y-2 rounded-xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-900"
    >
      {guard.relabelled && (
        <div>
          <p className="font-semibold">Label diturunkan ke “bukan tomat”</p>
          <p className="mt-0.5 leading-relaxed text-amber-800">
            Model mendeteksi kelas kematangan, tetapi bentuk objeknya tidak
            tervalidasi sebagai tomat, jadi hasilnya diturunkan menjadi “bukan
            tomat”. Foto dengan satu tomat yang terlihat jelas bisa memberi hasil
            yang lebih pasti.
          </p>
        </div>
      )}

      {hasFindings && (
        <div>
          <p className="font-semibold">
            Hasil belum tervalidasi sebagai satu objek tomat
          </p>
          <p className="mt-0.5 leading-relaxed text-amber-800">
            Model tetap memberi jawaban, tetapi pengolahan citra tidak menemukan
            satu objek tomat yang utuh pada foto ini. Anggap hasil di atas
            sebagai indikasi awal, bukan kepastian.
          </p>
          <ul className="mt-2 list-inside list-disc space-y-0.5 leading-relaxed">
            {guard.findings.map((finding) => (
              <li key={finding.code}>
                {finding.message}
                {formatMetric(finding) && (
                  <span className="ml-1 font-mono text-[11px]">
                    {formatMetric(finding)}
                  </span>
                )}
              </li>
            ))}
          </ul>
          {hints.length > 0 && (
            <div className="mt-2">
              <p className="font-medium">Saran foto ulang:</p>
              <ul className="list-inside list-disc space-y-0.5 text-amber-800">
                {hints.map((hint) => (
                  <li key={hint}>{hint}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {guard.margin_warning && (
        <div>
          <p className="font-semibold">Keyakinan antar kelas berdekatan</p>
          <p className="mt-0.5 leading-relaxed text-amber-800">
            Selisih kelas teratas dengan peringkat berikutnya hanya{" "}
            <span className="font-mono">
              {(guard.top_margin * 100).toFixed(1)} poin persen
            </span>
            . Foto dengan pencahayaan lebih merata atau sudut berbeda bisa
            memberi hasil yang lebih pasti.
          </p>
        </div>
      )}
    </div>
  );
}
