import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Copy, Download, Heart, Maximize2, MoreHorizontal, RefreshCw, Trash2, SplitSquareHorizontal, Pencil, Star, Loader2, Files } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogTitle } from "@/components/ui/dialog";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { Textarea } from "@/components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Label } from "@/components/ui/label";
import { apiDelete, apiPatch, apiPost, errorMessage } from "@/lib/api";
import { downloadFile } from "@/lib/hooks";
import { STYLES } from "@/lib/catalog";
import type { Asset, AdTexts, SceneParams, Ok } from "@/lib/types";
import { AdTextFields, BeforeAfter, ProviderBadge, SceneControls } from "./Shared";
import { cn } from "@/lib/utils";

function useAssetActions(asset: Asset, campaignId?: string | null) {
  const qc = useQueryClient();
  const refresh = () => { qc.invalidateQueries({ queryKey: ["campaign", campaignId] }); qc.invalidateQueries({ queryKey: ["me"] }); };
  const onError = (e: unknown) => toast.error(errorMessage(e));
  return {
    fav: useMutation({ mutationFn: () => apiPatch<Asset>(`/assets/${asset.id}`, { favourite: !asset.favourite }), onSuccess: refresh, onError }),
    regen: useMutation({ mutationFn: () => apiPost<Asset>(`/assets/${asset.id}/regenerate`), onSuccess: () => { refresh(); toast.success("Regenerated"); }, onError }),
    dup: useMutation({ mutationFn: () => apiPost<Asset>(`/assets/${asset.id}/duplicate`), onSuccess: () => { refresh(); toast.success("Duplicated"); }, onError }),
    del: useMutation({ mutationFn: () => apiDelete<Ok>(`/assets/${asset.id}`), onSuccess: () => { refresh(); toast.success("Deleted"); }, onError }),
    saveText: useMutation({ mutationFn: (text: string) => apiPatch<Asset>(`/assets/${asset.id}`, { text }), onSuccess: () => { refresh(); toast.success("Saved"); }, onError }),
    rerender: useMutation({
      mutationFn: (body: { params: SceneParams; texts?: AdTexts; format?: string; style?: string; replace_background?: boolean; out_format?: string }) => apiPost<Asset>(`/assets/${asset.id}/rerender`, body),
      onSuccess: () => { refresh(); toast.success("Updated"); }, onError,
    }),
  };
}

const ext = (f: string) => (f === "jpeg" ? "jpg" : f);

export function AssetCard({ asset, onOpen }: { asset: Asset; onOpen: (mode: "view" | "edit" | "compare") => void }) {
  const a = useAssetActions(asset, asset.campaign_id);
  const busy = a.regen.isPending || a.rerender.isPending;
  if (asset.kind === "copy") return <CopyCard asset={asset} />;
  return (
    <div className="group overflow-hidden rounded-2xl border border-[#E5E7EB] bg-white transition-all hover:shadow-md" data-testid={`asset-card-${asset.id}`}>
      <button type="button" className="relative block w-full bg-[#F7F5FF]" onClick={() => onOpen("view")} data-testid="asset-open">
        {asset.url && <img src={asset.url} alt={asset.title} className={cn("w-full object-contain", asset.width && asset.height && asset.width / asset.height > 1.6 ? "aspect-[3/1]" : "aspect-square")} loading="lazy" />}
        {busy && <div className="absolute inset-0 grid place-items-center bg-white/70"><Loader2 className="h-6 w-6 animate-spin text-[#7024D6]" /></div>}
        <Maximize2 className="absolute right-2 top-2 h-7 w-7 rounded-lg bg-white/90 p-1.5 opacity-0 transition-opacity group-hover:opacity-100" />
      </button>
      <div className="space-y-2 p-3">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold" data-testid="asset-title">{asset.title}</p>
            <p className="text-xs text-[#64748B]">{asset.width}×{asset.height} · {asset.kind}</p>
          </div>
          <div className="flex items-center gap-0.5">
            <Button variant="ghost" size="icon-sm" onClick={() => a.fav.mutate()} aria-label="Favourite" data-testid="asset-favourite">
              <Heart className={cn("h-4 w-4", asset.favourite && "fill-[#7024D6] text-[#7024D6]")} />
            </Button>
            <DropdownMenu>
              <DropdownMenuTrigger render={<Button variant="ghost" size="icon-sm" aria-label="More actions" data-testid="asset-menu" />}><MoreHorizontal className="h-4 w-4" /></DropdownMenuTrigger>
              <DropdownMenuContent align="end">
                <DropdownMenuItem onClick={() => onOpen("edit")} data-testid="asset-edit"><Pencil className="h-4 w-4" />Edit</DropdownMenuItem>
                <DropdownMenuItem onClick={() => onOpen("compare")} data-testid="asset-compare"><SplitSquareHorizontal className="h-4 w-4" />Compare with original</DropdownMenuItem>
                <DropdownMenuItem onClick={() => a.regen.mutate()} data-testid="asset-regenerate"><RefreshCw className="h-4 w-4" />Regenerate (1 credit)</DropdownMenuItem>
                <DropdownMenuItem onClick={() => a.dup.mutate()} data-testid="asset-duplicate"><Files className="h-4 w-4" />Duplicate</DropdownMenuItem>
                {(["png", "jpeg", "webp"] as const).map((f) => (
                  <DropdownMenuItem key={f} onClick={() => downloadFile(`/assets/${asset.id}/download?format=${f}`, `${asset.title}.${ext(f)}`)} data-testid={`asset-download-${f}`}><Download className="h-4 w-4" />Download {f.toUpperCase()}</DropdownMenuItem>
                ))}
                <DropdownMenuItem variant="destructive" onClick={() => a.del.mutate()} data-testid="asset-delete"><Trash2 className="h-4 w-4" />Delete</DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>
        <ProviderBadge report={asset.provider} />
      </div>
    </div>
  );
}

