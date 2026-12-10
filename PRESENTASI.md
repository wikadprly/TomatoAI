# Materi Presentasi TomatoAI (Lengkap)

Dokumen ini menyiapkan **isi presentasi + penjelasan teknis + pembagian orang + antisipasi pertanyaan** untuk tugas akhir yang menggabungkan dua mata kuliah:
- **Pengolahan Citra (PC)**
- **Rekayasa Kecerdasan Buatan (RKA)**

> Catatan penting: meskipun sistemnya satu aplikasi, penilaian/presentasi tetap dipisahkan. Dokumen ini sengaja memetakan setiap bagian ke **PC** atau **RKA** dengan bukti file kode.

---

## 1. Ringkasan Aplikasi

**TomatoAI** adalah aplikasi web klasifikasi tingkat kematangan tomat dari foto.

- **Kelas output (4):** `mentah`, `setengah_matang`, `matang`, `bukan_tomat`.
- **Frontend:** Next.js (`frontend/`) — upload gambar, tampilkan hasil, tampilkan visualisasi proses.
- **Backend:** FastAPI (`backend/`) — validasi gambar, jalankan pipeline, kembalikan JSON.
- **Model:** MobileNetV2 (`backend/models/mobilenetv2_tomat.keras`).
- **Metrik (test set 767 gambar):** Akurasi 93,61%, Macro F1 0,9412 (`backend/models/metrics.json`).

### Alur End-to-End
1. Pengguna unggah foto di frontend.
2. Frontend kirim `POST /api/v1/predict`.
3. Backend validasi format/ukuran/konten.
4. **(PC)** Preprocessing + segmentasi HSV + morfologi + analisis warna/ROI.
5. **(RKA)** MobileNetV2 memprediksi probabilitas 4 kelas.
6. **(Integrasi)** Guard memvalidasi hasil (bentuk objek/keyakinan; aturan khusus `bukan_tomat`).
7. Backend mengembalikan label, confidence, probabilities, color_analysis, shape_metrics, segmentation images.
8. Frontend menampilkan hasil dan bukti visual.

---

## 2. Cara Menjalankan Demo (Persiapan)

### Opsi A — Docker (paling aman saat presentasi)
```bash
docker compose up --build
```
- Frontend: http://localhost:3000
- Backend: http://localhost:8000
- Docs API: http://localhost:8000/docs

### Opsi B — Manual (development)
Backend:
```bash
cd backend
# aktifkan venv sesuai OS, lalu:
uvicorn app.main:app --reload
```
Frontend:
```bash
cd frontend
npm install
npm run dev
```

### Cek cepat sebelum demo
- `GET /api/v1/health` harus `status: ok` dan `model_loaded: true`.
- Siapkan 3 contoh gambar: tomat mentah, tomat matang, objek bukan tomat.
- Siapkan 1 contoh gagal (foto blur/terlalu jauh) untuk menunjukkan guard/penolakan.

---

## 3. Pemisahan Peran 2 Matkul (Wajib Ditegaskan Saat Presentasi)

| Aspek | Pengolahan Citra (PC) | Rekayasa Kecerdasan Buatan (RKA) |
|---|---|---|
| Pertanyaan utama | Citra diolah menjadi apa? | Model belajar/memutuskan apa? buktinya? |
| Input | Gambar mentah dari user | Citra hasil preprocessing/ROI + data latih |
| Proses inti | Resize, RGB→HSV, threshold, masking, morfologi, segmentasi, ROI, analisis warna | Dataset, training/fine-tuning, inferensi softmax, evaluasi metrik |
| Output | Mask, citra tersegmentasi, fitur warna, visualisasi, metrik bentuk | Probabilitas kelas, label, confidence, accuracy/F1/confusion matrix |
| Bukti kode | `backend/app/services/image_processing/*` | `backend/app/services/model/*`, `backend/models/*`, `backend/scripts/*` |
| Bukti tampil | Mask/overlay/input model di UI | Label + confidence + confusion matrix/F1 |

**Jembatan integrasi (dibahas singkat, bukan inti salah satu matkul):**
- `backend/app/services/pipeline.py` — menyambung PC → RKA → guard → respons.
- `backend/app/api/routes/predict.py` — endpoint HTTP.
- `frontend/src/lib/api.ts` — pemanggilan API dan penanganan error.

---

## 4. Peta Kode Lengkap

