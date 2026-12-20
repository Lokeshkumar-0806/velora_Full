import { useState } from "react";
import { Link } from "react-router-dom";
import { motion } from "motion/react";
import { ArrowRight, Check, ChevronDown, Upload, Wand2, Download, Sparkles } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { BeforeAfter } from "@/components/studio/Shared";
import { CATEGORIES, EXAMPLES, STYLES, TOOLS } from "@/lib/catalog";
import { cn } from "@/lib/utils";

export const FAQ = [
  ["What do I need to start?", "Just one product photo taken on your phone. JPG, PNG (including transparent PNG) or WebP up to 10 MB."],
  ["Will Velora change my product or its label?", "No. Your original product pixels — packaging, logo, label and colours — are cut out and placed into the scene. AI edits are checked against the original and fall back to compositing when the product changes."],
  ["Is it free?", "Velora is in free beta. Every new account receives 30 lifetime credits. One image costs 1 credit. Marketing copy is free."],
  ["Which AI does Velora use?", "Groq for product understanding and copy, Cloudflare Workers AI (FLUX) for backgrounds and edits, and our own local rendering engine. Every result shows which one was actually used."],
  ["Are my photos sent to third parties?", "Only if you switch on AI processing in your dashboard. Otherwise everything is rendered on Velora's own servers."],
  ["Can I write in Hindi?", "Yes — the copywriter supports English, Hindi and Hinglish, and ads can be generated in all three."],
] as const;

export function Faq() {
  const [open, setOpen] = useState(0);
  return (
    <div className="divide-y divide-[#E5E7EB] rounded-2xl border border-[#E5E7EB] bg-white">
      {FAQ.map(([q, a], i) => (
        <button key={q} type="button" className="block w-full p-5 text-left" onClick={() => setOpen(open === i ? -1 : i)} data-testid={`faq-item-${i}`}>
          <span className="flex items-center justify-between gap-4 font-semibold">{q}<ChevronDown className={cn("h-4 w-4 shrink-0 transition-transform", open === i && "rotate-180")} /></span>
          {open === i && <p className="mt-2 text-sm text-[#64748B]">{a}</p>}
        </button>
      ))}
    </div>
  );
}

const fade = { initial: { opacity: 0, y: 16 }, whileInView: { opacity: 1, y: 0 }, viewport: { once: true }, transition: { duration: 0.45 } };

