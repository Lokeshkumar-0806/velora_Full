import { useState } from "react";
import { ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useConsent, useMe } from "@/lib/hooks";

/** Customer images are never sent to Groq / Cloudflare until the customer explicitly allows it. */
export default function AiConsentBanner() {
  const { data: me } = useMe();
  const consent = useConsent();
  const [hidden, setHidden] = useState(false);
  if (!me || me.ai_consent || hidden) return null;
  return (
    <div className="mb-6 flex flex-col gap-3 rounded-2xl border border-[#A855F7]/25 bg-white p-4 sm:flex-row sm:items-center" data-testid="ai-consent-banner">
      <ShieldCheck className="h-6 w-6 shrink-0 text-[#7024D6]" />
      <p className="flex-1 text-sm text-[#64748B]">
        <span className="font-semibold text-[#111126]">AI processing is off.</span> Piqpromo currently uses only its local engine on our servers. Allow AI to send your product
        photos and details to Groq (product analysis, copywriting) and Cloudflare Workers AI (backgrounds, edits). You can switch this off at any time.
      </p>
      <div className="flex gap-2">
        <Button variant="ghost" size="sm" onClick={() => setHidden(true)} data-testid="ai-consent-later">Later</Button>
        <Button size="sm" onClick={() => consent.mutate(true)} disabled={consent.isPending} data-testid="ai-consent-allow">Allow AI processing</Button>
      </div>
    </div>
  );
}
