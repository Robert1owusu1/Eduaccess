"use client";

import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export interface WerPoint {
  version: string;
  base: number | null;
  personal: number;
}

/** Word error rate per adapter version on the learner's held-out clips (lower is better). */
export function WerChart({ data }: { data: WerPoint[] }) {
  return (
    <div className="h-64 w-full" role="img" aria-label="Word error rate of the base model and the personal model for each version">
      <ResponsiveContainer>
        <LineChart data={data} margin={{ top: 8, right: 16, bottom: 0, left: -8 }}>
          <CartesianGrid stroke="#e7e5e4" vertical={false} />
          <XAxis dataKey="version" tickLine={false} axisLine={false} fontSize={12} />
          <YAxis tickFormatter={(v: number) => `${Math.round(v * 100)}%`} domain={[0, "auto"]} tickLine={false}
                 axisLine={false} fontSize={12} />
          <Tooltip formatter={(v) => (typeof v === "number" ? `${(v * 100).toFixed(1)}%` : String(v ?? ""))} />
          <Legend iconType="plainline" />
          <Line name="Base model" dataKey="base" stroke="#a8a29e" strokeDasharray="4 4" strokeWidth={2} dot={false} />
          <Line name="Personal model" dataKey="personal" stroke="#1d7a46" strokeWidth={2.5} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
