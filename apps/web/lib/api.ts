import type { Item } from "./types";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly body: unknown,
  ) {
    super(message);
  }
}

interface ValidationIssue {
  loc: (string | number)[];
  msg: string;
}

function readableDetail(body: unknown): string {
  const detail = (body as { detail?: string | ValidationIssue[] } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (!Array.isArray(detail)) return "The API isn't responding. Check that it is running.";
  return detail
    .map(({ loc, msg }) => {
      const field = String(loc.at(-1)).replaceAll("_", " ").replace("upc", "barcode");
      return `${field.charAt(0).toUpperCase()}${field.slice(1)}: ${msg.replace("Value error, ", "")}`;
    })
    .join(". ");
}

export async function request(path: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(`/api${path}`, init).catch(() => {
    throw new Error("Can't reach the app. Check your connection.");
  });
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    throw new ApiError(readableDetail(body), body);
  }
  return response;
}

export async function api<T>(path: string, method = "GET", body?: object): Promise<T> {
  const isForm = body instanceof FormData;
  const response = await request(path, {
    method,
    headers: body && !isForm ? { "Content-Type": "application/json" } : undefined,
    body: isForm ? body : body && JSON.stringify(body),
  });
  return response.json() as Promise<T>;
}

export function uploadPhoto(itemId: string, photo: File): Promise<Item> {
  const form = new FormData();
  form.append("file", photo);
  return api<Item>(`/items/${itemId}/photos`, "POST", form);
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong.";
}
