/** Fractions of the photo: [x0, y0, x1, y1], each 0-1. */
export type Box = [number, number, number, number];
export const UPLOAD_SHORT_SIDE = 512; // the model looks at 224 px; a little more keeps thumbnails sharp

/** Size of the picture we upload: shortest side 512 px, never enlarged. */
export function targetSize(w: number, h: number, short = UPLOAD_SHORT_SIDE): [number, number] {
  const k = Math.min(1, short / Math.min(w, h));
  return [Math.max(1, Math.round(w * k)), Math.max(1, Math.round(h * k))];
}

/** Optionally crops, then shrinks a photo in the browser. Re-drawing also drops EXIF data such as the
 *  GPS location. If the browser can't decode the file, the original is sent and the server decides. */
export async function prepareImage(file: File, box?: Box): Promise<File> {
  try {
    const bmp = await createImageBitmap(file, { imageOrientation: "from-image" });
    const [x0, y0, x1, y1] = box ?? [0, 0, 1, 1];
    const sx = Math.round(x0 * bmp.width), sy = Math.round(y0 * bmp.height);
    const sw = Math.max(1, Math.round((x1 - x0) * bmp.width)), sh = Math.max(1, Math.round((y1 - y0) * bmp.height));
    const [w, h] = targetSize(sw, sh);
    const canvas = document.createElement("canvas");
    canvas.width = w; canvas.height = h;
    const ctx = canvas.getContext("2d")!;
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(bmp, sx, sy, sw, sh, 0, 0, w, h);
    bmp.close();
    const blob = await new Promise<Blob | null>((r) => canvas.toBlob(r, "image/jpeg", 0.92));
    return blob ? new File([blob], "photo.jpg", { type: "image/jpeg" }) : file;
  } catch {
    if (box) throw new Error("Couldn't cut out that part of the photo.");
    return file;
  }
}

/** A box between two points, in any drag direction, kept inside the photo. */
export function boxFrom(ax: number, ay: number, bx: number, by: number): Box {
  const c = (v: number) => Math.min(1, Math.max(0, v));
  return [c(Math.min(ax, bx)), c(Math.min(ay, by)), c(Math.max(ax, bx)), c(Math.max(ay, by))];
}
export const bigEnough = (b: Box) => b[2] - b[0] >= 0.08 && b[3] - b[1] >= 0.08;
