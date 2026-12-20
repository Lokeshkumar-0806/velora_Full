import { useState } from "react";
import { Button } from "@/components/ui/button";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ShieldCheck } from "lucide-react";
import { apiGet, apiPatch, apiPost, errorMessage } from "@/lib/api";
import { newRequestId, useMe } from "@/lib/hooks";
import type { Ok } from "@/lib/types";

interface ProvStat { configured: boolean; used_today: number; daily_limit: number; member_limit: number; exhausted: boolean }
interface Analytics {
  registered_users: number; active_users_30d: number; product_uploads: number; generated_photos: number; generated_ads: number; copy_items: number;
  completed_campaigns: number; downloads: number; regeneration_rate: number;
  satisfaction: { average: number | null; responses: number; problems: { problem: string; count: number }[] };
  jobs: { total: number; success_rate: number | null; avg_ms: number | null; p90_ms: number | null };
  provider_calls: Record<string, { success: number; failed: number; skipped: number }>;
  local_generations: number; fallback_count: number;
  failed_reasons: { provider: string; reason: string; count: number }[]; job_errors: { reason: string; tool: string }[];
  popular_templates: { style: string; name: string; count: number }[];
  free_usage_protection: { groq: ProvStat; cloudflare: ProvStat; rule: string };
}
interface UsersRes { users: { user_id: string; email: string; name: string; role: string; credits: number }[]; roles: string[] }

function AddCredits({ user }: { user: UsersRes["users"][number] }) {
  const qc = useQueryClient();
  const [amount, setAmount] = useState("10");
  const [requestId, setRequestId] = useState("");
  const count = Number(amount);
  const grant = useMutation({
    mutationFn: () => apiPost<{ credits: number; replayed: boolean }>(
      `/users/${encodeURIComponent(user.user_id)}/credits`, { amount: count, request_id: requestId }),
    onSuccess: async ({ credits, replayed }) => {
      toast.success(`${replayed ? "Already applied" : "Credits added"}. ${user.email} now has ${credits} credits.`);
      setRequestId("");
      await Promise.all(["admin-users", "me", "dashboard"].map(key => qc.invalidateQueries({ queryKey: [key] })));
    },
    onError: (error) => toast.error(errorMessage(error)),
  });
  if (!requestId) return (
    <Button size="sm" disabled={grant.isPending} onClick={() => { setAmount("10"); setRequestId(newRequestId()); }}>
      Add credits
    </Button>
  );
  return (
    <form className="w-full rounded-xl bg-[#F7F5FF] p-4" onSubmit={e => {
      e.preventDefault();
      if (!grant.isPending && Number.isSafeInteger(count) && count > 0) grant.mutate();
    }}>
      <label className="flex flex-wrap items-center gap-3 font-medium">
        Credits to add for {user.email}
        <input type="number" min="1" max="1000000" step="1" required autoFocus
          className="w-32 rounded-lg border bg-white px-3 py-2" value={amount}
          disabled={grant.isPending} onChange={e => {
            setAmount(e.target.value);
            setRequestId(newRequestId());
          }} />
      </label>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <span className="mr-auto">Balance after grant <b>{user.credits} → {Number.isSafeInteger(count) && count > 0 && count <= 1000000 ? user.credits + count : "—"}</b></span>
        <Button type="button" variant="outline" size="sm" disabled={grant.isPending} onClick={() => setRequestId("")}>Cancel</Button>
        <Button type="submit" size="sm" disabled={grant.isPending}>{grant.isPending ? "Adding…" : "Confirm grant"}</Button>
      </div>
    </form>
  );
}

