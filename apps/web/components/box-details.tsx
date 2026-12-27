"use client";

import Image from "next/image";
import { useEffect, useState } from "react";
import type { Box } from "@/lib/boxes";
import { canUseLiveCamera, takePhoto } from "@/lib/camera";
import { useAction, useBrowserCheck, useIsPhone } from "@/lib/hooks";
import type { Condition, Item } from "@/lib/types";
import { LiveVideo, useLiveCamera } from "./camera";
import { ConditionOptions } from "./condition-options";
import { Icon } from "./icon";
import { Step } from "./step";
import { Button, PhotoButton } from "./ui";

export function BoxDetails({ item, onDone }: { item: Item; onDone: (box: Box) => void }) {
  const isPhone = useIsPhone();
  const [condition, setCondition] = useState<Condition>("new");
  const [photo, setPhoto] = useState<{ file: File; url: string }>();
  const [cameraFailed, setCameraFailed] = useState(false);
  const shutter = useAction();
  const liveCamera = useBrowserCheck(canUseLiveCamera) && isPhone && !cameraFailed;
  const { video, live } = useLiveCamera(liveCamera, () => setCameraFailed(true));

  useEffect(() => () => URL.revokeObjectURL(photo?.url ?? ""), [photo]);

  const done = () => onDone({ item, condition, photo: photo?.file });
  const pick = (file: File) => setPhoto({ file, url: URL.createObjectURL(file) });
  const photoButton = (label: string, variant: "dot" | "plain") => (
    <PhotoButton
      label={label}
      useCamera={isPhone}
      variant={variant}
      onPick={pick}
    />
  );

  return (
    <Step
      title={photo ? "Looks good?" : isPhone ? "Photograph the box" : "Add a photo of the box"}
      hint={shutter.error ?? `Barcode ${item.upc}`}
      above={
        <label className="flex items-center justify-center gap-3 pb-4 text-soft md:justify-start">
          Type
          <select
            className="min-h-12 cursor-pointer rounded-full bg-fill px-5 text-ink"
            value={condition}
            onChange={(event) => setCondition(event.target.value as Condition)}
          >
            <ConditionOptions />
          </select>
        </label>
      }
      view={
        <>
          {liveCamera ? (
            <LiveVideo video={video} live={live} label="Live camera. Point it at the box." />
          ) : (
            <Icon name="box" large />
          )}
          {photo && (
            <Image src={photo.url} alt="Photo of the box" fill unoptimized className="bg-fill object-cover md:object-contain" />
          )}
        </>
      }
      action={
        photo ? (
          <Button variant="dot" onClick={done}>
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
          <Button variant="plain" onClick={done}>
            Skip photo
          </Button>
        ) : liveCamera ? (
          <Button variant="plain" onClick={() => setPhoto(undefined)}>
            Retake photo
          </Button>
        ) : (
          photoButton(isPhone ? "Retake photo" : "Change photo", "plain")
        )
      }
    />
  );
}