### 4.1 Pengolahan Citra
| File | Fungsi | Konsep PC |
|---|---|---|
| `backend/app/services/image_processing/preprocessing.py` | Baca bytes gambar, konversi RGB, resize | Normalisasi input |
| `backend/app/services/image_processing/color_space.py` | RGB → HSV | Representasi warna |
| `backend/app/services/image_processing/thresholding.py` | Ambang HSV area tomat | Segmentasi berbasis warna |
| `backend/app/services/image_processing/masking.py` | Terapkan mask biner | Pemisahan objek/latar |
| `backend/app/services/image_processing/morphology.py` | Pembersihan mask | Operasi morfologi |
| `backend/app/services/image_processing/segmentation.py` | Gabungkan HSV+threshold+morfologi | Segmentasi objek tomat |
| `backend/app/services/image_processing/roi.py` | Pilih input model: original/crop/segment | ROI/cropping |
| `backend/app/services/image_processing/color_analysis.py` | Mean H/S/V + object_ratio (rasio luas tomat) | Ekstraksi fitur warna |
| `backend/app/services/image_processing/artifacts.py` | Encode mask/overlay/input ke data URL | Visualisasi hasil PC |

### 4.2 Rekayasa Kecerdasan Buatan
| File | Fungsi | Konsep RKA |
|---|---|---|
| `backend/app/services/model/dataset.py` | Penyiapan dataset/pipeline data | Data pipeline |
| `backend/app/services/model/training.py` | Training/fine-tuning MobileNetV2 | Transfer learning |
| `training_colab.ipynb` | Notebook training | Eksperimen/training |
| `backend/app/services/model/predictor.py` | Load model, preprocess 1/255, prediksi probabilitas | Inferensi |
| `backend/app/services/model/evaluation.py` | Evaluasi model | Pengukuran performa |
| `backend/scripts/export_metrics.py` | Ekspor metrik ke JSON | Pelaporan eksperimen |
| `backend/models/metrics.json` | Hasil evaluasi test set | Bukti performa |
| `backend/models/mobilenetv2_tomat.keras` | Bobot model terlatih | Artefak model |

### 4.3 Integrasi / Pendukung
| File | Fungsi |
|---|---|
| `backend/app/services/pipeline.py` | Orkestrasi end-to-end PC→AI |
| `backend/app/services/tomato_guard.py` | Guard heuristik (bentuk + keyakinan) |
| `backend/app/api/routes/predict.py` | Endpoint prediksi + validasi + error handling |
| `backend/app/api/routes/health.py` | Status backend/model |
| `backend/app/api/routes/model_info.py` | Informasi performa model |
| `backend/app/core/config.py` | Konfigurasi (threshold, mode input, CORS, dll.) |
| `frontend/src/lib/api.ts` | Client API frontend |
| `frontend/src/lib/types.ts` | Tipe data respons |
| `docker-compose.yml` | Menjalankan frontend+backend |
| `.github/workflows/ci.yml` | CI test/lint/build |

---

## 5. Pembagian Presentasi 8 Orang (Adil: 4 PC + 4 RKA)

> README saat ini belum memuat pembagian orang (hanya pembagian peran sistem). Gunakan tabel ini untuk slide/pembagian lisan.

| No | Nama | Matkul | Fokus presentasi | File utama | Bukti saat presentasi |
|---:|---|---|---|---|---|
| 1 | **Atha** | PC | Pembuka + penjelasan awal aplikasi + preprocessing & HSV | `preprocessing.py`, `color_space.py` | Jelaskan alur aplikasi; tampilkan contoh resize/RGB→HSV |
| 2 | **Amelia** | PC | Thresholding & masking | `thresholding.py`, `masking.py` | Tampilkan mask biner hasil threshold |
| 3 | **Naufal** | PC | Morfologi & segmentasi | `morphology.py`, `segmentation.py` | Tampilkan before/after morfologi & hasil segmentasi |
| 4 | **Wika** | PC | ROI/mode input, analisis warna, artefak visual + **Demo** | `roi.py`, `color_analysis.py`, `artifacts.py`, frontend hasil | Demo live + tampilkan mask/overlay/input model |
| 5 | **Fauzan** | RKA | Dataset & penyiapan data | `dataset.py`, `scripts/split_dataset.py`, `scripts/clean_dataset.py` | Jelaskan 4 kelas, split train/val/test |
| 6 | **Faqih** | RKA | Arsitektur & training MobileNetV2 | `training.py`, `training_colab.ipynb` | Jelaskan transfer learning/fine-tuning, artefak model |
| 7 | **Haikal** | RKA | Inferensi & evaluasi metrik + penutup metrik | `predictor.py`, `evaluation.py`, `models/metrics.json` | Jelaskan probabilitas + confusion matrix/F1 |
| 8 | **Arkan** | RKA/Integrasi | Pipeline API, guard, batasan & saran | `pipeline.py`, `tomato_guard.py`, `predict.py` | Jelaskan sambungan PC→AI, demo penolakan/guard, limitasi |

