"use client";

import { type ReactNode, type RefObject, useEffect, useEffectEvent, useRef, useState } from "react";
import { decodeBarcode } from "@/lib/barcode";
import { closeCamera, openCamera } from "@/lib/camera";
import { Step } from "./step";

const FRAME_MS = 120;
const EMPTY_FRAMES_BEFORE_REPEAT = 5;

export type Say = { title: string; hint?: string };

const BLOCKED: Say = {
  title: "Camera is blocked",
  hint: "Allow the camera in your browser settings, or take a photo of the barcode.",
};
const UNAVAILABLE: Say = {
  title: "Camera didn’t start",
  hint: "Close other apps using the camera, or take a photo of the barcode.",
};
const STARTING: Say = { title: "Starting camera…", hint: "Tap Allow if your browser asks" };

export function useLiveCamera(enabled: boolean, onFail: (problem: Say) => void) {
  const video = useRef<HTMLVideoElement>(null);
  const [live, setLive] = useState(false);
  const fail = useEffectEvent(onFail);

  useEffect(() => {
    if (!enabled) return;
    let stopped = false;
    const start = async () => {
      const stream = await openCamera();
      if (stopped || !video.current) return;
      video.current.srcObject = stream;
      await video.current.play();
      setLive(true);
    };
    start().catch((error: unknown) => {
      if (stopped) return;
      const blocked = error instanceof DOMException && error.name === "NotAllowedError";
      fail(blocked ? BLOCKED : UNAVAILABLE);
    });
    return () => {
      stopped = true;
      closeCamera();
    };
  }, [enabled]);

  return { video, live };
}

export function LiveVideo({
  video,
  live,
  label,
}: {
  video: RefObject<HTMLVideoElement | null>;
  live: boolean;
  label: string;
}) {
  return (
    <video
      ref={video}
      muted
      playsInline
      aria-label={label}
      className={`absolute inset-0 size-full object-cover ${live ? "" : "invisible"}`}
    />
  );
}

export function Aim({ className = "border-line" }: { className?: string }) {
  return (
    <div className={`absolute inset-x-[12%] top-[33%] h-[34%] rounded-lg border-2 ${className}`} />
  );
}

interface CameraProps {
  say: Say;
  ignore?: string;
  above: ReactNode;
  under: ReactNode;
  onCode: (code: string) => void;
  onFail: (problem: Say) => void;
}

export function Camera({ say, ignore, above, under, onCode, onFail }: CameraProps) {
  const { video, live } = useLiveCamera(true, onFail);
  const report = useEffectEvent(onCode);
  const fail = useEffectEvent(onFail);
  const firstIgnored = useEffectEvent(() => ignore);

  useEffect(() => {
    if (!live) return;
    let stopped = false;
    const canvas = document.createElement("canvas");
    const context = canvas.getContext("2d", { willReadFrequently: true });

    const readFrame = () => {
      const source = video.current;
      if (!source?.videoWidth || !context) return undefined;
      canvas.width = source.videoWidth;
      canvas.height = source.videoHeight;
      context.drawImage(source, 0, 0);
      return decodeBarcode(context.getImageData(0, 0, canvas.width, canvas.height));
    };

    const scan = async () => {
      let previous = firstIgnored();
      let emptyFrames = 0;
      while (!stopped) {
        const code = await readFrame();
        if (stopped) return;
        emptyFrames = code ? 0 : emptyFrames + 1;
        if (emptyFrames >= EMPTY_FRAMES_BEFORE_REPEAT) previous = undefined;
        if (code && code !== previous) {
          previous = code;
          report(code);
        }
        await new Promise((resolve) => setTimeout(resolve, FRAME_MS));
      }
    };

    scan().catch(() => {
      if (!stopped) fail(UNAVAILABLE);
    });
    return () => {
      stopped = true;
    };
  }, [live, video]);

  return (
    <Step
      {...(live ? say : STARTING)}
      above={above}
      view={
        <>
          <LiveVideo video={video} live={live} label="Live camera. Point it at the barcode." />
          <Aim className={live ? "border-white" : undefined} />
        </>
      }
      under={under}
    />
  );
}
