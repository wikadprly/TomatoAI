# 🍅 Susunan Slide — Bagian Wika
**PC4: ROI / Mode Input, Analisis Warna, Artefak Visual + Demo**
Durasi total: ± 3–4 menit · 3 slide

> Semua angka & perilaku di bawah mengacu pada kode aktual:
> `roi.py`, `color_analysis.py`, `artifacts.py`, `SegmentationPanel.tsx`, `ColorAnalysisCard.tsx`.

---

## Slide 1 — Region of Interest (ROI)
**± 1 menit**

### Isi slide (tampilkan di layar)

**Judul: Region of Interest (ROI) — Citra apa yang masuk ke model?**

- **ROI** = area/citra yang *dipilih* dari hasil pengolahan citra untuk dikirim ke MobileNetV2.
- Sistem punya **3 mode input** lewat `INFERENCE_INPUT_MODE` (`roi.py`):

| Mode | Yang dikirim ke model | Kapan dipakai |
| --- | --- | --- |
| `original` *(default)* | Citra asli hasil resize 224×224 | Distribusi sama dengan saat training |
| `crop` | Potongan bbox mask + margin 15% → resize 224 | Ingin fokus ke objek saja |
| `segment` | Citra hasil masking (latar hitam) → resize 224 | Ingin latar benar-benar hilang |

- **Kenapa `original` jadi default?**
  Model dilatih pada citra utuh (`rescale 1/255`), jadi mode ini paling cocok dengan distribusi training.
- Mode tidak diganti asal-asalan: ada `scripts/evaluate_input_modes.py` untuk **membandingkan ketiga mode pada test set tanpa retrain**.

### Visual / aset
- Diagram 3 kotak: `original` | `crop` | `segment` dengan panah ke "MobileNetV2".
- Screenshot salah satu hasil deteksi (tab "Input Model" menampilkan mode aktif).

### Catatan pembicara (narasi)
> "Setelah gambar tersegmentasi oleh tahap sebelumnya, pertanyaannya: citra mana yang akhirnya dikirim ke model? Di sistem kami ini disebut pemilihan ROI, diatur di `roi.py`. Ada tiga mode: original, crop, dan segment. Default-nya original karena model dilatih dengan citra utuh — jadi kita tidak mengubah distribusi input. Penggantian mode pun tidak asal, ada skrip evaluasi untuk membandingkan performa ketiganya di test set."

### Transisi
> "Kalau ROI menentukan *citra* yang masuk model, sekarang saya jelaskan *fitur warna* yang dihitung dari area tomat."

---

## Slide 2 — Analisis Warna
**± 1 menit**

### Isi slide (tampilkan di layar)

**Judul: Analisis Warna HSV pada Area Tomat**

Dihitung dari piksel yang **masuk mask tomat** (`color_analysis.py::analyze_color`):

- **Mean Hue (H)** — 0–179 (skala OpenCV); menunjukkan dominasi merah / jingga / hijau.
- **Mean Saturation (S)** — 0–255; tingkat kepekatan warna.
- **Mean Value (V)** — 0–255; intensitas / kecerahan (brightness).
- **Object Ratio** — luas piksel tomat ÷ luas seluruh gambar (0–1).

**Peran:** metadata **pendukung & interpretasi** hasil klasifikasi.
Keputusan kelas tetap di **MobileNetV2**, bukan heuristik warna.

### Visual / aset
- Kartu "Analisis Warna HSV & Segmentasi" di halaman hasil (`ColorAnalysisCard.tsx`): 4 kotak H / S / V / Rasio Tomat.
- Contoh nilai nyata dari satu deteksi.

### Catatan pembicara (narasi)
> "Analisis warna bertujuan memberi gambaran karakteristik warna area tomat. Kami konversi ke HSV lalu ambil rata-rata hanya pada piksel yang termasuk mask tomat, sehingga latar tidak ikut terhitung. Ada empat keluaran: Mean Hue, Saturasi, Value atau kecerahan, dan rasio luas objek. Angka ini jadi metadata pendukung — keputusan tingkat kematangan tetap dari MobileNetV2."

