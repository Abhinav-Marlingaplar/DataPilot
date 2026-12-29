import { NavLink, Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../lib/auth";
import Backdrop from "./Backdrop";
import { Logo, PageLoader } from "./ui";

const NAV = [
  { to: "/app", label: "Dashboard", end: true, icon: "M3 12l9-9 9 9M5 10v10h5v-6h4v6h5V10" },
  { to: "/app/datasets", label: "Datasets", end: false, icon: "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zm0 0v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6m-16 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6" },
];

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
        <Logo className="px-6 py-6" />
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
        <div className="m-3 flex items-center gap-3 rounded-2xl bg-white/70 p-3 shadow-soft ring-1 ring-slate-900/5">
          <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-500 text-sm font-semibold uppercase text-white">{user.email[0]}</span>
          <div className="min-w-0">
          <p className="truncate text-sm font-medium text-slate-700" title={user.email}>{user.email}</p>
          <button onClick={signOut} className="text-xs text-slate-500 transition-colors hover:text-indigo-600">Sign out</button>
          </div>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-white/60 bg-white/70 px-4 py-3 backdrop-blur-xl md:hidden">
          <Logo />
          <div className="flex items-center gap-4 text-sm font-medium">
            <NavLink to="/app" end className={({ isActive }) => (isActive ? "text-indigo-700" : "text-slate-500")}>Dashboard</NavLink>
            <NavLink to="/app/datasets" className={({ isActive }) => (isActive ? "text-indigo-700" : "text-slate-500")}>Datasets</NavLink>
            <button onClick={signOut} className="text-slate-400">Sign out</button>
          </div>
        </header>
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-10 sm:px-8">
          <div key={pathname} className="animate-page"><Outlet /></div>
        </main>
      </div>
    </div>
  );
}
