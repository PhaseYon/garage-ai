"use client";

import { useEffect, useRef, useState } from "react";
import { decodeBarcode } from "@/lib/barcode";
import { canUseLiveCamera } from "@/lib/camera";
import { useAction, useBrowserCheck, useIsPhone } from "@/lib/hooks";
import { Aim, Camera, type Say } from "./camera";
import { Icon } from "./icon";
import type { Condition } from "@/lib/types";
import { ConditionOptions } from "./condition-options";
import { Step } from "./step";
import { Button, Form, inputClass, PhotoButton } from "./ui";

const UNREADABLE: Say = {
  title: "No barcode found",
  hint: "Try again closer and straight on, or type it.",
};

export type ScanMode = "camera" | "typing";

interface BarcodeInputProps {
  mode: ScanMode;
  condition: Condition;
  busy: boolean;
  problem?: Say;
  savedTitle?: string;
  lastCode?: string;
  onModeChange: (mode: ScanMode) => void;
  onConditionChange: (condition: Condition) => void;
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
    <Form
      id="barcode"
      className="px-8 md:px-0"
      onSubmit={() => {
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
    </Form>
  );
}

export function BarcodeInput({
  mode,
  condition,
  busy,
  problem,
  savedTitle,
  lastCode,
  onModeChange,
  onConditionChange,
  onCode,
}: BarcodeInputProps) {
  const decoding = useAction();
  const [trouble, setTrouble] = useState<Say>();
  const [cameraProblem, setCameraProblem] = useState<Say>();
  const isPhone = useIsPhone();
  const liveCamera = useBrowserCheck(canUseLiveCamera);

  const decodePhoto = (photo: File) =>
    decoding.run(async () => {
      setTrouble(undefined);
      const found = await decodeBarcode(photo);
      if (found) onCode(found);
      else setTrouble(UNREADABLE);
    });

  const changeMode = (next: ScanMode) => {
    setTrouble(undefined);
    setCameraProblem(undefined);
    onModeChange(next);
  };

  const say = (hint: string, title = "Scan a box"): Say => {
    if (decoding.busy) return { title: "Reading barcode…" };
    if (busy) return { title: "Adding box…", hint: lastCode && `Barcode ${lastCode}` };
    if (decoding.error) return { title: "Can’t read photos", hint: decoding.error };
    if (trouble) return trouble;
    if (problem) return problem;
    return { title: savedTitle ?? title, hint };
  };

  const typePicker = (
    <label className="flex items-center justify-center gap-3 pb-4 text-soft md:justify-start">
      Type
      <select
        className="min-h-12 cursor-pointer rounded-full bg-fill px-5 text-ink"
        value={condition}
        onChange={(event) => onConditionChange(event.target.value as Condition)}
      >
        <ConditionOptions />
      </select>
    </label>
  );
  const photoButton = (variant: "dot" | "plain") => (
    <PhotoButton
      label={variant === "dot" ? "Photo of\nbarcode" : "Photo of barcode"}
      useCamera
      variant={variant}
      disabled={busy || decoding.busy}
      onPick={decodePhoto}
    />
  );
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
        above={typePicker}
        action={
          <Button variant="dot" type="submit" form="barcode" disabled={busy}>
            {busy ? "Adding…" : "Add box"}
          </Button>
        }
        under={
          isPhone && (
            <Button variant="plain" onClick={() => changeMode("camera")}>
              Use camera
            </Button>
          )
        }
      >
        <BarcodeField onCode={(code) => !busy && onCode(code)} />
      </Step>
    );
  }

  if (liveCamera && !cameraProblem) {
    return (
      <Camera
        say={say(savedTitle ? "Now find the next barcode" : "Point the camera at its barcode")}
        ignore={lastCode}
        above={typePicker}
        under={
          <>
            {photoButton("plain")}
            {typeButton}
          </>
        }
        onCode={onCode}
        onFail={setCameraProblem}
      />
    );
  }

  return (
    <Step
      {...say(
        cameraProblem?.hint ?? `Take a photo of ${savedTitle ? "the next" : "its"} barcode`,
        cameraProblem?.title,
      )}
      above={typePicker}
      view={cameraProblem ? <Icon name="noCamera" large /> : <Aim />}
      action={photoButton("dot")}
      under={
        <>
          {cameraProblem && (
            <Button variant="plain" onClick={() => changeMode("camera")}>
              Try camera again
            </Button>
          )}
          {typeButton}
        </>
      }
    />
  );
}
