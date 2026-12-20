import { API_ORIGIN } from "@/lib/api";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { getApps, initializeApp } from "firebase/app";
import { getAuth, GoogleAuthProvider, onAuthStateChanged, signInWithPopup, signOut, type Auth, type User } from "firebase/auth";
import { beginSession, configureAuthSession, endSession } from "@/lib/session";

type Session = { auth: Auth | null; user: User | null; loading: boolean };
const initial = { auth: null, user: null, loading: true };
const SessionContext = createContext<Session>(initial);

export default function FirebaseAuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session>(initial);
  useEffect(() => {
    let active = true;
    let unsubscribe: (() => void) | undefined;
    async function connect() {
      const response = await fetch(API_ORIGIN + "/api/firebase/config", {cache: "no-store"});
      const config = await response.json();
      if (!active) return;
      if (!config.projectId) throw new Error("Firebase setup required");
      const auth = getAuth(getApps()[0] ?? initializeApp(config));
      configureAuthSession({
        getToken: async () => auth.currentUser?.getIdToken(),
        signOut: async (url) => { await signOut(auth); window.location.assign(url); },
      });
      unsubscribe = onAuthStateChanged(auth, user => {
        beginSession();
        setSession({ auth, user, loading: false });
      });
    }
    connect().catch(() => { if (active) setSession({...initial, loading: false}); });
    return () => { active = false; unsubscribe?.(); configureAuthSession(null); };
  }, []);
  return <SessionContext.Provider value={session}>{children}</SessionContext.Provider>;
}

export function RequireAuth({ children }: { children: ReactNode }) {
  const { loading, user } = useContext(SessionContext);
  if (loading) return <p className="p-8">Checking sign-in…</p>;
  return user ? <>{children}</> : <Navigate to="/sign-in" replace />;
}

export function Show({ when, children }: { when: "signed-in" | "signed-out"; children: ReactNode }) {
  const { user, loading } = useContext(SessionContext);
  return !loading && Boolean(user) === (when === "signed-in") ? <>{children}</> : null;
}

export function useUser() {
  const { user } = useContext(SessionContext);
  return { user: user && { firstName: user.displayName?.split(" ")[0] || user.email?.split("@")[0] } };
}

export function UserButton() {
  return <button className="text-sm font-medium hover:underline" onClick={() => void endSession("/")}>Sign out</button>;
}

export function SignIn() {
  const { auth, user, loading } = useContext(SessionContext);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  if (user) return <Navigate to="/app" replace />;
  async function login() {
    if (!auth) return;
    setBusy(true);
    setError("");
    try { await signInWithPopup(auth, new GoogleAuthProvider()); }
    catch { setError("Google sign-in didn’t finish. Allow pop-ups and try again."); }
    finally { setBusy(false); }
  }
  return <section className="w-full max-w-sm rounded-2xl border bg-white p-8 shadow-sm">
    <h1 className="text-2xl font-bold">Sign in to Velora</h1>
    <p className="my-4 text-sm text-slate-600">{loading ? "Checking sign-in…" : auth ? "Use your Google account to sign in or create an account." : "Firebase sign-in is unavailable. Check your project settings and refresh."}</p>
    <button disabled={!auth || busy} onClick={login} className="w-full rounded-xl bg-[#7024D6] p-3 font-semibold text-white disabled:opacity-50">{busy ? "Signing in…" : "Continue with Google"}</button>
    {error && <p role="alert" className="mt-3 text-sm text-red-700">{error}</p>}
  </section>;
}
