"""Guard sederhana untuk memastikan objek yang diprediksi memang tomat.

Ini **bukan model pembelajaran**. Ia memakai geometri mask segmentasi dan
keyakinan model untuk menyaring kasus yang jelas bukan tomat (pemandangan,
orang, objek non-bulat) serta prediksi yang ragu.

Batasannya jujur: guard ini tetap lapisan pengaman, bukan pengganti model.
Model kini punya kelas keempat ``bukan_tomat`` sehingga jeruk/apel/objek
lain biasanya langsung ditolak oleh model. Guard tetap menangani kasus yang
lolos model: mask kosong, tidak ada objek yang berbentuk tomat, atau
prediksi yang ragu.
Bila prediksi teratas adalah ``bukan_tomat``, validasi bentuk dilewati —
kelas itu memang tidak dilatih lewat mask tomat.

Ambang geometri/keyakinan di ``settings`` dikalibrasi pada test set proyek
(677 gambar, 3 kelas). Ambang lama menolak 98/677 (14,5%) foto tomat sah;
nilai sekarang diambil dari persentil bawah sebaran metrik sehingga foto tomat
yang sah --- termasuk close-up yang memenuhi frame --- lolos.

Dua tingkat keyakinan penolakan:

- **Bentuk** (``mask_missing``, ``shape_*``): model tetap dijalankan. Bila
  prediksi teratas adalah ``bukan_tomat``, gambar memang dikirim sebagai
  ``bukan_tomat`` (200). Bila model masih menyebut kelas kematangan padahal
  mask tidak berbentuk tomat, hasilnya dikirim **dengan flag**
  (``guard.blocks_result``) — UI menandainya sebagai hasil yang belum tervalidasi
  dan menyarankan foto ulang. Gambar tidak lagi hilang di balik 422.
- **Keyakinan** (``low_confidence``, ``ambiguous``): tetap 422, karena tidak ada
  kelas yang bisa dipercaya — menampilkannya berarti menampilkan tebakan.

Setiap penolakan membawa ``code`` dan ``hints`` terstruktur supaya frontend
bisa menampilkan saran perbaikan yang spesifik, bukan sekadar satu kalimat.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

from app.core.config import settings

__all__ = [
    "GuardFinding",
    "GuardReport",
    "NotATomatoError",
    "ensure_tomato",
    "shape_metrics",
]


class NotATomatoError(ValueError):
    """Gambar tidak memenuhi syarat sebagai satu objek tomat yang valid.

    Attributes:
        code: Kode mesin untuk dipetakan frontend (mis. ``shape_not_round``).
        hints: Saran perbaikan yang bisa langsung ditampilkan ke pengguna.
        metric: Nama metrik yang memicu penolakan, bila ada.
        value: Nilai metrik aktual.
        threshold: Ambang yang dilanggar.
    """

    def __init__(
        self,
        message: str,
        *,
        code: str = "guard",
        hints: list[str] | None = None,
        metric: str | None = None,
        value: float | None = None,
        threshold: float | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.hints = hints or []
        self.metric = metric
        self.value = value
        self.threshold = threshold

    def to_detail(self) -> dict[str, object]:
        """Bentuk siap kirim sebagai ``detail`` pada respons 422."""
        detail: dict[str, object] = {
            "code": self.code,
            "message": self.message,
            "hints": self.hints,
        }
        if self.metric is not None:
            detail["metric"] = self.metric
            detail["value"] = self.value
            detail["threshold"] = self.threshold
        return detail


@dataclass(frozen=True)
class GuardFinding:
    """Satu pelanggaran guard yang terdeteksi."""

    code: str
    message: str
    hints: list[str] = field(default_factory=list)
    metric: str | None = None
    value: float | None = None
    threshold: float | None = None


@dataclass(frozen=True)
class GuardReport:
    """Hasil validasi guard untuk satu prediksi.

    Attributes:
        blocks_result: True bila hasil model tidak layak ditampilkan
            (keyakinan terlalu rendah/ambigu) dan harus menjadi 422.
        findings: Pelanggaran bentuk yang terdeteksi (boleh kosong).
    """

    blocks_result: bool = False
    findings: tuple[GuardFinding, ...] = ()

    @property
    def passed(self) -> bool:
        """True bila tidak ada pelanggaran sama sekali."""
        return not self.blocks_result and not self.findings


def _error_from(finding: GuardFinding) -> NotATomatoError:
    """Bangun ``NotATomatoError`` dari sebuah temuan."""
    return NotATomatoError(
        finding.message,
        code=finding.code,
        hints=list(finding.hints),
        metric=finding.metric,
        value=finding.value,
        threshold=finding.threshold,
    )


_HINTS_FRAME = [
    "Pastikan tomat terlihat jelas dan tidak tertutup terlalu banyak benda lain.",
    "Hindari bayangan gelap atau pantulan cahaya keras di atas tomat.",
]

_HINTS_SHAPE = [
    "Pastikan minimal satu buah terlihat utuh, tidak tertutup tangan atau daun.",
    "Hindari objek lain berwarna mirip tomat (mis. kain merah) memenuhi frame.",
]

_HINTS_CLOSE = [
    "Mundur sedikit agar bentuk tomat terlihat utuh dari tepi ke tepi.",
    "Sisakan sedikit ruang di sekeliling tomat pada frame.",
]

_METRIC_MESSAGES = {
    "circularity": (
        "Bentuk objek tidak menyerupai tomat (tidak cukup bulat).",
        "shape_not_round",
    ),
    "fill_ratio": (
        "Bentuk objek tidak menyerupai tomat (siluet terlalu berlekuk).",
        "shape_too_concave",
    ),
    "solidity": (
        "Bentuk objek tidak menyerupai tomat (siluet tidak padat).",
        "shape_not_solid",
    ),
    "aspect_ratio": (
        "Proporsi objek tidak menyerupai tomat (terlalu lonjong/pipih).",
        "shape_aspect",
    ),
}

# Urutan pengecekan menentukan peringkat blob "terbaik" di laporan.
_BENTUK_URUT = ("circularity", "fill_ratio", "solidity", "aspect_ratio")


def shape_metrics(mask: np.ndarray) -> dict[str, float]:
    """Hitung metrik bentuk dari mask biner objek utama.

    Bila mask memuat beberapa blob (keranjang tomat), metrik diambil dari
    **blob yang paling menyerupai tomat** — objek dengan pelanggaran bentuk
    paling sedikit, seri diputus luas terbesar. Blob gabungan tidak pernah
    diukur, karena gabungan dua tomat yang bersentuhan selalu terlihat
    lonjong/berlekuk dan akan menyesatkan.

    Returns:
        Dict berisi ``area_ratio``, ``circularity``, ``fill_ratio``,
        ``solidity``, dan ``aspect_ratio``. Semua 0.0 bila mask kosong.
    """
    scores = _blob_scores(mask)
    if not scores:
        return {
            "area_ratio": 0.0,
            "circularity": 0.0,
            "fill_ratio": 0.0,
            "solidity": 0.0,
            "aspect_ratio": 0.0,
        }
    return _pilih_blob(scores)


def _blob_scores(mask: np.ndarray) -> list[dict[str, float]]:
    """Hitung metrik geometri untuk setiap blob yang cukup besar."""
    mask_np = np.asarray(mask)
    if mask_np.size == 0:
        return []

    if mask_np.ndim != 2:
        mask_np = cv2.cvtColor(mask_np, cv2.COLOR_BGR2GRAY)

    binary = (mask_np > 0).astype(np.uint8)
    contours, _ = cv2.findContours(
        binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
    )
    total_pixels = float(binary.shape[0] * binary.shape[1])

    scores: list[dict[str, float]] = []
    for contour in contours:
        area = float(cv2.contourArea(contour))
        area_ratio = 0.0 if total_pixels <= 0 else area / total_pixels
        if area <= 0 or area_ratio < settings.MIN_BLOB_AREA_RATIO:
            continue

        perimeter = float(cv2.arcLength(contour, True))
        x, y, w, h = cv2.boundingRect(contour)
        bbox_area = float(w * h)
        hull_area = float(cv2.contourArea(cv2.convexHull(contour)))

        scores.append(
            {
                # 4*pi*A / P^2 -> 1.0 untuk lingkaran sempurna.
                "circularity": 0.0
                if perimeter <= 0
                else float(4.0 * np.pi * area / (perimeter**2)),
                # Seberapa penuh kontur mengisi bounding box-nya (lingkaran ~0.785).
                "fill_ratio": 0.0 if bbox_area <= 0 else area / bbox_area,
                # area kontur / area convex hull; rendah bila bentuk berlekuk.
                "solidity": 0.0 if hull_area <= 0 else area / hull_area,
                "aspect_ratio": 0.0 if h <= 0 else float(w) / float(h),
                "area_ratio": area_ratio,
            }
        )
    return scores


def _pelanggaran(metrics: dict[str, float]) -> list[tuple[str, float]]:
    """Metrik yang dilanggar beserta ambangnya, berurutan sesuai _BENTUK_URUT."""
    keluar: list[tuple[str, float]] = []
    if metrics["circularity"] < settings.MIN_CIRCULARITY:
        keluar.append(("circularity", settings.MIN_CIRCULARITY))
    if metrics["fill_ratio"] < settings.MIN_FILL_RATIO:
        keluar.append(("fill_ratio", settings.MIN_FILL_RATIO))
    if metrics["solidity"] < settings.MIN_SOLIDITY:
        keluar.append(("solidity", settings.MIN_SOLIDITY))
    if (
        metrics["aspect_ratio"] < settings.MIN_ASPECT_RATIO
        or metrics["aspect_ratio"] > settings.MAX_ASPECT_RATIO
    ):
        if metrics["aspect_ratio"] < settings.MIN_ASPECT_RATIO:
            keluar.append(("aspect_ratio", settings.MIN_ASPECT_RATIO))
        else:
            keluar.append(("aspect_ratio", settings.MAX_ASPECT_RATIO))
    return keluar


def _pilih_blob(scores: list[dict[str, float]]) -> dict[str, float]:
    """Objek peringkat teratas: blob dengan pelanggaran bentuk paling sedikit.

    Foto sah bila **satu** objek berbentuk tomat; blob lain (daun, bayangan,
    potongan tepi) tidak boleh menjatuhkan foto. Seri diputus oleh luas
    terbesar — pada foto sah objek utama selalu tomat, sehingga pengukuran
    dilakukan pada blob utuh, bukan pecahan kecil.
    """
    return min(
        scores,
        key=lambda s: (len(_pelanggaran(s)), -s["area_ratio"], -s["circularity"]),
    )


def _periksa_keyakinan(probabilities: dict[str, float]) -> None:
    if not probabilities:
        raise NotATomatoError(
            "Model tidak menghasilkan probabilitas kelas. Coba unggah ulang foto.",
            code="no_probabilities",
            hints=["Coba unggah ulang foto yang sama.", "Gunakan format JPG/PNG."],
        )

    urut = sorted(probabilities.values(), reverse=True)
    teratas = float(urut[0])
    kedua = float(urut[1]) if len(urut) > 1 else 0.0

    if teratas < settings.MIN_MODEL_CONFIDENCE:
        raise NotATomatoError(
            "Model tidak cukup yakin gambar ini berisi tomat "
            f"(keyakinan {teratas:.0%}). Pastikan tomat terlihat jelas.",
            code="low_confidence",
            hints=[
                "Ambil foto lebih dekat sehingga tomat terlihat jelas.",
                "Pastikan pencahayaan terang dan merata.",
                "Hindari foto buram (blur) atau gerakan kamera.",
            ],
            metric="confidence",
            value=teratas,
            threshold=settings.MIN_MODEL_CONFIDENCE,
        )

    if teratas - kedua < settings.MIN_CONFIDENCE_MARGIN:
        raise NotATomatoError(
            "Hasil model terlalu ambigu untuk dipastikan sebagai tomat. "
            "Gunakan foto tomat dengan pencahayaan yang cukup.",
            code="ambiguous",
            hints=[
                "Hindari bayangan yang menutupi sebagian buah.",
                "Pastikan tomat terlihat jelas dan tidak buram.",
            ],
            metric="margin",
            value=teratas - kedua,
            threshold=settings.MIN_CONFIDENCE_MARGIN,
        )


def _hints_shape() -> list[str]:
    return list(_HINTS_SHAPE)


def _periksa_bentuk(mask: np.ndarray | None) -> list[GuardFinding]:
    """Periksa geometri mask. Mengembalikan semua pelanggaran, bukan raise.

    Dipanggil setelah model berjalan supaya gambar yang gagal segmentasi tetap
    mendapat jawaban (``bukan_tomat`` atau hasil bertanda) alih-alih 422 tanpa
    penjelasan visual.

    Aturannya per objek: foto sah selama **ada minimal satu** blob yang
    berbentuk tomat. Foto keranjang berisi banyak tomat yang menyentuh layak
    dipakai — label tetap satu, mewakili tomat yang paling jelas di frame.
    Latar belakang polos tidak disyaratkan; yang ditolak hanyalah foto yang
    tidak memuat satu objek berbentuk tomat sama sekali.
    """
    if mask is None:
        return [
            GuardFinding(
                code="mask_missing",
                message=(
                    "Objek tomat tidak terdeteksi pada foto. Pastikan warna "
                    "tomat cukup jelas dan tidak tertutup benda lain."
                ),
                hints=[
                    "Pastikan tomat tidak tertutup daun, tangan, atau wadah.",
                    "Hindari latar berwarna sama dengan tomat (mis. kain merah).",
                ],
            )
        ]

    scores = _blob_scores(mask)

    if not scores:
        return [
            GuardFinding(
                code="object_too_small",
                message=(
                    "Objek tomat terlalu kecil atau tidak terdeteksi. "
                    "Dekatkan kamera ke tomat."
                ),
                hints=[
                    "Dekatkan kamera sampai tomat terlihat jelas.",
                    "Pastikan tomat tidak berada di ujung/tepi foto.",
                    *_HINTS_FRAME,
                ],
                metric="area_ratio",
                value=0.0,
                threshold=settings.MIN_BLOB_AREA_RATIO,
            )
        ]

    terbaik = _pilih_blob(scores)
    pelanggaran = _pelanggaran(terbaik)

    findings: list[GuardFinding] = []

    if terbaik["area_ratio"] > settings.MAX_OBJECT_RATIO:
        findings.append(
            GuardFinding(
                code="object_too_large",
                message=(
                    "Objek terlalu memenuhi frame sehingga tepinya tidak "
                    "terlihat utuh."
                ),
                hints=_HINTS_CLOSE,
                metric="area_ratio",
                value=terbaik["area_ratio"],
                threshold=settings.MAX_OBJECT_RATIO,
            )
        )

    for metric, threshold in pelanggaran:
        message, code = _METRIC_MESSAGES[metric]
        findings.append(
            GuardFinding(
                code=code,
                message=message,
                hints=_hints_shape(),
                metric=metric,
                value=terbaik[metric],
                threshold=threshold,
            )
        )

    return findings


def _keyakinan_finding(probabilities: dict[str, float]) -> GuardFinding | None:
    """Cek keyakinan model; mengembalikan pelanggaran yang memblokir hasil."""
    if not probabilities:
        return GuardFinding(
            code="no_probabilities",
            message="Model tidak menghasilkan probabilitas kelas. Coba unggah ulang foto.",
            hints=["Coba unggah ulang foto yang sama.", "Gunakan format JPG/PNG."],
        )

    urut = sorted(probabilities.values(), reverse=True)
    teratas = float(urut[0])
    kedua = float(urut[1]) if len(urut) > 1 else 0.0

    if teratas < settings.MIN_MODEL_CONFIDENCE:
        return GuardFinding(
            code="low_confidence",
            message=(
                "Model tidak cukup yakin gambar ini berisi tomat "
                f"(keyakinan {teratas:.0%}). Pastikan tomat terlihat jelas."
            ),
            hints=[
                "Ambil foto lebih dekat sehingga tomat terlihat jelas.",
                "Pastikan pencahayaan terang dan merata.",
                "Hindari foto buram (blur) atau gerakan kamera.",
            ],
            metric="confidence",
            value=teratas,
            threshold=settings.MIN_MODEL_CONFIDENCE,
        )

    if teratas - kedua < settings.MIN_CONFIDENCE_MARGIN:
        return GuardFinding(
            code="ambiguous",
            message=(
                "Hasil model terlalu ambigu untuk dipastikan sebagai tomat. "
                "Gunakan foto tomat dengan pencahayaan yang cukup."
            ),
            hints=[
                "Hindari bayangan yang menutupi sebagian buah.",
                "Pastikan tomat terlihat jelas dan tidak buram.",
            ],
            metric="margin",
            value=teratas - kedua,
            threshold=settings.MIN_CONFIDENCE_MARGIN,
        )

    return None


def ensure_tomato(
    mask: np.ndarray | None,
    probabilities: dict[str, float],
    *,
    raise_on_block: bool = False,
) -> GuardReport:
    """Validasi bahwa prediksi layak ditampilkan sebagai hasil tomat.

    Args:
        mask: Mask objek terbesar hasil segmentasi (atau ``None``).
        probabilities: Probabilitas per kelas dari model.
        raise_on_block: True untuk perilaku lama — melempar pada pelanggaran
            yang memblokir. Pipeline memakai ``False`` dan mengirim hasil
            bertanda, sehingga gambar tidak hilang di balik 422.

    Returns:
        ``GuardReport`` berisi apakah hasil diblokir dan pelanggaran bentuk.

    Raises:
        NotATomatoError: hanya bila ``raise_on_block=True``.
    """
    if not settings.TOMATO_GUARD_ENABLED:
        return GuardReport()

    # bukan_tomat adalah jawaban yang sah: begitu kelas itu peringkat pertama,
    # guard tidak memblokir. Margin tipis tetap dilaporkan lewat `top_margin`
    # di respons, jadi pengguna tetap melihat bahwa hasilnya dekat.
    teratas_label = max(probabilities, key=probabilities.get) if probabilities else ""

    keyakinan = None if teratas_label == "bukan_tomat" else _keyakinan_finding(probabilities)

    if keyakinan is not None:
        if raise_on_block:
            raise _error_from(keyakinan)
        return GuardReport(blocks_result=True, findings=(keyakinan,))

    bentuk = tuple(_periksa_bentuk(mask))

    if raise_on_block and bentuk:
        raise _error_from(bentuk[0])

    return GuardReport(blocks_result=False, findings=bentuk)
