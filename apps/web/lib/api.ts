import type { Item } from "./types";

declare global {
  interface Window {
    Clerk?: { session?: { getToken: () => Promise<string | null> } | null };
  }
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly body: unknown,
  ) {
    super(message);
  }
}

const INPUT_ERRORS: Record<string, string> = {
  email: "Enter an email address, like name@example.com.",
  upc: "That barcode doesn’t look right. Check its 12 or 13 digits.",
  item_id: "Item not found.",
  title: "The title can have up to 80 characters.",
  category_id: "Search for a category and pick one from the list.",
  market_price: "Enter the market price as a number, like 24.99.",
  discount_percent: "Enter the discount as a whole number from 0 to 90.",
  final_price: "Enter your own price as a number, like 24.99.",
};

function readableDetail(body: unknown): string {
  const detail = (body as { detail?: string | { loc: (string | number)[] }[] } | null)?.detail;
  if (typeof detail === "string") return detail;
  if (!Array.isArray(detail)) return "The app isn’t responding. Check that it’s running.";
  const errors = detail.map(
    ({ loc }) => INPUT_ERRORS[String(loc.at(-1))] ?? "Check what you typed and try again.",
  );
  return [...new Set(errors)].join(" ");
}

export async function request(path: string, init?: RequestInit): Promise<Response> {
  const token = await window.Clerk?.session?.getToken();
  const headers = new Headers(init?.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`/api${path}`, { ...init, headers }).catch(() => {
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
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export function uploadPhoto(itemId: string, photo: File): Promise<Item> {
  const form = new FormData();
  form.append("file", photo);
  return api<Item>(`/items/${itemId}/photos`, "POST", form);
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong.";
}
