"use client";

import Link from "next/link";
import { useState } from "react";
import { api } from "@/lib/api";
import { saveExport, writableFolder } from "@/lib/exports";
import { useAction } from "@/lib/hooks";
import { plural } from "@/lib/items";
import type { Export } from "@/lib/types";
import { Button, ErrorText, linkClass, StatusText } from "./ui";

export function ExportButton({ count, onExported }: { count: number; onExported: () => void }) {
  const { busy, error, run } = useAction();
  const [result, setResult] = useState<string>();

  const exportItems = () =>
    run(async () => {
      const folder = await writableFolder();
      const created = await api<Export>("/exports", "POST");
      onExported();
      setResult(await saveExport(created, folder));
    });

  return (
    <>
      {count > 0 && (
        <Button variant="primary" disabled={busy} onClick={exportItems}>
          Export {plural(count, "approved item")}
        </Button>
      )}
      <StatusText>
        {result && (
          <>
            {result}{" "}
            <Link href="/exports" className={linkClass}>
              How to upload it
            </Link>
          </>
        )}
      </StatusText>
      <ErrorText>{error}</ErrorText>
    </>
  );
}
