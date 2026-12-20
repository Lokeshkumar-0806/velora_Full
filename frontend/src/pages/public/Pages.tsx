import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { SignIn } from "@/components/auth/FirebaseAuthProvider";
import { Check } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { apiPost, errorMessage } from "@/lib/api";
import { BeforeAfter } from "@/components/studio/Shared";
import { EXAMPLES, STYLES, TOOLS } from "@/lib/catalog";
import type { Ok } from "@/lib/types";
import { Faq } from "./Landing";

const Wrap = ({ eyebrow, title, sub, children }: { eyebrow: string; title: string; sub?: string; children: React.ReactNode }) => (
  <main className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
    <p className="text-xs font-semibold uppercase tracking-wider text-[#7024D6]">{eyebrow}</p>
    <h1 className="mt-2 max-w-3xl text-4xl font-bold sm:text-5xl" data-testid="page-title">{title}</h1>
    {sub && <p className="mt-4 max-w-2xl text-lg text-[#64748B]">{sub}</p>}
    <div className="mt-12">{children}</div>
  </main>
);

export function Features() {
  const details: Record<string, string[]> = {
    photoshoot: ["Local background removal (U2-Net)", "15 styles + custom prompt", "Lighting, shadow, reflection, blur, size & position", "Square, portrait, story, landscape & custom"],
    ads: ["9 advertisement types", "Exact prices, strike-through & discount badges", "Auto text wrapping, font sizing & contrast checks", "Logo, CTA and website"],
    banners: ["Website hero & promo banners", "Instagram, Facebook, WhatsApp, YouTube", "One approved design across all sizes", "Custom dimensions"],
    copy: ["10 copy types", "English, Hindi, Hinglish", "6 tones", "Copy, edit, save & regenerate"],
    custom: ["Choose quantities per asset", "Live deliverable & credit totals", "Only selected assets are generated", "Saved as a draft"],
    full: ["9 guided steps", "Editable campaign brief", "Starter, Growth & Launch packages", "Consistent look across every asset"],
  };
  return (
    <Wrap eyebrow="Features" title="Everything a product launch needs" sub="Six independent tools built around your real product photo.">
      <div className="grid gap-6 md:grid-cols-2">
        {TOOLS.map((t) => (
          <div key={t.key} className="rounded-2xl border border-[#E5E7EB] p-6" data-testid={`feature-${t.key}`}>
            <t.icon className="h-6 w-6 text-[#7024D6]" /><h2 className="mt-3 text-xl font-bold">{t.title}</h2><p className="mt-1 text-sm text-[#64748B]">{t.desc}</p>
            <ul className="mt-4 space-y-1.5 text-sm">{details[t.key].map((d) => <li key={d} className="flex gap-2"><Check className="h-4 w-4 text-[#7024D6]" />{d}</li>)}</ul>
          </div>
        ))}
      </div>
      <div className="mt-10 rounded-2xl bg-[#F7F5FF] p-6 text-sm text-[#64748B]"><b className="text-[#111126]">Three generation paths.</b> Quick Studio renders locally in seconds. AI Background asks Cloudflare FLUX.1 Schnell for an empty scene and composites your original product into it. AI Product Edit uses FLUX.2 Klein with an identity check — if your product changes, Velora keeps the original-product composite.</div>
    </Wrap>
  );
}

export function Templates() {
  return (
    <Wrap eyebrow="Templates" title="15 photography styles" sub="Explore sample scenes and choose a style for your product.">
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
        {STYLES.map(([k, n]) => (
          <Link key={k} to={`/app/photoshoot?style=${k}`} className="overflow-hidden rounded-2xl border border-[#E5E7EB] transition-shadow hover:shadow-lg" data-testid={`template-${k}`}>
            <img src={`/styles/${k}.jpg`} alt={n} className="aspect-square w-full object-cover" loading="lazy" /><p className="p-3 text-sm font-semibold">{n}</p>
          </Link>
        ))}
      </div>
    </Wrap>
  );
}

export function Examples() {
  return (
    <Wrap eyebrow="Examples" title="Before and after" sub="Drag each slider to compare a plain backdrop with a styled scene.">
      <div className="grid gap-8 md:grid-cols-2 lg:grid-cols-3">
        {EXAMPLES.map((e) => (
          <div key={e.key} data-testid={`example-${e.key}`}>
            <BeforeAfter before={`/examples/${e.key}-before.jpg`} after={`/examples/${e.key}-after.jpg`} testid={`example-compare-${e.key}`} />
            <p className="mt-3 font-semibold">{e.label}</p><p className="text-sm text-[#64748B]">{e.style} style</p>
            <img src={`/examples/${e.key}-ad.jpg`} alt={`${e.label} advertisement`} className="mt-3 w-full rounded-2xl border border-[#E5E7EB]" loading="lazy" />
          </div>
        ))}
      </div>
      <p className="mt-6 text-xs text-[#64748B]">AI-generated product illustrations. Brands and prices are examples.</p>
    </Wrap>
  );
}

