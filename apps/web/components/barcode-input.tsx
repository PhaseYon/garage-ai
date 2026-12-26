"use client";

import { useEffect, useRef, useState } from "react";
import { decodeBarcode } from "@/lib/barcode";
import { useAction, useBrowserCheck, useIsPhone } from "@/lib/hooks";
import { Camera } from "./camera";
import { Icon } from "./icon";
import { Button, ErrorText, Field, inputClass, PhotoButton } from "./ui";

const canUseLiveCamera = () => window.isSecureContext && !!navigator.mediaDevices;

interface BarcodeInputProps {
  busy: boolean;
  cameraOn: boolean;
  lastCode?: string;
  onCameraChange: (on: boolean) => void;
  onCode: (code: string) => void;
}

export function BarcodeInput({
  busy,
  cameraOn,
  lastCode,
  onCameraChange,
  onCode,
}: BarcodeInputProps) {
  const field = useRef<HTMLInputElement>(null);
  const [code, setCode] = useState("");
  const decoding = useAction();
  const [cameraError, setCameraError] = useState<string>();
  const isPhone = useIsPhone();
  const liveCamera = useBrowserCheck(canUseLiveCamera);

  useEffect(() => {
    if (matchMedia("(pointer: fine)").matches) field.current?.focus();
    const catchScannerKeys = (event: KeyboardEvent) => {
      const isTyping = event.target instanceof HTMLInputElement && event.target.type === "text";
      if (/^\d$/.test(event.key) && !isTyping) field.current?.focus();
    };
    document.addEventListener("keydown", catchScannerKeys);
    return () => document.removeEventListener("keydown", catchScannerKeys);
  }, []);

  const decodePhoto = (photo: File) =>
    decoding.run(async () => {
      const found = await decodeBarcode(photo);
      if (!found) throw new Error("No barcode found. Try again closer and straight on, or type it.");
      onCode(found);
    });

  const showCamera = (on: boolean, error?: string) => {
    setCameraError(error);
    onCameraChange(on);
  };

  return (
    <>
      {isPhone && cameraOn && liveCamera && (
        <Camera
          ignore={lastCode}
          onCode={onCode}
          onClose={(error) => showCamera(false, error)}
        />
      )}
      {isPhone && !cameraOn && (
        <>
          {liveCamera && (
            <Button
              variant="primary"
              className="min-h-24 text-lg"
              onClick={() => showCamera(true)}
            >
              <Icon name="scan" />
              Scan with camera
            </Button>
          )}
          <PhotoButton
            label={decoding.busy ? "Reading…" : "Take a photo of the barcode"}
            useCamera
            variant={liveCamera ? "secondary" : "primary"}
            className={liveCamera ? "" : "min-h-24 text-lg"}
            disabled={busy || decoding.busy}
            onPick={decodePhoto}
          />
        </>
      )}
      <ErrorText>{cameraError ?? decoding.error}</ErrorText>
      <form
        className="grid gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          if (busy || !code.trim()) return;
          onCode(code);
          setCode("");
        }}
      >
        <Field
          label={isPhone ? "Or type the barcode" : "Barcode"}
          hint={!isPhone && "Type it, or use a USB scanner. To scan with a camera, open this page on your phone."}
        >
          <input
            ref={field}
            type="text"
            inputMode="numeric"
            autoComplete="off"
            placeholder="12 or 13 digits"
            className={`${inputClass} font-mono`}
            value={code}
            onChange={(event) => setCode(event.target.value)}
          />
        </Field>
        <Button type="submit" variant={isPhone ? "secondary" : "primary"} disabled={busy}>
          Add box
        </Button>
      </form>
    </>
  );
}