function LimitEditor({ limits }: { limits: Analytics["free_usage_protection"] }) {
  const qc = useQueryClient();
  const [editing, setEditing] = useState(false);
  const save = useMutation({
    mutationFn: (form: FormData) => {
      const cap = (p: string) => ({
        member: Number(form.get(p + "-member")), shared: Number(form.get(p + "-shared")),
      });
      return apiPatch("/admin/ai-limits", { groq: cap("groq"), cloudflare: cap("cloudflare") });
    },
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["admin"] });
      setEditing(false);
      toast.success("Daily AI limits updated");
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  if (!editing) return <Button className="mt-3" variant="outline" size="sm" onClick={() => setEditing(true)}>Edit daily limits</Button>;
  return (
    <form className="mt-4 space-y-3 border-t pt-4" onSubmit={e => {
      e.preventDefault();
      if (!save.isPending) save.mutate(new FormData(e.currentTarget));
    }}>
      {(["groq", "cloudflare"] as const).map(p => (
        <fieldset key={p} disabled={save.isPending}>
          <legend className="mb-1 text-sm font-semibold capitalize">{p}</legend>
          <div className="grid grid-cols-2 gap-3">
            {(["member", "shared"] as const).map(scope => (
              <label key={scope} className="text-xs text-slate-600">
                {scope === "member" ? "Per member" : "All accounts combined"}
                <input name={p + "-" + scope} type="number" min="0" step="1" max="1000000" required
                  defaultValue={scope === "member" ? limits[p].member_limit : limits[p].daily_limit}
                  className="mt-1 w-full rounded-lg border bg-white px-3 py-2 text-sm text-slate-900" />
              </label>
            ))}
          </div>
        </fieldset>
      ))}
      <p className="text-xs text-slate-600">Zero blocks requests for that group. Saving keeps today’s usage and changes the limits immediately.</p>
      <div className="flex gap-2">
        <Button size="sm" type="submit" disabled={save.isPending}>{save.isPending ? "Saving…" : "Save limits"}</Button>
        <Button size="sm" variant="outline" type="button" disabled={save.isPending} onClick={() => setEditing(false)}>Cancel</Button>
      </div>
    </form>
  );
}

