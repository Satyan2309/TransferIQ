"use client";

import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  CheckCircle2,
  Cpu,
  FileBarChart,
  Layers,
  LoaderCircle,
  ShieldCheck,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import {
  ModelAnalyticsResponse,
  apiGet,
  formatCompactEuro,
  formatExactEuro,
} from "@/lib/api";

export default function ModelAnalyticsPage() {
  const { user, loading: authLoading } = useAuth();
  const [data, setData] = useState<ModelAnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (authLoading || !user) return;
    const controller = new AbortController();
    apiGet<ModelAnalyticsResponse>("/api/v1/analytics/model", controller.signal)
      .then(setData)
      .catch((err) => {
        if (err instanceof Error && err.name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load model report.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [authLoading, user]);

  const expC = data?.rolling_summary.find((m) => m.model === "experiment_c");
  const naive = data?.rolling_summary.find((m) => m.model === "naive_current_value");
  const features = (data?.metadata?.features as string[] | undefined) || [];

  return (
    <AppShell breadcrumb="Model & ROI Analytics">
      <div className="max-w-[1540px] mx-auto px-4 sm:px-8 py-6 space-y-6">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white flex items-center gap-2.5">
            <FileBarChart size={22} className="text-emerald-400" />
            Experiment C Model Evaluation &amp; Backtesting
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Expanding-window chronological validation across 6 unseen cohorts (4,775 test predictions).
          </p>
        </div>

        {loading ? (
          <div className="flex items-center justify-center py-24 rounded-2xl border border-white/[0.08] bg-[#121723]">
            <LoaderCircle className="animate-spin text-emerald-400 mr-2" size={24} />
            <span className="text-xs text-slate-300">Loading evaluation reports...</span>
          </div>
        ) : error || !data ? (
          <div className="rounded-2xl border border-rose-400/25 bg-rose-500/10 p-6 text-xs text-rose-200">
            {error || "Model report unavailable."}
          </div>
        ) : (
          <>
            {/* Summary Metrics */}
            <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
              <div className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5">
                <div className="text-xs text-slate-400">Experiment C MAE</div>
                <div className="text-2xl font-extrabold text-white mt-2">
                  {formatExactEuro(expC?.MAE)}
                </div>
                <div className="text-[11px] text-emerald-400 mt-1">
                  vs Naive {formatExactEuro(naive?.MAE)} (-{expC?.MAE_improvement_vs_naive_pct?.toFixed(2)}%)
                </div>
              </div>

              <div className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5">
                <div className="text-xs text-slate-400">Rolling R² Score</div>
                <div className="text-2xl font-extrabold text-white mt-2">
                  {expC?.R2?.toFixed(4)}
                </div>
                <div className="text-[11px] text-slate-400 mt-1">
                  Naive R²: {naive?.R2?.toFixed(4)}
                </div>
              </div>

              <div className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5">
                <div className="text-xs text-slate-400">Median Absolute Error</div>
                <div className="text-2xl font-extrabold text-white mt-2">
                  {formatExactEuro(expC?.Median_AE)}
                </div>
                <div className="text-[11px] text-slate-400 mt-1">
                  Naive Median AE: {formatExactEuro(naive?.Median_AE)}
                </div>
              </div>

              <div className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5">
                <div className="text-xs text-slate-400">Training Footprint</div>
                <div className="text-2xl font-extrabold text-white mt-2">
                  {Number(data.metadata.training_examples || 59784).toLocaleString()}
                </div>
                <div className="text-[11px] text-violet-300 mt-1">
                  {String(data.metadata.feature_count || 33)} leakage-safe features · α ={" "}
                  {String(data.metadata.calibration_alpha || 0.7)}
                </div>
              </div>
            </section>

            {/* Cohort MAE Comparison Chart */}
            <section className="grid grid-cols-1 xl:grid-cols-[1.3fr_0.7fr] gap-5">
              <div className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5 sm:p-6 min-w-0">
                <h2 className="text-base font-bold text-white mb-1">
                  Cohort MAE: Experiment C vs Naive Baseline
                </h2>
                <p className="text-xs text-slate-400 mb-4">
                  Lower MAE indicates stronger 1-year market valuation accuracy on unseen cohorts
                </p>

                <div className="h-72 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={data.rolling_by_date}
                      margin={{ top: 10, right: 12, left: 0, bottom: 0 }}
                    >
                      <CartesianGrid
                        stroke="rgba(255,255,255,0.06)"
                        strokeDasharray="3 4"
                        vertical={false}
                      />
                      <XAxis
                        dataKey="prediction_date"
                        tick={{ fill: "#94a3b8", fontSize: 11 }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <YAxis
                        tickFormatter={(v) => formatCompactEuro(Number(v))}
                        tick={{ fill: "#94a3b8", fontSize: 11 }}
                        axisLine={false}
                        tickLine={false}
                        width={60}
                      />
                      <Tooltip
                        contentStyle={{
                          background: "#161d2d",
                          border: "1px solid rgba(255,255,255,0.14)",
                          borderRadius: 12,
                          fontSize: 12,
                          color: "#fff",
                        }}
                        formatter={(val) => formatExactEuro(Number(val))}
                      />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                      <Bar
                        dataKey="naive_MAE"
                        name="Naive Baseline MAE"
                        fill="#475569"
                        radius={[6, 6, 0, 0]}
                      />
                      <Bar
                        dataKey="model_MAE"
                        name="Experiment C MAE"
                        fill="#8b5cf6"
                        radius={[6, 6, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5 sm:p-6 space-y-4">
                <div className="flex items-center gap-2">
                  <Cpu size={18} className="text-violet-400" />
                  <h2 className="text-sm font-bold text-white">
                    Model Specification
                  </h2>
                </div>

                <div className="space-y-2.5 text-xs">
                  <div className="flex justify-between py-1.5 border-b border-white/[0.06]">
                    <span className="text-slate-400">Algorithm</span>
                    <span className="font-semibold text-white">
                      {String(data.metadata.model || "HistGradientBoostingRegressor")}
                    </span>
                  </div>
                  <div className="flex justify-between py-1.5 border-b border-white/[0.06]">
                    <span className="text-slate-400">Training Window</span>
                    <span className="font-semibold text-white">
                      {String(data.metadata.training_prediction_date_min)} →{" "}
                      {String(data.metadata.training_prediction_date_max)}
                    </span>
                  </div>
                  <div className="flex justify-between py-1.5 border-b border-white/[0.06]">
                    <span className="text-slate-400">Calibration Alpha</span>
                    <span className="font-semibold text-emerald-300">
                      {String(data.metadata.calibration_alpha)}
                    </span>
                  </div>
                  <div className="flex justify-between py-1.5">
                    <span className="text-slate-400">Leakage Safeguard</span>
                    <span className="font-semibold text-sky-300 flex items-center gap-1">
                      <ShieldCheck size={13} /> 90-day cutoff
                    </span>
                  </div>
                </div>

                <div className="pt-2 border-t border-white/[0.07]">
                  <div className="text-[11px] font-bold text-slate-300 mb-2 flex items-center gap-1.5">
                    <Layers size={13} className="text-violet-400" /> 33 Engineered Features
                  </div>
                  <div className="max-h-48 overflow-y-auto flex flex-wrap gap-1.5 pr-1">
                    {features.map((f) => (
                      <span
                        key={f}
                        className="inline-flex items-center gap-1 rounded-md border border-white/10 bg-white/[0.03] px-2 py-0.5 text-[10px] text-slate-300"
                      >
                        <CheckCircle2 size={10} className="text-emerald-400" />
                        {f}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            </section>
          </>
        )}
      </div>
    </AppShell>
  );
}

