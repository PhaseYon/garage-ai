const NAME = "garage-ebay";
const VERSION = 2;

export type StoreName = "folders" | "boxes";

const STORES: StoreName[] = ["folders", "boxes"];

export function settled<T>(request: IDBRequest<T>): Promise<T> {
  return new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

let database: Promise<IDBDatabase> | undefined;

function openDatabase(): Promise<IDBDatabase> {
  const opening = indexedDB.open(NAME, VERSION);
  opening.onupgradeneeded = () => {
    const existing = opening.result.objectStoreNames;
    STORES.filter((name) => !existing.contains(name)).forEach((name) =>
      opening.result.createObjectStore(name),
    );
  };
  return settled(opening).then((opened) => {
    opened.onversionchange = () => opened.close();
    opened.onclose = () => (database = undefined);
    return opened;
  });
}

export async function openStore(name: StoreName): Promise<IDBObjectStore> {
  database ??= openDatabase();
  return (await database).transaction(name, "readwrite").objectStore(name);
}
