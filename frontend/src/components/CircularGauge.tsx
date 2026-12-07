"use client";

type CircularGaugeProps = {
  label: string;
  value: number;
  subtitle: string;
  color?: string;
};

export function CircularGauge({
  label,
  value,
  subtitle,
  color = "#eab308",
}: CircularGaugeProps) {
  const clamped = Math.max(0, Math.min(100, value));
  const radius = 34;
  const circumference = 2 * Math.PI * radius;
  const strokeDashoffset = circumference - (clamped / 100) * circumference;

  return (
    <div className="flex flex-col items-center text-center rounded-2xl border border-white/[0.07] bg-white/[0.02] p-3.5">
      <div className="relative h-20 w-20 flex items-center justify-center">
        <svg className="h-20 w-20 -rotate-90" viewBox="0 0 84 84">
          <circle
            cx="42"
            cy="42"
            r={radius}
            fill="transparent"
            stroke="rgba(255,255,255,0.08)"
            strokeWidth="7"
          />
          <circle
            cx="42"
            cy="42"
            r={radius}
            fill="transparent"
            stroke={color}
            strokeWidth="7"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={strokeDashoffset}
            className="transition-all duration-700"
          />
        </svg>
        <span className="absolute text-sm font-extrabold text-white">
          {Math.round(clamped)}%
        </span>
      </div>
      <div className="mt-2 text-[11px] font-semibold text-slate-200">
        {label}
      </div>
      <div className="text-[10px] text-slate-400 mt-0.5">{subtitle}</div>
    </div>
  );
}

