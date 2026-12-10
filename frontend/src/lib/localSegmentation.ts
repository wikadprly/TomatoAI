/**
 * Segmentasi HSV objek tomat di browser, meniru pipeline backend.
 *
 * Tahapannya sama dengan `backend/app/services/image_processing/`:
 * RGB -> HSV -> threshold dua rentang Hue (merah 160-179/0-20 dan
 * kuning-hijau 20-90, S>=50, V>=50) -> buang blob < 500 piksel ->
 * opening + closing 3x3 -> ambil komponen terbesar.
 *
 * Hasilnya dipakai untuk tiga hal: mask biner (PNG), overlay kontur pada
 * foto 224x224, dan metrik bentuk yang ditampilkan di halaman hasil.
 * Semua perhitungan piksel murni (tanpa DOM) supaya bisa diuji unit.
 */

import type { ColorAnalysis, ShapeMetrics } from "./types";

export const SEGMENT_SIZE = 224;
const MIN_OBJECT_AREA = 500;
const JPEG_QUALITY = 0.8;
const CONTOUR_GREEN = [63, 125, 88] as const;
const CONTOUR_WHITE = [255, 255, 255] as const;

const DIRS: ReadonlyArray<readonly [number, number]> = [
  [1, 0],
  [1, 1],
  [0, 1],
  [-1, 1],
  [-1, 0],
  [-1, -1],
  [0, -1],
  [1, -1],
];

export type PixelSegmentation = {
  /** Mask biner: 255 untuk objek, 0 untuk latar. */
  mask: Uint8Array;
  /** Salinan RGBA foto asli dengan kontur hijau + halo putih. */
  overlay: Uint8ClampedArray;
  metrics: ShapeMetrics;
  colorAnalysis: ColorAnalysis;
};

export type SegmentationResult = {
  mask_png: string;
  model_input_jpeg: string;
  overlay_jpeg: string;
  metrics: ShapeMetrics;
  colorAnalysis: ColorAnalysis;
};

function rgbToHsv(
  r: number,
  g: number,
  b: number
): { h: number; s: number; v: number } {
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const delta = max - min;

  const v = max;
  const s = max === 0 ? 0 : Math.round((delta / max) * 255);

  let hue = 0;
  if (delta !== 0) {
    if (max === r) {
      hue = ((g - b) / delta) % 6;
    } else if (max === g) {
      hue = (b - r) / delta + 2;
    } else {
      hue = (r - g) / delta + 4;
    }
    hue *= 60;
    if (hue < 0) hue += 360;
  }

  // Skala OpenCV: Hue 0-179, S/V 0-255.
  return { h: Math.round(hue / 2) % 180, s, v };
}

function buildCandidateMask(
  rgba: Uint8ClampedArray,
  size: number
): { mask: Uint8Array; hue: Uint8Array; sat: Uint8Array; val: Uint8Array } {
  const total = size * size;
  const mask = new Uint8Array(total);
  const hue = new Uint8Array(total);
  const sat = new Uint8Array(total);
  const val = new Uint8Array(total);

  for (let p = 0, i = 0; p < total; p++, i += 4) {
    const { h, s, v } = rgbToHsv(rgba[i], rgba[i + 1], rgba[i + 2]);
    hue[p] = h;
    sat[p] = s;
    val[p] = v;

    // Rentang melingkar (160-179 dan 0-20) OR rentang (20-90).
    const inHue = h <= 90 || h >= 160;
    if (inHue && s >= 50 && v >= 50) {
      mask[p] = 255;
    }
  }

  return { mask, hue, sat, val };
}

function connectedComponents(
  mask: Uint8Array,
  size: number
): { labels: Int32Array; areas: number[] } {
  const total = size * size;
  const labels = new Int32Array(total);
  const areas: number[] = [];
  const stack = new Int32Array(total);

  for (let start = 0; start < total; start++) {
    if (mask[start] === 0 || labels[start] !== 0) continue;

    const label = areas.length + 1;
    let area = 0;
    let top = 0;
    stack[top++] = start;
    labels[start] = label;

    while (top > 0) {
      const index = stack[--top];
      area++;
      const x = index % size;
      const y = (index - x) / size;

      for (let dy = -1; dy <= 1; dy++) {
        const ny = y + dy;
        if (ny < 0 || ny >= size) continue;
        for (let dx = -1; dx <= 1; dx++) {
          if (dx === 0 && dy === 0) continue;
          const nx = x + dx;
          if (nx < 0 || nx >= size) continue;
          const next = ny * size + nx;
          if (mask[next] !== 0 && labels[next] === 0) {
            labels[next] = label;
            stack[top++] = next;
          }
        }
      }
    }

    areas.push(area);
  }

  return { labels, areas };
}