> **Catatan istilah:** "Brightness" pada slide = **Mean Value (V)**.
> Sistem ini **tidak** menghitung `red_ratio`/`green_ratio` terpisah; cukup
> H/S/V + Object Ratio (sesuai `color_analysis.py`).

### Transisi
> "Angka-angka warna ini bisa kita lihat langsung di aplikasi. Berikut buktinya dan demonya."

---

## Slide 3 — Artefak Visual & Demo
**± 1–2 menit**

### Isi slide (tampilkan di layar)

**Judul: Bukti Pengolahan Citra + Demo Langsung**

Dibuat oleh `artifacts.py::build_segmentation_images` → 3 gambar (data URL, ~40 KB):

- **Mask** (`mask_png`): area putih = objek tomat, hitam = latar hasil threshold HSV + morfologi.
- **Overlay** (`overlay_jpeg`): foto asli + kontur hijau objek yang terdeteksi.
- **Model Input** (`model_input_jpeg`): citra **persis** yang diterima MobileNetV2.

Di frontend (`SegmentationPanel.tsx`) tinggal berpindah tab:
**Foto Asli · Mask HSV · Input Model · Kontur** (+ chip metrik bentuk).

### Alur demo (urut, jaga waktu)
1. Buka halaman **Deteksi**.
2. Unggah foto tomat (contoh: matang atau mentah).
3. Tunjukkan **label + confidence + probabilitas**.
4. Pindah tab **Mask HSV → Kontur → Input Model** (bukti pengolahan citra).
5. Tunjukkan **kartu Analisis Warna** (H/S/V + rasio).
6. (Opsional, jika waktu) unggah gambar **bukan tomat / buruk** → tunjukkan penolakan 422.

### Catatan pembicara (narasi)
> "Ini bagian yang membuktikan sistem benar-benar melakukan pengolahan citra, bukan sekadar mengirim foto mentah. Ada tiga artefak: mask hasil pemisahan objek dan latar, overlay kontur di foto asli, dan citra persis yang diterima model. Semuanya bisa dicek di tab panel ini. Saya demokan langsung."

### Transisi ke Fauzan
> "Sampai di sini bagian Pengolahan Citra. Sekarang Fauzan masuk ke Rekayasa Kecerdasan Buatan: bagaimana data disiapkan untuk melatih model."

---

## Aset gambar untuk Slide 3 (perlu dibuat sendiri)
Gambar mask/overlay/input **tidak ada di repo** — dihasilkan runtime oleh
`artifacts.py`, jadi harus **screenshot dari aplikasi yang berjalan**.

Langkah:
1. Jalankan backend + frontend (`docker compose up --build` atau manual).
2. Buka `/deteksi`, unggah **foto tomat asli** (bukan sampel ilustrasi).
3. Di halaman hasil, screenshot tiap tab: **Mask HSV**, **Kontur**, **Input Model**.
4. Screenshot juga kartu **Analisis Warna** (H/S/V + rasio).
5. Simpan ke `frontend/public/demo/` lalu rujuk di slide.

| Aset | Nama file saran | Sumber |
| --- | --- | --- |
| Mask biner | `frontend/public/demo/mask.png` | tab "Mask HSV" |
| Overlay kontur | `frontend/public/demo/kontur.png` | tab "Kontur" |
| Input model | `frontend/public/demo/input-model.png` | tab "Input Model" |
| Analisis warna | `frontend/public/demo/warna.png` | kartu Analisis Warna |

> Tips: gunakan 1 foto tomat matang + 1 mentah agar kontras jelas. Hindari memakai
> tombol "sampel ilustrasi" sebagai bukti, karena itu bukan hasil pengolahan foto asli.

---

## Ringkasan bukti yang dihafal (Wika)
- Mode input: **original (default) / crop / segment** — `roi.py`.
- Preprocessing konsisten training & inferensi: **rescale 1/255**.
- Fitur warna nyata: **Mean H, S, V, Object Ratio** — `color_analysis.py`.
- Artefak: **mask_png, overlay_jpeg, model_input_jpeg** — `artifacts.py`.
- Evaluasi mode: `scripts/evaluate_input_modes.py` (tanpa retrain).
