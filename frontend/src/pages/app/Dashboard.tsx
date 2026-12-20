import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useUser } from "@/components/auth/FirebaseAuthProvider";
import { ArrowRight, Coins, FolderKanban, ImageIcon, Package, Rocket } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { apiGet } from "@/lib/api";
import { useCampaigns, useProducts } from "@/lib/hooks";
import { TOOLS, STYLES } from "@/lib/catalog";
import type { Dashboard as DashboardT } from "@/lib/types";
import { Badge } from "@/components/ui/badge";

export function StatusBadge({ status }: { status: string }) {
  const cls: Record<string, string> = { ready: "bg-emerald-50 text-emerald-700", generating: "bg-[#F3E8FF] text-[#7024D6]", draft: "bg-gray-100 text-[#64748B]", failed: "bg-red-50 text-red-700" };
  return <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${cls[status] || cls.draft}`} data-testid="campaign-status">{status}</span>;
}

export default function Dashboard() {
  const { user } = useUser();
  const stats = useQuery({ queryKey: ["dashboard"], queryFn: () => apiGet<DashboardT>("/dashboard") });
  const { data: campaigns } = useCampaigns();
  const { data: products } = useProducts();
  const recent = (campaigns || []).filter((c) => c.status !== "draft").slice(0, 6);
  const drafts = (campaigns || []).filter((c) => c.status === "draft").slice(0, 4);
  const cards = [
    ["Available credits", stats.data?.credits, Coins, "stat-credits"], ["Total projects", stats.data?.total_projects, FolderKanban, "stat-projects"],
    ["Images generated", stats.data?.images_generated, ImageIcon, "stat-images"], ["Products", stats.data?.products, Package, "stat-products"],
  ] as const;
  return (
    <div className="space-y-10">
      <section className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-[#7024D6]">Dashboard</p>
          <h1 className="mt-1 text-3xl font-bold" data-testid="dashboard-welcome">Welcome{user?.firstName ? `, ${user.firstName}` : ""} 👋</h1>
          <p className="text-[#64748B]">Turn one product photo into a complete campaign.</p>
        </div>
        <Link to="/app/campaign/new" className={buttonVariants({ size: "lg" })} data-testid="dashboard-create-campaign"><Rocket className="h-4 w-4" />Create Full Campaign</Link>
      </section>
      <section className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {cards.map(([label, v, Icon, tid]) => (
          <div key={tid} className="rounded-2xl border border-[#E5E7EB] bg-white p-5">
            <Icon className="h-5 w-5 text-[#7024D6]" />
            <p className="mt-3 font-heading text-3xl font-bold" data-testid={tid}>{v ?? "—"}</p>
            <p className="text-sm text-[#64748B]">{label}</p>
          </div>
        ))}
      </section>
      <section>
        <h2 className="mb-4 text-xl font-bold">Creative tools</h2>
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {TOOLS.map((t) => (
            <Link key={t.key} to={t.to} className="group rounded-2xl border border-[#E5E7EB] bg-white p-5 transition-all hover:-translate-y-0.5 hover:border-[#7024D6]/30 hover:shadow-md" data-testid={`tool-card-${t.key}`}>
              <t.icon className="h-6 w-6 text-[#7024D6]" />
              <p className="mt-3 font-heading font-semibold">{t.title}</p>
              <p className="mt-1 text-sm text-[#64748B]">{t.desc}</p>
              <span className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-[#7024D6]">Open <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" /></span>
            </Link>
          ))}
        </div>
      </section>
      <section className="grid gap-6 lg:grid-cols-3">
        <div className="rounded-2xl border border-[#E5E7EB] bg-white p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between"><h2 className="font-heading text-lg font-bold">Recent campaigns</h2><Link to="/app/projects" className="text-sm font-semibold text-[#7024D6]" data-testid="dashboard-all-projects">View all</Link></div>
          {recent.length ? (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {recent.map((c) => (
                <Link key={c.id} to={`/app/campaigns/${c.id}`} className="overflow-hidden rounded-xl border border-[#E5E7EB] transition-shadow hover:shadow-md" data-testid={`recent-campaign-${c.id}`}>
                  <div className="aspect-[4/3] bg-[#F7F5FF]">{c.cover_url && <img src={c.cover_url} alt="" className="h-full w-full object-cover" />}</div>
                  <div className="p-3"><p className="truncate text-sm font-semibold">{c.title}</p><div className="mt-1 flex gap-2 text-xs text-[#64748B]"><StatusBadge status={c.status} />{c.asset_count} assets</div></div>
                </Link>
              ))}
            </div>
          ) : <p className="rounded-xl bg-[#F7F5FF] p-6 text-sm text-[#64748B]" data-testid="recent-empty">No campaigns yet — start with a product photoshoot.</p>}
        </div>
        <div className="space-y-6">
          <div className="rounded-2xl border border-[#E5E7EB] bg-white p-5">
            <h2 className="mb-3 font-heading text-lg font-bold">Saved drafts</h2>
            {drafts.length ? drafts.map((d) => (
              <Link key={d.id} to={d.type === "custom" ? `/app/custom-campaign?id=${d.id}` : `/app/campaign/${d.id}`} className="flex items-center justify-between rounded-lg px-2 py-2 text-sm hover:bg-[#F7F5FF]" data-testid={`draft-${d.id}`}>
                <span className="truncate">{d.title}</span><Badge variant="secondary">Step {d.step}</Badge>
              </Link>
            )) : <p className="text-sm text-[#64748B]">No drafts.</p>}
          </div>
          <div className="rounded-2xl border border-[#E5E7EB] bg-white p-5">
            <div className="mb-3 flex items-center justify-between"><h2 className="font-heading text-lg font-bold">Recent products</h2><Link to="/app/products" className="text-sm font-semibold text-[#7024D6]" data-testid="dashboard-products">Library</Link></div>
            <div className="grid grid-cols-4 gap-2">
              {(products || []).slice(0, 8).map((p) => <img key={p.id} src={p.cutout_url} alt={p.name} title={p.name} className="aspect-square rounded-lg bg-[#F7F5FF] object-contain p-1" />)}
            </div>
            {!products?.length && <p className="text-sm text-[#64748B]">Upload your first product in any tool.</p>}
          </div>
        </div>
      </section>
      <section>
        <h2 className="mb-4 text-xl font-bold">Recommended templates</h2>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {STYLES.slice(0, 6).map(([k, n]) => (
            <Link key={k} to={`/app/photoshoot?style=${k}`} className="overflow-hidden rounded-xl border border-[#E5E7EB] bg-white transition-shadow hover:shadow-md" data-testid={`recommended-template-${k}`}>
              <img src={`/styles/${k}.jpg`} alt={n} className="aspect-square w-full object-cover" /><p className="p-2 text-xs font-semibold">{n}</p>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
