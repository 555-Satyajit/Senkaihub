import { BANNER_MIN_HEIGHT, BANNER_MIN_WIDTH, BannerPrepareError, bannerCrop } from "../model/banner-file";

const WEBP_QUALITY = 0.85;
const JPEG_QUALITY = 0.88;

function toBlob(canvas: HTMLCanvasElement, type: string, quality: number): Promise<Blob | null> {
  return new Promise((resolve) => canvas.toBlob(resolve, type, quality));
}

/**
 * Crops a chosen photo to the banner shape and re-encodes it as WebP in the browser, so the
 * upload is small. Browsers that can't encode WebP fall back to JPEG; the server converts
 * every upload to WebP either way.
 */
export async function prepareBannerImage(file: File): Promise<Blob> {
  let bitmap: ImageBitmap;
  try {
    bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
  } catch {
    throw new BannerPrepareError("We couldn't read that image. Try a JPEG, PNG, or WebP.");
  }

  try {
    const crop = bannerCrop(bitmap.width, bitmap.height);
    if (!crop) {
      throw new BannerPrepareError(
        `Choose an image at least ${BANNER_MIN_WIDTH}×${BANNER_MIN_HEIGHT} pixels.`,
      );
    }
    const canvas = document.createElement("canvas");
    canvas.width = crop.width;
    canvas.height = crop.height;
    const context = canvas.getContext("2d");
    if (!context) throw new BannerPrepareError("Your browser couldn't prepare that image.");
    context.imageSmoothingQuality = "high";
    context.drawImage(bitmap, crop.sx, crop.sy, crop.sw, crop.sh, 0, 0, crop.width, crop.height);

    // Safari versions without a WebP encoder silently return PNG; use JPEG then instead.
    const webp = await toBlob(canvas, "image/webp", WEBP_QUALITY);
    if (webp?.type === "image/webp") return webp;
    const jpeg = await toBlob(canvas, "image/jpeg", JPEG_QUALITY);
    if (!jpeg) throw new BannerPrepareError("Your browser couldn't prepare that image.");
    return jpeg;
  } finally {
    bitmap.close();
  }
}
