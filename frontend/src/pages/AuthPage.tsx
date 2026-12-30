import { useState, type FormEvent } from "react";
import { Link, Navigate } from "react-router-dom";
import { Button, ErrorBanner, Logo } from "../components/ui";
import { useAuth } from "../lib/auth";
import Backdrop from "../components/Backdrop";

export default function AuthPage({ mode }: { mode: "login" | "register" }) {
  const { user, signIn } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const isLogin = mode === "login";

  if (user) return <Navigate to="/app" replace />;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      await signIn(email, password, mode);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  const input =
    "mt-1.5 block w-full rounded-xl border-0 bg-white px-3.5 py-2.5 text-sm ring-1 ring-inset ring-slate-200 transition-shadow placeholder:text-slate-400 hover:ring-slate-300 focus:ring-2 focus:ring-indigo-500 focus:outline-none";

  return (
    <div className="relative flex min-h-screen flex-col items-center justify-center overflow-hidden px-4">
      <Backdrop />
      <Logo className="animate-page mb-8" height="h-11" />
      <div className="animate-page glow-border w-full max-w-sm rounded-[1.6rem] p-px shadow-[0_30px_80px_-30px_rgba(79,70,229,0.45)]">
      <div className="rounded-[1.55rem] bg-white/90 p-8 backdrop-blur-xl">
        <h1 className="text-2xl font-semibold tracking-tight">{isLogin ? "Welcome back" : "Create your account"}</h1>
        <p className="mt-1.5 text-sm text-slate-500">{isLogin ? "Sign in to ask questions about your data." : "Upload a file and start exploring your data."}</p>
        <form onSubmit={submit} className="mt-7 space-y-4">
          <div>
            <label htmlFor="email" className="text-sm font-medium text-slate-700">Email</label>
            <input id="email" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} className={input} placeholder="you@example.com" />
          </div>
          <div>
            <label htmlFor="password" className="text-sm font-medium text-slate-700">Password</label>
            <input id="password" type="password" required minLength={8} maxLength={72} autoComplete={isLogin ? "current-password" : "new-password"} value={password} onChange={(e) => setPassword(e.target.value)} className={input} placeholder="At least 8 characters" />
          </div>
          <ErrorBanner message={error} />
          <Button type="submit" loading={busy} className="w-full py-3">{isLogin ? "Sign in" : "Create account"}</Button>
        </form>
      </div>
      </div>
      <p className="animate-page mt-6 text-sm text-slate-500">
        {isLogin ? "New to DataPilot? " : "Already have an account? "}
        <Link to={isLogin ? "/register" : "/login"} className="font-medium text-indigo-600 transition-colors hover:text-indigo-500">
          {isLogin ? "Create an account" : "Sign in"}
        </Link>
      </p>
      <Link to="/" className="mt-3 text-sm text-slate-400 transition-colors hover:text-slate-700">← Back to home</Link>
    </div>
  );
}
