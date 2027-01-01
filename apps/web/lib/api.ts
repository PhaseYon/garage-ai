import { forgetGarage, GARAGE_HEADER, savedGarage } from "./garage";
import type { FullItem, UploadLink } from "./types";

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
  item_id: "Item not found.",
  title: "The title can have up to 80 characters.",
  category_id: "Search for a category and pick one from the list.",
  market_price: "Enter the market price as a number, like 24.99.",
  discount_percent: "Enter the discount as a whole number from 0 to 90.",
  final_price: "Enter your own price as a number, like 24.99.",
  weight_pounds: "Enter the weight in pounds, like 3.5.",
  length_inches: "Enter the length in inches, like 12.",
  width_inches: "Enter the width in inches, like 9.",
  height_inches: "Enter the height in inches, like 6.",
  sold_price: "Enter what it sold for as a number, like 24.99.",
  shipping_cost: "Enter the shipping label’s cost as a number, like 8.25.",
  sold_at: "Pick the day it sold.",
  shelf: "A shelf name can have up to 40 characters.",
  name: "Enter a name, up to 60 characters.",
  ships_from: "Enter a town and state, like Springfield, IL.",
  monthly_goal: "Enter your goal as a number, like 500.",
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
  const garage = headers.get(GARAGE_HEADER) ?? savedGarage();
  if (garage) headers.set(GARAGE_HEADER, garage);
  const response = await fetch(`/api${path}`, { ...init, headers }).catch(() => {
    throw new Error("Can’t reach the app. Check your connection.");
  });
  if (response.status === 403 && garage && path === "/me") {
    forgetGarage();
    return request(path);
  }
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    throw new ApiError(readableDetail(body), body);
  }
  return response;
}

export async function api<T>(
  path: string,
  method = "GET",
  body?: object,
  headers?: Record<string, string>,
): Promise<T> {
  const response = await request(path, {
    method,
    headers: { ...(body && { "Content-Type": "application/json" }), ...headers },
    body: body && JSON.stringify(body),
  });
  return (response.status === 204 ? undefined : await response.json()) as T;
}

export async function upload(photo: Blob, headers?: Record<string, string>): Promise<string> {
  const { id, url, fields } = await api<UploadLink>("/uploads", "POST", undefined, headers);
  const form = new FormData();
  Object.entries(fields).forEach(([name, value]) => form.append(name, value));
  form.append("file", photo);
  const response = await fetch(url, { method: "POST", body: form }).catch(() => null);
  if (!response?.ok) throw new Error("Couldn’t upload the photo. It can be up to 20 MB.");
  return id;
}

export async function uploadPhoto(
  itemId: string,
  photo: Blob,
  headers?: Record<string, string>,
): Promise<FullItem> {
  const upload_id = await upload(photo, headers);
  return api<FullItem>(`/items/${itemId}/photos`, "POST", { upload_id }, headers);
}

export function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong.";
}
