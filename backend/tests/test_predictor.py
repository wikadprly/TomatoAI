"""Test predictor: urutan label, guard, dan kasus kelas bukan_tomat.

Model dan probabilitas ditiru (monkeypatch) supaya test tidak butuh bobot
TensorFlow maupun file .keras.
"""

import pytest

pytest.importorskip("numpy", reason="numpy tidak terpasang")
pytest.importorskip("PIL", reason="pillow tidak terpasang")

from PIL import Image

from app.services.model import predictor
from app.services.tomato_guard import NotATomatoError


def _citra() -> Image.Image:
    return Image.new("RGB", (224, 224), (200, 40, 40))


def _pasang_model(monkeypatch, probs: dict[str, float]) -> None:
    monkeypatch.setattr(predictor, "load_model", lambda: object())
    monkeypatch.setattr(
        predictor, "predict_proba", lambda model, image: dict(probs)
    )


def test_predict_label_bukan_tomat_tanpa_mask(monkeypatch):
    """bukan_tomat harus tetap dikembalikan walau mask None (guard dilewati)."""
    _pasang_model(
        monkeypatch,
        {"mentah": 0.05, "setengah_matang": 0.05, "matang": 0.10, "bukan_tomat": 0.80},
    )

    hasil = predictor.predict_label(_citra(), mask=None)

    assert hasil.label == "bukan_tomat"
    assert hasil.confidence == pytest.approx(0.80)
    assert set(hasil.probabilities) == {
        "mentah",
        "setengah_matang",
        "matang",
        "bukan_tomat",
    }


def test_mask_kosong_tetap_memberi_hasil_bertanda(monkeypatch):
    """Mask kosong tidak lagi 422: hasil dikirim dengan temuan guard."""
    _pasang_model(
        monkeypatch,
        {"mentah": 0.05, "setengah_matang": 0.10, "matang": 0.85, "bukan_tomat": 0.00},
    )

    hasil, report = predictor.predict_label(_citra(), mask=None, return_guard=True)

    assert hasil.label == "matang"
    assert report.blocks_result is False
    assert [f.code for f in report.findings] == ["mask_missing"]


def test_keyakinan_rendah_tetap_ditolak(monkeypatch):
    """Keyakinan di bawah ambang tetap 422 — tidak ada jawaban yang layak."""
    _pasang_model(
        monkeypatch,
        {"mentah": 0.34, "setengah_matang": 0.33, "matang": 0.33},
    )

    with pytest.raises(NotATomatoError):
        predictor.predict_label(_citra(), mask=None)


def test_predict_label_pilih_kelas_tertinggi(monkeypatch):
    # Guard dimatikan agar fokus hanya pada pemilihan kelas teratas.
    from app.core.config import settings

    monkeypatch.setattr(settings, "TOMATO_GUARD_ENABLED", False)
    _pasang_model(
        monkeypatch,
        {"mentah": 0.10, "setengah_matang": 0.75, "matang": 0.14, "bukan_tomat": 0.01},
    )

    hasil = predictor.predict_label(_citra(), mask=None)

    assert hasil.label == "setengah_matang"
    assert hasil.confidence == pytest.approx(0.75)
