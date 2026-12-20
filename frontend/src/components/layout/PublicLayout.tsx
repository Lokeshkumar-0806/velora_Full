import { useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { Show, UserButton } from "@/components/auth/FirebaseAuthProvider";
import { Menu, X } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export function Logo({ className }: { className?: string }) {
  return (
    <Link to="/" className={cn("flex items-center gap-2 font-heading text-xl font-extrabold tracking-tight text-[#111126]", className)} data-testid="nav-logo">
      <img src="/velora-logo.png" alt="Velora" width="144" height="41" className="h-auto w-28 sm:w-36" />
    </Link>
  );
}

const LINKS = [["/features", "Features"], ["/templates", "Templates"], ["/examples", "Examples"], ["/pricing", "Pricing"]] as const;

export default function PublicLayout() {
  const [open, setOpen] = useState(false);
  const loc = useLocation();
  return (
    <div className="min-h-screen bg-white text-[#111126]">
      <header className="sticky top-0 z-40 border-b border-[#E5E7EB]/70 bg-white/85 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <Logo />
          <nav className="hidden items-center gap-1 md:flex">
            {LINKS.map(([to, label]) => (
              <NavLink key={to} to={to} data-testid={`nav-${label.toLowerCase()}`}
                className={({ isActive }) => cn("rounded-lg px-3 py-2 text-sm font-medium text-[#64748B] transition-colors hover:text-[#111126]", isActive && "text-[#7024D6]")}>
                {label}
              </NavLink>
            ))}
          </nav>
          <div className="hidden items-center gap-2 md:flex">
            <Show when="signed-out">
              <Link to="/login" className={buttonVariants({ variant: "ghost" })} data-testid="nav-login">Login</Link>
              <Link to="/signup" className={buttonVariants()} data-testid="nav-get-started">Get Started</Link>
            </Show>
            <Show when="signed-in">
              <Link to="/app" className={buttonVariants()} data-testid="nav-dashboard">Dashboard</Link>
              <UserButton />
            </Show>
          </div>
          <button className="rounded-lg p-2 md:hidden" onClick={() => setOpen((o) => !o)} aria-label="Menu" data-testid="nav-mobile-toggle">
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
        {open && (
          <div className="border-t border-[#E5E7EB] bg-white px-4 py-3 md:hidden" key={loc.pathname} onClick={() => setOpen(false)}>
            {LINKS.map(([to, label]) => (
              <Link key={to} to={to} className="block rounded-lg px-3 py-3 text-base font-medium" data-testid={`mobile-nav-${label.toLowerCase()}`}>{label}</Link>
            ))}
            <div className="mt-2 grid grid-cols-2 gap-2">
              <Show when="signed-out">
                <Link to="/login" className={buttonVariants({ variant: "outline" })} data-testid="mobile-nav-login">Login</Link>
                <Link to="/signup" className={buttonVariants()} data-testid="mobile-nav-get-started">Get Started</Link>
              </Show>
              <Show when="signed-in">
                <Link to="/app" className={cn(buttonVariants(), "col-span-2")} data-testid="mobile-nav-dashboard">Dashboard</Link>
              </Show>
            </div>
          </div>
        )}
      </header>
      <Outlet />
      <footer className="border-t border-[#E5E7EB] bg-[#F7F5FF]">
        <div className="mx-auto grid max-w-7xl gap-10 px-4 py-14 sm:px-6 md:grid-cols-4 lg:px-8">
          <div className="md:col-span-2">
            <Logo />
            <p className="mt-3 max-w-sm text-sm text-[#64748B]">One photo. A full campaign. Professional product photography, advertisements and marketing copy for growing brands.</p>
          </div>
          <div className="space-y-2 text-sm">
            <p className="font-semibold">Product</p>
            {LINKS.map(([to, l]) => <Link key={to} to={to} className="block text-[#64748B] hover:text-[#7024D6]" data-testid={`footer-${l.toLowerCase()}`}>{l}</Link>)}
          </div>
          <div className="space-y-2 text-sm">
            <p className="font-semibold">Company</p>
            <Link to="/contact" className="block text-[#64748B] hover:text-[#7024D6]" data-testid="footer-contact">Contact</Link>
            <Link to="/privacy" className="block text-[#64748B] hover:text-[#7024D6]" data-testid="footer-privacy">Privacy policy</Link>
            <Link to="/terms" className="block text-[#64748B] hover:text-[#7024D6]" data-testid="footer-terms">Terms and conditions</Link>
          </div>
        </div>
        <p className="border-t border-[#E5E7EB] py-5 text-center text-xs text-[#64748B]">© {new Date().getFullYear()} Velora · Free beta</p>
      </footer>
    </div>
  );
}
