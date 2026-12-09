"""Tahap 4: masking.

Mengubah hasil thresholding menjadi mask final objek tomat, yaitu citra biner
yang hanya berisi 255 untuk piksel tomat dan 0 untuk piksel lainnya.
"""

from __future__ import annotations

from PIL import Image
import numpy as np
import cv2

__all__ = ["build_mask", "largest_object", "apply_mask", "split_touching_blobs"]


def build_mask(
    candidate_mask: np.ndarray,
    min_object_area: int = 500,
) -> np.ndarray:
    """Bersihkan mask kandidat menjadi mask objek tomat.

    Args:
        candidate_mask: Mask biner dari :func:`thresholding.threshold_hsv`
            (array 2-D ``uint8``).
        min_object_area: Luas minimum (piksel) agar sebuah blob dianggap tomat.

    Returns:
        Mask biner final (array 2-D ``uint8``): 255 untuk tomat, 0 untuk
        latar belakang.
    """
    mask_np = np.asarray(candidate_mask)

    # Cari komponen terhubung (contours)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(mask_np, connectivity=8)

    cleaned_mask = np.zeros_like(mask_np)

    # Lewati label 0 (background), lalu filter berdasarkan luas minimum
    for i in range(1, num_labels):
        area = stats[i, cv2.CC_STAT_AREA]
        if area >= min_object_area:
            cleaned_mask[labels == i] = 255

    return cleaned_mask


def largest_object(mask: np.ndarray) -> np.ndarray:
    """Ambil hanya komponen terbesar sebagai objek tomat utama.

    Args:
        mask: Mask biner (array 2-D ``uint8``).

    Returns:
        Mask yang hanya menyisakan komponen terbesar (array 2-D ``uint8``).
    """
    mask_np = np.asarray(mask)
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(mask_np, connectivity=8)

    if num_labels <= 1:
        return np.zeros_like(mask_np)

    # Cari indeks komponen terbesar (selain background di indeks 0).
    largest_label = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))

    largest_mask = np.zeros_like(mask_np)
    largest_mask[labels == largest_label] = 255

    return largest_mask


def split_touching_blobs(
    mask: np.ndarray,
    *,
    min_area: int = 100,
    erode_ratio: float = 0.60,
    min_peak_area: int = 50,
) -> np.ndarray:
    """Pisahkan blob yang saling bersentuhan menjadi satu blob per objek.

    Tomat di keranjang hampir selalu bersentuhan, sehingga thresholding HSV
    menghasilkan satu blob gabungan yang lonjong (bukan bentuk tomat). Fungsi
    ini mencari satu inti per objek lewat erosi, lalu menempelkan setiap piksel
    mask ke inti terdekat. Piksel di perbatasan dua inti dibuang sebagai garis
    pemisah, supaya hasilnya benar-benar berupa objek terpisah.

    Blob yang hanya punya satu inti dikembalikan utuh: erosi hanya dipakai
    untuk menemukan inti, bukan untuk memotong (tomat lonjong yang terbelah
    akan berubah menjadi dua objek yang bentuknya juga bukan tomat).

    Args:
        mask: Mask biner (array 2-D ``uint8``).
        min_area: Blob di bawah luas ini diabaikan.
        erode_ratio: Radius erosi, pecahan dari jarak maksimum ke tepi mask.
        min_peak_area: Inti hasil erosi di bawah luas ini dianggap noise.

    Returns:
        Mask biner baru dengan setiap objek sebagai komponen terhubung
        tersendiri. Bentuk asli dikembalikan bila tidak ada yang perlu dipecah.
    """
    mask_np = np.asarray(mask)
    binary = (mask_np > 0).astype(np.uint8)
    if mask_np.size == 0 or not binary.any():
        return np.zeros(binary.shape, dtype=np.uint8)

    asli = binary * 255
    height, width = binary.shape[:2]
    max_distance = float(cv2.distanceTransform(binary, cv2.DIST_L2, 5).max())
    # Mask yang menutupi seluruh frame tidak punya bentuk yang bisa diukur.
    if max_distance <= 1 or max_distance >= min(height, width) / 2:
        return asli

    radius = max(1, int(round(max_distance * erode_ratio)))
    kernel = cv2.getStructuringElement(
        cv2.MORPH_ELLIPSE, (radius * 2 + 1, radius * 2 + 1)
    )
    peaks = cv2.erode(binary, kernel)

    count, inti = cv2.connectedComponents(peaks, connectivity=8)
    if count <= 2:
        return asli

    # Piksel inti dijadikan titik sumber (nilai 0) dan piksel lain nilai 255,
    # sehingga titik terdekat tiap piksel mask selalu piksel inti. Indeks yang
    # dikembalikan OpenCV kemudian dipetakan ke label inti pemiliknya.
    sumber = np.where(peaks > 0, 0, 255).astype(np.uint8)
    _, terdekat = cv2.distanceTransformWithLabels(
        sumber, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL
    )
    pemilik = np.zeros(int(terdekat.max()) + 1, dtype=np.int32)
    ys, xs = np.nonzero(peaks)
    pemilik[terdekat[ys, xs]] = inti[ys, xs]

    labels = np.where(binary > 0, pemilik[terdekat], 0).astype(np.int32)

    # Garis pemisah: piksel mask yang bertetangga langsung dengan piksel
    # berlabel lain. Tanpa ini kedua bagian tetap menempel di satu titik dan
    # tetap terhitung sebagai satu komponen.
    beda = _piksel_pemisah(labels)

    result = np.zeros_like(binary)
    for label in range(1, count):
        bagian = (labels == label) & (binary > 0) & ~beda
        if int(bagian.sum()) >= min_peak_area:
            result[bagian] = 1

    # Kalau hasilnya tidak benar-benar terpecah, kembalikan mask utuh.
    if int(cv2.connectedComponents(result, connectivity=8)[0] - 1) < 2:
        return asli

    return build_mask(result * 255, min_object_area=max(1, min_area))