export function Pricing() {
  return (
    <Wrap eyebrow="Pricing" title="Free while we're in beta" sub="No subscriptions or payments yet. Paid plans will be announced before beta ends.">
      <div className="grid gap-6 lg:grid-cols-3">
        {[["Free beta", "₹0", ["30 lifetime credits on sign-up", "All six tools", "ZIP downloads", "Local engine + optional AI"], true], ["Pro", "Coming soon", ["More credits", "Brand kits", "Priority generation"], false], ["Business", "Coming soon", ["Team seats", "Bulk catalogues", "Dedicated support"], false]].map(([n, p, f, hl]) => (
          <div key={String(n)} className={`rounded-2xl border p-6 ${hl ? "border-2 border-[#7024D6] shadow-lg shadow-[#7024D6]/10" : "border-[#E5E7EB]"}`} data-testid={`plan-${String(n).toLowerCase().replace(" ", "-")}`}>
            <h2 className="text-lg font-bold">{String(n)}</h2><p className="mt-2 font-heading text-3xl font-extrabold">{String(p)}</p>
            <ul className="mt-5 space-y-2 text-sm">{(f as string[]).map((x) => <li key={x} className="flex gap-2"><Check className="h-4 w-4 text-[#7024D6]" />{x}</li>)}</ul>
            {hl ? <Link to="/signup" className={`${buttonVariants()} mt-6 w-full`} data-testid="pricing-start">Get started free</Link> : <Button variant="outline" disabled className="mt-6 w-full">Not available yet</Button>}
          </div>
        ))}
      </div>
      <p className="mt-6 text-sm text-[#64748B]">Credits: 1 per generated image (photos, ads, banners, social), 0 for marketing copy. Failed renders are refunded automatically.</p>
      <div className="mx-auto mt-16 max-w-3xl"><Faq /></div>
    </Wrap>
  );
}

export function Contact() {
  const [f, setF] = useState({ name: "", email: "", message: "" });
  const send = useMutation({ mutationFn: () => apiPost<Ok>("/contact", f), onSuccess: () => { toast.success("Message sent — we'll reply by email."); setF({ name: "", email: "", message: "" }); }, onError: (e) => toast.error(errorMessage(e)) });
  return (
    <Wrap eyebrow="Contact" title="Talk to the Velora team" sub="Questions, feedback or partnership ideas — we read every message.">
      <form className="max-w-xl space-y-4 rounded-2xl border border-[#E5E7EB] p-6" onSubmit={(e) => { e.preventDefault(); send.mutate(); }}>
        {(["name", "email"] as const).map((k) => <div key={k}><Label className="capitalize">{k}</Label><Input className="mt-1" type={k === "email" ? "email" : "text"} required value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })} data-testid={`contact-${k}`} /></div>)}
        <div><Label>Message</Label><Textarea className="mt-1" rows={5} required minLength={5} value={f.message} onChange={(e) => setF({ ...f, message: e.target.value })} data-testid="contact-message" /></div>
        <Button type="submit" disabled={send.isPending} data-testid="contact-submit">Send message</Button>
      </form>
    </Wrap>
  );
}

const LEGAL: Record<string, [string, [string, string][]]> = {
  privacy: ["Privacy policy", [
    ["What we collect", "Your account email and name (via our sign-in provider), product photos you upload, product details, generated assets, feedback and usage events needed to run the service."],
    ["How images are processed", "By default images are processed only on Velora's servers by our local engine. If you enable AI processing, product images and details are sent to Groq and Cloudflare Workers AI solely to generate your results."],
    ["Storage and access", "Your files are private to your account and served through signed, expiring links. Other customers cannot access them."],
    ["Your choices", "You can switch AI processing off, delete products, assets and projects at any time, or contact us to delete your account."],
  ]],
  terms: ["Terms and conditions", [
    ["Beta service", "Velora is provided as a free beta without guarantees of availability. Features and credit amounts may change."],
    ["Your content", "You keep all rights to your photos and generated assets. Only upload images you own or are authorised to use."],
    ["Accuracy", "You are responsible for prices, discounts and claims shown in your advertisements. Velora only prints the information you provide."],
    ["Acceptable use", "Do not use Velora for unlawful, misleading or infringing content, or attempt to abuse rate limits or other customers' data."],
  ]],
};

export function Legal() {
  const { kind = "privacy" } = useParams();
  const [title, sections] = LEGAL[kind] || LEGAL.privacy;
  return (
    <Wrap eyebrow="Legal" title={title} sub="Last updated for the Velora free beta.">
      <div className="max-w-3xl space-y-6">{sections.map(([h, p]) => <section key={h}><h2 className="text-xl font-bold">{h}</h2><p className="mt-2 text-[#64748B]">{p}</p></section>)}</div>
    </Wrap>
  );
}

function AuthShell({ children }: { children: React.ReactNode }) {
  return (
    <main className="grid min-h-[calc(100vh-4rem)] lg:grid-cols-2">
      <div className="hidden flex-col justify-center bg-[#F7F5FF] p-12 lg:flex">
        <BeforeAfter before="/examples/skincare-before.jpg" after="/examples/skincare-after.jpg" testid="auth-before-after" className="max-w-md" />
        <p className="mt-6 max-w-md font-heading text-2xl font-bold">One photo. A full campaign.</p>
      </div>
      <div className="flex items-center justify-center p-4 py-10">{children}</div>
    </main>
  );
}

export const SignInPage = () => <AuthShell><SignIn /></AuthShell>;
export const SignUpPage = SignInPage;
export const ForgotPassword = SignInPage;