function CopyCard({ asset }: { asset: Asset }) {
  const a = useAssetActions(asset, asset.campaign_id);
  const [text, setText] = useState(asset.text || "");
  const [editing, setEditing] = useState(false);
  return (
    <div className="rounded-2xl border border-[#E5E7EB] bg-white p-4 sm:col-span-2" data-testid={`copy-card-${asset.id}`}>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm font-semibold">{asset.title}</p>
        <ProviderBadge report={asset.provider} />
      </div>
      {editing ? <Textarea rows={6} value={text} onChange={(e) => setText(e.target.value)} data-testid="copy-edit-text" />
        : <p className="whitespace-pre-line text-sm text-[#334155]" data-testid="copy-text">{asset.text}</p>}
      <div className="mt-3 flex flex-wrap gap-1.5">
        <Button size="sm" variant="outline" onClick={() => { navigator.clipboard.writeText(asset.text || ""); toast.success("Copied"); }} data-testid="copy-copy"><Copy className="h-3.5 w-3.5" />Copy</Button>
        {editing ? <Button size="sm" onClick={() => { a.saveText.mutate(text); setEditing(false); }} data-testid="copy-save">Save</Button>
          : <Button size="sm" variant="outline" onClick={() => { setText(asset.text || ""); setEditing(true); }} data-testid="copy-edit"><Pencil className="h-3.5 w-3.5" />Edit</Button>}
        <Button size="sm" variant="outline" onClick={() => a.regen.mutate()} disabled={a.regen.isPending} data-testid="copy-regenerate"><RefreshCw className={cn("h-3.5 w-3.5", a.regen.isPending && "animate-spin")} />Regenerate</Button>
        <Button size="sm" variant="outline" onClick={() => a.fav.mutate()} data-testid="copy-favourite"><Heart className={cn("h-3.5 w-3.5", asset.favourite && "fill-[#7024D6] text-[#7024D6]")} />Save</Button>
        <Button size="sm" variant="ghost" onClick={() => a.del.mutate()} data-testid="copy-delete"><Trash2 className="h-3.5 w-3.5" /></Button>
      </div>
    </div>
  );
}

const FORMAT_OPTIONS = ["square", "portrait", "story", "landscape", "hero-banner", "promo-banner", "instagram-post", "instagram-story", "facebook", "whatsapp-status", "youtube-thumbnail"];

export function AssetViewer({ asset, mode, onClose }: { asset: Asset | null; mode: "view" | "edit" | "compare"; onClose: () => void }) {
  return (
    <Dialog open={!!asset} onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[92vh] w-[96vw] max-w-6xl overflow-y-auto sm:max-w-6xl" data-testid="asset-viewer">
        <DialogTitle>{asset?.title}</DialogTitle>
        {asset && <ViewerBody key={asset.id + mode} asset={asset} mode={mode} />}
      </DialogContent>
    </Dialog>
  );
}

