import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Download, Loader2, Pencil, Plus } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { apiPatch, errorMessage } from "@/lib/api";
import { downloadFile, useCampaign } from "@/lib/hooks";
import type { Asset, Campaign } from "@/lib/types";
import { AssetCard, AssetViewer, FeedbackCard } from "@/components/studio/Assets";
import { StatusBadge } from "./Dashboard";

const TABS = [["all", "All Assets"], ["photo", "Product Photos"], ["ad", "Advertisements"], ["social", "Social Media"], ["banner", "Banners"], ["copy", "Marketing Copy"]] as const;
const GEN_MORE: Record<string, string> = { photoshoot: "/app/photoshoot", ad: "/app/ads", banner: "/app/banners", copy: "/app/copywriter", custom: "/app/custom-campaign", full: "/app/campaign/new" };

export default function CampaignResults() {
  const { id } = useParams();
  const nav = useNavigate();
  const qc = useQueryClient();
  const { data: c, isLoading, isError } = useCampaign(id);
  const [tab, setTab] = useState("all");
  const [open, setOpen] = useState<{ a: Asset; m: "view" | "edit" | "compare" } | null>(null);
  const [title, setTitle] = useState<string | null>(null);
  const rename = useMutation({ mutationFn: (t: string) => apiPatch<Campaign>(`/campaigns/${id}`, { title: t }), onSuccess: () => { qc.invalidateQueries({ queryKey: ["campaign", id] }); setTitle(null); toast.success("Renamed"); }, onError: (e) => toast.error(errorMessage(e)) });
  if (isLoading) return <div className="skeleton h-96 rounded-2xl" />;
  if (isError || !c) return <p className="rounded-2xl bg-white p-8 text-sm text-[#64748B]" data-testid="campaign-unavailable">This campaign is unavailable. <Link to="/app/projects" className="text-[#7024D6]">Back to projects</Link></p>;
  const assets = c.assets.filter((a) => tab === "all" || a.kind === tab);
  const imgs = c.assets.filter((a) => a.kind !== "copy");
  const ai = imgs.filter((a) => a.provider.ai_used).length;
  const current = open ? c.assets.find((a) => a.id === open.a.id) || open.a : null;
  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 rounded-2xl border border-[#E5E7EB] bg-white p-5 sm:flex-row sm:items-center">
        {c.cover_url && <img src={c.cover_url} alt="" className="h-20 w-20 rounded-xl bg-[#F7F5FF] object-cover" data-testid="campaign-product-preview" />}
        <div className="min-w-0 flex-1">
          {title !== null ? (
            <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); rename.mutate(title); }}>
              <Input value={title} onChange={(e) => setTitle(e.target.value)} autoFocus data-testid="campaign-rename-input" /><Button type="submit" size="sm" data-testid="campaign-rename-save">Save</Button>
            </form>
          ) : (
            <h1 className="flex items-center gap-2 truncate text-2xl font-bold" data-testid="campaign-title">{c.title}<button onClick={() => setTitle(c.title)} aria-label="Rename" data-testid="campaign-rename"><Pencil className="h-4 w-4 text-[#64748B]" /></button></h1>
          )}
          <div className="mt-1 flex flex-wrap items-center gap-2 text-sm text-[#64748B]">
            <StatusBadge status={c.status} />
            <span>{c.assets.length} assets</span>
            {imgs.length > 0 && <span data-testid="campaign-provider-summary">· {ai} of {imgs.length} images used AI, {imgs.length - ai} local engine</span>}
          </div>
          {c.status === "generating" && (
            <div className="mt-3 flex items-center gap-2 text-sm text-[#7024D6]" data-testid="campaign-progress"><Loader2 className="h-4 w-4 animate-spin" />Generating {c.progress.done ?? 0} / {c.progress.total ?? "…"}</div>
          )}
          {c.error && c.status !== "generating" && <p className="mt-2 text-sm text-amber-700">{c.error}</p>}
        </div>
        <div className="flex flex-wrap gap-2">
          <DropdownMenu>
            <DropdownMenuTrigger render={<Button disabled={!c.assets.length} data-testid="campaign-download-all" />}><Download className="h-4 w-4" />Download All</DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              {(["png", "jpeg", "webp"] as const).map((f) => <DropdownMenuItem key={f} onClick={() => downloadFile(`/campaigns/${c.id}/download?format=${f}`, `${c.title}.zip`)} data-testid={`campaign-zip-${f}`}>ZIP · {f.toUpperCase()}</DropdownMenuItem>)}
            </DropdownMenuContent>
          </DropdownMenu>
          <Button variant="outline" onClick={() => nav(GEN_MORE[c.type] || "/app")} data-testid="campaign-generate-more"><Plus className="h-4 w-4" />Generate More</Button>
        </div>
      </div>
      <Tabs value={tab} onValueChange={(v) => setTab(String(v))}>
        <TabsList className="flex h-auto w-full flex-wrap justify-start">
          {TABS.map(([k, l]) => <TabsTrigger key={k} value={k} data-testid={`results-tab-${k}`}>{l} ({k === "all" ? c.assets.length : c.assets.filter((a) => a.kind === k).length})</TabsTrigger>)}
        </TabsList>
      </Tabs>
      {c.status === "generating" && !c.assets.length ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">{[1, 2, 3].map((i) => <div key={i} className="skeleton aspect-square rounded-2xl" />)}</div>
      ) : assets.length ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4" data-testid="results-grid">
          {assets.map((a) => <AssetCard key={a.id} asset={a} onOpen={(m) => setOpen({ a, m })} />)}
        </div>
      ) : <p className="rounded-2xl bg-white p-8 text-center text-sm text-[#64748B]" data-testid="results-empty">No assets in this tab.</p>}
      {c.status === "ready" && c.assets.length > 0 && <FeedbackCard campaignId={c.id} />}
      <AssetViewer asset={current} mode={open?.m || "view"} onClose={() => setOpen(null)} />
    </div>
  );
}
