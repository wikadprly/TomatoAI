/**
 * Inferensi MobileNetV2 sepenuhnya di browser memakai TensorFlow.js.
 *
 * Model asli (`backend/models/mobilenetv2_tomat.keras`) dikonversi ke format
 * graph-model TF.js dan disajikan sebagai aset statis di
 * `frontend/public/model/`. Pipeline yang dijalankan sama dengan backend:
 * citra di-resize ke 224x224, nilai piksel di-rescale ke 0-1, lalu
 * diklasifikasikan ke 4 kelas (mentah, setengah_matang, matang, bukan_tomat).
 */

import * as tf from "@tensorflow/tfjs";
import { analyzeTomatoClientSide } from "./clientClassifier";
import { segmentTomatoImage } from "./localSegmentation";
import { CLASS_ORDER } from "./maturity";
import type { MaturityLevel, PredictionResponse } from "./types";

export const IMAGE_SIZE = 224;
export const MODEL_URL = "/model/model.json";
/** Perkiraan ukuran unduhan model (model.json + 3 shard bobot). */
export const MODEL_SIZE_MB = 9.7;

export type LocalModelState = "idle" | "loading" | "ready" | "error";

let modelPromise: Promise<tf.GraphModel> | null = null;
let modelState: LocalModelState = "idle";
let modelError: string | null = null;

export function getLocalModelState(): {
  state: LocalModelState;
  error: string | null;
} {
  return { state: modelState, error: modelError };
}

/**
 * Muat model TF.js sekali per sesi (singleton).
 *
 * Pemanggilan berulang mengembalikan promise yang sama, sehingga React
 * Strict Mode atau beberapa komponen tidak mengunduh model berkali-kali.
 */
export function loadTomatoModel(
  onProgress?: (percent: number) => void
): Promise<tf.GraphModel> {
  if (modelPromise) {
    if (modelState === "ready") onProgress?.(100);
    return modelPromise;
  }

  modelState = "loading";
  modelError = null;
  onProgress?.(10);

  modelPromise = (async () => {
    await tf.ready();
    onProgress?.(30);

    const model = await tf.loadGraphModel(MODEL_URL);
    onProgress?.(70);

    // Warmup: kompilasi shader WebGL sekarang, supaya prediksi pertama
    // tidak terasa lambat bagi pengguna.
    tf.tidy(() => {
      const warm = tf.zeros([1, IMAGE_SIZE, IMAGE_SIZE, 3], "float32");
      const prediction = model.predict({ input_layer: warm }) as tf.Tensor;
      prediction.dataSync();
    });

    modelState = "ready";
    onProgress?.(100);
    return model;
  })().catch((error: unknown) => {
    modelState = "error";
    modelError =
      error instanceof Error
        ? error.message
        : "Model gagal dimuat di browser.";
    modelPromise = null;
    throw error instanceof Error ? error : new Error(modelError);
  });

  return modelPromise;
}

function loadImage(dataUrl: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("Gagal membaca file gambar."));
    image.src = dataUrl;
  });
}

/**
 * Ubah gambar menjadi tensor [1, 224, 224, 3] dengan nilai 0-1.
 *
 * Sama dengan `predict_proba` di backend: resize penuh (mode "original"),
 * urutan kanal RGB, dan `rescale=1/255`.
 */
function imageToTensor(image: HTMLImageElement): tf.Tensor4D {
  return tf.tidy(() => {
    const canvas = document.createElement("canvas");
    canvas.width = IMAGE_SIZE;
    canvas.height = IMAGE_SIZE;

    const ctx = canvas.getContext("2d", { willReadFrequently: true });
    if (!ctx) {
      throw new Error("Canvas 2D tidak tersedia di browser ini.");
    }

    ctx.drawImage(image, 0, 0, IMAGE_SIZE, IMAGE_SIZE);
    const { data } = ctx.getImageData(0, 0, IMAGE_SIZE, IMAGE_SIZE);

    const pixels = new Float32Array(IMAGE_SIZE * IMAGE_SIZE * 3);
    for (let i = 0, j = 0; i < data.length; i += 4) {
      pixels[j++] = data[i] / 255;
      pixels[j++] = data[i + 1] / 255;
      pixels[j++] = data[i + 2] / 255;
    }

    return tf.tensor4d(pixels, [1, IMAGE_SIZE, IMAGE_SIZE, 3], "float32");
  });
}

/**
 * Klasifikasikan satu foto tomat di browser.
 *
 * Probabilitas berasal dari MobileNetV2 (TF.js). Segmentasi HSV juga
 * dijalankan di canvas 224x224 untuk menghasilkan mask, input model, dan
 * overlay kontur; bila mask kosong, artefak visual bernilai null tetapi
 * hasil model tetap dikembalikan. Analisis warna memakai mask yang sama,
 * dengan fallback heuristik bila segmentasi tidak menemukan objek.
 */
export async function classifyTomatoLocal(
  dataUrl: string,
  onProgress?: (percent: number) => void
): Promise<PredictionResponse> {
  const model = await loadTomatoModel(
    onProgress ? (percent) => onProgress(Math.round(percent * 0.8)) : undefined
  );

  onProgress?.(82);
  const image = await loadImage(dataUrl);

  let segmentationResult: ReturnType<typeof segmentTomatoImage> = null;
  try {
    onProgress?.(84);
    segmentationResult = segmentTomatoImage(image);
  } catch {
    segmentationResult = null;
  }

  const input = imageToTensor(image);

  let scores: number[];
  try {
    onProgress?.(88);
    const prediction = model.predict({ input_layer: input });
    const output = Array.isArray(prediction)
      ? prediction[0]
      : (prediction as tf.Tensor);

    try {
      scores = Array.from(await output.data());
    } finally {
      if (Array.isArray(prediction)) {
        prediction.forEach((tensor) => tensor.dispose());
      } else {
        output.dispose();
      }
    }
  } finally {
    input.dispose();
  }

  const probabilities: Partial<Record<MaturityLevel, number>> = {};
  let label: MaturityLevel = CLASS_ORDER[0];
  let best = -1;

  CLASS_ORDER.forEach((level, index) => {
    const score = scores[index] ?? 0;
    probabilities[level] = score;
    if (score > best) {
      best = score;
      label = level;
    }
  });

  let colorAnalysis: PredictionResponse["color_analysis"] =
    segmentationResult?.colorAnalysis ?? null;
  if (!colorAnalysis) {
    try {
      const heuristic = await analyzeTomatoClientSide(dataUrl);
      colorAnalysis = heuristic.color_analysis ?? null;
    } catch {
      colorAnalysis = null;
    }
  }

  onProgress?.(100);

  return {
    label,
    confidence: best < 0 ? 0 : best,
    probabilities,
    color_analysis: colorAnalysis,
    segmentation: segmentationResult
      ? {
          mask_png: segmentationResult.mask_png,
          model_input_jpeg: segmentationResult.model_input_jpeg,
          overlay_jpeg: segmentationResult.overlay_jpeg,
        }
      : null,
    shape_metrics: segmentationResult?.metrics ?? null,
    input_mode: "original",
  };
}
