/** The page background: drifting aurora light, a fading grid and fine grain. Fixed behind everything. */
export default function Backdrop({ variant = "landing" }: { variant?: "landing" | "app" }) {
  const soft = variant === "app";
  return (
    <div aria-hidden className="pointer-events-none fixed inset-0 -z-10 overflow-hidden bg-canvas">
      <div className={`aurora absolute -left-[12%] -top-[22%] h-[65vh] w-[60vw] rounded-full blur-[110px] ${soft ? "bg-indigo-200/45" : "bg-indigo-300/45"}`} />
      <div className={`aurora absolute -right-[12%] top-[6%] h-[55vh] w-[48vw] rounded-full blur-[110px] [animation-delay:-8s] ${soft ? "bg-sky-200/35" : "bg-sky-300/40"}`} />
      <div className={`aurora absolute -bottom-[25%] left-[18%] h-[60vh] w-[55vw] rounded-full blur-[120px] [animation-delay:-16s] ${soft ? "bg-violet-100/50" : "bg-fuchsia-200/45"}`} />
      <div className={`bg-grid absolute inset-0 ${soft ? "opacity-60" : ""}`} />
      <div className="grain absolute inset-0" />
    </div>
  );
}
