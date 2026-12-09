"""Test integrasi pipeline: segmentasi + analisis warna tersambung ke prediksi.

Model prediksi ditiru (monkeypatch) supaya test tidak butuh TensorFlow.
Membutuhkan numpy + opencv-python; di mesin tanpa keduanya test di-skip.
"""

from io import BytesIO

import pytest

pytest.importorskip("cv2", reason="opencv-python tidak terpasang")
pytest.importorskip("numpy", reason="numpy tidak terpasang")

from PIL import Image, ImageDraw

from app.schemas.prediction import PredictionResponse
from app.services import pipeline
from app.services.tomato_guard import GuardFinding, GuardReport


def _bytes_gambar_lingkaran_merah(size: int = 224) -> bytes:
    citra = Image.new("RGB", (size, size), (240, 240, 240))
    gambar = ImageDraw.Draw(citra)
    margin = size // 4
    gambar.ellipse([margin, margin, size - margin, size - margin], fill=(220, 30, 30))
    buffer = BytesIO()
    citra.save(buffer, format="PNG")
    return buffer.getvalue()


def test_classify_tomato_mengisi_color_analysis(monkeypatch):
    monkeypatch.setattr(pipeline, "model_is_ready", lambda: True)

    def predict_tiruan(image, color_analysis=None, mask=None, return_guard=False):
        assert mask is not None
        result = PredictionResponse(
            label="matang",
            confidence=0.9,
            probabilities={"matang": 0.9},
            color_analysis=color_analysis,
        )
        return (result, GuardReport()) if return_guard else result

    monkeypatch.setattr(pipeline, "predict_label", predict_tiruan)

    hasil = pipeline.classify_tomato(_bytes_gambar_lingkaran_merah())

    assert hasil.label == "matang"
    assert hasil.color_analysis is not None
    assert hasil.color_analysis.object_ratio > 0


def test_classify_tomato_menyertakan_artefak_segmentasi(monkeypatch):
    """Frontend butuh visual mask + citra input model untuk ditampilkan."""
    monkeypatch.setattr(pipeline, "model_is_ready", lambda: True)

    def predict_tiruan(image, color_analysis=None, mask=None, return_guard=False):
        result = PredictionResponse(
            label="matang",
            confidence=0.9,
            probabilities={"matang": 0.9},
            color_analysis=color_analysis,
        )
        return (result, GuardReport()) if return_guard else result

    monkeypatch.setattr(pipeline, "predict_label", predict_tiruan)

    hasil = pipeline.classify_tomato(_bytes_gambar_lingkaran_merah())

    assert hasil.segmentation is not None
    assert hasil.segmentation.overlay_jpeg.startswith("data:image/jpeg;base64,")
    assert hasil.shape_metrics is not None
    assert hasil.shape_metrics.circularity > 0.5


def test_artefak_segmentasi_bisa_dimatikan(monkeypatch):
    monkeypatch.setattr(pipeline, "model_is_ready", lambda: True)
    monkeypatch.setattr(pipeline.settings, "SEGMENTATION_IMAGES_ENABLED", False)
    def predict_tiruan(image, color_analysis=None, mask=None, return_guard=False):
        result = PredictionResponse(
            label="mentah",
            confidence=0.8,
            probabilities={"mentah": 0.8},
            color_analysis=color_analysis,
        )
        return (result, GuardReport()) if return_guard else result

    monkeypatch.setattr(pipeline, "predict_label", predict_tiruan)

    hasil = pipeline.classify_tomato(_bytes_gambar_lingkaran_merah())
    assert hasil.segmentation is None


def test_classify_tomato_menolak_saat_model_belum_siap(monkeypatch):
    monkeypatch.setattr(pipeline, "model_is_ready", lambda: False)

    with pytest.raises(pipeline.ModelNotReadyError):
        pipeline.classify_tomato(_bytes_gambar_lingkaran_merah())


def test_pipeline_mengirim_guard_sebagai_temuan(monkeypatch):
    """Pelanggaran bentuk ikut di respons (200), bukan menghilangkan hasil."""
    monkeypatch.setattr(pipeline, "model_is_ready", lambda: True)

    finding = GuardFinding(
        code="shape_not_round",
        message="Bentuk objek tidak menyerupai tomat (tidak cukup bulat).",
        hints=["Gunakan satu tomat saja."],
        metric="circularity",
        value=0.12,
        threshold=0.2,
    )

    def predict_tiruan(image, color_analysis=None, mask=None, return_guard=False):
        result = PredictionResponse(
            label="matang",
            confidence=0.72,
            probabilities={"matang": 0.72, "mentah": 0.18, "bukan_tomat": 0.05},
            color_analysis=color_analysis,
        )
        return (result, GuardReport(findings=(finding,))) if return_guard else result

    monkeypatch.setattr(pipeline, "predict_label", predict_tiruan)

    hasil = pipeline.classify_tomato(_bytes_gambar_lingkaran_merah())

    assert hasil.label == "matang"
    assert hasil.guard is not None
    assert hasil.guard.passed is False
    assert hasil.guard.findings[0].code == "shape_not_round"
    assert hasil.guard.top_margin == pytest.approx(0.54)
    assert hasil.guard.margin_warning is False


def test_pipeline_menandai_margin_tipis(monkeypatch):
    monkeypatch.setattr(pipeline, "model_is_ready", lambda: True)

    def predict_tiruan(image, color_analysis=None, mask=None, return_guard=False):
        result = PredictionResponse(
            label="bukan_tomat",
            confidence=0.56,
            probabilities={"bukan_tomat": 0.56, "mentah": 0.47},
            color_analysis=color_analysis,
        )
        return (result, GuardReport()) if return_guard else result

    monkeypatch.setattr(pipeline, "predict_label", predict_tiruan)

    hasil = pipeline.classify_tomato(_bytes_gambar_lingkaran_merah())

    assert hasil.guard is not None
    assert hasil.guard.top_margin == pytest.approx(0.09)
    assert hasil.guard.margin_warning is True
