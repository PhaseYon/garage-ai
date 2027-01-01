declare global {
  interface MediaTrackCapabilities {
    torch?: boolean | boolean[];
  }
  interface MediaTrackConstraintSet {
    torch?: boolean;
  }
  interface MediaTrackSupportedConstraints {
    torch?: boolean;
  }
}

const KEEP_OPEN_MS = 1000;
const ANY_BACK_LENS: MediaTrackConstraints = { facingMode: "environment" };

let lens: MediaTrackConstraints | undefined;
let opening: Promise<MediaStream> | undefined;
let closing: ReturnType<typeof setTimeout> | undefined;

export const canUseLiveCamera = () => window.isSecureContext && !!navigator.mediaDevices;

const openLens = (wanted: MediaTrackConstraints) =>
  navigator.mediaDevices.getUserMedia({
    video: { ...wanted, width: { ideal: 3840 }, height: { ideal: 2160 } },
  });

const stopTracks = (stream: MediaStream) => stream.getTracks().forEach((track) => track.stop());

async function openLensWithFlashlight(): Promise<MediaStream> {
  const stream = await openLens(lens ?? ANY_BACK_LENS);
  if (lens || !navigator.mediaDevices.getSupportedConstraints().torch) return stream;
  lens = ANY_BACK_LENS;
  const openId = stream.getVideoTracks()[0]?.getSettings().deviceId;
  const others = (await navigator.mediaDevices.enumerateDevices())
    .filter(({ label, deviceId }) => label.includes("facing back") && deviceId !== openId)
    .reverse();
  if (readFlashlight(stream) !== undefined || !others.length) return stream;
  stopTracks(stream);
  for (const { deviceId } of others) {
    const wanted = { deviceId: { exact: deviceId } };
    const other = await openLens(wanted).catch(() => undefined);
    if (!other) continue;
    if (readFlashlight(other) !== undefined) {
      lens = wanted;
      return other;
    }
    stopTracks(other);
  }
  return openLens(ANY_BACK_LENS);
}

export async function openCamera(): Promise<MediaStream> {
  clearTimeout(closing);
  const open = await opening?.catch(() => undefined);
  if (open?.active) return open;
  opening = openLensWithFlashlight();
  return opening;
}

export function stopCamera(): void {
  clearTimeout(closing);
  void opening?.then(stopTracks, () => undefined);
  opening = undefined;
}

export function closeCamera(): void {
  clearTimeout(closing);
  closing = setTimeout(stopCamera, KEEP_OPEN_MS);
}

export function keepCamera(): () => void {
  clearTimeout(closing);
  return closeCamera;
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
