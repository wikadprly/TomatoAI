# 🚀 Panduan Deploy TomatoAI

Panduan ini sudah diverifikasi di Linux/Windows (Python 3.12 + Node 22). Prinsipnya:
**training TIDAK dijalankan saat deploy** — cukup bawa file model + kode inferensi.

## Yang dibutuhkan server

| Perlu ✅                                                                        | Tidak perlu ❌                                   |
| ------------------------------------------------------------------------------- | ------------------------------------------------ |
| `backend/models/mobilenetv2_tomat.keras` (bawa dari repo)                     | `datasets/` (ratusan MB)                       |
| `backend/models/metrics.json` (dokumentasi metrik)                            | `training_colab.ipynb`                         |
| `requirements-prod.txt` (atau `requirements.txt` + `requirements-ml.txt`) | `training.py`, `evaluation.py`, `scripts/` |
| Kode `backend/app/` (API + pipeline inferensi)                                | —                                               |
| `frontend/` (build Next.js)                                                   | —                                               |

> Catatan: `training.py`/`evaluation.py` ada di dalam `app/` tapi **tidak pernah
> dipanggil** oleh endpoint API — hanya dipakai saat training manual. Aman dibawa
> atau dibuang; yang wajib hanya route + `pipeline.py` + `predictor.py` +
> `image_processing/`.

## 1. Backend (FastAPI)

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -r requirements-ml.txt  # wajib — TensorFlow untuk prediksi AI

# Env (opsional, default sudah benar untuk lokal)
export MODEL_PATH=models/mobilenetv2_tomat.keras
export CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000

uvicorn app.main:app --host 0.0.0.0 --port 8000
```

**Cek sehat:** `GET /api/v1/health` harus `"model_loaded": true`.

Endpoint lain yang dipakai frontend:

| Endpoint | Kegunaan |
| --- | --- |
| `GET /api/v1/health` | Status model, uptime, mode input |
| `POST /api/v1/predict` | Klasifikasi + visual segmentasi + metrik bentuk |
| `GET /api/v1/model/info` | Akurasi/F1/confusion matrix dari `models/metrics.json` |

> `models/metrics.json` wajib ikut bila halaman **/performa** ingin menampilkan
> angka; tanpa file itu endpoint membalas 503 (halaman menampilkan pesan, bukan crash).

| `model_loaded` | Artinya                                                                     |
| ---------------- | --------------------------------------------------------------------------- |
| `true`         | AI siap — `/predict` akan memakai MobileNetV2                            |
| `false`        | TF/bobot tidak ada → `/predict` balas 503 → frontend menawarkan analisis warna lokal (opt-in) |

## 2. Deploy backend gratis via Docker (Hugging Face Spaces)

`backend/Dockerfile` sudah disiapkan untuk Space ber-SDK **Docker**. Image ini
memakai `requirements-prod.txt` (tanpa kaggle/pytest/matplotlib/scikit-learn)
dan port **7860** sesuai default HF Spaces.

1. Buat Space baru → pilih SDK **Docker** → blank.
2. Jadikan isi folder `backend/` sebagai root repo Space (Dockerfile,
   `app/`, `models/`, `requirements-prod.txt`).
3. Di **Settings → Variables and secrets**, set:
   - `CORS_ORIGINS` = `https://<domain-vercel-kamu>` (wajib, tanpa ini browser diblokir)
   - opsional `MODEL_PATH=models/mobilenetv2_tomat.keras`
4. Tunggu build. Cek `https://<user>-<space>.hf.space/api/v1/health` →
   `model_loaded: true`.

Catatan free tier: Space **tidur setelah ±48 jam idle**, request pertama bisa
lambat (cold start) — timeout frontend sudah dinaikkan ke 90 detik.

### 2.1 Alternatif: seluruh stack lewat Docker Compose

Dari root repo:

```bash
docker compose up --build
```

- Backend: `http://localhost:8000` (image `backend/Dockerfile`, `requirements-prod.txt`)
- Frontend: `http://localhost:3000` (image `frontend/Dockerfile`, Next.js standalone)