### Catatan pembagian beban
- **Arkan & Naufal** mendapat bagian yang lebih ringkas, tetapi tetap **ada kode nyata** yang harus dikuasai.
- Arkan fokus ke alur `classify_tomato()` (mudah diceritakan langkah demi langkah) dan batasan sistem.
- Naufal fokus ke before/after morfologi + hasil segmentasi (visual, mudah dibuktikan).
- Semua anggota tetap harus bisa menjawab: “bagian kamu masuk PC atau RKA, dan apa buktinya di kode?”

---

## 6. Naskah / Isi Penjelasan per Orang

## 1) Atha — Pembuka + Penjelasan Awal Aplikasi + PC1 (3 menit)
**Label matkul: Pengolahan Citra.**

### Yang harus disampaikan
- “TomatoAI adalah sistem klasifikasi kematangan tomat berbasis web. Kami memisahkan tugas: PC untuk mengolah citra, RKA untuk mengklasifikasikan.”
- Masalah: penilaian kematangan manual subjektif/tidak konsisten.
- Solusi: user upload foto → backend proses → hasil kelas + confidence + visualisasi proses.
- Kelas: mentah, setengah_matang, matang, bukan_tomat.

### Penjelasan teknis PC1
- `preprocessing.py`: gambar dibaca dari bytes upload lalu dinormalisasi ke RGB dan di-resize ke 224×224.
- Kenapa resize: model butuh ukuran input konsisten; 224×224 adalah ukuran input MobileNetV2.
- `color_space.py`: konversi RGB → HSV.
- Kenapa HSV: memisahkan komponen warna (Hue) dari kecerahan (Value), sehingga threshold warna tomat lebih stabil saat pencahayaan berubah dibanding RGB.

### Bukti yang ditampilkan
- 1 contoh gambar input.
- Diagram/penjelasan singkat: RGB → resize 224 → HSV.

### Kalimat transisi
“Setelah citra diseragamkan dan dikonversi ke HSV, Amelia akan memisahkan area tomat dari latar menggunakan threshold dan masking.”

---

## 2) Amelia — PC2 Thresholding & Masking (2–3 menit)
**Label matkul: Pengolahan Citra.**

### Yang harus disampaikan
- Tujuan tahap ini: mengambil kandidat area tomat berdasarkan warna.
- `thresholding.py`: menentukan rentang HSV untuk warna tomat (merah/oranye/kuning/hijau sesuai implementasi) sehingga pixel yang cocok jadi kandidat objek.
- `masking.py`: membuat mask biner (objek vs latar). Mask ini menjadi dasar pemisahan objek.
- Kenapa ini penting: model tidak perlu “melihat” semua background secara dominan; kita juga bisa menganalisis warna area objek.

### Bukti yang ditampilkan
- Gambar mask biner (putih = objek kandidat, hitam = latar).
- Contoh kasus sulit: latar warna mirip tomat → mask bisa noisy (alasan lanjut morfologi).

### Kalimat transisi
“Mask awal masih bisa punya noise atau lubang, jadi Naufal akan merapikan mask dengan morfologi dan membentuk segmentasi objek tomat.”

---

## 3) Naufal — PC3 Morfologi & Segmentasi (2 menit)
**Label matkul: Pengolahan Citra.**

### Yang harus disampaikan
- `morphology.py`: operasi morfologi pada mask biner untuk membersihkan noise kecil dan menutup celah/lubang pada objek.
- Efeknya: bentuk objek tomat lebih utuh dan stabil untuk dihitung metriknya.
- `segmentation.py` (`segment_tomato_with_mask`): menggabungkan proses PC menjadi output terstruktur: `segmented_image`, `mask`, `hsv_array`.
- Hasil ini dipakai ke dua jalur: analisis warna (PC) dan penentuan input model (integrasi ke RKA).

### Bukti yang ditampilkan
- Before/after morfologi.
- Hasil segmentasi (latar lebih terpisah).

### Kalimat transisi
“Objek sudah tersegmentasi. Wika akan menjelaskan bagaimana hasil segmentasi ini dipakai sebagai ROI/fitur warna dan divisualisasikan saat demo.”

---

## 4) Wika — PC4 ROI, Analisis Warna, Artefak Visual + Demo (3–4 menit)
**Label matkul: Pengolahan Citra (plus demo aplikasi).**

### Yang harus disampaikan
- `roi.py` (`prepare_model_input`) menentukan citra yang masuk ke model berdasarkan `INFERENCE_INPUT_MODE`:
  - `original` (default): citra asli 224. Dipilih karena sesuai distribusi training.
  - `crop`: potong area objek (bbox mask + margin) lalu resize 224.
  - `segment`: pakai hasil masking (latar hitam).
