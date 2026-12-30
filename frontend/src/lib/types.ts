// Hand-written mirrors of backend/models/schemas.py — keep in sync.
export type Mode = "quick" | "ai_background" | "ai_edit";
export type OutFormat = "png" | "jpeg" | "webp";

export interface Me {
  user_id: string;
  email: string;
  name: string;
  role: string;
  credits: number;
  ai_consent: boolean;
}

export interface ProviderReport {
  provider: string;
  model: string;
  ai_used: boolean;
  mode?: string | null;
  notes: string[];
  fallback: boolean;
  identity_score?: number | null;
  copy_provider?: string | null;
  calls: (Record<string, unknown> | null)[];
}

export interface Product {
  id: string;
  name: string;
  category: string;
  brand: string;
  colors: string[];
  hex_colors: string[];
  packaging: string;
  material: string;
  original_price: number | null;
  selling_price: number | null;
  benefits: string[];
  suggested_styles: string[];
  original_url: string;
  cutout_url: string;
  cutout_box?: [number, number, number, number] | null;
  analysis_provider: string;
  created_at: string;
}

export interface Asset {
  id: string;
  campaign_id: string | null;
  product_id: string | null;
  kind: "photo" | "ad" | "banner" | "social" | "copy";
  format: string;
  title: string;
  url: string | null;
  original_url: string | null;
  compare_url: string | null;
  width: number | null;
  height: number | null;
  text: string | null;
  favourite: boolean;
  mode: string | null;
  out_format: string | null;
  params: Record<string, unknown>;
  texts: Record<string, unknown>;
  provider: ProviderReport;
  created_at: string;
}

export interface Campaign {
  id: string;
  title: string;
  type: string;
  status: "draft" | "generating" | "ready" | "failed";
  product_id: string | null;
  product_name: string;
  cover_url: string | null;
  objective: string;
  style: string;
  mode: Mode;
  theme: Record<string, string | undefined>;
  brief: Record<string, unknown>;
  quantities: Record<string, number>;
  texts: AdTexts;
  progress: { done?: number; total?: number };
  step: number;
  error: string | null;
  asset_count: number;
  created_at: string;
  updated_at: string;
}

export interface CampaignDetail extends Campaign {
  assets: Asset[];
}

export interface AdTexts {
  brand?: string | null;
  headline?: string | null;
  tagline?: string | null;
  benefits?: string[];
  original_price?: number | null;
  selling_price?: number | null;
  discount?: number | null;
  currency?: string;
  cta?: string | null;
  website?: string | null;
  badge?: string | null;
  logo_file_id?: string | null;
  font?: "jakarta" | "inter" | "playfair" | null;
  accent_color?: string | null;
  text_color?: string | null;
}

export interface SceneParams {
  background_color?: string | null;
  light_direction?: "front" | "left" | "right" | "top" | "back" | null;
  light_intensity?: number | null;
  product_size?: number | null;
  position?: "left" | "center" | "right" | null;
  offset_x?: number | null;
  offset_y?: number | null;
  shadow?: number | null;
  reflection?: boolean | null;
  blur?: number | null;
  props?: string[] | null;
  float?: boolean | null;
}

export interface CopyResult {
  campaign_id: string;
  provider: string;
  model: string;
  results: Record<string, string[]>;
  asset_ids: Record<string, string>;
}

export interface Dashboard {
  credits: number;
  total_projects: number;
  images_generated: number;
  products: number;
  drafts: number;
}

export interface Packages {
  packages: Record<string, Record<string, number>>;
  image_keys: string[];
  copy_keys: string[];
  credits_per_image: number;
  credits_per_copy: number;
}

export interface Ok {
  ok: boolean;
  id?: string | null;
}
