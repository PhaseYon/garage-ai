import type { CONDITION_LABELS, STATUS_LABELS } from "./items";

export type Status = keyof typeof STATUS_LABELS;

export type Condition = keyof typeof CONDITION_LABELS;

export type ResearchState =
  | "pending"
  | "waiting"
  | "running"
  | "ready"
  | "low_confidence"
  | "needs_name"
  | "failed";

export interface Comparable {
  title: string;
  url: string;
  source: string;
  total_price: string;
  sold_on: string | null;
  condition: string | null;
  used: boolean;
  reason: string;
}

export interface PriceRun {
  id: string;
  comparables: Comparable[];
  reasoning: string | null;
  market_price: string | null;
}

export interface Item {
  id: string;
  number: number;
  sku: string;
  status: Status;
  research_state: ResearchState;
  research_error: string | null;
  research_at: string | null;
  product_name: string | null;
  title: string | null;
  category: string | null;
  brand: string | null;
  shelf: string | null;
  missing: string[];
  price: string | null;
  payout: string | null;
  sold_price: string | null;
  shipping_cost: string | null;
  shipping_estimate: string | null;
  photos: { id: string; url: string }[];
  export: Omit<Export, "item_count"> | null;
  created_at: string;
  listed_at: string | null;
  sold_at: string | null;
  shipped_at: string | null;
  archived_at: string | null;
}

export interface FullItem extends Item {
  description: string | null;
  category_id: string | null;
  item_type: string | null;
  specifics: Record<string, string | null>;
  condition: Condition;
  weight_pounds: string | null;
  length_inches: string | null;
  width_inches: string | null;
  height_inches: string | null;
  size_source: { url: string; is_exact: boolean } | null;
  market_price: string | null;
  discount_percent: number | null;
  final_price: string | null;
  labels: string[];
  price_runs: PriceRun[];
  retry: FullItem | null;
}

export interface UploadLink {
  id: string;
  url: string;
  fields: Record<string, string>;
}

export interface Category {
  id: string;
  path: string;
}

export interface CategoryDetails {
  path: string;
  required: string[];
  suggestions: Record<string, string[]>;
}

export interface Export {
  id: string;
  batch: number;
  item_count: number;
  starts_at: string | null;
  created_at: string;
}

export type Role = "admin" | "editor" | "viewer";

export interface Member {
  email: string;
  role: Role;
  joined_at: string | null;
}

export interface Garage {
  id: string;
  name: string;
  ships_from: string;
  discount_percent: number;
  monthly_goal: string | null;
}

export interface Me {
  email: string;
  has_logins: boolean;
  starts_garages: boolean;
  goes_live: boolean;
  garages: { role: Role; garage: Garage }[];
}

export interface Invited {
  emailed: boolean | null;
}