- Pemilihan mode tidak asal ganti: ada script `backend/scripts/evaluate_input_modes.py` untuk membandingkan mode pada test set.
- `color_analysis.py`: menghitung fitur warna area tomat (mean hue/saturation/value — V = kecerahan/brightness — dan object_ratio/area_ratio). Ini bukti analisis PC, bukan keputusan model.
- `artifacts.py`: membuat `mask_png`, `model_input_jpeg`, `overlay_jpeg` agar user/dosen bisa melihat proses PC.

### Demo (urut)
1. Tampilkan halaman upload.
2. Upload foto tomat (mentah/matang).
3. Tunjukkan hasil: label, confidence, probabilities.
4. Tunjukkan visualisasi PC: mask, overlay, input model.
5. Tunjukkan color analysis (mean H/S/V + rasio luas objek).
6. Upload contoh bukan tomat / gambar buruk untuk menunjukkan penolakan.

### Kalimat transisi
“Sampai sini adalah bagian Pengolahan Citra. Sekarang Fauzan masuk ke Rekayasa Kecerdasan Buatan: bagaimana data disiapkan untuk melatih model.”

---

## 5) Fauzan — RKA1 Dataset & Penyiapan Data (2 menit)
**Label matkul: Rekayasa Kecerdasan Buatan.**

### Yang harus disampaikan
- Model butuh data berlabel. Kelas yang digunakan: `mentah`, `setengah_matang`, `matang`, `bukan_tomat`.
- Struktur data dipisah per kelas (folder dataset) agar generator/pipeline bisa membaca label.
- `scripts/download_dataset.py`: mengambil/menyiapkan sumber dataset.
- `scripts/clean_dataset.py`: membersihkan data yang bermasalah (mis. file rusak/tidak layak).
- `scripts/split_dataset.py`: membagi train/val/test.
- Kenapa split penting: test set dipakai sebagai pengujian akhir; tidak boleh bocor ke training.
- `dataset.py` menyiapkan data untuk proses training/evaluasi.

### Bukti yang ditampilkan
- Diagram struktur dataset 4 kelas.
- Jelaskan fungsi train (belajar), val (pantau saat training), test (uji akhir).

### Kalimat transisi
“Data sudah siap dan terbagi. Faqih akan menjelaskan model MobileNetV2 dan proses training-nya.”

---

## 6) Faqih — RKA2 Arsitektur & Training MobileNetV2 (3 menit)
**Label matkul: Rekayasa Kecerdasan Buatan.**

### Yang harus disampaikan
- Model utama: **MobileNetV2** (arsitektur CNN yang ringan/efisien).
- Pendekatan: **transfer learning** dari bobot pretrained, lalu fine-tuning untuk domain tomat.
- Alasan MobileNetV2: cocok untuk klasifikasi citra dengan komputasi lebih ringan (penting untuk demo/web).
- Input model: citra 224×224 RGB.
- Output: 4 probabilitas kelas (`mentah`, `setengah_matang`, `matang`, `bukan_tomat`).
- Training dilakukan via `training.py` / `training_colab.ipynb`, menghasilkan artefak `mobilenetv2_tomat.keras`.
- Konsistensi preprocessing penting: training memakai rescale 1/255; inferensi harus sama.

### Bukti yang ditampilkan
- Tunjukkan file model `.keras`.
- Jelaskan singkat: base model MobileNetV2 + classification head + softmax.

### Kalimat transisi
“Model sudah dilatih. Haikal akan menjelaskan bagaimana model dipakai saat inferensi dan bagaimana performanya dievaluasi.”

---

## 7) Haikal — RKA3 Inferensi & Evaluasi (3 menit)
**Label matkul: Rekayasa Kecerdasan Buatan.**

### Yang harus disampaikan
- `predictor.py`:
  - `load_model()` memuat model (di-cache).
  - `predict_proba()` melakukan resize 224, ubah ke float32, normalisasi ` / 255.0`, lalu `model.predict()`.
  - `predict_label()` mengambil kelas probabilitas tertinggi sebagai label + confidence.
- Hasil dikembalikan sebagai `PredictionResponse` (label, confidence, probabilities, color_analysis).

### Evaluasi (`models/metrics.json`)
- Model: `mobilenetv2_tomat.keras`
- Generated at: `2026-11-04T01:29:33+00:00`
- Ukuran test set: **767**
- Akurasi: **0.9361 (93,61%)**
- Precision macro: **0.9306**
- Recall macro: **0.9539**
- F1 macro: **0.9412**

