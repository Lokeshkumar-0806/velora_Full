import { Routes, Route, Navigate, useParams } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import FirebaseAuthProvider, { RequireAuth } from "@/components/auth/FirebaseAuthProvider";
import PublicLayout from "@/components/layout/PublicLayout";
import AppLayout from "@/components/layout/AppLayout";
import Landing from "@/pages/public/Landing";
import { Contact, Examples, Features, ForgotPassword, Legal, Pricing, SignInPage, SignUpPage, Templates } from "@/pages/public/Pages";
import Dashboard from "@/pages/app/Dashboard";
import Photoshoot from "@/pages/app/Photoshoot";
import AdStudio from "@/pages/app/AdStudio";
import Copywriter from "@/pages/app/Copywriter";
import CampaignBuilder from "@/pages/app/CampaignBuilder";
import CampaignResults from "@/pages/app/CampaignResults";
import { Products, Projects } from "@/pages/app/Library";
import Admin from "@/pages/app/Admin";

function WizardRoute() {
  const { id } = useParams();
  return <CampaignBuilder key={id} />;
}

export default function App() {
  return (
    <FirebaseAuthProvider>
      <Routes>
        <Route element={<PublicLayout />}>
          <Route path="/" element={<Landing />} />
          <Route path="/features" element={<Features />} />
          <Route path="/templates" element={<Templates />} />
          <Route path="/examples" element={<Examples />} />
          <Route path="/pricing" element={<Pricing />} />
          <Route path="/contact" element={<Contact />} />
          <Route path="/:kind" element={<LegalGuard />} />
          <Route path="/sign-in/*" element={<SignInPage />} />
          <Route path="/sign-up/*" element={<SignUpPage />} />
          <Route path="/login" element={<Navigate to="/sign-in" replace />} />
          <Route path="/signup" element={<Navigate to="/sign-up" replace />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
        </Route>
        <Route path="/app" element={<RequireAuth><AppLayout /></RequireAuth>}>
          <Route index element={<Dashboard />} />
          <Route path="photoshoot" element={<Photoshoot />} />
          <Route path="ads" element={<AdStudio key="ad" kind="ad" />} />
          <Route path="banners" element={<AdStudio key="banner" kind="banner" />} />
          <Route path="copywriter" element={<Copywriter />} />
          <Route path="custom-campaign" element={<CampaignBuilder custom />} />
          <Route path="campaign/:id" element={<WizardRoute />} />
          <Route path="campaigns/:id" element={<CampaignResults />} />
          <Route path="projects" element={<Projects />} />
          <Route path="products" element={<Products />} />
          <Route path="admin" element={<Admin />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <Toaster richColors />
    </FirebaseAuthProvider>
  );
}

function LegalGuard() {
  const { kind } = useParams();
  return kind === "privacy" || kind === "terms" ? <Legal /> : <Navigate to="/" replace />;
}