`NEXT_PUBLIC_API_BASE_URL` di-embed saat build lewat build arg di
`docker-compose.yml`. Untuk domain lain, ubah argumen itu lalu build ulang.

## 3. Frontend (Next.js)

```bash
cd frontend
cp .env.example .env.local         # isi NEXT_PUBLIC_API_BASE_URL = URL backend
npm ci
npm run build
npm start                          # port 3000 (cek lokal)
```

`next.config.ts` memakai `output: "standalone"` agar image Docker kecil
(kecuali saat build Netlify, lihat 3.1); `npm start` tetap bekerja untuk
pengecekan lokal (Next hanya mengeluarkan peringatan). Di dalam container,
entry point-nya `node server.js` dari `.next/standalone` — sudah diatur
`frontend/Dockerfile`.

`.env.local` production contohnya:

```
NEXT_PUBLIC_API_BASE_URL=https://api-domain-kamu.com
```

Backend harus mengizinkan origin frontend lewat `CORS_ORIGINS` (pisah koma).

### 3.1 Deploy statis ke Netlify (tanpa backend)

Branch `portofolio` memindahkan inferensi ke browser dengan TensorFlow.js.
Netlify hanya menyajikan hasil **export statis**; tidak ada fungsi server,
tidak butuh `NEXT_PUBLIC_API_BASE_URL`.

- `frontend/public/model/` (~9,7 MB): `model.json` + 3 shard bobot.
- `next.config.ts`: saat env `NETLIFY=true` memakai `output: "export"` +
  `images.unoptimized`, sedangkan Docker tetap `standalone`.
- `netlify.toml` (root): `base = "frontend"`, `publish = "out"`, plus header
  keamanan dan `cache-control: immutable` untuk `/model/*`.

```bash
cd frontend
# PowerShell: $env:NETLIFY="true"; npm run build
NETLIFY=true npm run build
cd ..
netlify deploy --prod --dir frontend/out --no-build
```

Atau hubungkan repo di Netlify (build command `npm run build`, publish `out`,
base `frontend`) agar setiap push ter-deploy otomatis. Catatan Windows: bila
memakai CLI dari root repo, `netlify deploy --build` salah me-resolve folder
`publish`; build dulu lalu pakai `--dir frontend/out --no-build` seperti di atas.

## 4. Verifikasi setelah deploy

```bash
curl https://API-DOMAIN/api/v1/health          # → model_loaded: true
curl -F "file=@foto_tomat.jpg" https://API-DOMAIN/api/v1/predict
                                              # → label + confidence + color_analysis
                                              #   + shape_metrics + segmentation (mask/overlay)
curl https://API-DOMAIN/api/v1/model/info      # → accuracy, F1, confusion matrix
```

Di UI: unggah foto → judul kartu probabilitas harus **"Distribusi Keyakinan
MobileNetV2"** dan panel **Pengolahan Citra** menampilkan mask/overlay. Bila
muncul banner kuning **"Hasil Heuristik Warna — Bukan Output AI"**, berarti Anda
menekan tombol analisis lokal karena backend/TF tidak terjangkau — cek poin di
atas. Fallback itu **tidak pernah** berjalan otomatis.

Guard "khusus tomat" aktif sebagai jaring pengaman kedua: bila model memilih
kelas `bukan_tomat` (jeruk, apel, objek lain), API membalas **200** dengan
label `bukan_tomat` — guard bentuk dilewati, karena kelas itu memang tidak
dilatih lewat mask tomat. Bila model tetap memilih kelas kematangan tetapi
bentuknya bukan satu tomat (pemandangan/orang/objek tak bulat, atau mask
kosong), API membalas **422** dengan pesan alasan. Atur ambangnya lewat env
`MIN_*`/`MAX_*`, atau matikan dengan `TOMATO_GUARD_ENABLED=0`.

## 5. `models/metrics.json` — hasil training dalam format JSON

File ini berisi accuracy, F1, confusion matrix, dan laporan per kelas hasil
evaluasi test set. **Otomatis ditulis** setiap kali `training.py` selesai, atau
regenerasi manual tanpa training ulang:

