import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Copy, Play, Trash2, Rocket, Download } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import { apiDelete, apiPost, errorMessage } from "@/lib/api";
import { downloadFile, useCampaigns, useProducts } from "@/lib/hooks";
import type { Campaign, Ok } from "@/lib/types";
import { ProductPicker } from "@/components/studio/Shared";
import { ProductDetails } from "./Photoshoot";
import { StatusBadge } from "./Dashboard";
import { useState } from "react";

export function Projects() {
  const { data, isLoading } = useCampaigns();
  const qc = useQueryClient();
  const nav = useNavigate();
  const onError = (e: unknown) => toast.error(errorMessage(e));
  const dup = useMutation({ mutationFn: (id: string) => apiPost<Campaign>(`/campaigns/${id}/duplicate`), onSuccess: () => { qc.invalidateQueries({ queryKey: ["campaigns"] }); toast.success("Duplicated as draft"); }, onError });
  const del = useMutation({ mutationFn: (id: string) => apiDelete<Ok>(`/campaigns/${id}`), onSuccess: () => { qc.invalidateQueries({ queryKey: ["campaigns"] }); toast.success("Project deleted"); }, onError });
  const resume = (c: Campaign) => nav(c.status === "draft" ? (c.type === "custom" ? `/app/custom-campaign?id=${c.id}` : c.type === "full" ? `/app/campaign/${c.id}` : `/app/campaigns/${c.id}`) : `/app/campaigns/${c.id}`);
  return (
    <div className="space-y-6">
      <div className="flex items-end justify-between"><h1 className="text-3xl font-bold">Projects</h1><Link to="/app/campaign/new" className={buttonVariants()} data-testid="projects-create"><Rocket className="h-4 w-4" />Create project</Link></div>
      {isLoading ? <div className="skeleton h-40 rounded-2xl" /> : !data?.length ? <p className="rounded-2xl bg-white p-8 text-sm text-[#64748B]" data-testid="projects-empty">No projects yet.</p> : (
        <div className="overflow-hidden rounded-2xl border border-[#E5E7EB] bg-white">
          {data.map((c) => (
            <div key={c.id} className="flex flex-wrap items-center gap-4 border-b border-[#E5E7EB] p-4 last:border-0" data-testid={`project-row-${c.id}`}>
              <div className="h-14 w-14 overflow-hidden rounded-xl bg-[#F7F5FF]">{c.cover_url && <img src={c.cover_url} alt="" className="h-full w-full object-cover" />}</div>
              <div className="min-w-0 flex-1"><p className="truncate font-semibold">{c.title}</p><div className="flex gap-2 text-xs text-[#64748B]"><StatusBadge status={c.status} /><span className="capitalize">{c.type}</span><span>{c.asset_count} assets</span><span>{new Date(c.updated_at).toLocaleDateString()}</span></div></div>
              <div className="flex gap-1">
                <Button size="sm" variant="outline" onClick={() => resume(c)} data-testid="project-open"><Play className="h-3.5 w-3.5" />{c.status === "draft" ? "Resume" : "Open"}</Button>
                {c.asset_count > 0 && <Button size="icon-sm" variant="ghost" onClick={() => downloadFile(`/campaigns/${c.id}/download?format=png`, `${c.title}.zip`)} aria-label="Download" data-testid="project-download"><Download className="h-4 w-4" /></Button>}
                <Button size="icon-sm" variant="ghost" onClick={() => dup.mutate(c.id)} aria-label="Duplicate" data-testid="project-duplicate"><Copy className="h-4 w-4" /></Button>
                <Button size="icon-sm" variant="ghost" onClick={() => confirm("Delete this project and its assets?") && del.mutate(c.id)} aria-label="Delete" data-testid="project-delete"><Trash2 className="h-4 w-4" /></Button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function Products() {
  const { data } = useProducts();
  const [sel, setSel] = useState<string | null>(null);
  const qc = useQueryClient();
  const del = useMutation({ mutationFn: (id: string) => apiDelete<Ok>(`/products/${id}`), onSuccess: () => { setSel(null); qc.invalidateQueries({ queryKey: ["products"] }); toast.success("Product removed"); }, onError: (e) => toast.error(errorMessage(e)) });
  const p = data?.find((x) => x.id === sel);
  return (
    <div className="space-y-6">
      <h1 className="text-3xl font-bold">Product Library</h1>
      <div className="grid gap-6 lg:grid-cols-[1fr_1fr]">
        <div className="rounded-2xl border border-[#E5E7EB] bg-white p-5"><ProductPicker value={sel} onChange={(x) => setSel(x.id)} /></div>
        <div className="rounded-2xl border border-[#E5E7EB] bg-white p-5">
          {p ? (
            <div className="space-y-4">
              <ProductDetails key={p.id} product={p} />
              <div className="flex flex-wrap gap-2">
                <Link to="/app/photoshoot" className={buttonVariants({ size: "sm" })} data-testid="library-photoshoot">New photoshoot</Link>
                <Link to="/app/campaign/new" className={buttonVariants({ size: "sm", variant: "outline" })} data-testid="library-campaign">New campaign</Link>
                <Button size="sm" variant="ghost" onClick={() => confirm("Remove this product?") && del.mutate(p.id)} data-testid="library-delete"><Trash2 className="h-4 w-4" />Remove</Button>
              </div>
            </div>
          ) : <p className="text-sm text-[#64748B]" data-testid="library-empty">Select a product to see its original photo, transparent cutout and details.</p>}
        </div>
      </div>
    </div>
  );
}
