"use client";

import { useEffect, useEffectEvent, useRef, useState } from "react";
import { decodeBarcode } from "@/lib/barcode";
import { ErrorText } from "./ui";

const FRAME_MS = 120;
const EMPTY_FRAMES_BEFORE_REPEAT = 5;

export function Camera({ ignore, onCode }: { ignore?: string; onCode: (code: string) => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [error, setError] = useState<string>();
  const report = useEffectEvent(onCode);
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

    scan().catch(() => {
      if (!stopped) setError("The camera isn't available. Allow it in the browser, or type the barcode.");
    });
    return stop;
  }, []);

  return error ? (
    <ErrorText>{error}</ErrorText>
  ) : (
    <video
      ref={video}
      muted
      playsInline
      aria-label="Live camera. Point it at the barcode."
      className="aspect-video w-full rounded-lg bg-black object-cover"
    />
  );
}
