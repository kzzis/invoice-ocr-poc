/**
 * Bake the EXIF orientation into the pixels and cap the size, then re-encode as JPEG.
 *
 * Phones often store photos sideways + an EXIF flag. The browser applies the flag when showing
 * the image, but the OCR service may not, which would put the highlight boxes in the wrong place.
 * A canvas export has no EXIF, so what you see is exactly what gets analyzed.
 *
 * PDFs, and images the browser cannot decode (e.g. HEIC in Chrome), are returned unchanged.
 */
export async function normalizeImage(file: File, maxSide = 3000): Promise<File> {
  if (!file.type.startsWith("image/")) return file;
  try {
    const bmp = await createImageBitmap(file, { imageOrientation: "from-image" });
    const scale = Math.min(1, maxSide / Math.max(bmp.width, bmp.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bmp.width * scale);
    canvas.height = Math.round(bmp.height * scale);
    canvas.getContext("2d")!.drawImage(bmp, 0, 0, canvas.width, canvas.height);
    bmp.close();

    const blob = await new Promise<Blob | null>((r) => canvas.toBlob(r, "image/jpeg", 0.92));
    if (!blob) return file;
    const base = file.name.replace(/\.[^.]+$/, "") || "image";
    return new File([blob], `${base}.jpg`, { type: "image/jpeg" });
  } catch {
    return file;
  }
}
