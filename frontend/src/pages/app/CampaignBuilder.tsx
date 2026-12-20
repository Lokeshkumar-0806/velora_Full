import { useEffect, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowLeft, ArrowRight, Loader2, Minus, Plus, Rocket, Save } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { apiGet, apiPatch, apiPost, errorMessage } from "@/lib/api";
import { useCampaign, useMe, useProducts } from "@/lib/hooks";
import { AD_TYPES, COPY_QTY, IMAGE_QTY, LANGUAGES, QTY_LABELS, STYLE_NAME, TONES } from "@/lib/catalog";
import type { AdTexts, Campaign, Mode, Packages, Product } from "@/lib/types";
import { AdTextFields, ModePicker, ProductPicker, StylePicker } from "@/components/studio/Shared";
import { Panel, ProductDetails } from "./Photoshoot";
import { cn } from "@/lib/utils";

export function QuantityPicker({ value, onChange }: { value: Record<string, number>; onChange: (v: Record<string, number>) => void }) {
  const set = (k: string, d: number) => onChange({ ...value, [k]: Math.max(0, Math.min(10, (value[k] || 0) + d)) });
  const images = IMAGE_QTY.reduce((s, k) => s + (value[k] || 0), 0);
  const copy = COPY_QTY.reduce((s, k) => s + (value[k] || 0), 0);
  return (
    <div>
      <div className="grid gap-2 sm:grid-cols-2">
        {[...IMAGE_QTY, ...COPY_QTY].map((k) => (
          <div key={k} className="flex items-center justify-between rounded-xl border border-[#E5E7EB] bg-white px-3 py-2">
            <div><p className="text-sm font-medium">{QTY_LABELS[k]}</p><p className="text-[11px] text-[#64748B]">{IMAGE_QTY.includes(k) ? "1 credit each" : "free"}</p></div>
            <div className="flex items-center gap-2">
              <Button variant="outline" size="icon-sm" onClick={() => set(k, -1)} aria-label={`less ${k}`} data-testid={`qty-minus-${k}`}><Minus className="h-3.5 w-3.5" /></Button>
              <span className="w-5 text-center font-semibold" data-testid={`qty-value-${k}`}>{value[k] || 0}</span>
              <Button variant="outline" size="icon-sm" onClick={() => set(k, 1)} aria-label={`more ${k}`} data-testid={`qty-plus-${k}`}><Plus className="h-3.5 w-3.5" /></Button>
            </div>
          </div>
        ))}
      </div>
      <div className="mt-4 flex flex-wrap gap-4 rounded-xl bg-[#F7F5FF] p-4 text-sm">
        <span>Total deliverables: <b data-testid="qty-total">{images + copy}</b></span>
        <span>Expected credits: <b data-testid="qty-credits">{images}</b></span>
      </div>
    </div>
  );
}

const STEPS = ["Product", "Confirm details", "Objective", "Theme & brand", "Campaign brief", "Package", "Review", "Generate", "Results"];

