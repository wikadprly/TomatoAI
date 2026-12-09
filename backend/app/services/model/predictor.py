"""Prediksi memakai MobileNetV2.

Fungsi di sini yang dipakai `services/pipeline.py` dan route `/predict`.

Catatan preprocessing: model TomatoAI dilatih dengan citra yang di-rescale
ke rentang 0-1 (`rescale=1/255`), bukan `preprocess_input` MobileNetV2 yang
menormalisasi ke [-1, 1]. Inferensi WAJIB memakai rescale yang sama supaya
distribusi input cocok dengan bobot hasil training.
"""

from __future__ import annotations

import numpy as np
from functools import lru_cache
from pathlib import Path

from PIL import Image

from app.core.config import settings
from app.schemas.prediction import ColorAnalysis, PredictionResponse
from app.services.tomato_guard import GuardReport, NotATomatoError, ensure_tomato

__all__ = [
    "model_is_ready",
    "tensorflow_available",
    "load_model",
    "predict_proba",
    "predict_label",
]


def model_is_ready() -> bool:
    """True bila file bobot MobileNetV2 sudah tersedia di disk."""
    return Path(settings.MODEL_PATH).is_file()


@lru_cache(maxsize=1)
def tensorflow_available() -> bool:
    """True bila TensorFlow bisa diimpor di environment ini.

    Dipakai ``/api/v1/health`` supaya ``model_loaded`` tidak sekadar menguji
    keberadaan file bobot, tetapi juga ketersediaan runtime ML yang
    dibutuhkan ``load_model``. Hasilnya di-cache (sekali per proses).
    """
    try:
        import tensorflow  # noqa: F401
    except ImportError:
        return False
    return True


@lru_cache(maxsize=1)
def load_model():
    """Muat model MobileNetV2 yang sudah dilatih (di-cache, sekali per proses).

    Returns:
        Objek model Keras siap menerima input untuk inferensi.

    Raises:
        FileNotFoundError: bila file bobot belum ada.
    """
    if not model_is_ready():
        raise FileNotFoundError(
            f"Bobot model belum tersedia di {settings.MODEL_PATH}."
        )
    from tensorflow.keras.models import load_model

    return load_model(settings.MODEL_PATH)


def predict_proba(model, image: Image.Image) -> dict[str, float]:
    """Hitung nilai keyakinan model untuk setiap kelas.

    Args:
        model: Model hasil `load_model`.
        image: Citra tomat hasil segmentasi.

    Returns:
        Dictionary {nama_kelas: nilai_keyakinan}, jumlah nilainya 1.0.
    """
    # Resize sesuai IMAGE_SIZE dari config
    img = image.resize((settings.IMAGE_SIZE, settings.IMAGE_SIZE))

    # Convert ke array (RGB -> float32)
    img_array = np.asarray(img, dtype=np.float32)

    # Tambahkan batch dimension: shape (1, H, W, 3)
    img_array = np.expand_dims(img_array, axis=0)

    # Preprocessing yang sama dengan saat training: rescale ke 0-1.
    img_array = img_array / 255.0

    # Prediksi probabilitas
    preds = model.predict(img_array, verbose=0)[0]  # shape: (n_kelas,)

    # Map ke dict {class_name: probability}
    probs: dict[str, float] = {}
    for name, prob in zip(settings.CLASS_NAMES, preds):
        probs[name] = float(prob)

    return probs


def predict_label(
    image: Image.Image,
    color_analysis: ColorAnalysis | None = None,
    mask: np.ndarray | None = None,
    return_guard: bool = False,
) -> PredictionResponse | tuple[PredictionResponse, GuardReport]:
    """Klasifikasikan satu citra tomat.

    Ambil kelas dengan nilai keyakinan tertinggi dari `predict_proba`, lalu
    kembalikan sebagai `PredictionResponse` supaya bisa langsung dikirim
    ke frontend.

    Args:
        image: Citra tomat hasil segmentasi.
        color_analysis: Analisis warna dari tahap segmentasi, boleh `None`.
        mask: Mask objek terbesar dari segmentasi. Dipakai guard "khusus
            tomat" untuk memvalidasi bentuk sebelum hasil dikembalikan.
        return_guard: True untuk juga mengembalikan ``GuardReport``. Pipeline
            memakai ini supaya rincian guard bisa dikirim ke frontend.

    Returns:
        Hasil klasifikasi (dan ``GuardReport`` bila ``return_guard``).

    Raises:
        NotATomatoError: bila keyakinan model terlalu rendah/ambigu sehingga
            hasil tidak layak ditampilkan.
    """
    model = load_model()
    probs = predict_proba(model, image)

    # Keyakinan rendah tetap ditolak (tidak ada jawaban yang layak), sedangkan
    # pelanggaran bentuk dilaporkan sebagai temuan agar gambar tidak hilang
    # di balik 422 ketika model tetap memberi kelas kematangan.
    report = ensure_tomato(mask=mask, probabilities=probs)
    if report.blocks_result:
        raise NotATomatoError(
            report.findings[0].message,
            code=report.findings[0].code,
            hints=list(report.findings[0].hints),
            metric=report.findings[0].metric,
            value=report.findings[0].value,
            threshold=report.findings[0].threshold,
        )

    best_class = max(probs, key=probs.get)
    confidence = probs[best_class]

    result = PredictionResponse(
        label=best_class,
        confidence=confidence,
        probabilities=probs,
        color_analysis=color_analysis,
    )

    if return_guard:
        return result, report
    return result