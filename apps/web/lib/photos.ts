const QUALITY = 0.92;

export const PHOTO_SIDE = 1600;
export const LABEL_SIDE = 2576;

export async function shrink(photo: Blob, maxSide: number): Promise<Blob> {
  const image = await createImageBitmap(photo).catch(() => undefined);
  if (!image) return photo;
  const scale = Math.min(maxSide / Math.max(image.width, image.height), 1);
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(image.width * scale);
  canvas.height = Math.round(image.height * scale);
  const context = canvas.getContext("2d");
  if (context) context.imageSmoothingQuality = "high";
  context?.drawImage(image, 0, 0, canvas.width, canvas.height);
  image.close();
  const small = await new Promise<Blob | null>((resolve) =>
    canvas.toBlob(resolve, "image/jpeg", QUALITY),
  );
  return small && small.size < photo.size ? small : photo;
}
