declare global {
  interface MediaTrackCapabilities {
    torch?: boolean | boolean[];
  }
  interface MediaTrackConstraintSet {
    torch?: boolean;
  }
}

const KEEP_OPEN_MS = 1000;

let opening: Promise<MediaStream> | undefined;
let closing: ReturnType<typeof setTimeout> | undefined;

export const canUseLiveCamera = () => window.isSecureContext && !!navigator.mediaDevices;

export async function openCamera(): Promise<MediaStream> {
  clearTimeout(closing);
  const open = await opening?.catch(() => undefined);
  if (open?.active) return open;
  opening = navigator.mediaDevices.getUserMedia({
    video: { facingMode: "environment", width: { ideal: 3840 }, height: { ideal: 2160 } },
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

export function readFlashlight(stream: MediaStream): boolean | undefined {
  const track = stream.getVideoTracks()[0];
  const canSwitch = [track?.getCapabilities?.().torch].flat().includes(true);
  return canSwitch ? !!track?.getSettings().torch : undefined;
}

export async function switchFlashlight(on: boolean): Promise<void> {
  const stream = await openCamera();
  await stream
    .getVideoTracks()[0]
    ?.applyConstraints({ advanced: [{ torch: on }] })
    .catch(() => undefined);
  if (readFlashlight(stream) !== on) throw new Error("The flashlight didn’t work. Try again.");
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
