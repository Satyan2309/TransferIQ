"use client";

import {
  PolarAngleAxis,
  PolarGrid,
  PolarRadiusAxis,
  Radar,
  RadarChart,
  ResponsiveContainer,
  Tooltip,
} from "recharts";
import { RadarTrait } from "@/lib/api";

type PlayerRadarChartProps = {
  traits: RadarTrait[];
  height?: number;
  accentColor?: string;
  secondaryTraits?: RadarTrait[];
  primaryLabel?: string;
  secondaryLabel?: string;
};

export function PlayerRadarChart({
  traits,
  height = 280,
  accentColor = "#6366f1",
  secondaryTraits,
  primaryLabel = "Percentile",
  secondaryLabel = "Comparison",
  showTraitSummary = false,
}: PlayerRadarChartProps & { showTraitSummary?: boolean }) {
  const data = traits.map((item, idx) => ({
    trait: item.trait,
    score: item.score,
    raw: item.raw,
    secondary: secondaryTraits?.[idx]?.score ?? undefined,
    secondaryRaw: secondaryTraits?.[idx]?.raw ?? undefined,
  }));

  return (
    <div className="w-full">
      <div style={{ width: "100%", height }}>
        <ResponsiveContainer width="100%" height="100%">
          <RadarChart data={data} cx="50%" cy="50%" outerRadius="70%">
            <PolarGrid stroke="rgba(255,255,255,0.10)" />
            <PolarAngleAxis
              dataKey="trait"
              tick={{ fill: "#cbd5e1", fontSize: 11, fontWeight: 500 }}
            />
            <PolarRadiusAxis
              angle={30}
              domain={[0, 100]}
              tick={false}
              axisLine={false}
            />
            <Radar
              name={primaryLabel}
              dataKey="score"
              stroke={accentColor}
              strokeWidth={2.2}
              fill={accentColor}
              fillOpacity={0.34}
            />
            {secondaryTraits && (
              <Radar
                name={secondaryLabel}
                dataKey="secondary"
                stroke="#34d399"
                strokeWidth={2}
                fill="#34d399"
                fillOpacity={0.18}
              />
            )}
            <Tooltip
              contentStyle={{
                background: "#131926",
                border: "1px solid rgba(255,255,255,0.14)",
                borderRadius: 12,
                fontSize: 12,
                color: "#fff",
              }}
              formatter={(value, name, props) => {
                const payload = props?.payload as
                  | { raw?: string; secondaryRaw?: string }
                  | undefined;
                const rawVal =
                  name === secondaryLabel ? payload?.secondaryRaw : payload?.raw;
                return [
                  `${Number(value).toFixed(0)}th pct${rawVal ? ` (${rawVal})` : ""}`,
                  String(name),
                ];
              }}
            />
          </RadarChart>
        </ResponsiveContainer>
      </div>

      {showTraitSummary && (
        <div className="grid grid-cols-3 gap-1.5 mt-2">
          {traits.map((t) => (
            <div
              key={t.trait}
              className="rounded-lg border border-white/[0.06] bg-white/[0.02] px-2 py-1.5 text-center"
            >
              <div className="text-[10px] text-slate-400 truncate">{t.trait}</div>
              <div className="text-[11px] font-bold text-white">
                {t.raw}{" "}
                <span className="text-[10px] font-normal text-indigo-300">
                  ({Math.round(t.score)}%)
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

