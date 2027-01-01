"use client";

import Image from "next/image";
import { type ReactNode, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { canUseLiveCamera, stopCamera, takePhoto } from "@/lib/camera";
import { useAction, useBrowserCheck, useIsPhone } from "@/lib/hooks";
import { LiveVideo, useLiveCamera } from "./camera";
import { Icon } from "./icon";
import { Step } from "./step";
import { Button, PhotoButton } from "./ui";

interface TakePhotoProps {
  title: string;
  hint: string;
  check: string;
  phoneCamera: boolean;
  onPhoneCamera: (on: boolean) => void;
  onDone: (photo: File) => void;
  onAnother?: (photo: File) => void;
  onSkip?: () => void;
  skip?: string;
  children?: ReactNode;
}

export function TakePhoto({
  title,
  hint,
  check,
  phoneCamera,
  onPhoneCamera,
  onDone,
  onAnother,
  onSkip,
  skip = "Skip photo",
  children,
}: TakePhotoProps) {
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
  const photoButton = (label: string, variant: "dot" | "plain") => (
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
    <Step
      title={photo ? check : title}
      hint={shutter.error ?? (photo ? undefined : hint)}
      view={
        <>
          {liveCamera ? (
            <LiveVideo video={video} live={live} label="Live camera. Point it at the box." />
          ) : (
            <Icon name="box" large />
          )}
          {(live || phoneCamera) && !photo && (
            <Button
              variant="plain"
              aria-label="Flashlight"
              aria-pressed={phoneCamera || !!flashlight}
              disabled={shutter.busy}
              className="absolute top-3 right-3 rounded-full bg-white aria-pressed:bg-accent aria-pressed:text-white"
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
      action={
        photo ? (
          <Button variant="dot" onClick={() => onDone(photo.file)}>
            Next
          </Button>
        ) : liveCamera ? (
          <Button
            variant="dot"
            disabled={!live || shutter.busy}
            onClick={() =>
              shutter.run(async () => {
                if (video.current) pick(await takePhoto(video.current));
              })
            }
          >
            {"Take\nphoto"}
          </Button>
        ) : (
          photoButton(isPhone ? "Take\nphoto" : "Upload\nphoto", "dot")
        )
      }
      under={
        !photo ? (
          onSkip && (
            <Button variant="plain" onClick={onSkip}>
              {skip}
            </Button>
          )
        ) : (
          <div className="flex gap-6">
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
        )
      }
    >
      {!photo && children}
    </Step>
  );
}