### Confusion Matrix (label sebenarnya = baris, prediksi = kolom)
Urutan kelas: `[mentah, setengah_matang, matang, bukan_tomat]`

| Label sebenarnya \ Prediksi | mentah | setengah_matang | matang | bukan_tomat |
|---|---:|---:|---:|---:|
| mentah | 129 | 7 | 0 | 0 |
| setengah_matang | 16 | 369 | 20 | 0 |
| matang | 0 | 6 | 130 | 0 |
| bukan_tomat | 0 | 0 | 0 | 90 |

### Interpretasi
- Kelas `bukan_tomat` sempurna (90/90) pada test set ini.
- Kesalahan terbesar ada di kelas transisi `setengah_matang` (tertukar ke mentah/matang), karena batas visual kematangan bersifat gradasi.
- Macro F1 tinggi (0,9412) menunjukkan performa cukup seimbang antar kelas.

### Kalimat transisi
“Hasil AI sudah ada, tetapi sistem juga perlu memastikan input layak diproses. Arkan akan menjelaskan integrasi pipeline, guard, dan batasan sistem.”

---

## 8) Arkan — Integrasi, Guard, API, Batasan & Saran (2–3 menit)
**Label matkul: Integrasi RKA (dengan validasi hasil PC).**

### Yang harus disampaikan
- `pipeline.py` (`classify_tomato`) adalah penghubung utama:
  1. cek model siap,
  2. load/resize gambar,
  3. segmentasi + mask (PC),
  4. analisis warna (PC),
  5. pilih input model (`original/crop/segment`),
  6. prediksi MobileNetV2 (RKA),
  7. guard validasi,
  8. lampirkan artefak visual.
- `predict.py`:
  - validasi content type (jpeg/png/webp),
  - validasi ukuran max upload,
  - validasi file kosong,
  - mapping error: 400/413/415/422/503.
- `tomato_guard.py`:
  - menolak input tidak layak (mask kosong, objek terlalu kecil/besar, bentuk tidak bulat/padat, proporsi aneh, confidence rendah/ambigu).
  - **bukan model ML**; ini aturan heuristik.
  - jika prediksi top-1 `bukan_tomat`, validasi bentuk dilewati (karena memang kelas non-tomat).
- `health.py`: `model_loaded` true hanya jika bobot ada dan TensorFlow tersedia.

### Batasan sistem (jujur saat presentasi)
- Guard berbasis bentuk sederhana: buah bulat non-tomat tertentu masih bisa lolos.
- Kesalahan utama model ada di batas transisi kematangan.
- Performa bergantung kualitas foto (pencahayaan, blur, jarak, latar).

### Saran pengembangan
- Tambah dataset nyata/OOD (objek mirip tomat, background kompleks).
- Kalibrasi ulang ambang guard dengan data false-accept/false-reject.
- Evaluasi mode input `crop/segment` pada test set sebelum jadi default.
- Logging/monitoring latensi dan error produksi.

### Kalimat penutup
“Kesimpulannya, PC bertanggung jawab menyiapkan dan menjelaskan citra, RKA bertanggung jawab memutuskan kelas dengan bukti metrik, dan pipeline menggabungkan keduanya menjadi layanan yang bisa dipakai pengguna.”

---

## 7. Bukti / Angka yang Perlu Dihafal

- Kelas: `mentah`, `setengah_matang`, `matang`, `bukan_tomat`.
- Input model: 224x224 RGB.
- Model: MobileNetV2 (`.keras`).
- Test set: 767 gambar.
- Akurasi: 93,61%.
- Macro F1: 0,9412.
- `bukan_tomat`: 90/90 benar (pada test set).
- Error utama: `setengah_matang` ↔ `mentah`/`matang`.
- Endpoint utama: `POST /api/v1/predict`, `GET /api/v1/health`, `GET /api/v1/model/info`.

---

## 8. Antisipasi Pertanyaan (Lengkap)

## A. Pertanyaan Umum / Integrasi

### Q1. Apa bedanya peran Pengolahan Citra dan AI di sistem ini?
**Jawab:** PC mengolah citra mentah menjadi citra/mask/fitur yang lebih bermakna (resize, HSV, threshold, morfologi, segmentasi, analisis warna). AI (MobileNetV2) mempelajari pola dari data dan memprediksi kelas kematangan beserta probabilitasnya. PC = “siapkan dan jelaskan citra”; AI = “ambil keputusan klasifikasi”.

### Q2. Di mana titik sambung PC dan AI di kode?
**Jawab:** Di `backend/app/services/pipeline.py` fungsi `classify_tomato()`. Di sana hasil PC (mask/segmented/ROI) dipakai untuk memilih input model lalu diprediksi oleh `predict_label()`.

