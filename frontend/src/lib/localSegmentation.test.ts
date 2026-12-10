import { describe, expect, it } from "vitest";
import { SEGMENT_SIZE, segmentPixels } from "./localSegmentation";

function blankImage(size: number, rgb: [number, number, number]) {
  const data = new Uint8ClampedArray(size * size * 4);
  for (let i = 0; i < data.length; i += 4) {
    data[i] = rgb[0];
    data[i + 1] = rgb[1];
    data[i + 2] = rgb[2];
    data[i + 3] = 255;
  }
  return data;
}

function drawDisk(
  data: Uint8ClampedArray,
  size: number,
  cx: number,
  cy: number,
  radius: number,
  rgb: [number, number, number]
) {
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      if ((x - cx) ** 2 + (y - cy) ** 2 > radius ** 2) continue;
      const i = (y * size + x) * 4;
      data[i] = rgb[0];
      data[i + 1] = rgb[1];
      data[i + 2] = rgb[2];
      data[i + 3] = 255;
    }
  }
}

const RED: [number, number, number] = [180, 40, 35];

describe("segmentPixels", () => {
  it("menemukan satu objek tomat pada latar polos", () => {
    const size = SEGMENT_SIZE;
    const data = blankImage(size, [250, 250, 250]);
    drawDisk(data, size, 112, 112, 60, RED);

    const result = segmentPixels(data, size);

    expect(result).not.toBeNull();
    if (!result) return;

    let count = 0;
    for (const value of result.mask) {
      if (value !== 0) count++;
    }
    expect(count).toBeGreaterThan(10000);
    expect(count).toBeLessThan(12000);
    expect(result.mask[0]).toBe(0);
    expect(result.mask[112 * size + 112]).toBe(255);

    expect(result.metrics.area_ratio).toBeGreaterThan(0.2);
    expect(result.metrics.area_ratio).toBeLessThan(0.25);
    expect(result.metrics.circularity).toBeGreaterThan(0.7);
    expect(result.metrics.fill_ratio).toBeGreaterThan(0.72);
    expect(result.metrics.fill_ratio).toBeLessThan(0.82);
    expect(result.metrics.solidity).toBeGreaterThan(0.9);
    expect(result.metrics.aspect_ratio).toBeGreaterThan(0.9);
    expect(result.metrics.aspect_ratio).toBeLessThan(1.1);

    expect(result.colorAnalysis.object_ratio).toBeGreaterThan(0.2);
    expect(result.colorAnalysis.mean_hue).toBeLessThan(10);
    expect(result.colorAnalysis.mean_saturation).toBeGreaterThan(150);
  });

  it("menggambar kontur hijau pada overlay", () => {
    const size = SEGMENT_SIZE;
    const data = blankImage(size, [250, 250, 250]);
    drawDisk(data, size, 112, 112, 60, RED);

    const result = segmentPixels(data, size);
    expect(result).not.toBeNull();
    if (!result) return;

    let greenPixels = 0;
    for (let i = 0; i < result.overlay.length; i += 4) {
      const r = result.overlay[i];
      const g = result.overlay[i + 1];
      const b = result.overlay[i + 2];
      if (g > r + 10 && g > b + 10) greenPixels++;
    }

    expect(greenPixels).toBeGreaterThan(200);
  });

  it("mengembalikan null bila tidak ada objek berwarna", () => {
    const size = SEGMENT_SIZE;
    const data = blankImage(size, [250, 250, 250]);
    expect(segmentPixels(data, size)).toBeNull();
  });

  it("mengabaikan blob yang lebih kecil dari 500 piksel", () => {
    const size = SEGMENT_SIZE;
    const data = blankImage(size, [250, 250, 250]);
    drawDisk(data, size, 40, 40, 10, RED);
    expect(segmentPixels(data, size)).toBeNull();
  });
});
