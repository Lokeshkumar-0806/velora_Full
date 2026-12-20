import { Camera, Megaphone, PanelsTopLeft, PenLine, LayoutGrid, Rocket } from "lucide-react";

export const STYLES = [
  ["white-studio", "White Studio"], ["modern-luxury", "Modern Luxury"], ["clean-minimal", "Clean Minimal"],
  ["natural-botanicals", "Natural Botanicals"], ["cinematic", "Cinematic"], ["water-splash", "Water Splash"],
  ["floating-product", "Floating Product"], ["pastel-aesthetic", "Pastel Aesthetic"], ["dark-premium", "Dark Premium"],
  ["modern-technology", "Modern Technology"], ["festive-collection", "Festive Collection"], ["marble-studio", "Marble Studio"],
  ["lifestyle", "Lifestyle"], ["fashion-editorial", "Fashion Editorial"], ["custom", "Custom Background"],
] as const;
export const STYLE_NAME: Record<string, string> = Object.fromEntries(STYLES);

export const TOOLS = [
  { key: "photoshoot", to: "/app/photoshoot", icon: Camera, title: "AI Product Photoshoot", desc: "Remove the background and place your product in 15 professional studio styles." },
  { key: "ads", to: "/app/ads", icon: Megaphone, title: "AI Advertisement Studio", desc: "Posters with exact prices, discounts, CTA and your logo — precise typography." },
  { key: "banners", to: "/app/banners", icon: PanelsTopLeft, title: "AI Banner Generator", desc: "Website heroes, Instagram, Facebook, WhatsApp and YouTube sizes from one design." },
  { key: "copy", to: "/app/copywriter", icon: PenLine, title: "AI Marketing Copywriter", desc: "Headlines, captions, hashtags, listings and emails in English, Hindi or Hinglish." },
  { key: "custom", to: "/app/custom-campaign", icon: LayoutGrid, title: "Custom Campaign Builder", desc: "Pick exactly how many photos, posters, banners and captions you need." },
  { key: "full", to: "/app/campaign/new", icon: Rocket, title: "Full Product Campaign", desc: "A guided 9-step builder that creates a consistent, complete campaign." },
] as const;

export const EXAMPLES = [
  { key: "perfume", label: "Perfume", style: "Modern Luxury" },
  { key: "skincare", label: "Skincare", style: "Natural Botanicals" },
  { key: "shoe", label: "Shoes", style: "Floating Product" },
  { key: "headphones", label: "Electronics", style: "Modern Technology" },
  { key: "watch", label: "Watches & jewellery", style: "Dark Premium" },
  { key: "bottle", label: "Bottles", style: "Water Splash" },
] as const;

export const AD_TYPES = [
  ["product-launch", "Product launch"], ["discount-sale", "Discount sale"], ["festival-promotion", "Festival promotion"],
  ["new-arrival", "New arrival"], ["limited-time-offer", "Limited-time offer"], ["product-features", "Product features"],
  ["premium-collection", "Premium collection"], ["brand-awareness", "Brand awareness"], ["clearance-sale", "Clearance sale"],
] as const;

export const PHOTO_FORMATS = [["square", "Square 1:1"], ["portrait", "Portrait 4:5"], ["story", "Story 9:16"], ["landscape", "Landscape 16:9"], ["custom", "Custom"]] as const;
export const BANNER_FORMATS = [
  ["hero-banner", "Website hero 1920×640"], ["promo-banner", "Promo banner 1200×628"], ["instagram-post", "Instagram post"],
  ["instagram-story", "Instagram story"], ["facebook", "Facebook creative"], ["whatsapp-status", "WhatsApp status"],
  ["youtube-thumbnail", "YouTube thumbnail"], ["custom", "Custom size"],
] as const;
export const AD_FORMATS = [["portrait", "Poster 4:5"], ["square", "Square 1:1"], ["story", "Story 9:16"], ["landscape", "Landscape 16:9"]] as const;

export const COPY_TYPES = [
  ["headlines", "Marketing headlines"], ["ad_copy", "Advertisement copy"], ["taglines", "Taglines"], ["instagram_captions", "Instagram captions"],
  ["hashtags", "Hashtags"], ["whatsapp_messages", "WhatsApp messages"], ["product_descriptions", "Product descriptions"],
  ["listing_titles", "E-commerce listing titles"], ["seo_descriptions", "SEO descriptions"], ["emails", "Promotional emails"],
] as const;
export const TONES = ["professional", "luxury", "friendly", "persuasive", "premium", "informative"] as const;
export const LANGUAGES = [["en", "English"], ["hi", "Hindi"], ["hinglish", "Hinglish"]] as const;

export const QTY_LABELS: Record<string, string> = {
  photos: "Product photographs", posters: "Advertisement posters", banners: "Website banners", instagram_posts: "Instagram posts",
  instagram_stories: "Instagram stories", whatsapp: "WhatsApp creatives", captions: "Captions", descriptions: "Product descriptions", hashtags: "Hashtag sets",
};
export const IMAGE_QTY = ["photos", "posters", "banners", "instagram_posts", "instagram_stories", "whatsapp"];
export const COPY_QTY = ["captions", "descriptions", "hashtags"];

export const CATEGORIES = ["Perfume", "Skincare", "Cosmetics", "Shoes", "Apparel", "Electronics", "Jewellery", "Watches", "Bottles", "Food & beverage", "Home decor", "Handmade"];