```bash
cd backend
python -m scripts.export_metrics     # butuh dataset uji + TensorFlow
```

Untuk deploy, file ini cukup dibawa apa adanya (sudah ter-commit di repo) —
berguna untuk membuktikan performa model di laporan/README tanpa membuka
notebook.

## 6. Langkah cepat — siap tempel (model 4 kelas)

Asumsi: training 4 kelas selesai, `metrics.json` hijau, semua test lulus.
Ganti `<user>` dan `<space>` dengan punya kamu.

### 6.1 Commit & push

```bash
cd TomatoAI
git add -A
git commit -m "feat: model 4 kelas + kelas penolakan bukan_tomat"
git push origin HEAD
```

### 6.2 Backend → Hugging Face Spaces (Docker)

```bash
# 1. Buat Space: https://huggingface.co/new-space → SDK "Docker" → blank
# 2. Upload isi backend/ sebagai root Space
pip install -U huggingface_hub
huggingface-cli login                 # tempel token HF (role write)
cd backend
huggingface-cli upload <user>/<space> . --repo-type=space \
  --exclude "datasets/**" --exclude ".venv/**" --exclude "**/__pycache__/**"
```

3. Di Space → **Settings → Variables and secrets** tambah:
   - `CORS_ORIGINS` = `https://<nama-aplikasi-vercel>.app` (wajib)
4. Tunggu build, lalu cek:

```bash
curl -s https://<user>-<space>.hf.space/api/v1/health
# → "model_loaded": true
```

### 6.3 Frontend → Vercel

1. Import repo → **Root Directory**: `frontend` → Framework: Next.js.
2. Tambah Environment Variable (lalu **Redeploy**, karena `NEXT_PUBLIC_*`
   dibakar saat build):
   - `NEXT_PUBLIC_API_BASE_URL` = `https://<user>-<space>.hf.space`
3. Deploy.

### 6.4 Smoke test wajib

```bash
API=https://<user>-<space>.hf.space

# 1. Sehat?
curl -s $API/api/v1/health

# 2. Foto jeruk/apel → HARUS label "bukan_tomat" (200), bukan kematangan
curl -s -o /dev/null -w "%{http_code}\n" -F "file=@foto_jeruk.jpg" $API/api/v1/predict
curl -s -F "file=@foto_jeruk.jpg" $API/api/v1/predict | grep bukan_tomat

# 3. Foto tomat → HARUS salah satu kelas kematangan (200) atau 422
curl -s -F "file=@foto_tomat.jpg" $API/api/v1/predict
```

### 6.5 Anti-tidur (cold start ±48 jam)

Space free tier tidur setelah idle. Pasang monitor yang ping tiap ≤45 menit,
mis. UptimeRobot (gratis) atau cron GitHub Actions:

```yaml
# .github/workflows/warmup.yml
on:
  schedule: [{ cron: "20 */3 * * *" }]   # tiap 3 jam
  workflow_dispatch: {}
jobs:
  ping:
    runs-on: ubuntu-latest
    steps:
      - run: curl -sf https://<user>-<space>.hf.space/api/v1/health > /dev/null
```

## 7. Checklist ringkas

- [ ] Lokal: `pip install -r requirements.txt && pip install -r requirements-ml.txt`
- [ ] Docker: build `backend/Dockerfile` (pakai `requirements-prod.txt`, port 7860) atau `docker compose up --build`
- [ ] `GET /api/v1/health` → `model_loaded: true`
- [ ] `CORS_ORIGINS` mencakup origin frontend (domain Vercel)
- [ ] `NEXT_PUBLIC_API_BASE_URL` menunjuk ke backend yang benar
- [ ] Upload foto uji → muncul "MobileNetV2" + panel segmentasi, bukan banner heuristik
- [ ] Foto jeruk → label `bukan_tomat`, bukan `setengah_matang`
- [ ] Cold start HF Space terlewati (< 90 detik) atau Space di-warm-up
- [ ] `metrics.json` ikut ter-deploy (opsional, untuk dokumentasi)