function ViewerBody({ asset, mode }: { asset: Asset; mode: "view" | "edit" | "compare" }) {
  const a = useAssetActions(asset, asset.campaign_id);
  const [params, setParams] = useState<SceneParams>({
    background_color: (asset.params.background_color as string) ?? null, light_direction: (asset.params.light_direction as SceneParams["light_direction"]) ?? "front",
    light_intensity: (asset.params.light_intensity as number) ?? 1, product_size: (asset.params.product_size as number) ?? 62, position: (asset.params.position as SceneParams["position"]) ?? "center",
    offset_y: (asset.params.offset_y as number) ?? 0, shadow: (asset.params.shadow as number) ?? 0.5, reflection: !!asset.params.reflection, blur: (asset.params.blur as number) ?? 0,
  });
  const [texts, setTexts] = useState<AdTexts>(asset.texts as AdTexts);
  const [format, setFormat] = useState(asset.format);
  const [style, setStyle] = useState<string>("");
  const isAd = asset.kind !== "photo";
  const compareSrc = asset.compare_url || asset.original_url;
  return (
    <div className={cn("grid gap-6", mode === "edit" && "lg:grid-cols-[1fr_380px]")}>
      <div className="space-y-3">
        {mode === "compare" && compareSrc && asset.url ? (
          <BeforeAfter before={compareSrc} after={asset.url} testid="asset-compare-view" className="mx-auto max-w-xl" />
        ) : (
          <div className="relative grid place-items-center rounded-2xl bg-[#F7F5FF] p-2">
            {asset.url && <img src={asset.url} alt={asset.title} className="max-h-[70vh] w-auto rounded-xl object-contain" data-testid="asset-viewer-image" />}
            {a.rerender.isPending && <div className="absolute inset-0 grid place-items-center bg-white/60"><Loader2 className="h-8 w-8 animate-spin text-[#7024D6]" /></div>}
          </div>
        )}
        <div className="flex flex-wrap items-center gap-2 text-xs text-[#64748B]">
          <ProviderBadge report={asset.provider} />
          <span>{asset.provider.model}</span>
          {asset.provider.identity_score != null && <span>· identity score {asset.provider.identity_score}</span>}
          {asset.provider.notes?.map((n) => <span key={n} className="w-full text-amber-700">{n}</span>)}
        </div>
      </div>
      {mode === "edit" && (
        <div className="space-y-5" data-testid="customize-panel">
          <p className="text-xs text-[#64748B]">Changes re-render on our local engine and reuse your existing AI background — no new AI request.</p>
          <SceneControls value={params} onChange={setParams} />
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label className="text-xs">Aspect ratio / size</Label>
              <Select value={format} onValueChange={setFormat}>
                <SelectTrigger className="mt-1 w-full" data-testid="customize-format"><SelectValue /></SelectTrigger>
                <SelectContent>{FORMAT_OPTIONS.map((f) => <SelectItem key={f} value={f}>{f}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <div>
              <Label className="text-xs">Replace background style</Label>
              <Select value={style || "keep"} onValueChange={(v) => setStyle(v === "keep" ? "" : v)}>
                <SelectTrigger className="mt-1 w-full" data-testid="customize-style"><SelectValue>{(v) => (v === "keep" ? "Keep current" : STYLES.find(([k]) => k === v)?.[1])}</SelectValue></SelectTrigger>
                <SelectContent><SelectItem value="keep">Keep current</SelectItem>{STYLES.map(([k, n]) => <SelectItem key={k} value={k}>{n}</SelectItem>)}</SelectContent>
              </Select>
            </div>
          </div>
          {isAd && <AdTextFields value={texts} onChange={setTexts} />}
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => a.rerender.mutate({ params, texts: isAd ? texts : undefined, format, style: style || undefined })} disabled={a.rerender.isPending} data-testid="customize-apply">Apply changes</Button>
            {asset.mode !== "quick" && <Button variant="outline" onClick={() => a.rerender.mutate({ params, texts: isAd ? texts : undefined, format, replace_background: true })} data-testid="customize-new-background">New AI background (1 credit)</Button>}
          </div>
        </div>
      )}
    </div>
  );
}

const PROBLEMS = [["product_accuracy", "Product accuracy"], ["background_quality", "Background quality"], ["product_placement", "Product placement"], ["lighting", "Lighting"], ["shadows", "Shadows"], ["ad_design", "Advertisement design"], ["marketing_copy", "Marketing copy"], ["speed", "Speed"]] as const;

export function FeedbackCard({ campaignId }: { campaignId: string }) {
  const [rating, setRating] = useState(0);
  const [problems, setProblems] = useState<string[]>([]);
  const [sent, setSent] = useState(false);
  const send = useMutation({ mutationFn: () => apiPost<Ok>("/feedback", { campaign_id: campaignId, rating, problems }), onSuccess: () => { setSent(true); toast.success("Thanks for the feedback!"); }, onError: (e) => toast.error(errorMessage(e)) });
  if (sent) return <div className="rounded-2xl border border-[#E5E7EB] bg-white p-5 text-sm" data-testid="feedback-thanks">Thank you — your rating helps us improve Velora.</div>;
  return (
    <div className="rounded-2xl border border-[#E5E7EB] bg-white p-5" data-testid="feedback-card">
      <p className="font-heading font-semibold">How did this generation turn out?</p>
      <div className="mt-2 flex gap-1">
        {[1, 2, 3, 4, 5].map((n) => (
          <button key={n} type="button" onClick={() => setRating(n)} aria-label={`${n} stars`} data-testid={`feedback-star-${n}`}>
            <Star className={cn("h-7 w-7 transition-colors", n <= rating ? "fill-[#7024D6] text-[#7024D6]" : "text-[#CBD5E1]")} />
          </button>
        ))}
      </div>
      {rating > 0 && rating < 5 && (
        <div className="mt-3 flex flex-wrap gap-2">
          {PROBLEMS.map(([k, l]) => (
            <button key={k} type="button" onClick={() => setProblems((p) => (p.includes(k) ? p.filter((x) => x !== k) : [...p, k]))} data-testid={`feedback-problem-${k}`}
              className={cn("rounded-full border px-3 py-1 text-xs font-medium", problems.includes(k) ? "border-[#7024D6] bg-[#F3E8FF] text-[#7024D6]" : "border-[#E5E7EB]")}>{l}</button>
          ))}
        </div>
      )}
      <Button className="mt-4" size="sm" disabled={!rating || send.isPending} onClick={() => send.mutate()} data-testid="feedback-submit">Submit rating</Button>
    </div>
  );
}