/** Full Product Campaign (9 steps) and Custom Campaign (quantities only) share one draft-backed builder. */
export default function CampaignBuilder({ custom = false }: { custom?: boolean }) {
  const { id: routeId } = useParams();
  const [sp] = useSearchParams();
  const nav = useNavigate();
  const qc = useQueryClient();
  const { data: me } = useMe();
  const { data: products } = useProducts();
  const [id, setId] = useState<string | undefined>(routeId && routeId !== "new" ? routeId : sp.get("id") || undefined);
  const { data: camp } = useCampaign(id);
  const pk = useQuery({ queryKey: ["packages"], queryFn: () => apiGet<Packages>("/campaign-packages") });
  const [step, setStep] = useState(1);
  const [d, setD] = useState<Partial<Campaign>>({ title: custom ? "Custom campaign" : "Full product campaign", style: "white-studio", mode: "quick", objective: "product-launch", theme: { tone: "premium", language: "en" }, quantities: { photos: 2, posters: 1, instagram_posts: 1, captions: 2, hashtags: 1 }, texts: {} });
  const [loaded, setLoaded] = useState(false);
  useEffect(() => {
    if (camp && !loaded) { setD(camp); setStep(custom ? 1 : Math.min(camp.step || 1, 7)); setLoaded(true); }
    if (camp?.status === "generating" || camp?.status === "ready") if (step >= 8 || custom) nav(`/app/campaigns/${camp.id}`);
  }, [camp, loaded, custom, step, nav]);
  const product: Product | undefined = products?.find((p) => p.id === d.product_id);

  const save = useMutation({
    mutationFn: async (extra: Partial<Campaign> = {}) => {
      let cid = id;
      if (!cid) {
        const c = await apiPost<Campaign>("/campaigns", { title: d.title, type: custom ? "custom" : "full", product_id: d.product_id ?? null });
        cid = c.id; setLoaded(true); setId(c.id);
      }
      const body = { title: d.title, product_id: d.product_id, objective: d.objective, style: d.style, mode: me?.ai_consent ? d.mode : "quick", theme: d.theme, brief: d.brief, quantities: d.quantities, texts: d.texts, step, ...extra };
      return apiPatch<Campaign>(`/campaigns/${cid}`, body);
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["campaigns"] }),
    onError: (e) => toast.error(errorMessage(e)),
  });
  const brief = useMutation({
    mutationFn: async () => { const c = await save.mutateAsync({}); return apiPost<Campaign>(`/campaigns/${c.id}/brief`); },
    onSuccess: (c) => setD((x) => ({ ...x, brief: c.brief })), onError: (e) => toast.error(errorMessage(e)),
  });
  const generate = useMutation({
    mutationFn: async () => { const c = await save.mutateAsync({ step: 8 }); return apiPost<Campaign>(`/campaigns/${c.id}/generate`); },
    onSuccess: (c) => { qc.invalidateQueries({ queryKey: ["me"] }); nav(`/app/campaigns/${c.id}`); }, onError: (e) => toast.error(errorMessage(e)),
  });
  const theme = d.theme || {};
  const setTheme = (k: string, v: string) => setD({ ...d, theme: { ...theme, [k]: v } });
  const next = () => { const s = Math.min(8, step + 1); setStep(s); save.mutate({ step: s }); if (s === 5 && !d.brief?.key_message) brief.mutate(); };
  const canNext = step !== 1 || !!d.product_id;
  const b = (d.brief || {}) as Record<string, unknown>;

  const qtyPanel = (
    <>
      <div className="mb-4 flex flex-wrap gap-2">
        {Object.entries(pk.data?.packages || {}).map(([name, q]) => (
          <button key={name} type="button" onClick={() => setD({ ...d, quantities: q })} className="rounded-full border border-[#E5E7EB] px-3 py-1.5 text-xs font-semibold capitalize hover:border-[#7024D6]" data-testid={`package-${name}`}>{name} package</button>
        ))}
      </div>
      <QuantityPicker value={d.quantities || {}} onChange={(q) => setD({ ...d, quantities: q })} />
    </>
  );

  if (custom) {
    return (
      <div className="space-y-6">
        <div><p className="text-xs font-semibold uppercase tracking-wider text-[#7024D6]">Tool 5</p><h1 className="text-3xl font-bold">Custom Campaign Builder</h1></div>
        <div className="grid gap-6 lg:grid-cols-2">
          <Panel title="Product" step={1}><ProductPicker value={d.product_id ?? null} onChange={(p) => setD({ ...d, product_id: p.id, title: `${p.name} — Custom campaign` })} /></Panel>
          <div className="space-y-6">
            <Panel title="Choose quantities" step={2}>{qtyPanel}</Panel>
            <Panel title="Style" step={3}><StylePicker product={product} value={d.style || "white-studio"} onChange={(s) => setD({ ...d, style: s })} suggested={product?.suggested_styles} />
              <div className="mt-4"><ModePicker value={me?.ai_consent ? d.mode as Mode : "quick"} onChange={(m) => setD({ ...d, mode: m })} aiAllowed={!!me?.ai_consent} /></div></Panel>
            <div className="flex gap-2">
              <Button variant="outline" onClick={() => save.mutate({})} disabled={!d.product_id} data-testid="custom-save-draft"><Save className="h-4 w-4" />Save draft</Button>
              <Button className="flex-1" size="lg" disabled={!d.product_id || generate.isPending} onClick={() => generate.mutate()} data-testid="custom-generate">{generate.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Rocket className="h-4 w-4" />}Generate selected assets</Button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><p className="text-xs font-semibold uppercase tracking-wider text-[#7024D6]">Tool 6 · Step {step} of 9</p><h1 className="text-3xl font-bold">Full Product Campaign</h1></div>
        <Input className="max-w-xs" value={d.title || ""} onChange={(e) => setD({ ...d, title: e.target.value })} data-testid="wizard-title" />
      </div>
      <ol className="flex gap-1.5 overflow-x-auto pb-1" data-testid="wizard-steps">
        {STEPS.map((s, i) => (
          <li key={s} className={cn("shrink-0 rounded-full px-3 py-1 text-xs font-medium", i + 1 === step ? "bg-[#7024D6] text-white" : i + 1 < step ? "bg-[#F3E8FF] text-[#7024D6]" : "bg-white text-[#64748B]")}>{i + 1}. {s}</li>
        ))}
      </ol>
      <div className="rounded-2xl border border-[#E5E7EB] bg-white p-5 sm:p-6" data-testid={`wizard-step-${step}`}>
        {step === 1 && <ProductPicker value={d.product_id ?? null} onChange={(p) => setD({ ...d, product_id: p.id, title: d.title === "Full product campaign" ? `${p.name} campaign` : d.title })} />}
        {step === 2 && (product ? <ProductDetails product={product} /> : <p className="text-sm text-[#64748B]">Select a product first.</p>)}
        {step === 3 && (
          <div className="flex flex-wrap gap-2">
            {AD_TYPES.map(([k, l]) => <button key={k} type="button" onClick={() => setD({ ...d, objective: k })} data-testid={`objective-${k}`} className={cn("rounded-xl border px-4 py-3 text-sm font-medium", d.objective === k ? "border-2 border-[#7024D6] bg-[#F7F5FF]" : "border-[#E5E7EB]")}>{l}</button>)}
          </div>
        )}
        {step === 4 && (
          <div className="space-y-5">
            <StylePicker product={product} value={d.style || "white-studio"} onChange={(s) => setD({ ...d, style: s })} suggested={product?.suggested_styles} />
            <ModePicker value={me?.ai_consent ? d.mode as Mode : "quick"} onChange={(m) => setD({ ...d, mode: m })} aiAllowed={!!me?.ai_consent} />
            <div className="grid gap-3 sm:grid-cols-3">
              <div><Label className="text-xs">Audience</Label><Input className="mt-1" value={theme.audience || ""} onChange={(e) => setTheme("audience", e.target.value)} placeholder="e.g. young professionals" data-testid="wizard-audience" /></div>
              <div><Label className="text-xs">Tone</Label><select className="mt-1 h-9 w-full rounded-lg border border-[#E5E7EB] px-2 text-sm capitalize" value={theme.tone} onChange={(e) => setTheme("tone", e.target.value)} data-testid="wizard-tone">{TONES.map((t) => <option key={t}>{t}</option>)}</select></div>
              <div><Label className="text-xs">Language</Label><select className="mt-1 h-9 w-full rounded-lg border border-[#E5E7EB] px-2 text-sm" value={theme.language} onChange={(e) => setTheme("language", e.target.value)} data-testid="wizard-language">{LANGUAGES.map(([k, l]) => <option key={k} value={k}>{l}</option>)}</select></div>
              <div className="sm:col-span-3"><Label className="text-xs">Creative direction (optional, overrides style defaults)</Label><Input className="mt-1" value={theme.prompt || ""} onChange={(e) => setTheme("prompt", e.target.value)} placeholder="e.g. soft lilac studio, no props" data-testid="wizard-prompt" /></div>
            </div>
            <AdTextFields value={(d.texts || {}) as AdTexts} onChange={(t) => setD({ ...d, texts: t })} />
          </div>
        )}
        {step === 5 && (
          <div className="space-y-3">
            {brief.isPending && <p className="flex items-center gap-2 text-sm"><Loader2 className="h-4 w-4 animate-spin" />Writing your campaign brief…</p>}
            {(["key_message", "tagline", "summary", "audience", "visual_direction"] as const).map((k) => (
              <div key={k}><Label className="text-xs capitalize">{k.replace("_", " ")}</Label>
                <Textarea className="mt-1" rows={k === "summary" ? 3 : 1} value={String(b[k] ?? "")} onChange={(e) => setD({ ...d, brief: { ...b, [k]: e.target.value } })} data-testid={`brief-${k}`} /></div>
            ))}
            <div className="flex items-center gap-3"><Button variant="outline" size="sm" onClick={() => brief.mutate()} disabled={brief.isPending} data-testid="brief-regenerate">Regenerate brief</Button>
              {!!b.provider && <span className="text-xs text-[#64748B]">Written by {b.provider === "local" ? "local templates" : "AI"}</span>}</div>
          </div>
        )}
        {step === 6 && qtyPanel}
        {step === 7 && (
          <div className="grid gap-4 sm:grid-cols-2" data-testid="wizard-review">
            <div className="space-y-1 text-sm"><p><b>Product:</b> {product?.name}</p><p><b>Objective:</b> {AD_TYPES.find(([k]) => k === d.objective)?.[1]}</p><p><b>Style:</b> {STYLE_NAME[d.style || ""]}</p><p><b>Mode:</b> {d.mode}{d.mode !== "quick" && !me?.ai_consent ? " (AI off — local fallback)" : ""}</p><p><b>Headline:</b> {String(b.key_message || d.texts?.headline || "auto")}</p></div>
            <div className="space-y-1 text-sm">{Object.entries(d.quantities || {}).filter(([, v]) => v > 0).map(([k, v]) => <p key={k}>{QTY_LABELS[k]}: <b>{v}</b></p>)}
              <p className="pt-2">Credits needed: <b data-testid="review-credits">{IMAGE_QTY.reduce((s, k) => s + (d.quantities?.[k] || 0), 0)}</b> · available {me?.credits}</p></div>
          </div>
        )}
        {step === 8 && (
          <div className="py-6 text-center">
            <Rocket className="mx-auto h-10 w-10 text-[#7024D6]" />
            <p className="mt-3 font-heading text-lg font-bold">Ready to generate your campaign</p>
            <p className="text-sm text-[#64748B]">One background and style is reused across every format for a consistent look.</p>
            <Button size="lg" className="mt-5" onClick={() => generate.mutate()} disabled={generate.isPending} data-testid="wizard-generate">{generate.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Rocket className="h-4 w-4" />}Generate campaign</Button>
          </div>
        )}
      </div>
      <div className="flex justify-between">
        <Button variant="outline" onClick={() => setStep(Math.max(1, step - 1))} disabled={step === 1} data-testid="wizard-back"><ArrowLeft className="h-4 w-4" />Back</Button>
        <div className="flex gap-2">
          <Button variant="ghost" onClick={() => save.mutate({}, { onSuccess: () => toast.success("Draft saved") })} disabled={!d.product_id} data-testid="wizard-save-draft"><Save className="h-4 w-4" />Save draft</Button>
          {step < 8 && <Button onClick={next} disabled={!canNext} data-testid="wizard-next">Next<ArrowRight className="h-4 w-4" /></Button>}
        </div>
      </div>
    </div>
  );
}