### Q3. Kenapa tidak langsung gambar masuk ke model tanpa pengolahan citra?
**Jawab:** Secara teknis model bisa menerima gambar asli (dan default kami `original` memang begitu). Tetapi modul PC tetap penting untuk: normalisasi input, segmentasi objek, ekstraksi fitur warna, visualisasi bukti proses, validasi bentuk (guard), dan eksperimen mode input (`crop/segment`). Jadi PC memberi explainability dan kontrol kualitas input.

### Q4. Kalau default input model `original`, apakah PC jadi tidak kepakai?
**Jawab:** Tidak. PC tetap dipakai untuk resize, segmentasi mask, analisis warna, shape metrics, visualisasi mask/overlay, dan guard. Selain itu, mode `crop/segment` tersedia dan bisa dievaluasi dengan `scripts/evaluate_input_modes.py`.

### Q5. Kenapa ada kelas `bukan_tomat`?
**Jawab:** Untuk menangani input di luar domain. Tanpa kelas ini, sistem akan memaksa objek non-tomat masuk ke salah satu kelas kematangan, yang menyesatkan pengguna.

### Q6. Kenapa perlu guard kalau sudah ada kelas `bukan_tomat`?
**Jawab:** Karena model tetap bisa salah pada kasus OOD/ambigu. Guard menambah lapisan validasi berbasis bentuk mask dan keyakinan prediksi untuk menolak kasus yang jelas tidak layak (mask kosong, objek terlalu kecil, bentuk tidak menyerupai tomat, confidence rendah).

### Q7. Guard itu AI juga?
**Jawab:** Bukan. Guard adalah aturan heuristik (threshold geometri + confidence) di `tomato_guard.py`. AI-nya adalah MobileNetV2 di `predictor.py`.

### Q8. Apa batasan terbesar sistem?
**Jawab:** Batas domain data dan kondisi foto. Kesalahan paling sering pada kelas transisi `setengah_matang`. Guard juga belum setara detektor objek umum, jadi objek bulat non-tomat tertentu masih bisa menipu.

---

## B. Pertanyaan Pengolahan Citra

### Q9. Kenapa pakai HSV, bukan RGB?
**Jawab:** Di RGB, perubahan pencahayaan sangat mempengaruhi nilai kanal. HSV memisahkan Hue (warna) dari Value (terang/gelap), sehingga threshold warna tomat lebih mudah dan lebih stabil.

### Q10. Apa fungsi thresholding?
**Jawab:** Memisahkan piksel kandidat objek tomat dari latar berdasarkan rentang nilai HSV. Hasilnya mask biner.

### Q11. Kenapa perlu morfologi setelah threshold?
**Jawab:** Hasil threshold sering noisy (bintik kecil) atau berlubang. Morfologi membersihkan noise dan menutup lubang agar objek lebih utuh.

### Q12. Apa itu mask biner?
**Jawab:** Citra 2 nilai (umumnya 0 dan 255/1) yang menandai area objek dan non-objek. Di proyek ini mask dipakai untuk segmentasi, analisis warna, ROI, dan guard.

### Q13. Apa bedanya segmentasi dan cropping?
**Jawab:** Segmentasi memisahkan piksel objek dari latar (mask). Cropping/ROI mengambil area bounding box objek untuk dijadikan input. Di proyek ini, `segment` memakai hasil masking, `crop` memakai bbox objek.

### Q14. Fitur warna apa yang dihitung?
**Jawab:** `mean_hue`, `mean_saturation`, `mean_value` (V = kecerahan), dan `object_ratio`/`area_ratio` (di `color_analysis.py`). Red/green ratio tidak dihitung terpisah.

### Q15. Kenapa analisis warna tetap ditampilkan walau keputusan utama dari CNN?
**Jawab:** Karena memberi explainability. User/dosen bisa melihat bukti warna objek (mis. dominasi merah/hijau) yang mendukung interpretasi kematangan.

### Q16. Bagaimana kalau latar belakang merah/hijau mirip tomat?
**Jawab:** Mask bisa terganggu (false positive). Itu sebabnya ada morfologi, pemilihan objek terbesar, dan guard bentuk. Tetap menjadi batasan, sehingga disarankan foto dengan latar kontras/polos.

### Q17. Kenapa ukuran 224x224?
**Jawab:** Itu ukuran input standar yang kami gunakan untuk MobileNetV2 di proyek ini (`settings.IMAGE_SIZE = 224`), sehingga semua citra konsisten saat inferensi/training.

### Q18. Apa output PC yang paling terlihat ke user?
**Jawab:** Visualisasi `mask`, `overlay`, dan `model_input`, plus ringkasan color analysis.

