import { CutoutEditor } from "./CutoutEditor";
import { useRef, useState } from "react";
import { ImagePlus, Loader2, Check, Sparkles, Cpu, Cloud } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Checkbox } from "@/components/ui/checkbox";
import { useProducts, useUploadProducts } from "@/lib/hooks";
import { STYLES, STYLE_NAME } from "@/lib/catalog";
import type { Mode, ProviderReport, SceneParams, AdTexts, Product } from "@/lib/types";
import { cn } from "@/lib/utils";

export function BeforeAfter({ before, after, testid = "before-after", className }: { before: string; after: string; testid?: string; className?: string }) {
  const [pos, setPos] = useState(50);
  return (
    <div className={cn("relative aspect-square select-none overflow-hidden rounded-3xl border border-[#E5E7EB] bg-white shadow-xl shadow-[#7024D6]/10", className)} data-testid={testid}>
      <img src={after} alt="Piqpromo result" className="absolute inset-0 h-full w-full object-cover" />
      <div className="absolute inset-0 overflow-hidden" style={{ clipPath: `inset(0 ${100 - pos}% 0 0)` }}>
        <img src={before} alt="Original phone photo" className="h-full w-full object-cover" />
      </div>
      <div className="pointer-events-none absolute inset-y-0" style={{ left: `${pos}%` }}>
        <div className="h-full w-0.5 -translate-x-1/2 bg-white shadow" />
        <div className="absolute top-1/2 grid h-10 w-10 -translate-x-1/2 -translate-y-1/2 place-items-center rounded-full bg-white text-[#7024D6] shadow-lg">⇆</div>
      </div>
      <span className="absolute left-3 top-3 rounded-full bg-white/90 px-2.5 py-1 text-xs font-semibold">Original</span>
      <span className="absolute right-3 top-3 rounded-full bg-[#7024D6] px-2.5 py-1 text-xs font-semibold text-white">Piqpromo</span>
      <input type="range" min={0} max={100} value={pos} onChange={(e) => setPos(Number(e.target.value))} aria-label="Compare before and after"
        className="absolute inset-0 h-full w-full cursor-ew-resize opacity-0" data-testid={`${testid}-slider`} />
    </div>
  );
}

export function ProviderBadge({ report }: { report?: ProviderReport }) {
  if (!report) return null;
  const p = report.provider || "local";
  const isCf = p.startsWith("cloudflare");
  const isGroq = p.startsWith("groq");
  const cls = isCf ? "bg-orange-50 text-orange-700 border-orange-200" : isGroq ? "bg-red-50 text-red-700 border-red-200" : "bg-emerald-50 text-emerald-700 border-emerald-200";
  const Icon = isCf ? Cloud : isGroq ? Sparkles : Cpu;
  const label = isCf ? (report.mode !== "ai_edit" ? "AI background" : "AI edit") : isGroq ? "AI copy" : "Studio";
  return (
    <span className={cn("inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-semibold", cls)} data-testid="provider-badge">
      <Icon className="h-3 w-3" />{label}{report.fallback ? " · fallback" : ""}
    </span>
  );
}

