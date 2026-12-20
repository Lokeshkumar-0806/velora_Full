import { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { Copy, Loader2, PenLine } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { apiPost, errorMessage } from "@/lib/api";
import { COPY_TYPES, LANGUAGES, TONES } from "@/lib/catalog";
import type { CopyResult, Product } from "@/lib/types";
import { ProductPicker } from "@/components/studio/Shared";
import { Panel } from "./Photoshoot";
import { cn } from "@/lib/utils";

export default function Copywriter() {
  const [product, setProduct] = useState<Product | null>(null);
  const [usePhoto, setUsePhoto] = useState(false);
  const [facts, setFacts] = useState({ product_name: "", brand: "", category: "", benefits: "", selling_price: "", offer: "", audience: "" });
  const [types, setTypes] = useState<string[]>(["headlines", "instagram_captions", "hashtags"]);
  const [language, setLanguage] = useState("en");
  const [tone, setTone] = useState("professional");
  const [instructions, setInstructions] = useState("");
  const gen = useMutation({
    mutationFn: () => apiPost<CopyResult>("/studio/copy", {
      product_id: usePhoto ? product?.id ?? null : null, types, language, tone, instructions: instructions || null,
      facts: { ...facts, benefits: facts.benefits.split(",").map((s) => s.trim()).filter(Boolean), selling_price: facts.selling_price ? Number(facts.selling_price) : null },
    }),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const r = gen.data;
  return (
    <div className="space-y-6">
      <div><p className="text-xs font-semibold uppercase tracking-wider text-[#7024D6]">Tool 4</p><h1 className="text-3xl font-bold">AI Marketing Copywriter</h1></div>
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-6">
          <Panel title="Product facts" step={1}>
            <label className="mb-3 flex items-center gap-2 text-sm"><input type="checkbox" checked={usePhoto} onChange={(e) => setUsePhoto(e.target.checked)} className="accent-[#7024D6]" data-testid="copy-use-photo" />Use a product from my library (optional)</label>
            {usePhoto && <div className="mb-4"><ProductPicker value={product?.id ?? null} onChange={setProduct} /></div>}
            <div className="grid gap-3 sm:grid-cols-2">
              {([["product_name", "Product name"], ["brand", "Brand"], ["category", "Category"], ["selling_price", "Price (₹, optional)"], ["offer", "Offer (optional)"], ["audience", "Audience"]] as const).map(([k, l]) => (
                <div key={k}><Label className="text-xs">{l}</Label><Input className="mt-1" value={facts[k]} onChange={(e) => setFacts({ ...facts, [k]: e.target.value })} data-testid={`copy-fact-${k}`} /></div>
              ))}
              <div className="sm:col-span-2"><Label className="text-xs">Benefits (comma separated, true claims only)</Label><Input className="mt-1" value={facts.benefits} onChange={(e) => setFacts({ ...facts, benefits: e.target.value })} data-testid="copy-fact-benefits" /></div>
            </div>
          </Panel>
          <Panel title="What to write" step={2}>
            <div className="flex flex-wrap gap-2">
              {COPY_TYPES.map(([k, l]) => (
                <button key={k} type="button" data-testid={`copy-type-${k}`} onClick={() => setTypes((t) => (t.includes(k) ? t.filter((x) => x !== k) : [...t, k]))}
                  className={cn("rounded-full border px-3 py-1.5 text-xs font-medium", types.includes(k) ? "border-[#7024D6] bg-[#F3E8FF] text-[#7024D6]" : "border-[#E5E7EB]")}>{l}</button>
              ))}
            </div>
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <div><Label className="text-xs">Language</Label><div className="mt-1 flex gap-1.5">{LANGUAGES.map(([k, l]) => <button key={k} type="button" onClick={() => setLanguage(k)} data-testid={`copy-lang-${k}`} className={cn("rounded-lg border px-3 py-1.5 text-xs", language === k ? "border-[#7024D6] bg-[#F3E8FF] text-[#7024D6]" : "border-[#E5E7EB]")}>{l}</button>)}</div></div>
              <div><Label className="text-xs">Tone</Label><div className="mt-1 flex flex-wrap gap-1.5">{TONES.map((t) => <button key={t} type="button" onClick={() => setTone(t)} data-testid={`copy-tone-${t}`} className={cn("rounded-lg border px-2.5 py-1.5 text-xs capitalize", tone === t ? "border-[#7024D6] bg-[#F3E8FF] text-[#7024D6]" : "border-[#E5E7EB]")}>{t}</button>)}</div></div>
            </div>
            <Textarea className="mt-4" rows={2} placeholder="Extra instructions (optional)" value={instructions} onChange={(e) => setInstructions(e.target.value)} data-testid="copy-instructions" />
            <Button className="mt-4 w-full" size="lg" disabled={!types.length || gen.isPending || (!facts.product_name && !(usePhoto && product))} onClick={() => gen.mutate()} data-testid="copy-generate">
              {gen.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <PenLine className="h-4 w-4" />}Write copy · free
            </Button>
          </Panel>
        </div>
        <Panel title="Results" className="lg:sticky lg:top-20 lg:self-start">
          {!r && <p className="rounded-xl bg-[#F7F5FF] p-6 text-sm text-[#64748B]" data-testid="copy-empty">Your copy will appear here. Each result is saved to a project where you can edit and regenerate it.</p>}
          {r && (
            <div className="space-y-4" data-testid="copy-results">
              <p className="text-xs text-[#64748B]">Written by <span className="font-semibold" data-testid="copy-provider">{r.provider === "local" ? "Velora local templates (AI off or unavailable)" : `Groq · ${r.model}`}</span></p>
              {Object.entries(r.results).map(([t, lines]) => (
                <div key={t}>
                  <p className="mb-1 text-xs font-semibold uppercase tracking-wider text-[#7024D6]">{COPY_TYPES.find(([k]) => k === t)?.[1]}</p>
                  {lines.map((l, i) => (
                    <div key={i} className="group mb-2 flex gap-2 rounded-xl border border-[#E5E7EB] p-3 text-sm">
                      <p className="flex-1 whitespace-pre-line">{l}</p>
                      <button type="button" onClick={() => { navigator.clipboard.writeText(l); toast.success("Copied"); }} aria-label="Copy" data-testid={`copy-line-${t}-${i}`}><Copy className="h-4 w-4 text-[#64748B]" /></button>
                    </div>
                  ))}
                </div>
              ))}
              <div className="flex gap-2">
                <Button variant="outline" onClick={() => gen.mutate()} data-testid="copy-regenerate-all">Regenerate</Button>
                <Link to={`/app/campaigns/${r.campaign_id}`} className={buttonVariants()} data-testid="copy-open-project">Edit & save in project</Link>
              </div>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