export default function Admin() {
  const { data: me } = useMe();
  const q = useQuery({ queryKey: ["admin"], queryFn: () => apiGet<Analytics>("/admin/analytics"), enabled: me?.role === "admin" });
  const users = useQuery({ queryKey: ["admin-users"], queryFn: () => apiGet<UsersRes>("/users"), enabled: me?.role === "admin" });
  const qc = useQueryClient();
  const role = useMutation({ mutationFn: (v: { id: string; role: string }) => apiPatch<Ok>(`/users/${v.id}/role`, { role: v.role }), onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-users"] }), onError: (e) => toast.error(errorMessage(e)) });
  if (me && me.role !== "admin") return <p className="rounded-2xl bg-white p-8 text-sm" data-testid="admin-forbidden">Admins only.</p>;
  const a = q.data;
  if (!a) return <div className="skeleton h-96 rounded-2xl" />;
  const pct = (v: number | null) => (v == null ? "—" : `${Math.round(v * 100)}%`);
  const stats: [string, string | number][] = [
    ["Registered users", a.registered_users], ["Active users (30d)", a.active_users_30d], ["Product uploads", a.product_uploads], ["Generated photographs", a.generated_photos],
    ["Generated ads & banners", a.generated_ads], ["Completed campaigns", a.completed_campaigns], ["Downloads", a.downloads], ["Regeneration rate", a.regeneration_rate],
    ["Customer satisfaction", a.satisfaction.average ? `${a.satisfaction.average} / 5 (${a.satisfaction.responses})` : "No ratings yet"], ["Generation success rate", pct(a.jobs.success_rate)],
    ["Avg processing time", a.jobs.avg_ms ? `${(a.jobs.avg_ms / 1000).toFixed(1)}s` : "—"], ["Local generations", a.local_generations], ["Provider fallbacks", a.fallback_count],
  ];
  return (
    <div className="space-y-6">
      <div><p className="text-xs font-semibold uppercase tracking-wider text-[#7024D6]">Admin</p><h1 className="text-3xl font-bold">Analytics</h1><p className="text-sm text-[#64748B]">All figures are live counts from the database.</p></div>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {stats.map(([l, v]) => <div key={l} className="rounded-2xl border border-[#E5E7EB] bg-white p-4"><p className="font-heading text-2xl font-bold" data-testid={`admin-stat-${l.toLowerCase().replace(/[^a-z]+/g, "-")}`}>{v}</p><p className="text-xs text-[#64748B]">{l}</p></div>)}
      </div>
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-2xl border border-[#E5E7EB] bg-white p-5" data-testid="admin-free-usage">
          <h2 className="mb-3 flex items-center gap-2 font-heading font-bold"><ShieldCheck className="h-5 w-5 text-emerald-600" />AI request limits</h2>
          {(["groq", "cloudflare"] as const).map((p) => {
            const s = a.free_usage_protection[p];
            const c = a.provider_calls[p] || { success: 0, failed: 0, skipped: 0 };
            return (
              <div key={p} className="mb-3 rounded-xl bg-[#F7F5FF] p-3 text-sm">
                <p className="font-semibold capitalize">{p} {s.configured ? "· key configured" : "· not configured (local fallback)"}</p>
                <p className="text-[#64748B]">Per member · {s.member_limit} calls/day</p>
                <p className="text-[#64748B]">All accounts today · {s.used_today} / {s.daily_limit} calls{s.exhausted ? " · provider quota exhausted" : ""} · all-time ok {c.success}, failed {c.failed}, skipped {c.skipped}</p>
                <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-white"><div className="h-full bg-[#7024D6]" style={{ width: `${s.daily_limit ? Math.min(100, (s.used_today / s.daily_limit) * 100) : 0}%` }} /></div>
              </div>
            );
          })}
          <p className="text-xs text-[#64748B]">{a.free_usage_protection.rule}</p>
          <LimitEditor limits={a.free_usage_protection} />
        </section>
        <section className="rounded-2xl border border-[#E5E7EB] bg-white p-5">
          <h2 className="mb-3 font-heading font-bold">Popular templates</h2>
          {a.popular_templates.length ? a.popular_templates.map((t) => <p key={t.style} className="flex justify-between border-b border-[#E5E7EB] py-1.5 text-sm last:border-0"><span>{t.name}</span><b>{t.count}</b></p>) : <p className="text-sm text-[#64748B]">No data yet.</p>}
          <h2 className="mb-2 mt-5 font-heading font-bold">Failed generation reasons</h2>
          {[...a.failed_reasons.map((r) => `${r.provider}: ${r.reason} (${r.count})`), ...a.job_errors.map((j) => `${j.tool}: ${j.reason}`)].map((r, i) => <p key={i} className="text-xs text-[#64748B]">{r}</p>)}
          {!a.failed_reasons.length && !a.job_errors.length && <p className="text-sm text-[#64748B]">None recorded.</p>}
          <h2 className="mb-2 mt-5 font-heading font-bold">Reported problems</h2>
          {a.satisfaction.problems.length ? a.satisfaction.problems.map((p) => <p key={p.problem} className="text-sm">{p.problem.replace("_", " ")}: <b>{p.count}</b></p>) : <p className="text-sm text-[#64748B]">None yet.</p>}
        </section>
      </div>
      <section className="rounded-2xl border border-[#E5E7EB] bg-white p-5">
        <h2 className="mb-3 font-heading font-bold">Users</h2>
        {users.data?.users.map((u) => (
          <div key={u.user_id} className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E5E7EB] py-2 text-sm last:border-0" data-testid={`admin-user-${u.user_id}`}>
            <span className="mr-auto">{u.name} · <span className="text-[#64748B]">{u.email}</span> · {u.credits} credits</span>
            <select value={u.role} onChange={(e) => role.mutate({ id: u.user_id, role: e.target.value })} className="h-8 rounded-lg border border-[#E5E7EB] px-2" data-testid="admin-user-role">
              {users.data.roles.map((r) => <option key={r}>{r}</option>)}
            </select>
            <AddCredits user={u} />
          </div>
        ))}
      </section>
    </div>
  );
}
