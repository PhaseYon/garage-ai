"use client";

import { type RefObject, useEffect, useEffectEvent, useRef, useState } from "react";
import { closeCamera, openCamera, readFlashlight, switchFlashlight } from "@/lib/camera";

export function useLiveCamera(enabled: boolean, onFail: () => void) {
  const video = useRef<HTMLVideoElement>(null);
  const [live, setLive] = useState(false);
  const [flashlight, setFlashlight] = useState<boolean>();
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
      setFlashlight(readFlashlight(stream));
    };
    start().catch(() => {
      if (!stopped) fail();
    });
    return () => {
      stopped = true;
      setLive(false);
      closeCamera();
    };
  }, [enabled]);

  const toggleFlashlight = async () => {
    await switchFlashlight(!flashlight);
    setFlashlight(!flashlight);
  };

  return { video, live, flashlight, toggleFlashlight };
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
      className={`absolute inset-0 size-full object-contain ${live ? "" : "invisible"}`}
    />
  );
}