export default function Landing() {
  const [ex, setEx] = useState<string>("perfume");
  return (
    <main>
      <section className="mx-auto grid max-w-7xl items-center gap-12 px-4 pb-20 pt-14 sm:px-6 lg:grid-cols-[1.05fr_1fr] lg:px-8 lg:pt-20">
        <motion.div {...fade}>
          <span className="inline-flex items-center gap-1.5 rounded-full border border-[#A855F7]/20 bg-[#F3E8FF] px-3 py-1 text-xs font-semibold text-[#7024D6]"><Sparkles className="h-3.5 w-3.5" />Free beta — 30 lifetime credits on sign-up</span>
          <h1 className="mt-5 text-5xl font-extrabold leading-[1.05] sm:text-6xl" data-testid="hero-headline">One photo.<br /><span className="text-[#7024D6]">A full campaign.</span></h1>
          <p className="mt-5 max-w-xl text-lg leading-relaxed text-[#64748B]">Transform ordinary product photos into professional photography, stunning advertisements and complete marketing campaigns with AI.</p>
          <div className="mt-8 flex flex-wrap gap-3">
            <Link to="/signup" className={buttonVariants({ size: "lg" })} data-testid="hero-create-campaign">Create Free Campaign<ArrowRight className="h-4 w-4" /></Link>
            <Link to="/examples" className={buttonVariants({ size: "lg", variant: "outline" })} data-testid="hero-explore-examples">Explore Examples</Link>
          </div>
          <ul className="mt-8 grid gap-2 text-sm text-[#64748B] sm:grid-cols-2">
            {["Your real product, never redrawn", "Exact prices & discounts you set", "15 studio styles", "English, Hindi & Hinglish copy"].map((t) => <li key={t} className="flex items-center gap-2"><Check className="h-4 w-4 text-[#7024D6]" />{t}</li>)}
          </ul>
        </motion.div>
        <motion.div {...fade} className="relative">
          <BeforeAfter before="/examples/perfume-before.jpg" after="/examples/perfume-after.jpg" testid="hero-before-after" />
          <img src="/examples/perfume-ad.jpg" alt="Generated advertisement" className="float-slow absolute -bottom-8 -left-6 hidden w-40 rounded-2xl border-4 border-white shadow-2xl sm:block" />
          <p className="mt-3 text-center text-xs text-[#64748B]">Drag to compare · sample studio scene</p>
        </motion.div>
      </section>

      <section className="bg-[#F7F5FF] py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <p className="text-xs font-semibold uppercase tracking-wider text-[#7024D6]">Six creative tools</p>
          <h2 className="mt-2 max-w-2xl text-4xl font-bold">Use one tool, or let them work together</h2>
          <div className="mt-10 grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {TOOLS.map((t, i) => (
              <motion.div key={t.key} {...fade} transition={{ duration: 0.4, delay: i * 0.05 }} className="rounded-2xl border border-[#E5E7EB] bg-white p-6 transition-all hover:-translate-y-0.5 hover:shadow-lg" data-testid={`landing-tool-${t.key}`}>
                <t.icon className="h-6 w-6 text-[#7024D6]" /><h3 className="mt-4 text-lg font-bold">{t.title}</h3><p className="mt-2 text-sm text-[#64748B]">{t.desc}</p>
              </motion.div>
            ))}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div><p className="text-xs font-semibold uppercase tracking-wider text-[#7024D6]">Template gallery</p><h2 className="mt-2 text-4xl font-bold">Professional studio styles</h2></div>
          <Link to="/templates" className="text-sm font-semibold text-[#7024D6]" data-testid="landing-all-templates">See all 15 templates →</Link>
        </div>
        <div className="mt-8 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
          {STYLES.slice(0, 10).map(([k, n]) => <div key={k} className="overflow-hidden rounded-2xl border border-[#E5E7EB]"><img src={`/styles/${k}.jpg`} alt={n} className="aspect-square w-full object-cover" loading="lazy" /><p className="p-2.5 text-sm font-semibold">{n}</p></div>)}
        </div>
        <div className="mt-12 flex flex-wrap gap-2" data-testid="landing-categories">
          {CATEGORIES.map((c) => <span key={c} className="rounded-full border border-[#E5E7EB] bg-white px-4 py-2 text-sm">{c}</span>)}
        </div>
      </section>

      <section className="bg-[#F7F5FF] py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <h2 className="text-4xl font-bold">How it works</h2>
          <div className="mt-10 grid gap-6 md:grid-cols-3">
            {[[Upload, "Upload one photo", "Velora removes the background locally and suggests product details you can edit."], [Wand2, "Choose a style & goal", "Pick a studio style, campaign objective, prices and the assets you need."], [Download, "Download your campaign", "Preview, tweak, regenerate any asset and download everything as a ZIP."]].map(([Icon, t, d], i) => {
              const I = Icon as typeof Upload;
              return <div key={String(t)} className="rounded-2xl bg-white p-6"><span className="text-sm font-bold text-[#A855F7]">0{i + 1}</span><I className="mt-3 h-6 w-6 text-[#7024D6]" /><h3 className="mt-3 text-lg font-bold">{String(t)}</h3><p className="mt-2 text-sm text-[#64748B]">{String(d)}</p></div>;
            })}
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-4 py-20 sm:px-6 lg:px-8">
        <p className="text-xs font-semibold uppercase tracking-wider text-[#7024D6]">Full campaign demonstration</p>
        <h2 className="mt-2 text-4xl font-bold">One photo in, every format out</h2>
        <div className="mt-6 flex flex-wrap gap-2">
          {EXAMPLES.map((e) => <button key={e.key} type="button" onClick={() => setEx(e.key)} data-testid={`demo-${e.key}`} className={cn("rounded-full border px-4 py-1.5 text-sm font-medium", ex === e.key ? "border-[#7024D6] bg-[#F3E8FF] text-[#7024D6]" : "border-[#E5E7EB]")}>{e.label}</button>)}
        </div>
        <div className="mt-8 grid items-start gap-4 md:grid-cols-[1fr_1fr_0.6fr]" data-testid="campaign-demo">
          <figure><img src={`/examples/${ex}-before.jpg`} alt="original" className="aspect-square w-full rounded-2xl object-cover" /><figcaption className="mt-2 text-xs text-[#64748B]">Original photo</figcaption></figure>
          <figure><img src={`/examples/${ex}-after.jpg`} alt="photo" className="aspect-square w-full rounded-2xl object-cover" /><figcaption className="mt-2 text-xs text-[#64748B]">Product photograph</figcaption></figure>
          <figure><img src={`/examples/${ex}-story.jpg`} alt="story" className="w-full rounded-2xl" /><figcaption className="mt-2 text-xs text-[#64748B]">Instagram story</figcaption></figure>
          <figure className="md:col-span-2"><img src={`/examples/${ex}-banner.jpg`} alt="banner" className="w-full rounded-2xl" /><figcaption className="mt-2 text-xs text-[#64748B]">Website banner</figcaption></figure>
          <figure><img src={`/examples/${ex}-ad.jpg`} alt="ad" className="w-full rounded-2xl" /><figcaption className="mt-2 text-xs text-[#64748B]">Advertisement poster</figcaption></figure>
        </div>
        <p className="mt-4 text-xs text-[#64748B]">Brand names and prices in these samples are illustrative demo text entered in the generator.</p>
      </section>

      <section className="mx-auto max-w-7xl px-4 pb-20 sm:px-6 lg:px-8">
        <div className="grid gap-10 rounded-3xl bg-[#7024D6] p-8 text-white sm:p-12 lg:grid-cols-2">
          <div><h2 className="text-4xl font-bold">Free during beta</h2><p className="mt-3 text-white/80">30 lifetime credits for every new account. No card required, no subscription. Paid plans are not available yet.</p>
            <Link to="/signup" className={cn(buttonVariants({ size: "lg", variant: "secondary" }), "mt-6")} data-testid="beta-cta">Start free</Link></div>
          <ul className="space-y-2 text-sm">{["1 credit per image, copy is free", "Every format: square, portrait, story, banners", "ZIP download in PNG, JPEG or WebP", "Clear report of which AI was used per asset"].map((t) => <li key={t} className="flex gap-2"><Check className="h-4 w-4" />{t}</li>)}</ul>
        </div>
      </section>

      <section className="mx-auto max-w-3xl px-4 pb-24 sm:px-6"><h2 className="mb-6 text-center text-4xl font-bold">FAQ</h2><Faq /></section>
    </main>
  );
}