def _piksel_pemisah(labels: np.ndarray) -> np.ndarray:
    """Tandai piksel yang bertetangga 4-arah dengan label objek berbeda."""
    beda = np.zeros(labels.shape, dtype=bool)
    kiri, kanan = labels[:, :-1], labels[:, 1:]
    atas, bawah = labels[:-1, :], labels[1:, :]
    beda_h = (kiri > 0) & (kanan > 0) & (kiri != kanan)
    beda_v = (atas > 0) & (bawah > 0) & (atas != bawah)
    beda[:, :-1] |= beda_h
    beda[:, 1:] |= beda_h
    beda[:-1, :] |= beda_v
    beda[1:, :] |= beda_v
    return beda


def apply_mask(image: Image.Image, mask: np.ndarray) -> Image.Image:
    """Terapkan mask pada citra asli.

    Fungsi ini mengembalikan citra dengan area di luar mask menjadi hitam,
    yang kemudian dikirim ke model MobileNetV2.

    Args:
        image: Citra asli (PIL.Image RGB).
        mask: Mask biner hasil :func:`build_mask` (array 2-D ``uint8``).

    Returns:
        Citra baru (PIL.Image RGB) dengan area di luar mask menjadi hitam.
    """
    img_np = np.asarray(image, dtype=np.uint8)
    mask_np = np.asarray(mask)

    # Pastikan mask 2-D sesuai ukuran HxW citra. Bila ukuran tidak cocok,
    # resize mask ke ukuran citra untuk menghindari crash OpenCV.
    if mask_np.shape[:2] != img_np.shape[:2]:
        mask_np = cv2.resize(
            mask_np, (img_np.shape[1], img_np.shape[0]),
            interpolation=cv2.INTER_NEAREST,
        )

    # Pastikan mask memiliki 3 channel untuk operasi bitwise_and.
    if mask_np.ndim == 2:
        mask_3ch = cv2.cvtColor(mask_np, cv2.COLOR_GRAY2RGB)
    else:
        mask_3ch = mask_np

    result = cv2.bitwise_and(img_np, mask_3ch)
    return Image.fromarray(result)