---

## C. Pertanyaan RKA / Model

### Q19. Kenapa memilih MobileNetV2?
**Jawab:** MobileNetV2 ringan dan efisien, cocok untuk klasifikasi gambar dengan resource terbatas dan kebutuhan demo web responsif. Cocok juga untuk transfer learning.

### Q20. Apa itu transfer learning di proyek ini?
**Jawab:** Menggunakan model CNN pretrained (MobileNetV2) lalu menyesuaikan (fine-tuning) ke dataset tomat 4 kelas, sehingga training lebih efisien daripada melatih dari nol.

### Q21. Bagaimana model menghasilkan prediksi?
**Jawab:** Gambar dipreprocess (resize 224, normalisasi 1/255), masuk ke model, model mengeluarkan skor/probabilitas softmax per kelas. Kelas dengan probabilitas tertinggi dipilih sebagai label.

### Q22. Kenapa preprocessing inferensi harus sama dengan training?
**Jawab:** Karena distribusi input model harus konsisten. Model dilatih dengan rescale 1/255; jika inferensi memakai normalisasi berbeda, performa bisa turun drastis.

### Q23. Berapa performa model?
**Jawab:** Pada test set 767 gambar: akurasi 93,61%, macro precision 0,9306, recall 0,9539, F1 0,9412.

### Q24. Kelas mana yang paling sulit?
**Jawab:** `setengah_matang`. Dari confusion matrix, ada 16 salah ke `mentah` dan 20 salah ke `matang`. Ini wajar karena warna transisi.

### Q25. Kenapa `bukan_tomat` bisa sempurna?
**Jawab:** Pada test set saat ini hasilnya 90/90 benar. Namun ini tidak berarti sempurna untuk semua kondisi dunia nyata; perlu uji data OOD lebih luas.

### Q26. Apa arti confidence?
**Jawab:** Nilai probabilitas tertinggi dari model untuk kelas terpilih. Bukan jaminan kebenaran mutlak, tetapi indikator keyakinan model.

### Q27. Apa bedanya accuracy dan F1?
**Jawab:** Accuracy = proporsi prediksi benar keseluruhan. F1 = harmonic mean precision dan recall, lebih informatif saat ingin melihat keseimbangan performa antar kelas.

### Q28. Kenapa pakai macro average?
**Jawab:** Macro average memberi bobot setara tiap kelas, sehingga performa kelas kecil/tengah tetap terlihat.

### Q29. Apakah model pernah retraining?
**Jawab:** Ya, artefak dan riwayat commit menunjukkan model 4 kelas (`bukan_tomat`) dilatih/diintegrasikan. Bukti artefak: `backend/models/mobilenetv2_tomat.keras` dan `backend/models/metrics.json`.

### Q30. Kenapa pakai TensorFlow/Keras?
**Jawab:** Sesuai stack proyek (TensorFlow 2.18, Keras 3, format `.keras`) dan pipeline training/inferensi yang sudah dibangun.

---

## D. Pertanyaan API / Frontend / Deployment

### Q31. Endpoint apa saja yang dipakai?
**Jawab:** `POST /api/v1/predict` (klasifikasi), `GET /api/v1/health` (status), `GET /api/v1/model/info` (metrik model).

### Q32. Bagaimana jika file bukan gambar?
**Jawab:** Backend menolak dengan HTTP 415 dan pesan format yang didukung (jpeg/png/webp).

### Q33. Bagaimana jika file terlalu besar?
**Jawab:** Backend menolak dengan HTTP 413 (batas default 5 MB via `MAX_UPLOAD_BYTES`).

### Q34. Bagaimana jika gambar bukan tomat?
**Jawab:** Bisa ditolak guard (HTTP 422 dengan code/hints) atau diprediksi sebagai `bukan_tomat` (HTTP 200) tergantung kasus.

### Q35. Kenapa health check penting?
**Jawab:** Mencegah demo gagal diam-diam. Health mengecek backend hidup dan model+TensorFlow benar-benar siap.

### Q36. Kenapa ada rate limit?
**Jawab:** Inferensi CPU-bound; rate limit mencegah server kehabisan resource saat banyak request bersamaan.

### Q37. Kenapa ada warmup model?
**Jawab:** Request pertama TensorFlow sering lambat karena inisialisasi. Warmup mengurangi latency awal saat demo.

### Q38. Bagaimana frontend menangani error?
**Jawab:** `frontend/src/lib/api.ts` membedakan error jaringan/timeout dengan error API (termasuk guard 422 yang punya `code`, `hints`, `metric`).

---

## E. Pertanyaan "Menjebak" / Kritis

