"use client";

import { useEffect, useEffectEvent, useRef, useState } from "react";
import { decodeBarcode } from "@/lib/barcode";
import { Step } from "./step";
import { Button } from "./ui";

const FRAME_MS = 120;
const EMPTY_FRAMES_BEFORE_REPEAT = 5;

export type Say = { title: string; hint?: string };

const BLOCKED: Say = {
  title: "Camera is blocked",
  hint: "Allow it in your browser settings, or take a photo of the barcode.",
};
const UNAVAILABLE: Say = {
  title: "Camera didn’t start",
  hint: "Close other apps using it, or take a photo of the barcode.",
};
const STARTING: Say = { title: "Starting camera…", hint: "Tap Allow if your browser asks" };

interface CameraProps {
  say: Say;
  ignore?: string;
  onCode: (code: string) => void;
  onClose: (problem?: Say) => void;
}

export function Aim({ className = "border-line" }: { className?: string }) {
  return (
    <div className={`absolute inset-x-[12%] top-[33%] h-[34%] rounded-lg border-2 ${className}`} />
  );
}

export function Camera({ say, ignore, onCode, onClose }: CameraProps) {
  const video = useRef<HTMLVideoElement>(null);
  const [live, setLive] = useState(false);
  const report = useEffectEvent(onCode);
  const close = useEffectEvent(onClose);
  const firstIgnored = useEffectEvent(() => ignore);

  useEffect(() => {
    let stopped = false;
    let stream: MediaStream | undefined;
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
      stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "environment", width: { ideal: 1280 } },
      });
      if (stopped || !video.current) return stop();
      video.current.srcObject = stream;
      await video.current.play();
      setLive(true);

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

    const stop = () => {
      stopped = true;
      stream?.getTracks().forEach((track) => track.stop());
    };

    scan().catch((error: unknown) => {
      if (stopped) return;
      const blocked = error instanceof DOMException && error.name === "NotAllowedError";
      close(blocked ? BLOCKED : UNAVAILABLE);
    });
    return stop;
  }, []);

  return (
    <Step
      {...(live ? say : STARTING)}
      view={
        <>
          <video
            ref={video}
            muted
            playsInline
            aria-label="Live camera. Point it at the barcode."
            className={`absolute inset-0 size-full object-cover ${live ? "" : "invisible"}`}
          />
          <Aim className={live ? "border-white" : undefined} />
        </>
      }
      action={
        <Button variant="idle" onClick={() => onClose()}>
          {live ? "Close\ncamera" : "Cancel"}
        </Button>
      }
    />
  );
}
