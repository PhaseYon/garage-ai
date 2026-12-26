"use client";

import { useEffect, useRef, useState } from "react";
import { decodeBarcode } from "@/lib/barcode";
import { useAction, useBrowserCheck, useIsPhone } from "@/lib/hooks";
import { Aim, Camera, type Say } from "./camera";
import { Icon } from "./icon";
import { Step } from "./step";
import { Button, inputClass, PhotoButton } from "./ui";

const canUseLiveCamera = () => window.isSecureContext && !!navigator.mediaDevices;

const UNREADABLE: Say = {
  title: "No barcode found",
  hint: "Try again closer and straight on, or type it.",
};

export type ScanMode = "ready" | "camera" | "typing";

interface BarcodeInputProps {
  mode: ScanMode;
  busy: boolean;
  problem?: Say;
  savedTitle?: string;
  lastCode?: string;
  onModeChange: (mode: ScanMode) => void;
  onCode: (code: string) => void;
}

function BarcodeField({ onCode }: { onCode: (code: string) => void }) {
  const field = useRef<HTMLInputElement>(null);
  const [code, setCode] = useState("");

  useEffect(() => {
    field.current?.focus();
    const catchScannerKeys = (event: KeyboardEvent) => {
      if (/^\d$/.test(event.key)) field.current?.focus();
    };
    document.addEventListener("keydown", catchScannerKeys);
    return () => document.removeEventListener("keydown", catchScannerKeys);
  }, []);

  return (
    <form
      id="barcode"
      className="px-8 md:px-0"
      onSubmit={(event) => {
        event.preventDefault();
        if (!code.trim()) return;
        onCode(code);
        setCode("");
      }}
    >
      <input
        ref={field}
        type="text"
        inputMode="numeric"
        autoComplete="off"
        aria-label="Barcode"
        placeholder="12 or 13 digits"
        className={`${inputClass} text-2xl font-light tabular-nums max-md:text-center`}
        value={code}
        onChange={(event) => setCode(event.target.value)}
      />
    </form>
  );
}

export function BarcodeInput({
  mode,
  busy,
  problem,
  savedTitle,
  lastCode,
  onModeChange,
  onCode,
}: BarcodeInputProps) {
  const decoding = useAction();
  const [trouble, setTrouble] = useState<Say>();
  const [cameraFailed, setCameraFailed] = useState(false);
  const isPhone = useIsPhone();
  const liveCamera = useBrowserCheck(canUseLiveCamera);

  const decodePhoto = (photo: File) =>
    decoding.run(async () => {
      setTrouble(undefined);
      const found = await decodeBarcode(photo);
      if (found) onCode(found);
      else setTrouble(UNREADABLE);
    });

  const changeMode = (next: ScanMode, cameraTrouble?: Say) => {
    setTrouble(cameraTrouble);
    setCameraFailed(!!cameraTrouble);
    onModeChange(next);
  };

  const say = (hint: string, title = "Scan a box"): Say => {
    if (decoding.busy) return { title: "Reading barcode…" };
    if (busy) return { title: "Adding box…", hint: lastCode && `Barcode ${lastCode}` };
    if (decoding.error) return { title: "Can’t read photos", hint: decoding.error };
    if (problem) return problem;
    return { title: savedTitle ?? title, hint };
  };

  const photoButton = (variant: "dot" | "plain") => (
    <PhotoButton
      label={variant === "dot" ? "Photo of\nbarcode" : "Photo of barcode"}
      useCamera
      variant={variant}
      disabled={busy || decoding.busy}
      onPick={decodePhoto}
    />
  );
  const openCamera = () => changeMode("camera");
  const typeButton = (
    <Button variant="plain" onClick={() => changeMode("typing")}>
      Type barcode
    </Button>
  );

  if (!isPhone || mode === "typing") {
    return (
      <Step
        {...say(
          isPhone
            ? "Find the numbers under the lines"
            : "Type its barcode or use a USB scanner. To scan with a camera, open this page on your phone.",
          isPhone ? "Type the barcode" : undefined,
        )}
        action={
          <Button variant="dot" type="submit" form="barcode" disabled={busy}>
            {busy ? "Adding…" : "Add box"}
          </Button>
        }
        under={
          isPhone && (
            <Button variant="plain" onClick={() => changeMode("ready")}>
              Stop typing
            </Button>
          )
        }
      >
        <BarcodeField onCode={(code) => !busy && onCode(code)} />
      </Step>
    );
  }

  if (mode === "camera" && liveCamera) {
    return (
      <Camera
        say={say(savedTitle ? "Now find the next barcode" : "Point the camera at its barcode")}
        ignore={lastCode}
        onCode={onCode}
        onClose={(cameraTrouble) => changeMode("ready", cameraTrouble)}
      />
    );
  }

  const readySay = say(
    `${liveCamera ? "Point the camera at" : "Take a photo of"} ${savedTitle ? "the next" : "its"} barcode`,
  );
  const usePhoto = !liveCamera || cameraFailed;

  return (
    <Step
      {...(decoding.busy || busy ? readySay : (trouble ?? readySay))}
      view={cameraFailed ? <Icon name="noCamera" large /> : <Aim />}
      action={
        usePhoto ? (
          photoButton("dot")
        ) : (
          <Button variant="dot" disabled={busy || decoding.busy} onClick={openCamera}>
            {"Open\ncamera"}
          </Button>
        )
      }
      under={
        <>
          {cameraFailed && (
            <Button variant="plain" onClick={openCamera}>
              Try camera again
            </Button>
          )}
          {!usePhoto && photoButton("plain")}
          {typeButton}
        </>
      }
    />
  );
}