### Q39. Apakah sistem ini sudah bisa dipakai umum?
**Jawab:** Sebagai prototype/tugas akhir sudah berfungsi end-to-end. Untuk produksi umum masih perlu dataset lebih beragam, pengujian OOD, hardening keamanan, dan monitoring.

### Q40. Apa risiko false positive (bukan tomat tapi lolos)?
**Jawab:** Ada, terutama objek bulat berwarna mirip tomat. Mitigasi saat ini: kelas `bukan_tomat`, guard bentuk, dan validasi confidence. Mitigasi lanjutan: tambah data negatif dan/atau model deteksi objek.

### Q41. Apa risiko false negative (tomat asli tapi ditolak)?
**Jawab:** Ada jika foto blur, terlalu dekat, terpotong, atau latar mengganggu mask. Guard memberi hints agar user memperbaiki foto.

### Q42. Kenapa tidak pakai YOLO/segmentasi deep learning?
**Jawab:** Scope proyek menekankan pengolahan citra klasik (HSV/threshold/morfologi) + klasifikasi CNN. YOLO bisa jadi pengembangan lanjutan untuk deteksi objek multi-instance.

### Q43. Bagaimana membuktikan kontribusi PC bukan sekadar kosmetik?
**Jawab:** Tunjukkan artefak mask/overlay/input model, hasil color analysis, shape metrics, serta efek mode input (`original/crop/segment`) dan guard yang memakai hasil segmentasi.

### Q44. Bagaimana membuktikan kontribusi RKA?
**Jawab:** Tunjukkan proses training, artefak model `.keras`, kode inferensi, output probabilitas, dan metrik evaluasi (confusion matrix, accuracy, F1).

### Q45. Kalau dosen minta tunjukkan satu file paling penting per matkul, apa?
**Jawab:** PC: `backend/app/services/image_processing/segmentation.py` (inti segmentasi). RKA: `backend/app/services/model/predictor.py` (inti inferensi) dan `models/metrics.json` (bukti evaluasi). Integrasi: `backend/app/services/pipeline.py`.

### Q46. Kenapa `setengah_matang` sering salah?
**Jawab:** Secara visual berada di antara hijau dan merah; distribusi warnanya overlap. Ini terlihat dari confusion matrix (16 ke mentah, 20 ke matang).

### Q47. Apa yang akan kalian lakukan jika diminta meningkatkan akurasi?
**Jawab:** Tambah data kelas transisi, perbaiki kualitas label, augmentasi terkontrol, evaluasi ulang split, fine-tuning hyperparameter, dan analisis error per contoh gagal.

### Q48. Apakah hasil bisa direproduksi?
**Jawab:** Kode training/evaluasi ada di repo. Namun hasil training penuh bisa dipengaruhi random seed, environment, dan dataset yang digunakan. Artefak model dan metrics saat ini disertakan sebagai bukti hasil eksperimen yang dipakai aplikasi.

---

## 9. Checklist H-1 Presentasi

- [ ] `docker compose up --build` berhasil.
- [ ] `http://localhost:3000` bisa upload gambar.
- [ ] `http://localhost:8000/docs` bisa dibuka.
- [ ] `/api/v1/health` menampilkan `model_loaded: true`.
- [ ] Siapkan 3 gambar sukses + 1 gambar gagal/ditolak.
- [ ] Siapkan screenshot confusion matrix / buka `models/metrics.json`.
- [ ] Siapkan tampilan mask/overlay/input model.
- [ ] Tiap orang hafal: bagian masuk PC/RKA, file utama, 1 bukti.
- [ ] Siapkan jawaban untuk pertanyaan: “kenapa HSV?”, “kenapa MobileNetV2?”, “kenapa salah prediksi?”, “guard itu AI atau bukan?”.

---

## 10. Skrip Transisi Singkat (Biar Presentasi Mengalir)

- Atha → Amelia: “Citra sudah dinormalisasi dan masuk HSV; sekarang kita pisahkan objek tomatnya.”
- Amelia → Naufal: “Mask sudah terbentuk, tapi masih noisy; sekarang dirapikan.”
- Naufal → Wika: “Objek sudah tersegmentasi; sekarang kita ambil fitur warna, siapkan input model, dan lihat demo.”
- Wika → Fauzan: “Itu bagian Pengolahan Citra. Sekarang masuk RKA: data untuk melatih model.”
- Fauzan → Faqih: “Data siap; sekarang bagaimana model MobileNetV2 dilatih.”
- Faqih → Haikal: “Model sudah jadi; sekarang cara inferensi dan hasil evaluasinya.”
- Haikal → Arkan: “Performa sudah kita lihat; sekarang bagaimana semuanya disambung aman di API dan apa batasannya.”
