export type Status =
  | "scanned"
  | "photographed"
  | "awaiting_approval"
  | "approved"
  | "exported"
  | "listed"
  | "sold"
  | "shipped"
  | "ended"
  | "failed"
  | "archived";

export type ResearchState =
  | "pending"
  | "waiting"
  | "running"
  | "ready"
  | "low_confidence"
  | "needs_name"
  | "failed";

export type Condition = "new" | "open_box" | "used" | "for_parts";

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
  hint: string | null;
  comparables: Comparable[];
  reasoning: string | null;
  market_price: string | null;
  created_at: string;
}

export interface Item {
  id: string;
  sku: string;
  upc: string;
  status: Status;
  research_state: ResearchState;
  research_error: string | null;
  research_at: string | null;
  product_name: string | null;
  title: string | null;
  description: string | null;
  category_id: string | null;
  condition: Condition;
  market_price: string | null;
  discount_percent: number | null;
  final_price: string | null;
  price: string | null;
  payout: string | null;
  export_id: string | null;
  photos: { id: string }[];
  price_runs?: PriceRun[];
  created_at: string;
  updated_at: string;
}

export interface Category {
  id: string;
  path: string;
}

export interface Export {
  id: string;
  item_count: number;
  created_at: string;
}

export interface Preferences {
  discount_percent: number;
}
