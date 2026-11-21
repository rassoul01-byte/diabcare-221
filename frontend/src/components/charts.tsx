"use client";

import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Scatter,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { dateFr, dateTimeFr, glyZone, num, zoneColor } from "@/lib/format";

const axis = { stroke: "#b0b9c9", fontSize: 12, tickLine: false, axisLine: false } as const;
const grid = <CartesianGrid strokeDasharray="3 6" stroke="#e5e9ef" vertical={false} />;

function Tip({ active, payload, label: l, fmt }: any) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-2xl border border-ink-100 bg-white/95 px-3.5 py-2.5 text-sm shadow-xl backdrop-blur">
      <p className="mb-1 text-xs font-semibold text-ink-500">{fmt ? fmt(l, payload) : l}</p>
      {payload.filter((p: any) => p.value !== undefined && p.value !== null).map((p: any) => (
        <p key={p.dataKey} className="flex items-center gap-2 font-semibold text-ink-900">
          <span className="h-2 w-2 rounded-full" style={{ background: p.color || p.stroke || p.fill }} />
          {p.name}: {num(p.value)} {p.unit || ""}
        </p>
      ))}
    </div>
  );
}

/** Glycémie : points colorés par zone + moyenne glissante + bande cible */
export function GlucoseChart({ points, serie, min = 0.7, max = 1.8, height = 260 }: { points: { le: string; valeur: number }[]; serie?: { date: string; moyenne_7j: number }[]; min?: number; max?: number; height?: number }) {
  const data = points.map((p) => ({ t: new Date(p.le).getTime(), v: p.valeur }));
  const avg = (serie || []).map((s) => ({ t: new Date(s.date + "T12:00:00").getTime(), m: s.moyenne_7j }));
  const all = [...data, ...avg].sort((a, b) => a.t - b.t);
  const top = Math.max(2.6, ...data.map((d) => d.v)) + 0.2;
  return (
    <ResponsiveContainer width="100%" height={height}>
      <ComposedChart data={all} margin={{ top: 10, right: 8, left: -18, bottom: 0 }}>
        {grid}
        <ReferenceArea y1={min} y2={max} fill="#10b98a" fillOpacity={0.08} stroke="none" />
        <ReferenceLine y={min} stroke="#10b98a" strokeDasharray="4 4" strokeOpacity={0.6} />
        <ReferenceLine y={max} stroke="#10b98a" strokeDasharray="4 4" strokeOpacity={0.6} />
        <XAxis dataKey="t" type="number" scale="time" domain={["dataMin", "dataMax"]} tickFormatter={(t) => dateFr(new Date(t), { day: "2-digit", month: "short" })} {...axis} minTickGap={30} />
        <YAxis domain={[0, Math.ceil(top * 2) / 2]} tickFormatter={(v) => num(v, 1)} {...axis} width={44} />
        <Tooltip content={<Tip fmt={(t: number) => dateTimeFr(new Date(t))} />} />
        <Line dataKey="m" name="Moyenne 7 j" stroke="#04785f" strokeWidth={2.5} dot={false} connectNulls type="monotone" unit="g/L" />
        <Scatter dataKey="v" name="Glycémie" shape={(p: any) => (p.payload.v === undefined ? <g /> : <circle cx={p.cx} cy={p.cy} r={4.5} fill={zoneColor[glyZone(p.payload.v, min, max)]} stroke="#fff" strokeWidth={1.5} />)} />
      </ComposedChart>
    </ResponsiveContainer>
  );
}

export function Sparkline({ data, color = "#ffffff", height = 56 }: { data: { v: number }[]; color?: string; height?: number }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 4, right: 0, left: 0, bottom: 0 }}>
        <defs>
          <linearGradient id="spark" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor={color} stopOpacity={0.5} />
            <stop offset="1" stopColor={color} stopOpacity={0} />
          </linearGradient>
        </defs>
        <Area type="monotone" dataKey="v" stroke={color} strokeWidth={2} fill="url(#spark)" dot={false} isAnimationActive />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function LinesChart({ data, x, lines, height = 240, refs, unit, domain }: { data: any[]; x: string; lines: { key: string; name: string; color: string }[]; height?: number; refs?: { y: number; color: string; label?: string }[]; unit?: string; domain?: [number | string, number | string] }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 10, right: 8, left: -18, bottom: 0 }}>
        {grid}
        <XAxis dataKey={x} tickFormatter={(v) => dateFr(v, { day: "2-digit", month: "short" })} {...axis} minTickGap={24} />
        <YAxis {...axis} width={44} domain={domain || ["auto", "auto"]} />
        <Tooltip content={<Tip fmt={(v: string) => dateFr(v)} />} />
        {refs?.map((r) => <ReferenceLine key={r.y} y={r.y} stroke={r.color} strokeDasharray="4 4" label={r.label ? { value: r.label, fill: r.color, fontSize: 11, position: "insideTopRight" } : undefined} />)}
        {lines.map((l) => <Line key={l.key} dataKey={l.key} name={l.name} stroke={l.color} strokeWidth={2.5} dot={{ r: 3, fill: l.color }} activeDot={{ r: 5 }} type="monotone" unit={unit} connectNulls />)}
      </LineChart>
    </ResponsiveContainer>
  );
}

export function BarsChart({ data, x, y, name, color = "#10b98a", height = 220, target, unit, fmtX }: { data: any[]; x: string; y: string; name: string; color?: string; height?: number; target?: number; unit?: string; fmtX?: (v: any) => string }) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 10, right: 8, left: -18, bottom: 0 }}>
        {grid}
        <XAxis dataKey={x} tickFormatter={fmtX || ((v) => dateFr(v, { day: "2-digit", month: "short" }))} {...axis} />
        <YAxis {...axis} width={44} />
        <Tooltip cursor={{ fill: "rgba(16,185,138,.06)" }} content={<Tip fmt={fmtX || ((v: string) => dateFr(v))} />} />
        {target && <ReferenceLine y={target} stroke="#fe7c11" strokeDasharray="5 5" label={{ value: `Objectif ${target}`, fill: "#ef6107", fontSize: 11, position: "insideTopRight" }} />}
        <Bar dataKey={y} name={name} fill={color} radius={[8, 8, 3, 3]} unit={unit} maxBarSize={40} />
      </BarChart>
    </ResponsiveContainer>
  );
}

/** Répartition bas / cible / haut en barre empilée horizontale */
export function ZoneBar({ bas, cible, haut }: { bas: number; cible: number; haut: number }) {
  const parts = [
    { v: bas, c: "bg-amber-400", l: "Sous la cible" },
    { v: cible, c: "bg-brand-500", l: "Dans la cible" },
    { v: haut, c: "bg-sun-500", l: "Au-dessus" },
  ];
  return (
    <div>
      <div className="flex h-3 overflow-hidden rounded-full bg-ink-100">
        {parts.map((p) => <div key={p.l} className={p.c} style={{ width: `${p.v || 0}%`, transition: "width .8s" }} />)}
      </div>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-500">
        {parts.map((p) => <span key={p.l} className="flex items-center gap-1.5"><span className={`h-2 w-2 rounded-full ${p.c}`} />{p.l} <b className="text-ink-800">{num(p.v, 0)} %</b></span>)}
      </div>
    </div>
  );
}
