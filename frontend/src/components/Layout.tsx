import { NavLink, Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../lib/auth";
import Backdrop from "./Backdrop";
import { Logo, PageLoader } from "./ui";

const NAV = [
  { to: "/app", label: "Dashboard", end: true, icon: "M3 12l9-9 9 9M5 10v10h5v-6h4v6h5V10" },
  { to: "/app/datasets", label: "Datasets", end: false, icon: "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zm0 0v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6m-16 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6" },
  { to: "/app/jobs", label: "History", end: false, icon: "M12 7v5l3 2M21 12a9 9 0 11-18 0 9 9 0 0118 0z" },
];

const SignOutIcon = ({ className }: { className: string }) => (
  <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
    <path d="M15 17l5-5-5-5M20 12H9M12 21H5a2 2 0 01-2-2V5a2 2 0 012-2h7" />
  </svg>
);

const linkClass = ({ isActive }: { isActive: boolean }) =>
  `group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all duration-200 ${
    isActive ? "bg-white text-indigo-700 shadow-soft ring-1 ring-slate-900/5" : "text-slate-500 hover:bg-white/60 hover:text-slate-900"
  }`;

export default function Layout() {
  const { user, loading, signOut } = useAuth();
  const { pathname } = useLocation();
  if (loading) return <div className="mx-auto max-w-6xl px-8 py-10"><PageLoader /></div>;
  if (!user) return <Navigate to="/login" replace />;

  return (
    <div className="min-h-screen md:flex">
      <Backdrop variant="app" />
      <aside className="sticky top-0 hidden h-screen w-64 shrink-0 flex-col border-r border-white/60 bg-white/55 shadow-[1px_0_0_rgb(15_23_42/0.04)] backdrop-blur-2xl md:flex">
        <Logo className="px-6 py-6" to="/app" />
        <nav className="flex-1 space-y-1 px-3">
          {NAV.map((n) => (
            <NavLink key={n.to} to={n.to} end={n.end} className={linkClass}>
              <svg className="size-5 transition-transform duration-200 group-hover:scale-110" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                <path d={n.icon} />
              </svg>
              {n.label}
            </NavLink>
          ))}
        </nav>
        <div className="m-3 overflow-hidden rounded-2xl bg-white/70 shadow-soft ring-1 ring-slate-900/5">
          <div className="flex items-center gap-3 p-3">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-500 text-sm font-semibold uppercase text-white">{user.email[0]}</span>
            <div className="min-w-0">
              <p className="text-[11px] uppercase tracking-wide text-slate-400">Signed in as</p>
              <p className="truncate text-sm font-medium text-slate-700" title={user.email}>{user.email}</p>
            </div>
          </div>
          <button onClick={signOut} className="group flex w-full items-center justify-center gap-2 border-t border-slate-900/5 px-3 py-2.5 text-sm font-medium text-slate-500 transition-colors hover:bg-rose-50/80 hover:text-rose-600">
            <SignOutIcon className="size-4 transition-transform duration-200 group-hover:translate-x-0.5" />
            Sign out
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 border-b border-white/60 bg-white/70 px-4 pt-3 backdrop-blur-xl md:hidden">
          <div className="flex items-center justify-between">
            <Logo height="h-7" to="/app" />
            <button onClick={signOut} className="flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-sm font-medium text-slate-500 transition-colors hover:bg-rose-50 hover:text-rose-600">
              <SignOutIcon className="size-4" />
              Sign out
            </button>
          </div>
          <nav className="mt-2 flex gap-5 text-sm font-medium">
            {NAV.map((n) => (
              <NavLink key={n.to} to={n.to} end={n.end} className={({ isActive }) => `border-b-2 pb-2.5 transition-colors ${isActive ? "border-indigo-600 text-indigo-700" : "border-transparent text-slate-500"}`}>
                {n.label}
              </NavLink>
            ))}
          </nav>
        </header>
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-10 sm:px-8">
          <div key={pathname} className="animate-page"><Outlet /></div>
        </main>
      </div>
    </div>
  );
}
