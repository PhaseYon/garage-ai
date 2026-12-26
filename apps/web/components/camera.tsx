"use client";

import { useEffect, useEffectEvent, useRef, useState } from "react";
import { decodeBarcode } from "@/lib/barcode";
import { Button } from "./ui";

const FRAME_MS = 120;
const EMPTY_FRAMES_BEFORE_REPEAT = 5;

const BLOCKED = "Camera access is blocked. Allow it in your browser settings, or take a photo instead.";
const UNAVAILABLE = "The camera didn't start. Close other apps using it, or take a photo instead.";

interface CameraProps {
  ignore?: string;
  onCode: (code: string) => void;
  onClose: (error?: string) => void;
}

export function Camera({ ignore, onCode, onClose }: CameraProps) {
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
    <div className="grid gap-3">
      <div className="relative overflow-hidden rounded-xl bg-black">
        <video
          ref={video}
          muted
          playsInline
          aria-label="Live camera. Point it at the barcode."
          className="aspect-[4/3] w-full object-cover"
        />
        <p
          role="status"
          className="absolute inset-0 grid place-items-center p-6 text-center text-white empty:hidden"
        >
          {!live && "Starting the camera… Tap Allow if your browser asks."}
        </p>
        {live && <div className="absolute inset-x-[10%] inset-y-1/4 rounded-xl border-2 border-white" />}
      </div>
      <Button onClick={() => onClose()}>{live ? "Close camera" : "Cancel"}</Button>
    </div>
  );
}