function cleanSmallBlobs(mask: Uint8Array, size: number): Uint8Array {
  const { labels, areas } = connectedComponents(mask, size);
  const cleaned = new Uint8Array(mask.length);

  for (let p = 0; p < labels.length; p++) {
    const label = labels[p];
    if (label > 0 && areas[label - 1] >= MIN_OBJECT_AREA) {
      cleaned[p] = 255;
    }
  }

  return cleaned;
}

function morph(mask: Uint8Array, size: number, erode: boolean): Uint8Array {
  const out = new Uint8Array(mask.length);
  const border = erode ? 255 : 0;

  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      let value = erode ? 255 : 0;

      for (let dy = -1; dy <= 1; dy++) {
        const ny = y + dy;
        for (let dx = -1; dx <= 1; dx++) {
          const nx = x + dx;
          const sample =
            nx < 0 || ny < 0 || nx >= size || ny >= size
              ? border
              : mask[ny * size + nx];
          value = erode ? Math.min(value, sample) : Math.max(value, sample);
        }
      }

      out[y * size + x] = value;
    }
  }

  return out;
}

function applyMorphology(mask: Uint8Array, size: number): Uint8Array {
  // Opening = erosi lalu dilasi; closing = dilasi lalu erosi.
  const opened = morph(morph(mask, size, true), size, false);
  return morph(morph(opened, size, false), size, true);
}

function largestObject(mask: Uint8Array, size: number): Uint8Array {
  const { labels, areas } = connectedComponents(mask, size);
  if (areas.length === 0) return new Uint8Array(mask.length);

  let best = 0;
  for (let i = 1; i < areas.length; i++) {
    if (areas[i] > areas[best]) best = i;
  }

  const kept = new Uint8Array(mask.length);
  const target = best + 1;
  for (let p = 0; p < labels.length; p++) {
    if (labels[p] === target) kept[p] = 255;
  }

  return kept;
}

function dilateBoundary(
  binary: Uint8Array,
  size: number
): Uint8Array {
  const out = new Uint8Array(binary.length);

  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      let value = 0;
      for (let dy = -1; dy <= 1 && value === 0; dy++) {
        const ny = y + dy;
        if (ny < 0 || ny >= size) continue;
        for (let dx = -1; dx <= 1; dx++) {
          const nx = x + dx;
          if (nx < 0 || nx >= size) continue;
          if (binary[ny * size + nx] !== 0) {
            value = 255;
            break;
          }
        }
      }
      out[y * size + x] = value;
    }
  }

  return out;
}

function findBoundary(mask: Uint8Array, size: number): Uint8Array {
  const boundary = new Uint8Array(mask.length);

  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const p = y * size + x;
      if (mask[p] === 0) continue;

      const left = x === 0 || mask[p - 1] === 0;
      const right = x === size - 1 || mask[p + 1] === 0;
      const top = y === 0 || mask[p - size] === 0;
      const bottom = y === size - 1 || mask[p + size] === 0;

      if (left || right || top || bottom) boundary[p] = 255;
    }
  }

  return boundary;
}

function buildOverlay(
  rgba: Uint8ClampedArray,
  mask: Uint8Array,
  size: number
): Uint8ClampedArray {
  const boundary = findBoundary(mask, size);
  const green = dilateBoundary(boundary, size);
  const white = dilateBoundary(green, size);

  const overlay = new Uint8ClampedArray(rgba.length);
  overlay.set(rgba);

  for (let p = 0, i = 0; p < white.length; p++, i += 4) {
    if (white[p] === 0) continue;
    const color = green[p] !== 0 ? CONTOUR_GREEN : CONTOUR_WHITE;
    overlay[i] = color[0];
    overlay[i + 1] = color[1];
    overlay[i + 2] = color[2];
    overlay[i + 3] = 255;
  }

  // Samakan dengan `cv2.addWeighted(overlay, 0.85, rgb, 0.15, 0)`.
  for (let i = 0; i < overlay.length; i += 4) {
    overlay[i] = Math.round(overlay[i] * 0.85 + rgba[i] * 0.15);
    overlay[i + 1] = Math.round(overlay[i + 1] * 0.85 + rgba[i + 1] * 0.15);
    overlay[i + 2] = Math.round(overlay[i + 2] * 0.85 + rgba[i + 2] * 0.15);
    overlay[i + 3] = 255;
  }

  return overlay;
}

