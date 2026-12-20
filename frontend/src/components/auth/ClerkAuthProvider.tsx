import { useEffect, useLayoutEffect, useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { ClerkProvider, useAuth } from "@clerk/react";
import { beginSession, configureAuthSession } from "@/lib/session";

const appearance = {
  variables: {
    colorPrimary: "#7024D6",
    colorPrimaryForeground: "#FFFFFF",
    colorForeground: "#111126",
    colorBorder: "#E5E7EB",
    fontFamily: "'Inter Variable', sans-serif",
    borderRadius: "0.75rem",
  },
};

interface Cfg { enabled: boolean; publishable_key: string; proxy_url: string }

export default function ClerkAuthProvider({ children }: { children: React.ReactNode }) {
  const navigate = useNavigate();
  const [config, setConfig] = useState<Cfg | null>(null);
  const [unavailable, setUnavailable] = useState(false);

  useEffect(() => {
    let cancelled = false;
    const load = async (attempt = 0) => {
      try {
        const cfg = (await (await fetch(`/api/clerk/config`)).json()) as Cfg;
        if (cfg.enabled) {
          if (!cancelled) setConfig(cfg);
          return;
        }
      } catch {
        /* retry below */
      }
      if (cancelled) return;
      if (attempt >= 20) return setUnavailable(true);
      setTimeout(() => load(attempt + 1), 1500);
    };
    load();
    return () => { cancelled = true; };
  }, []);

  if (unavailable) return <p style={{ padding: 24 }}>Sign-in is unavailable right now. Refresh the page to try again.</p>;
  if (!config) return null;
  return (
    <ClerkProvider
      publishableKey={config.publishable_key}
      proxyUrl={config.proxy_url || undefined}
      appearance={appearance}
      routerPush={(to) => navigate(to)}
      routerReplace={(to) => navigate(to, { replace: true })}
      signInUrl="/sign-in"
      signUpUrl="/sign-up"
      signInFallbackRedirectUrl="/app"
      signUpFallbackRedirectUrl="/app"
      afterSignOutUrl="/"
    >
      <AuthBridge>{children}</AuthBridge>
    </ClerkProvider>
  );
}

function AuthBridge({ children }: { children: React.ReactNode }) {
  const { isLoaded, sessionId, getToken, signOut } = useAuth();
  const [readySession, setReadySession] = useState<typeof sessionId>();
  useLayoutEffect(() => {
    if (!isLoaded) return;
    configureAuthSession({ getToken: () => getToken(), signOut: (redirectUrl) => signOut({ redirectUrl }) });
    if (readySession === sessionId) return;
    if (readySession !== undefined) beginSession();
    setReadySession(sessionId);
  }, [isLoaded, sessionId, readySession, getToken, signOut]);
  return isLoaded && sessionId !== undefined && readySession === sessionId ? <>{children}</> : null;
}

export function RequireAuth({ children }: { children: React.ReactNode }) {
  const { isSignedIn } = useAuth();
  return isSignedIn ? <>{children}</> : <Navigate to="/sign-in" replace />;
}
