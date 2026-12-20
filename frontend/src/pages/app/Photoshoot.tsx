import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Loader2, Wand2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { apiPatch, apiPost, errorMessage } from "@/lib/api";
import { newRequestId, useMe } from "@/lib/hooks";
import { PHOTO_FORMATS } from "@/lib/catalog";
import type { CampaignDetail, Mode, OutFormat, Product, SceneParams } from "@/lib/types";
import { ModePicker, ProductPicker, SceneControls, StylePicker } from "@/components/studio/Shared";
import { cn } from "@/lib/utils";

export function Panel({ title, step, children, className }: { title: string; step?: number; children: React.ReactNode; className?: string }) {
  return (
    <section className={cn("rounded-2xl border border-[#E5E7EB] bg-white p-5", className)}>
      <h2 className="mb-4 flex items-center gap-2 font-heading text-base font-bold">
        {step && <span className="grid h-6 w-6 place-items-center rounded-full bg-[#F3E8FF] text-xs text-[#7024D6]">{step}</span>}{title}
      </h2>
      {children}
    </section>
  );
}

export function ProductDetails({ product, onSaved }: { product: Product; onSaved?: (p: Product) => void }) {
  const qc = useQueryClient();
  const [f, setF] = useState({ name: product.name, category: product.category, brand: product.brand, colors: product.colors.join(", "), packaging: product.packaging, material: product.material });
  const save = useMutation({
    mutationFn: () => apiPatch<Product>(`/products/${product.id}`, { ...f, colors: f.colors.split(",").map((s) => s.trim()).filter(Boolean) }),
    onSuccess: (p) => { qc.invalidateQueries({ queryKey: ["products"] }); toast.success("Product details saved"); onSaved?.(p); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <div className="grid gap-4 sm:grid-cols-[140px_1fr]">
      <div className="space-y-2">
        <img src={product.original_url} alt="original" className="aspect-square w-full rounded-xl border border-[#E5E7EB] object-cover" data-testid="product-original-preview" />
        <img src={product.cutout_url} alt="cutout" className="aspect-square w-full rounded-xl border border-[#E5E7EB] bg-[repeating-conic-gradient(#F1F5F9_0_25%,#fff_0_50%)] bg-[length:16px_16px] object-contain" data-testid="product-cutout-preview" />
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <p className="text-xs text-[#64748B] sm:col-span-2">
          Suggestions by <span className="font-semibold">{product.analysis_provider === "groq" ? "AI analysis" : "local colour analysis (AI off or unavailable)"}</span>. Edit anything.
        </p>
        {(["name", "category", "brand", "colors", "packaging", "material"] as const).map((k) => (
          <div key={k}><Label className="text-xs capitalize">{k === "name" ? "Product name" : k}</Label>
            <Input className="mt-1" value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} data-testid={`product-field-${k}`} /></div>
        ))}
        <div className="flex items-center gap-1.5 sm:col-span-2">{product.hex_colors.map((c) => <span key={c} className="h-5 w-5 rounded-full border border-[#E5E7EB]" style={{ background: c }} title={c} />)}</div>
        <Button variant="outline" size="sm" className="w-fit" onClick={() => save.mutate()} disabled={save.isPending} data-testid="product-save">Save details</Button>
      </div>
    </div>
  );
}

export default function Photoshoot() {
  const nav = useNavigate();
  const [sp] = useSearchParams();
  const { data: me } = useMe();
  const [product, setProduct] = useState<Product | null>(null);
  const [style, setStyle] = useState(sp.get("style") || "white-studio");
  const [mode, setMode] = useState<Mode>("quick");
  const [prompt, setPrompt] = useState("");
  const [params, setParams] = useState<SceneParams>({});
  const [formats, setFormats] = useState<string[]>(["square"]);
  const [custom, setCustom] = useState<[number, number]>([1200, 1200]);
  const [qty, setQty] = useState(1);
  const [out, setOut] = useState<OutFormat>("png");
  const gen = useMutation({
    mutationFn: () => apiPost<CampaignDetail>("/studio/photoshoot", { product_id: product!.id, style, mode: me?.ai_consent ? mode : "quick", prompt: prompt || null, params, formats, custom_size: formats.includes("custom") ? custom : null, quantity: qty, out_format: out, request_id: newRequestId() }),
    onSuccess: (c) => nav(`/app/campaigns/${c.id}`),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const total = formats.length * qty;
  return (
    <div className="space-y-6">
      <div><p className="text-xs font-semibold uppercase tracking-wider text-[#7024D6]">Tool 1</p><h1 className="text-3xl font-bold">AI Product Photoshoot</h1></div>
      <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
        <div className="space-y-6">
          <Panel title="Upload or choose a product" step={1}><ProductPicker value={product?.id ?? null} onChange={setProduct} /></Panel>
          {product && <Panel title="Confirm product details" step={2}><ProductDetails key={product.id} product={product} onSaved={setProduct} /></Panel>}
          <Panel title="Photography style" step={3}><StylePicker product={product} value={style} onChange={setStyle} suggested={product?.suggested_styles} /></Panel>
          <Panel title="Generation mode" step={4}><ModePicker value={me?.ai_consent ? mode : "quick"} onChange={setMode} aiAllowed={!!me?.ai_consent} /></Panel>
          <Panel title="Customize" step={5}>
            <div className="mb-4">
              <Label className="text-xs">Custom prompt (explicit instructions override the style)</Label>
              <Textarea className="mt-1" rows={2} value={prompt} onChange={(e) => setPrompt(e.target.value)} placeholder="e.g. Minimal soft lilac studio, no props, light from left" data-testid="photoshoot-prompt" />
            </div>
            <SceneControls value={params} onChange={setParams} />
          </Panel>
        </div>
        <aside className="space-y-4 lg:sticky lg:top-20 lg:self-start">
          <Panel title="Output">
            <Label className="text-xs">Formats</Label>
            <div className="mt-1 flex flex-wrap gap-2">
              {PHOTO_FORMATS.map(([k, l]) => (
                <button key={k} type="button" data-testid={`format-${k}`} onClick={() => setFormats((f) => (f.includes(k) ? (f.length > 1 ? f.filter((x) => x !== k) : f) : [...f, k]))}
                  className={cn("rounded-full border px-3 py-1 text-xs font-medium", formats.includes(k) ? "border-[#7024D6] bg-[#F3E8FF] text-[#7024D6]" : "border-[#E5E7EB]")}>{l}</button>
              ))}
            </div>
            {formats.includes("custom") && (
              <div className="mt-3 grid grid-cols-2 gap-2">
                <Input type="number" value={custom[0]} onChange={(e) => setCustom([Number(e.target.value), custom[1]])} data-testid="custom-width" />
                <Input type="number" value={custom[1]} onChange={(e) => setCustom([custom[0], Number(e.target.value)])} data-testid="custom-height" />
              </div>
            )}
            <div className="mt-4 grid grid-cols-2 gap-3">
              <div><Label className="text-xs">Variations</Label>
                <Select value={String(qty)} onValueChange={(v) => setQty(Number(v))}><SelectTrigger className="mt-1 w-full" data-testid="photoshoot-quantity"><SelectValue /></SelectTrigger>
                  <SelectContent>{[1, 2, 3, 4].map((n) => <SelectItem key={n} value={String(n)}>{n}</SelectItem>)}</SelectContent></Select></div>
              <div><Label className="text-xs">File type</Label>
                <Select value={out} onValueChange={(v) => setOut(v as OutFormat)}><SelectTrigger className="mt-1 w-full" data-testid="photoshoot-out-format"><SelectValue /></SelectTrigger>
                  <SelectContent>{["png", "jpeg", "webp"].map((n) => <SelectItem key={n} value={n}>{n.toUpperCase()}</SelectItem>)}</SelectContent></Select></div>
            </div>
            <p className="mt-4 text-sm text-[#64748B]">{total} image{total > 1 ? "s" : ""} · <span className="font-semibold text-[#111126]">{total} credit{total > 1 ? "s" : ""}</span> · {me?.credits ?? "—"} available</p>
            <Button className="mt-3 w-full" size="lg" disabled={!product || gen.isPending} onClick={() => gen.mutate()} data-testid="photoshoot-generate">
              {gen.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Wand2 className="h-4 w-4" />}{gen.isPending ? "Generating…" : "Generate photos"}
            </Button>
            {!product && <p className="mt-2 text-xs text-[#64748B]">Upload or choose a product first.</p>}
          </Panel>
        </aside>
      </div>
    </div>
  );
}