/** Telusuri kontur luar (radial sweep Moore) mulai dari piksel pertama. */
function traceContour(
  mask: Uint8Array,
  size: number,
  startX: number,
  startY: number
): Array<[number, number]> {
  const points: Array<[number, number]> = [];
  const limit = size * size * 4;

  let x = startX;
  let y = startY;
  let entry = 4; // datang dari arah barat (virtual background)

  for (let step = 0; step < limit; step++) {
    points.push([x, y]);

    let moved = false;
    for (let k = 1; k <= 8; k++) {
      const dir = (entry + k) % 8;
      const nx = x + DIRS[dir][0];
      const ny = y + DIRS[dir][1];
      if (nx >= 0 && nx < size && ny >= 0 && ny < size && mask[ny * size + nx]) {
        x = nx;
        y = ny;
        entry = (dir + 4) % 8;
        moved = true;
        break;
      }
    }

    if (!moved) break;
    if (x === startX && y === startY) break;
  }

  return points;
}

function convexHull(points: Array<[number, number]>): Array<[number, number]> {
  const unique = new Map<string, [number, number]>();
  for (const [x, y] of points) {
    unique.set(`${x},${y}`, [x, y]);
  }

  const sorted = Array.from(unique.values()).sort((a, b) =>
    a[0] === b[0] ? a[1] - b[1] : a[0] - b[0]
  );
  if (sorted.length < 3) return sorted;

  const cross = (
    origin: [number, number],
    a: [number, number],
    b: [number, number]
  ) =>
    (a[0] - origin[0]) * (b[1] - origin[1]) -
    (a[1] - origin[1]) * (b[0] - origin[0]);

  const lower: Array<[number, number]> = [];
  for (const point of sorted) {
    while (
      lower.length >= 2 &&
      cross(lower[lower.length - 2], lower[lower.length - 1], point) <= 0
    ) {
      lower.pop();
    }
    lower.push(point);
  }

  const upper: Array<[number, number]> = [];
  for (let i = sorted.length - 1; i >= 0; i--) {
    const point = sorted[i];
    while (
      upper.length >= 2 &&
      cross(upper[upper.length - 2], upper[upper.length - 1], point) <= 0
    ) {
      upper.pop();
    }
    upper.push(point);
  }

  lower.pop();
  upper.pop();
  return lower.concat(upper);
}

function polygonArea(points: Array<[number, number]>): number {
  if (points.length < 3) return 0;
  let sum = 0;
  for (let i = 0; i < points.length; i++) {
    const [x1, y1] = points[i];
    const [x2, y2] = points[(i + 1) % points.length];
    sum += x1 * y2 - x2 * y1;
  }
  return Math.abs(sum) / 2;
}

function computeMetrics(
  mask: Uint8Array,
  size: number,
  pixelCount: number
): ShapeMetrics {
  const total = size * size;
  if (pixelCount === 0) {
    return {
      area_ratio: 0,
      circularity: 0,
      fill_ratio: 0,
      solidity: 0,
      aspect_ratio: 0,
    };
  }

  let minX = size;
  let minY = size;
  let maxX = -1;
  let maxY = -1;
  let startX = -1;
  let startY = -1;

  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      if (mask[y * size + x] === 0) continue;
      if (startX < 0) {
        startX = x;
        startY = y;
      }
      if (x < minX) minX = x;
      if (x > maxX) maxX = x;
      if (y < minY) minY = y;
      if (y > maxY) maxY = y;
    }
  }

  const width = maxX - minX + 1;
  const height = maxY - minY + 1;
  const bboxArea = width * height;

  const contour = traceContour(mask, size, startX, startY);

  let perimeter = 0;
  if (contour.length > 1) {
    for (let i = 0; i < contour.length; i++) {
      const [x1, y1] = contour[i];
      const [x2, y2] = contour[(i + 1) % contour.length];
      perimeter += Math.hypot(x2 - x1, y2 - y1);
    }
  }

  const hull = convexHull(contour);
  const hullArea = polygonArea(hull);

  const circularity =
    perimeter > 0 ? (4 * Math.PI * pixelCount) / (perimeter * perimeter) : 0;
  const solidity = hullArea > 0 ? Math.min(1, pixelCount / hullArea) : 0;

  return {
    area_ratio: pixelCount / total,
    circularity,
    fill_ratio: bboxArea > 0 ? pixelCount / bboxArea : 0,
    solidity,
    aspect_ratio: height > 0 ? width / height : 0,
  };
}

