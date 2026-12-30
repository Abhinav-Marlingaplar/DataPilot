import { Fragment } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from "recharts";
import type { ChartSpec } from "../lib/types";

const COLORS = ["#6366f1", "#38bdf8", "#a78bfa", "#34d399", "#f59e0b", "#f472b6", "#14b8a6", "#fb7185"];
const AXIS = { tick: { fill: "#94a3b8", fontSize: 12 }, axisLine: false, tickLine: false } as const;
const compact = (v: unknown) => (typeof v === "number" ? new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 1 }).format(v) : String(v));
const TOOLTIP = {
  contentStyle: { borderRadius: 12, border: "1px solid #e2e8f0", boxShadow: "0 10px 30px -10px rgb(15 23 42 / 0.18)", fontSize: 13 },
  cursor: { fill: "rgb(99 102 241 / 0.06)" },
};

/** Correlation matrix as a colour grid: indigo = positive, rose = negative, stronger colour = stronger relationship. */
function Heatmap({ spec }: { spec: ChartSpec }) {
  const cats = spec.categories ?? [];
  const values = new Map(spec.data.map((d) => [`${d.y}|${d.x}`, d.value as number | null]));
  const bg = (v: number | null) =>
    v == null ? "#f1f5f9" : v >= 0 ? `rgb(99 102 241 / ${0.08 + Math.abs(v) * 0.85})` : `rgb(244 63 94 / ${0.08 + Math.abs(v) * 0.85})`;
  return (
    <div className="overflow-x-auto pb-1">
      <div className="grid gap-1" style={{ gridTemplateColumns: `minmax(84px,auto) repeat(${cats.length}, minmax(54px,1fr))` }}>
        <div />
        {cats.map((c) => <div key={c} className="truncate px-1 text-center text-xs text-slate-400" title={c}>{c}</div>)}
        {cats.map((r) => (
          <Fragment key={r}>
            <div className="self-center truncate pr-2 text-right text-xs text-slate-500" title={r}>{r}</div>
            {cats.map((c) => {
              const v = values.get(`${r}|${c}`) ?? null;
              return (
                <div key={c} title={`${r} × ${c}: ${v ?? "n/a"}`}
                  className="flex h-11 items-center justify-center rounded-lg text-xs font-medium transition-transform duration-200 hover:scale-105"
                  style={{ background: bg(v), color: v != null && Math.abs(v) > 0.55 ? "white" : "#334155" }}>
                  {v == null ? "–" : v.toFixed(2)}
                </div>
              );
            })}
          </Fragment>
        ))}
      </div>
    </div>
  );
}

export default function ChartView({ spec, height = 288 }: { spec: ChartSpec; height?: number }) {
  if (spec.type === "heatmap") return <Heatmap spec={spec} />;

  const grid = <CartesianGrid strokeDasharray="3 3" stroke="#eef0f4" vertical={false} />;

  if (spec.type === "bar" || spec.type === "histogram") {
    const horizontal = spec.type === "bar" && spec.horizontal;
    return (
      <ResponsiveContainer width="100%" height={horizontal ? Math.max(height, spec.data.length * 30 + 40) : height}>
        <BarChart data={spec.data} layout={horizontal ? "vertical" : "horizontal"} barCategoryGap={spec.type === "histogram" ? 2 : "24%"}
          margin={{ top: 8, right: 12, left: horizontal ? 8 : -8, bottom: 4 }}>
          {horizontal ? <CartesianGrid strokeDasharray="3 3" stroke="#eef0f4" horizontal={false} /> : grid}
          {horizontal ? (
            <>
              <XAxis type="number" tickFormatter={compact} {...AXIS} />
              <YAxis type="category" dataKey={spec.x} width={116} {...AXIS} />
            </>
          ) : (
            <>
              <XAxis dataKey={spec.x} {...AXIS} interval="preserveStartEnd" minTickGap={16} />
              <YAxis tickFormatter={compact} {...AXIS} width={56} />
            </>
          )}
          <Tooltip {...TOOLTIP} />
          {spec.y.length > 1 && <Legend iconType="circle" wrapperStyle={{ fontSize: 12 }} />}
          {spec.y.map((k, i) => (
            <Bar key={k} dataKey={k} fill={COLORS[i % COLORS.length]} radius={horizontal ? [0, 6, 6, 0] : [6, 6, 0, 0]} animationDuration={700} />
          ))}
        </BarChart>
      </ResponsiveContainer>
    );
  }

  if (spec.type === "line") {
    return (
      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={spec.data} margin={{ top: 8, right: 12, left: -8, bottom: 4 }}>
          {grid}
          <XAxis dataKey={spec.x} {...AXIS} interval="preserveStartEnd" minTickGap={28} />
          <YAxis tickFormatter={compact} {...AXIS} width={56} />
          <Tooltip {...TOOLTIP} cursor={{ stroke: "#c7d2fe" }} />
          {spec.y.map((k, i) => (
            <Line key={k} type="monotone" dataKey={k} stroke={COLORS[i % COLORS.length]} strokeWidth={2.5}
              dot={spec.data.length <= 24 ? { r: 3, strokeWidth: 2, fill: "white" } : false} activeDot={{ r: 5 }} animationDuration={900} />
          ))}
        </LineChart>
      </ResponsiveContainer>
    );
  }

  if (spec.type === "pie") {
    return (
      <ResponsiveContainer width="100%" height={height}>
        <PieChart>
          <Tooltip {...TOOLTIP} cursor={false} />
          <Legend verticalAlign="bottom" iconType="circle" wrapperStyle={{ fontSize: 12 }} />
          <Pie data={spec.data} dataKey={spec.y[0]} nameKey={spec.x} innerRadius="52%" outerRadius="82%" paddingAngle={2}
            stroke="white" strokeWidth={2} animationDuration={800}>
            {spec.data.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}
          </Pie>
        </PieChart>
      </ResponsiveContainer>
    );
  }

  // scatter
  const label = (value: string, position: "insideBottom" | "insideLeft") => ({ value, position, offset: position === "insideBottom" ? -2 : 8, fill: "#64748b", fontSize: 12 });
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ScatterChart margin={{ top: 8, right: 16, left: 4, bottom: 20 }}>
        <CartesianGrid strokeDasharray="3 3" stroke="#eef0f4" />
        <XAxis type="number" dataKey="x" name={spec.x_label} domain={["auto", "auto"]} tickFormatter={compact} {...AXIS} label={label(spec.x_label, "insideBottom")} />
        <YAxis type="number" dataKey="y" name={spec.y_label} domain={["auto", "auto"]} tickFormatter={compact} {...AXIS} width={60} label={{ ...label(spec.y_label, "insideLeft"), angle: -90 }} />
        <Tooltip {...TOOLTIP} cursor={{ strokeDasharray: "3 3" }} />
        <Scatter data={spec.data} fill="#6366f1" fillOpacity={0.6} animationDuration={800} />
      </ScatterChart>
    </ResponsiveContainer>
  );
}
