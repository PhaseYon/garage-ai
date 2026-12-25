import { request } from "./api";
import type { Export } from "./types";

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

const STORE = "folders";
const KEY = "exports";
const READ_WRITE: Permission = { mode: "readwrite" };

function settled<T>(request: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

async function folderStore(): Promise<IDBObjectStore> {
  const opening = indexedDB.open("garage-ebay", 1);
  opening.onupgradeneeded = () => opening.result.createObjectStore(STORE);
  const database = await settled(opening);
  return database.transaction(STORE, "readwrite").objectStore(STORE);
}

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

export async function writableFolder(): Promise<Folder | undefined> {
  const folder = await savedFolder().catch(() => undefined);
  if (!folder) return undefined;
  const allowed =
    (await folder.queryPermission(READ_WRITE)) === "granted" ||
    (await folder.requestPermission(READ_WRITE)) === "granted";
  return allowed ? folder : undefined;
}

async function writeFile(folder: Folder, name: string, content: Blob): Promise<void> {
  const file = await folder.getFileHandle(name, { create: true });
  const stream = await file.createWritable();
  await stream.write(content);
  await stream.close();
}

function downloadFile(name: string, content: Blob): void {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(content);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
}

export async function saveExport({ id }: Export, folder: Folder | undefined): Promise<string> {
  const response = await request(`/exports/${id}/file`);
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const name = /filename="([^"]+)"/.exec(disposition)?.[1] ?? "ebay-drafts.csv";
  const content = await response.blob();
  if (folder) {
    try {
      await writeFile(folder, name, content);
      return `Saved ${name} to ${folder.name}.`;
    } catch {
      downloadFile(name, content);
      return `Couldn't write to ${folder.name}, so ${name} was downloaded instead.`;
    }
  }
  downloadFile(name, content);
  return `Downloaded ${name}.`;
}
