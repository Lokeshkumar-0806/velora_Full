import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { Loader2, Upload, Wand2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { apiPost, apiUpload, errorMessage } from "@/lib/api";
import { newRequestId, useMe } from "@/lib/hooks";
import { AD_FORMATS, AD_TYPES, BANNER_FORMATS, LANGUAGES } from "@/lib/catalog";
import type { AdTexts, CampaignDetail, Mode, Product } from "@/lib/types";
import { AdTextFields, ModePicker, ProductPicker, StylePicker } from "@/components/studio/Shared";
import { Panel } from "./Photoshoot";
import { cn } from "@/lib/utils";

export default function AdStudio({ kind }: { kind: "ad" | "banner" }) {
  const nav = useNavigate();
  const { data: me } = useMe();
  const [product, setProduct] = useState<Product | null>(null);
  const [adType, setAdType] = useState("product-launch");
  const [style, setStyle] = useState(kind === "ad" ? "pastel-aesthetic" : "clean-minimal");
  const [mode, setMode] = useState<Mode>("quick");
  const [language, setLanguage] = useState("en");
  const [objective, setObjective] = useState("");
  const [texts, setTexts] = useState<AdTexts>({ currency: "₹" });
  const [logoUrl, setLogoUrl] = useState<string | null>(null);
  const formatsList = kind === "ad" ? AD_FORMATS : BANNER_FORMATS;
  const [formats, setFormats] = useState<string[]>(kind === "ad" ? ["portrait"] : ["hero-banner", "instagram-post", "instagram-story"]);
  const [custom, setCustom] = useState<[number, number]>([1500, 500]);
  const logo = useMutation({
    mutationFn: (f: File) => { const fd = new FormData(); fd.append("image", f); return apiUpload<{ file_id: string; url: string }>("/logos", fd); },
    onSuccess: (r) => { setTexts((t) => ({ ...t, logo_file_id: r.file_id })); setLogoUrl(r.url); },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const gen = useMutation({
    mutationFn: () => apiPost<CampaignDetail>("/studio/ad", { product_id: product!.id, kind, ad_type: adType, objective: objective || null, language, style, mode: me?.ai_consent ? mode : "quick", texts,
      formats, custom_size: formats.includes("custom") ? custom : null, request_id: newRequestId() }),
    onSuccess: (c) => nav(`/app/campaigns/${c.id}`),
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <div className="space-y-6">
      <div><p className="text-xs font-semibold uppercase tracking-wider text-[#7024D6]">{kind === "ad" ? "Tool 2" : "Tool 3"}</p><h1 className="text-3xl font-bold">{kind === "ad" ? "AI Advertisement Studio" : "AI Banner Generator"}</h1></div>
      <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
        <div className="space-y-6">
          <Panel title="Product (upload, library or previous photos)" step={1}><ProductPicker value={product?.id ?? null} onChange={(p) => { setProduct(p); setTexts((t) => ({ ...t, brand: t.brand || p.brand || null, selling_price: t.selling_price ?? p.selling_price, original_price: t.original_price ?? p.original_price })); }} /></Panel>
          <Panel title="Advertisement type & objective" step={2}>
            <div className="flex flex-wrap gap-2">
              {AD_TYPES.map(([k, l]) => (
                <button key={k} type="button" onClick={() => setAdType(k)} data-testid={`ad-type-${k}`} className={cn("rounded-full border px-3 py-1.5 text-xs font-medium", adType === k ? "border-[#7024D6] bg-[#F3E8FF] text-[#7024D6]" : "border-[#E5E7EB]")}>{l}</button>
              ))}
            </div>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              <div><Label className="text-xs">Marketing objective</Label><Input className="mt-1" value={objective} onChange={(e) => setObjective(e.target.value)} placeholder="e.g. Drive Diwali orders" data-testid="ad-objective" /></div>
              <div><Label className="text-xs">Language</Label>
                <Select value={language} onValueChange={setLanguage}><SelectTrigger className="mt-1 w-full" data-testid="ad-language"><SelectValue>{(v) => LANGUAGES.find(([k]) => k === v)?.[1]}</SelectValue></SelectTrigger>
                  <SelectContent>{LANGUAGES.map(([k, l]) => <SelectItem key={k} value={k}>{l}</SelectItem>)}</SelectContent></Select></div>
            </div>
          </Panel>
          <Panel title="Text, prices & brand" step={3}>
            <p className="mb-3 text-xs text-[#64748B]">Velora never invents prices, discounts or claims — only what you type here is printed. Empty headline/tagline are written for you.</p>
            <AdTextFields value={texts} onChange={setTexts} />
            <div className="mt-4 flex items-center gap-3">
              <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-[#E5E7EB] px-3 py-2 text-sm font-medium hover:bg-[#F7F5FF]" data-testid="ad-logo-upload">
                {logo.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}Brand logo
                <input type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={(e) => e.target.files?.[0] && logo.mutate(e.target.files[0])} />
              </label>
              {logoUrl && <img src={logoUrl} alt="logo" className="h-10 rounded border border-[#E5E7EB] bg-white p-1" data-testid="ad-logo-preview" />}
            </div>
          </Panel>
          <Panel title="Visual style" step={4}><StylePicker product={product} value={style} onChange={setStyle} suggested={product?.suggested_styles} /></Panel>
          <Panel title="Background" step={5}><ModePicker value={me?.ai_consent ? mode : "quick"} onChange={setMode} aiAllowed={!!me?.ai_consent} exclude={["ai_edit"]} /></Panel>
        </div>
        <aside className="lg:sticky lg:top-20 lg:self-start">
          <Panel title="Formats">
            <div className="flex flex-wrap gap-2">
              {formatsList.map(([k, l]) => (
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
            <p className="mt-4 text-sm text-[#64748B]">All formats share one approved design. <span className="font-semibold text-[#111126]">{formats.length} credit{formats.length > 1 ? "s" : ""}</span></p>
            <Button className="mt-3 w-full" size="lg" disabled={!product || gen.isPending} onClick={() => gen.mutate()} data-testid="ad-generate">
              {gen.isPending ? <Loader2 className="h-4 w-4 animate-spin" /> : <Wand2 className="h-4 w-4" />}{gen.isPending ? "Designing…" : kind === "ad" ? "Generate advertisement" : "Generate banners"}
            </Button>
          </Panel>
        </aside>
      </div>
    </div>
  );
}