/** Segmentasi murni dari buffer RGBA (tanpa canvas). */
export function segmentPixels(
  rgba: Uint8ClampedArray,
  size: number = SEGMENT_SIZE
): PixelSegmentation | null {
  const { mask: candidate, hue, sat, val } = buildCandidateMask(rgba, size);
  const cleaned = cleanSmallBlobs(candidate, size);
  const smoothed = applyMorphology(cleaned, size);
  const mask = largestObject(smoothed, size);

  let pixelCount = 0;
  let sumHue = 0;
  let sumSat = 0;
  let sumVal = 0;

  for (let p = 0; p < mask.length; p++) {
    if (mask[p] === 0) continue;
    pixelCount++;
    sumHue += hue[p];
    sumSat += sat[p];
    sumVal += val[p];
  }

  if (pixelCount === 0) return null;

  const total = size * size;
  const colorAnalysis: ColorAnalysis = {
    mean_hue: sumHue / pixelCount,
    mean_saturation: sumSat / pixelCount,
    mean_value: sumVal / pixelCount,
    object_ratio: pixelCount / total,
  };

  return {
    mask,
    overlay: buildOverlay(rgba, mask, size),
    metrics: computeMetrics(mask, size, pixelCount),
    colorAnalysis,
  };
}

function drawToCanvas(
  image: HTMLImageElement,
  width: number,
  height: number
): CanvasRenderingContext2D {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;

  const ctx = canvas.getContext("2d", { willReadFrequently: true });
  if (!ctx) {
    throw new Error("Canvas 2D tidak tersedia di browser ini.");
  }

  ctx.drawImage(image, 0, 0, width, height);
  return ctx;
}

function encodeJpeg(ctx: CanvasRenderingContext2D): string {
  return ctx.canvas.toDataURL("image/jpeg", JPEG_QUALITY);
}

function encodeMask(mask: Uint8Array, size: number): string {
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;

  const ctx = canvas.getContext("2d");
  if (!ctx) {
    throw new Error("Canvas 2D tidak tersedia di browser ini.");
  }

  const imageData = ctx.createImageData(size, size);
  for (let p = 0, i = 0; p < mask.length; p++, i += 4) {
    const value = mask[p] === 0 ? 0 : 255;
    imageData.data[i] = value;
    imageData.data[i + 1] = value;
    imageData.data[i + 2] = value;
    imageData.data[i + 3] = 255;
  }

  ctx.putImageData(imageData, 0, 0);
  return canvas.toDataURL("image/png");
}

/**
 * Segmentasi gambar yang sudah dimuat (resolusi 224x224) menjadi paket
 * visual siap tampil: mask PNG, input model 224x224, dan overlay kontur.
 */
export function segmentTomatoImage(
  image: HTMLImageElement,
  size: number = SEGMENT_SIZE
): SegmentationResult | null {
  const ctx = drawToCanvas(image, size, size);
  const pixels = ctx.getImageData(0, 0, size, size).data;
  const result = segmentPixels(pixels, size);
  if (!result) return null;

  const modelInput = encodeJpeg(drawToCanvas(image, size, size));

  const overlayCanvas = document.createElement("canvas");
  overlayCanvas.width = size;
  overlayCanvas.height = size;
  const overlayCtx = overlayCanvas.getContext("2d");
  if (!overlayCtx) {
    throw new Error("Canvas 2D tidak tersedia di browser ini.");
  }
  const overlayData = overlayCtx.createImageData(size, size);
  overlayData.data.set(result.overlay);
  overlayCtx.putImageData(overlayData, 0, 0);

  return {
    mask_png: encodeMask(result.mask, size),
    model_input_jpeg: modelInput,
    overlay_jpeg: encodeJpeg(overlayCtx),
    metrics: result.metrics,
    colorAnalysis: result.colorAnalysis,
  };
}
