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
  labels?: string[];
  id: string;
  sku: string;
  status: Status;
  research_state: ResearchState;
  research_error: string | null;
  research_at: string | null;
  product_name: string | null;
  title: string | null;
  description: string | null;
  category_id: string | null;
  category: string | null;
  brand: string | null;
  item_type: string | null;
  specifics: Record<string, string | null>;
  condition: Condition;
  market_price: string | null;
  discount_percent: number | null;
  final_price: string | null;
  price: string | null;
  payout: string | null;
  photos: { id: string; url: string }[];
  price_runs?: PriceRun[];
  created_at: string;
}

export interface ItemProps {
  item: Item;
  onChange: (item: Item) => void;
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

export interface CategoryRules {
  required: string[];
  suggestions: Record<string, string[]>;
}

export interface Export {
  id: string;
  item_count: number;
  starts_at: string | null;
  created_at: string;
}

export interface Preferences {
  discount_percent: number;
}

export type Role = "admin" | "editor" | "viewer";

export type Member = { email: string; role: Role };
