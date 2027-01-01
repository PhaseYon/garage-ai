"use client";

import Image from "next/image";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { canUseLiveCamera, stopCamera, takePhoto } from "@/lib/camera";
import { useAction, useBrowserCheck, useIsPhone } from "@/lib/hooks";
import { LiveVideo, useLiveCamera } from "./camera";
import { Icon } from "./icon";
import { ScanStep } from "./scan-step";
import { Button, PhotoButton, type Variant } from "./ui";

export function TakePhoto({
  title,
  hint,
  check,
  phoneCamera,
  onPhoneCamera,
  onDone,
  onAnother,
  children,
}: {
  title: string;
  hint: string;
  check: string;
  phoneCamera: boolean;
  onPhoneCamera: (on: boolean) => void;
  onDone: (photo: File) => void;
  onAnother?: (photo: File) => void;
  children?: ReactNode;
}) {
  const isPhone = useIsPhone();
  const [photo, setPhoto] = useState<{ file: File; url: string }>();
  const [cameraFailed, setCameraFailed] = useState(false);
  const fileInput = useRef<HTMLInputElement>(null);
  const shutter = useAction();
  const liveCamera =
    useBrowserCheck(canUseLiveCamera) && isPhone && !cameraFailed && !phoneCamera;
  const { video, live, flashlight, toggleFlashlight } = useLiveCamera(liveCamera, () =>
    setCameraFailed(true),
  );

  useEffect(() => () => URL.revokeObjectURL(photo?.url ?? ""), [photo]);

  const pick = (file: File) => setPhoto({ file, url: URL.createObjectURL(file) });
  const photoButton = (label: string, variant: Variant) => (
    <PhotoButton
      ref={fileInput}
      label={label}
      useCamera={isPhone}
      variant={variant}
      onPick={pick}
    />
  );
  const openPhoneCamera = () => {
    flushSync(() => onPhoneCamera(true));
    stopCamera();
    fileInput.current?.click();
  };
  const pressFlashlight = () => {
    if (phoneCamera) onPhoneCamera(false);
    else if (flashlight === undefined) openPhoneCamera();
    else void shutter.run(toggleFlashlight);
  };

  return (
    <ScanStep
      title={photo ? check : title}
      hint={shutter.error ?? (photo ? undefined : hint)}
      view={
        <>
          {liveCamera ? (
            <LiveVideo video={video} live={live} label="Live camera. Point it at the box." />
          ) : (
            <Icon name="box" className="size-16 text-line" />
          )}
          {(live || phoneCamera) && !photo && (
            <Button
              variant="icon"
              aria-label="Flashlight"
              aria-pressed={phoneCamera || !!flashlight}
              disabled={shutter.busy}
              className="absolute right-3 bottom-3 bg-white hover:bg-white aria-pressed:bg-accent aria-pressed:text-white"
              onClick={pressFlashlight}
            >
              <Icon name="flashlight" />
            </Button>
          )}
          {photo && (
            <Image src={photo.url} alt="Your photo" fill unoptimized className="bg-fill object-contain" />
          )}
        </>
      }
    >
      {photo ? (
        <Button variant="step" onClick={() => onDone(photo.file)}>
          Next
        </Button>
      ) : liveCamera ? (
        <Button
          variant="shutter"
          disabled={!live || shutter.busy}
          onClick={() =>
            shutter.run(async () => {
              if (video.current) pick(await takePhoto(video.current));
            })
          }
        >
          Take photo
        </Button>
      ) : (
        photoButton(isPhone ? "Take photo" : "Upload a photo", isPhone ? "shutter" : "step")
      )}
      {photo ? (
        <div className="flex gap-4">
          {liveCamera ? (
            <Button variant="plain" onClick={() => setPhoto(undefined)}>
              Retake photo
            </Button>
          ) : (
            photoButton(isPhone ? "Retake photo" : "Change photo", "plain")
          )}
          {onAnother && (
            <Button variant="plain" onClick={() => onAnother(photo.file)}>
              Add another
            </Button>
          )}
        </div>
      ) : (
        children
      )}
    </ScanStep>
  );
}
