import { request } from "./api";
import { openStore, settled } from "./database";
import { plural } from "./format";
import type { Export, Item } from "./types";

type Permission = { mode: "readwrite" };

export type Folder = FileSystemDirectoryHandle & {
  queryPermission(options: Permission): Promise<PermissionState>;
  requestPermission(options: Permission): Promise<PermissionState>;
};

declare global {
  interface Window {
    showDirectoryPicker?: (options: Permission) => Promise<Folder>;
  }
}

const KEY = "exports";
const READ_WRITE: Permission = { mode: "readwrite" };
const folderStore = () => openStore("folders");

export const canChooseFolder = () => "showDirectoryPicker" in window;

export async function savedFolder(): Promise<Folder | undefined> {
  if (!canChooseFolder()) return undefined;
  return settled((await folderStore()).get(KEY) as IDBRequest<Folder | undefined>);
}

export async function chooseFolder(): Promise<Folder | undefined> {
  const folder = await window.showDirectoryPicker?.(READ_WRITE).catch((error: unknown) => {
    if (error instanceof DOMException && error.name === "AbortError") return undefined;
    throw error;
  });
  if (folder) await settled((await folderStore()).put(folder, KEY));
  return folder;
}

export async function forgetFolder(): Promise<void> {
  await settled((await folderStore()).delete(KEY));
}

export interface Target {
  folder: Folder;
  isAllowed: boolean;
}

export async function prepareFolder(): Promise<Target | undefined> {
  const folder = await savedFolder().catch(() => undefined);
  if (!folder) return undefined;
  const isAllowed =
    (await folder.queryPermission(READ_WRITE)) === "granted" ||
    (await folder.requestPermission(READ_WRITE)) === "granted";
  return { folder, isAllowed };
}

const pad = (number: number) => String(number).padStart(2, "0");

export function fileName({ created_at, item_count }: Export, boxes: Item[]): string {
  const made = new Date(created_at);
  const day = [made.getFullYear(), pad(made.getMonth() + 1), pad(made.getDate())].join("-");
  const time = `${pad(made.getHours())}${pad(made.getMinutes())}${pad(made.getSeconds())}`;
  const [only] = item_count === 1 ? boxes : [];
  const what = only ? `box ${only.number}` : plural(item_count, "box");
  return `ebay-${day}-${time}-${what.replace(" ", "-")}.csv`;
}

async function unusedName(folder: Folder, name: string): Promise<string> {
  const [stem, extension] = [name.slice(0, -4), name.slice(-4)];
  for (let copy = 1; ; copy += 1) {
    const candidate = copy === 1 ? name : `${stem} (${copy})${extension}`;
    const taken = await folder.getFileHandle(candidate).then(
      () => true,
      () => false,
    );
    if (!taken) return candidate;
  }
}

async function writeFile(folder: Folder, name: string, content: Blob): Promise<string> {
  const unused = await unusedName(folder, name);
  const file = await folder.getFileHandle(unused, { create: true });
  const stream = await file.createWritable();
  await stream.write(content);
  await stream.close();
  return unused;
}

export function downloadFile(name: string, content: Blob): void {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(content);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
}

export async function saveExport(file: Export, boxes: Item[], target?: Target): Promise<string> {
  const content = await request(`/exports/${file.id}/file`)
    .then((response) => response.blob())
    .catch(() => undefined);
  if (!content) return "The file didn’t download. Get it from Exports.";
  const name = fileName(file, boxes);
  const written =
    target?.isAllowed && (await writeFile(target.folder, name, content).catch(() => undefined));
  if (written) return `Saved as ${written} in ${target.folder.name}.`;
  downloadFile(name, content);
  return target
    ? `The browser blocked ${target.folder.name}, so ${name} went to your downloads.`
    : `Downloaded ${name}.`;
}
