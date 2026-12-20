import { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { UserButton } from "@/components/auth/FirebaseAuthProvider";
import { BarChart3, Camera, FolderKanban, LayoutDashboard, LayoutGrid, Megaphone, Menu, Package, PanelsTopLeft, PenLine, Rocket, Coins } from "lucide-react";
import { Sheet, SheetContent, SheetTitle } from "@/components/ui/sheet";
import { Logo } from "./PublicLayout";
import { useMe } from "@/lib/hooks";
import { cn } from "@/lib/utils";
import AiConsentBanner from "@/components/studio/AiConsentBanner";

const NAV = [
  ["/app", "Dashboard", LayoutDashboard], ["/app/photoshoot", "Photoshoot", Camera], ["/app/ads", "Ad Studio", Megaphone],
  ["/app/banners", "Banners", PanelsTopLeft], ["/app/copywriter", "Copywriter", PenLine], ["/app/custom-campaign", "Custom Campaign", LayoutGrid],
  ["/app/campaign/new", "Full Campaign", Rocket], ["/app/projects", "Projects", FolderKanban], ["/app/products", "Product Library", Package],
] as const;

function NavItems({ admin, onClick }: { admin: boolean; onClick?: () => void }) {
  const items = admin ? [...NAV, ["/app/admin", "Admin", BarChart3] as const] : NAV;
  return (
    <nav className="space-y-1">
      {items.map(([to, label, Icon]) => (
        <NavLink key={to} to={to} end={to === "/app"} onClick={onClick} data-testid={`sidebar-${label.toLowerCase().replace(/\s+/g, "-")}`}
          className={({ isActive }) => cn("flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-[#64748B] transition-colors hover:bg-[#F7F5FF] hover:text-[#111126]", isActive && "bg-[#F7F5FF] text-[#7024D6]")}>
          <Icon className="h-4 w-4" />{label}
        </NavLink>
      ))}
    </nav>
  );
}

export default function AppLayout() {
  const { data: me } = useMe();
  const [open, setOpen] = useState(false);
  const admin = me?.role === "admin";
  return (
    <div className="min-h-screen bg-[#F7F5FF]">
      <aside className="fixed inset-y-0 left-0 hidden w-64 border-r border-[#E5E7EB] bg-white p-4 lg:block">
        <Logo className="mb-8 px-2" />
        <NavItems admin={admin} />
      </aside>
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent side="left" className="w-72 p-4">
          <SheetTitle className="sr-only">Navigation</SheetTitle>
          <Logo className="mb-6 px-2" />
          <NavItems admin={admin} onClick={() => setOpen(false)} />
        </SheetContent>
      </Sheet>
      <div className="lg:pl-64">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-[#E5E7EB] bg-white/85 px-4 backdrop-blur-xl sm:px-6 lg:px-8">
          <button className="rounded-lg p-2 lg:hidden" onClick={() => setOpen(true)} aria-label="Open menu" data-testid="app-mobile-menu"><Menu className="h-5 w-5" /></button>
          <div className="hidden text-sm text-[#64748B] lg:block">Free beta · Phase 1</div>
          <div className="flex items-center gap-3">
            <Link to="/app" className="flex items-center gap-1.5 rounded-full border border-[#A855F7]/20 bg-[#F3E8FF] px-3 py-1 text-xs font-semibold text-[#7024D6]" data-testid="header-credits">
              <Coins className="h-3.5 w-3.5" />{me ? `${me.credits} credits` : "— credits"}
            </Link>
            <UserButton />
          </div>
        </header>
        <main className="mx-auto max-w-7xl p-4 sm:p-6 lg:p-8">
          <AiConsentBanner />
          <Outlet />
        </main>
      </div>
    </div>
  );
}