export function ProductPicker({ value, onChange }: { value: string | null; onChange: (p: Product) => void }) {
  const { data: products } = useProducts();
  const selected = products?.find(p => p.id === value);
  const input = useRef<HTMLInputElement>(null);
  const [drag, setDrag] = useState(false);
  const upload = useUploadProducts((p) => p[0] && onChange(p[0]));
  const send = (list: FileList | null) => {
    if (!list?.length || upload.isPending) return;
    const files = Array.from(list).filter((f) => /image\/(jpeg|png|webp)/.test(f.type));
    const big = files.find((f) => f.size > 10 * 1024 * 1024);
    if (big) return alert(`${big.name} is larger than 10 MB`);
    if (files.length !== list.length) return alert("Choose JPG, PNG or WebP images.");
    if (files.length > 6) return alert("Choose up to 6 photos at once.");
    upload.mutate(files);
  };
  return (
    <div className="space-y-4">
      {selected && <CutoutEditor key={selected.id} product={selected} onChange={onChange} />}
      <div onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); send(e.dataTransfer.files); }} onClick={() => input.current?.click()}
        className={cn("flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-[#E5E7EB] bg-white px-6 py-8 text-center transition-colors hover:border-[#7024D6]/50", drag && "border-[#7024D6] bg-[#F7F5FF]")}
        data-testid="product-dropzone">
        {upload.isPending ? <Loader2 className="h-7 w-7 animate-spin text-[#7024D6]" /> : <ImagePlus className="h-7 w-7 text-[#7024D6]" />}
        <p className="mt-2 text-sm font-semibold">{upload.isPending ? "Connecting and processing photos…" : "Drop product photos or click to upload"}</p>
        <p className="text-xs text-[#64748B]">JPG, PNG (transparent supported) or WebP · up to 10 MB · up to 6 at once</p>
        <input ref={input} disabled={upload.isPending} type="file" accept="image/jpeg,image/png,image/webp" multiple hidden onChange={(e) => { send(e.target.files); e.target.value = ""; }} data-testid="product-file-input" />
      </div>
      {!!products?.length && (
        <div>
          <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-[#64748B]">Your products</p>
          <div className="grid grid-cols-3 gap-2 sm:grid-cols-4">
            {products.slice(0, 12).map((p) => (
              <button key={p.id} type="button" onClick={() => onChange(p)} data-testid={`product-option-${p.id}`}
                className={cn("relative rounded-xl border bg-[#F7F5FF] p-1.5 text-left transition-all hover:border-[#7024D6]/40", value === p.id ? "border-2 border-[#7024D6]" : "border-[#E5E7EB]")}>
                <img src={p.cutout_url} alt={p.name} className="aspect-square w-full object-contain" />
                <p className="mt-1 truncate text-[11px] font-medium">{p.name}</p>
                {value === p.id && <Check className="absolute right-1.5 top-1.5 h-4 w-4 rounded-full bg-[#7024D6] p-0.5 text-white" />}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export function StylePicker({ value, onChange, suggested = [] }: { value: string; onChange: (s: string) => void; suggested?: string[] }) {
  return (
    <div className="grid grid-cols-3 gap-2.5 sm:grid-cols-5" data-testid="style-picker">
      {STYLES.map(([key, name]) => (
        <button key={key} type="button" onClick={() => onChange(key)} data-testid={`style-tile-${key}`}
          className={cn("group relative overflow-hidden rounded-xl border text-left transition-all hover:-translate-y-0.5 hover:shadow-md", value === key ? "border-2 border-[#7024D6] shadow-md shadow-[#7024D6]/10" : "border-[#E5E7EB]")}>
          <img src={`/styles/${key}.jpg`} alt={name} className="aspect-square w-full object-cover" loading="lazy" />
          <p className="truncate px-2 py-1.5 text-[11px] font-semibold">{name}</p>
          {suggested.includes(key) && <span className="absolute left-1.5 top-1.5 rounded-full bg-white/90 px-1.5 py-0.5 text-[9px] font-bold text-[#7024D6]">Suggested</span>}
        </button>
      ))}
    </div>
  );
}

export const MODES: { key: Mode; title: string; desc: string }[] = [
  { key: "quick", title: "Quick Studio", desc: "Use the pictured backdrop and keep your original product." },
  { key: "ai_background", title: "AI Background", desc: "Create a new scene inspired by this style. Keep the product unchanged." },
  { key: "ai_edit", title: "AI Product Edit", desc: "Restyle the template lighting and background while preserving your product and label." },
];

export function ModePicker({ value, onChange, aiAllowed, exclude = [] }: { value: Mode; onChange: (m: Mode) => void; aiAllowed: boolean; exclude?: Mode[] }) {
  return (
    <div className="grid gap-2 sm:grid-cols-3">
      {MODES.filter((m) => !exclude.includes(m.key)).map((m) => (
        <button key={m.key} type="button" disabled={m.key !== "quick" && !aiAllowed} aria-pressed={value === m.key} onClick={() => onChange(m.key)} data-testid={`mode-${m.key}`}
          className={cn("rounded-xl border p-3 text-left transition-all disabled:cursor-not-allowed disabled:opacity-65", value === m.key ? "border-2 border-[#7024D6] bg-[#F7F5FF]" : "border-[#E5E7EB] bg-white hover:border-[#7024D6]/30")}>
          <p className="text-sm font-semibold">{m.title}</p>
          <p className="text-xs text-[#64748B]">{m.desc}</p>
          {m.key !== "quick" && !aiAllowed && <p className="mt-1 text-[11px] font-medium text-amber-700">Enable AI processing to use this option.</p>}
        </button>
      ))}
    </div>
  );
}

function Range({ label, value, min, max, step = 1, onChange, testid }: { label: string; value: number; min: number; max: number; step?: number; onChange: (v: number) => void; testid: string }) {
  return (
    <div>
      <div className="mb-1 flex justify-between text-xs"><Label className="text-xs">{label}</Label><span className="text-[#64748B]">{value}</span></div>
      <input type="range" min={min} max={max} step={step} value={value} onChange={(e) => onChange(Number(e.target.value))} className="w-full accent-[#7024D6]" data-testid={testid} />
    </div>
  );
}

export function SceneControls({ value, onChange }: { value: SceneParams; onChange: (v: SceneParams) => void }) {
  const set = (k: keyof SceneParams, v: unknown) => onChange({ ...value, [k]: v });
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <div>
        <Label className="text-xs">Background colour</Label>
        <div className="mt-1 flex items-center gap-2">
          <input type="color" value={value.background_color || "#F7F5FF"} onChange={(e) => set("background_color", e.target.value.toUpperCase())} className="h-9 w-12 cursor-pointer rounded-lg border border-[#E5E7EB]" data-testid="control-bg-color" />
          <button type="button" className="text-xs text-[#7024D6]" onClick={() => set("background_color", null)} data-testid="control-bg-color-reset">Use style colour</button>
        </div>
      </div>
      <div>
        <Label className="text-xs">Lighting direction</Label>
        <Select value={value.light_direction || "front"} onValueChange={(v) => set("light_direction", v)}>
          <SelectTrigger className="mt-1 w-full" data-testid="control-light-direction"><SelectValue /></SelectTrigger>
          <SelectContent>{["front", "left", "right", "top", "back"].map((d) => <SelectItem key={d} value={d}>{d[0].toUpperCase() + d.slice(1)}</SelectItem>)}</SelectContent>
        </Select>
      </div>
      <Range label="Lighting intensity" value={value.light_intensity ?? 1} min={0.5} max={1.5} step={0.05} onChange={(v) => set("light_intensity", v)} testid="control-light-intensity" />
      <Range label="Product size %" value={value.product_size ?? 62} min={20} max={95} onChange={(v) => set("product_size", v)} testid="control-product-size" />
      <div>
        <Label className="text-xs">Product position</Label>
        <Select value={value.position || "center"} onValueChange={(v) => set("position", v)}>
          <SelectTrigger className="mt-1 w-full" data-testid="control-position"><SelectValue /></SelectTrigger>
          <SelectContent>{["left", "center", "right"].map((d) => <SelectItem key={d} value={d}>{d[0].toUpperCase() + d.slice(1)}</SelectItem>)}</SelectContent>
        </Select>
      </div>
      <Range label="Vertical offset" value={value.offset_y ?? 0} min={-30} max={30} onChange={(v) => set("offset_y", v)} testid="control-offset-y" />
      <Range label="Shadow intensity" value={value.shadow ?? 0.5} min={0} max={1} step={0.05} onChange={(v) => set("shadow", v)} testid="control-shadow" />
      <Range label="Background blur" value={value.blur ?? 0} min={0} max={20} onChange={(v) => set("blur", v)} testid="control-blur" />
      <label className="flex items-center gap-2 text-sm"><Checkbox checked={!!value.reflection} onCheckedChange={(c) => set("reflection", !!c)} data-testid="control-reflection" />Floor reflection</label>
      <label className="flex items-center gap-2 text-sm"><Checkbox checked={value.props?.length !== 0} onCheckedChange={(c) => set("props", c ? null : [])} data-testid="control-props" />Use scene details</label>
    </div>
  );
}

export function AdTextFields({ value, onChange }: { value: AdTexts; onChange: (v: AdTexts) => void }) {
  const set = (k: keyof AdTexts, v: unknown) => onChange({ ...value, [k]: v === "" ? null : v });
  const num = (v: string) => (v === "" ? null : Number(v));
  const field = (k: keyof AdTexts, label: string, ph = "", type = "text") => (
    <div>
      <Label className="text-xs">{label}</Label>
      <Input className="mt-1" type={type} placeholder={ph} value={(value[k] as string | number | null | undefined) ?? ""} data-testid={`ad-field-${k.replace(/_/g, "-")}`}
        onChange={(e) => set(k, type === "number" ? num(e.target.value) : e.target.value)} />
    </div>
  );
  return (
    <div className="grid gap-3 sm:grid-cols-2">
      {field("brand", "Brand name", "e.g. Aurora")}
      {field("headline", "Headline", "Leave empty to generate")}
      {field("tagline", "Tagline", "Leave empty to generate")}
      {field("cta", "Call to action", "Shop now")}
      {field("original_price", "Original price (₹)", "1999", "number")}
      {field("selling_price", "Selling price (₹)", "1499", "number")}
      {field("discount", "Discount %", "auto from prices", "number")}
      {field("website", "Website", "yourbrand.in")}
      <div className="sm:col-span-2">
        <Label className="text-xs">Product benefits (comma separated, only true claims)</Label>
        <Input className="mt-1" value={(value.benefits || []).join(", ")} placeholder="Long-lasting, Cruelty-free" data-testid="ad-field-benefits"
          onChange={(e) => onChange({ ...value, benefits: e.target.value.split(",").map((s) => s.trim()).filter(Boolean) })} />
      </div>
      <div>
        <Label className="text-xs">Font</Label>
        <Select value={value.font || "jakarta"} onValueChange={(v) => set("font", v)}>
          <SelectTrigger className="mt-1 w-full" data-testid="ad-field-font"><SelectValue>{(v) => ({ jakarta: "Plus Jakarta Sans", inter: "Inter", playfair: "Playfair Display" })[v as string]}</SelectValue></SelectTrigger>
          <SelectContent><SelectItem value="jakarta">Plus Jakarta Sans</SelectItem><SelectItem value="inter">Inter</SelectItem><SelectItem value="playfair">Playfair Display</SelectItem></SelectContent>
        </Select>
      </div>
      <div>
        <Label className="text-xs">Accent colour</Label>
        <input type="color" value={value.accent_color || "#7024D6"} onChange={(e) => set("accent_color", e.target.value.toUpperCase())} className="mt-1 block h-9 w-full cursor-pointer rounded-lg border border-[#E5E7EB]" data-testid="ad-field-accent" />
      </div>
    </div>
  );
}

export function StyleBadge({ style }: { style?: unknown }) {
  return <Badge variant="secondary">{STYLE_NAME[String(style)] || "Studio"}</Badge>;
}
