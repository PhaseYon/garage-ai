const KEEP_OPEN_MS = 1000;

let opening: Promise<MediaStream> | undefined;
let closing: ReturnType<typeof setTimeout> | undefined;

export const canUseLiveCamera = () => window.isSecureContext && !!navigator.mediaDevices;

export async function openCamera(): Promise<MediaStream> {
  clearTimeout(closing);
  const open = await opening?.catch(() => undefined);
  if (open?.active) return open;
  opening = navigator.mediaDevices.getUserMedia({
    video: { facingMode: "environment", width: { ideal: 1920 }, height: { ideal: 1080 } },
  });
  return opening;
}

export function closeCamera(): void {
  clearTimeout(closing);
  closing = setTimeout(() => {
    void opening?.then(
      (stream) => stream.getTracks().forEach((track) => track.stop()),
      () => undefined,
    );
    opening = undefined;
  }, KEEP_OPEN_MS);
}

export async function takePhoto(video: HTMLVideoElement): Promise<File> {
  const canvas = document.createElement("canvas");
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvas.getContext("2d")?.drawImage(video, 0, 0);
  const photo = await new Promise<Blob | null>((resolve) =>
    canvas.toBlob(resolve, "image/jpeg", 0.92),
  );
  if (!photo) throw new Error("The photo didn’t work. Try again.");
  return new File([photo], "photo.jpg", { type: photo.type });
}
