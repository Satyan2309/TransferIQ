"use client";

/* eslint-disable @next/next/no-img-element */

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  Activity,
  ArrowRight,
  BrainCircuit,
  Clock3,
  LoaderCircle,
  ShieldAlert,
  Sparkles,
  Target,
  Users,
  Wallet,
  Zap,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import {
  ClubHubResponse,
  apiGet,
  formatCompactEuro,
  formatExactEuro,
  getInitials,
} from "@/lib/api";

function ClubHubContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { user, loading: authLoading } = useAuth();
  const clubFromUrl = searchParams.get("club");
  const selectedClub = clubFromUrl || user?.preferred_club || "Global Market";

  const [hub, setHub] = useState<ClubHubResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (authLoading || !user) return;
    const controller = new AbortController();
    async function loadHub() {
      setLoading(true);
      setError("");
      try {
        const query =
          selectedClub && selectedClub !== "Global Market"
            ? `?club=${encodeURIComponent(selectedClub)}`
            : "?club=Global+Market";
        const res = await apiGet<ClubHubResponse>(
          `/api/v1/analytics/hub${query}`,
          controller.signal
        );
        setHub(res);
      } catch (err) {
        if (err instanceof Error && err.name === "AbortError") return;
        setError(
          err instanceof Error
            ? err.message
            : "Unable to connect to the TransferIQ FastAPI backend."
        );
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    void loadHub();
    return () => controller.abort();
  }, [selectedClub, authLoading, user]);

  function handleClubChange(club: string) {
    if (club === "Global Market") {
      router.push("/hub?club=Global+Market");
    } else {
      router.push(`/hub?club=${encodeURIComponent(club)}`);
    }
  }

  return (
    <AppShell
      breadcrumb={
        selectedClub === "Global Market"
          ? "Club Hub"
          : `Club Hub · ${selectedClub}`
      }
      selectedClub={selectedClub}
      onSelectClub={handleClubChange}
      availableClubs={hub?.available_clubs || []}
    >
      <div className="max-w-[1540px] mx-auto px-4 sm:px-8 py-6 space-y-6">
        <section className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-[10px] font-bold tracking-[0.16em] text-slate-400">
              <span className="h-0.5 w-4 bg-violet-400" />
              TRANSFERIQ INTELLIGENCE
            </div>
            <h1 className="text-3xl sm:text-4xl font-extrabold tracking-tight text-white mt-1.5">
              {hub?.scope || selectedClub}{" "}
              <span className="text-violet-400">Hub.</span>
            </h1>
            <p className="text-xs text-slate-400 mt-1">
              Live database telemetry, Experiment C valuation signals &amp; positional squad depth.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              href="/scouting"
              className="inline-flex items-center gap-2 rounded-xl border border-white/10 bg-[#141926] hover:bg-white/5 px-4 py-2.5 text-xs font-semibold text-slate-200 transition"
            >
              <Users size={15} className="text-sky-400" />
              Open Scouting Explorer
            </Link>
            <Link
              href="/compare"
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 px-4 py-2.5 text-xs font-bold text-white shadow-lg shadow-violet-950/40 transition"
            >
              <Sparkles size={15} />
              Compare Players &amp; Predict
              <ArrowRight size={14} />
            </Link>
          </div>
        </section>

        {loading && !hub ? (
          <div className="flex flex-col items-center justify-center py-24 rounded-2xl border border-white/[0.07] bg-[#111622]">
            <LoaderCircle className="animate-spin text-violet-400 mb-3" size={32} />
            <p className="text-xs text-slate-400">
              Aggregating player valuations &amp; squad analytics...
            </p>
          </div>
        ) : error ? (
          <div className="rounded-2xl border border-rose-400/25 bg-rose-500/10 p-6 text-sm text-rose-200">
            <strong>Backend unavailable:</strong> {error}. Make sure FastAPI is running on{" "}
            <code className="text-white">http://127.0.0.1:8000</code>.
          </div>
        ) : hub ? (
          <>
            <section className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
              <div className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-slate-400">
                    {hub.is_club_filtered ? "Total Squad Value" : "Active Market Total"}
                  </span>
                  <div className="h-9 w-9 rounded-xl bg-violet-500/15 text-violet-300 flex items-center justify-center">
                    <Wallet size={17} />
                  </div>
                </div>
                <div className="text-3xl font-extrabold text-white mt-3">
                  {formatCompactEuro(hub.kpis.total_market_value)}
                </div>
                <div className="flex justify-between text-[11px] mt-2">
                  <span className="text-violet-300 font-medium">
                    Avg {formatCompactEuro(hub.kpis.average_market_value)}
                  </span>
                  <span className="text-slate-500">Latest snapshot</span>
                </div>
              </div>

              <div className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-slate-400">Players Tracked</span>
                  <div className="h-9 w-9 rounded-xl bg-sky-500/15 text-sky-300 flex items-center justify-center">
                    <Users size={17} />
                  </div>
                </div>
                <div className="text-3xl font-extrabold text-white mt-3">
                  {hub.kpis.players_tracked.toLocaleString()}
                </div>
                <div className="flex justify-between text-[11px] mt-2">
                  <span className="text-sky-300 font-medium">
                    Avg age {hub.kpis.average_age ? `${hub.kpis.average_age} yrs` : "—"}
                  </span>
                  <span className="text-slate-500">Active valued</span>
                </div>
              </div>

              <div className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-slate-400">Model Accuracy (R²)</span>
                  <div className="h-9 w-9 rounded-xl bg-emerald-500/15 text-emerald-300 flex items-center justify-center">
                    <BrainCircuit size={17} />
                  </div>
                </div>
                <div className="text-3xl font-extrabold text-white mt-3">
                  {(hub.kpis.model_r2 * 100).toFixed(1)}%
                </div>
                <div className="flex justify-between text-[11px] mt-2">
                  <span className="text-emerald-300 font-medium">
                    +{hub.kpis.mae_improvement_pct.toFixed(2)}% vs naive
                  </span>
                  <span className="text-slate-500">
                    MAE {formatCompactEuro(hub.kpis.model_mae)}
                  </span>
                </div>
              </div>

              <div className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-slate-400">Expiring Contracts</span>
                  <div className="h-9 w-9 rounded-xl bg-amber-500/15 text-amber-300 flex items-center justify-center">
                    <Clock3 size={17} />
                  </div>
                </div>
                <div className="text-3xl font-extrabold text-white mt-3">
                  {hub.kpis.expiring_contracts.toLocaleString()}
                </div>
                <div className="flex justify-between text-[11px] mt-2">
                  <span className="text-amber-300 font-medium">2025–2026 window</span>
                  <span className="text-slate-500">Renewal watch</span>
                </div>
              </div>
            </section>

            <section className="grid grid-cols-1 xl:grid-cols-[1.05fr_0.95fr] gap-5">
              <div className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5 flex flex-col justify-between">
                <div>
                  <div className="flex items-center justify-between mb-4">
                    <div className="flex items-center gap-2.5">
                      <div className="h-9 w-9 rounded-xl bg-violet-500/15 text-violet-300 flex items-center justify-center">
                        <Zap size={17} />
                      </div>
                      <div>
                        <h2 className="text-sm font-bold text-white">
                          AI Intelligence Feed
                        </h2>
                        <p className="text-[11px] text-slate-400">
                          Automated signals computed from {hub.scope} records
                        </p>
                      </div>
                    </div>
                    <Link
                      href="/analytics"
                      className="text-[11px] font-semibold text-violet-300 hover:text-violet-200"
                    >
                      Model metrics →
                    </Link>
                  </div>

                  <div className="space-y-3">
                    {hub.alerts.map((alert) => {
                      const badgeStyles =
                        alert.color === "green"
                          ? "bg-emerald-500/15 text-emerald-300 border-emerald-400/25"
                          : alert.color === "orange"
                            ? "bg-amber-500/15 text-amber-300 border-amber-400/25"
                            : "bg-sky-500/15 text-sky-300 border-sky-400/25";
                      return (
                        <Link
                          key={`${alert.type}-${alert.player_id}`}
                          href={`/players/${alert.player_id}`}
                          className="block rounded-xl border border-white/[0.07] bg-white/[0.02] hover:bg-white/[0.05] hover:border-violet-400/30 p-3.5 transition"
                        >
                          <div className="flex items-center justify-between gap-2 mb-1">
                            <span
                              className={`text-[10px] font-bold px-2 py-0.5 rounded border ${badgeStyles}`}
                            >
                              {alert.type}
                            </span>
                            <span className="text-[10px] text-slate-500">
                              {alert.tag_time}
                            </span>
                          </div>
                          <div className="text-xs font-bold text-white">
                            {alert.title}
                          </div>
                          <p className="text-[11px] text-slate-400 mt-0.5">
                            {alert.description}
                          </p>
                        </Link>
                      );
                    })}
                  </div>
                </div>
              </div>

              <div className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5 flex flex-col justify-between min-w-0">
                <div className="flex items-center justify-between gap-3 mb-4">
                  <div className="flex items-center gap-2.5">
                    <div className="h-9 w-9 rounded-xl bg-sky-500/15 text-sky-300 flex items-center justify-center">
                      <Activity size={17} />
                    </div>
                    <div>
                      <h2 className="text-sm font-bold text-white">
                        Historical Valuation Trajectory
                      </h2>
                      <p className="text-[11px] text-slate-400">
                        {hub.is_club_filtered
                          ? `Aggregate value across ${hub.scope} players (2016–present)`
                          : "Aggregate value across top 250 tracked players (2016–present)"}
                      </p>
                    </div>
                  </div>
                </div>

                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart
                      data={hub.market_trend}
                      margin={{ top: 10, right: 12, left: 0, bottom: 0 }}
                    >
                      <defs>
                        <linearGradient id="clubTrend" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="0%" stopColor="#8b5cf6" stopOpacity={0.35} />
                          <stop offset="95%" stopColor="#8b5cf6" stopOpacity={0.02} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid
                        stroke="rgba(255,255,255,0.06)"
                        strokeDasharray="3 4"
                        vertical={false}
                      />
                      <XAxis
                        dataKey="year"
                        tick={{ fill: "#8b95aa", fontSize: 11 }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <YAxis
                        tickFormatter={(v) => formatCompactEuro(Number(v))}
                        tick={{ fill: "#8b95aa", fontSize: 11 }}
                        axisLine={false}
                        tickLine={false}
                        width={62}
                      />
                      <Tooltip
                        contentStyle={{
                          background: "#161d2d",
                          border: "1px solid rgba(255,255,255,0.14)",
                          borderRadius: 12,
                          fontSize: 12,
                          color: "#fff",
                        }}
                        formatter={(val) => [
                          formatExactEuro(Number(val)),
                          "Total Market Value",
                        ]}
                      />
                      <Area
                        type="monotone"
                        dataKey="total_value"
                        stroke="#a78bfa"
                        strokeWidth={2.5}
                        fill="url(#clubTrend)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </section>

            <section className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5">
              <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
                <div className="flex items-center gap-2.5">
                  <div className="h-9 w-9 rounded-xl bg-emerald-500/15 text-emerald-300 flex items-center justify-center">
                    <Target size={17} />
                  </div>
                  <div>
                    <h2 className="text-sm font-bold text-white">
                      Top Valued &amp; Scouted Players ({hub.scope})
                    </h2>
                    <p className="text-[11px] text-slate-400">
                      Click any player card to open full valuation timeline &amp; Experiment C forecast
                    </p>
                  </div>
                </div>

                <Link
                  href="/scouting"
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-violet-300 hover:text-violet-200"
                >
                  Explore all players <ArrowRight size={14} />
                </Link>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
                {hub.watchlist.map((p) => (
                  <Link
                    key={p.player_id}
                    href={`/players/${p.player_id}`}
                    className="group rounded-xl border border-white/[0.08] bg-[#161c2b] hover:border-violet-400/45 p-4 transition flex flex-col justify-between"
                  >
                    <div>
                      <div className="flex items-center gap-3">
                        {p.player_image_url ? (
                          <img
                            src={p.player_image_url}
                            alt={p.player_name}
                            className="h-11 w-11 rounded-xl object-cover bg-slate-800 shrink-0"
                          />
                        ) : (
                          <div className="h-11 w-11 rounded-xl bg-violet-500/20 text-violet-300 flex items-center justify-center text-xs font-bold shrink-0">
                            {getInitials(p.player_name)}
                          </div>
                        )}
                        <div className="min-w-0 flex-1">
                          <div className="text-sm font-bold text-white group-hover:text-violet-300 truncate transition">
                            {p.player_name}
                          </div>
                          <div className="text-[11px] text-slate-400 truncate">
                            {p.position || p.main_position_group} ·{" "}
                            {p.age_years ? `${Math.floor(p.age_years)}y` : "—"} ·{" "}
                            {p.current_club_name || "—"}
                          </div>
                        </div>
                        {p.scouting_score !== null &&
                          p.scouting_score !== undefined && (
                            <span className="rounded-lg bg-emerald-500/15 text-emerald-300 px-2 py-1 text-xs font-extrabold">
                              {Math.round(p.scouting_score)}
                            </span>
                          )}
                      </div>
                    </div>

                    <div className="mt-4 pt-3 border-t border-white/[0.07] flex items-center justify-between text-xs">
                      <div>
                        <div className="text-[10px] text-slate-400">Market Value</div>
                        <div className="font-bold text-white">
                          {formatCompactEuro(p.latest_market_value)}
                        </div>
                      </div>
                      <div className="text-right">
                        <div className="text-[10px] text-slate-400">
                          Season Output
                        </div>
                        <div className="font-semibold text-violet-300">
                          {p.appearances ?? 0} apps ·{" "}
                          {((p.goals_per_90 ?? 0) + (p.assists_per_90 ?? 0)).toFixed(2)}{" "}
                          G+A/90
                        </div>
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
            </section>

            <section className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5">
              <div className="flex items-center gap-2 mb-4">
                <ShieldAlert size={17} className="text-sky-400" />
                <div>
                  <h2 className="text-sm font-bold text-white">
                    Squad Positional Depth &amp; Value Share
                  </h2>
                  <p className="text-[11px] text-slate-400">
                    Positional allocation and average age profile across {hub.scope}
                  </p>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
                {hub.position_needs.map((pos) => {
                  const tagColor =
                    pos.priority === "CRITICAL"
                      ? "bg-rose-500/20 text-rose-300 border-rose-400/30"
                      : pos.priority === "HIGH"
                        ? "bg-sky-500/20 text-sky-300 border-sky-400/30"
                        : "bg-slate-500/20 text-slate-300 border-white/10";

                  const barColor =
                    pos.priority === "CRITICAL"
                      ? "bg-rose-500"
                      : pos.priority === "HIGH"
                        ? "bg-sky-500"
                        : "bg-indigo-500";

                  return (
                    <div
                      key={pos.position}
                      className="rounded-xl border border-white/[0.07] bg-[#161c2b] p-4"
                    >
                      <div className="flex items-center justify-between mb-2">
                        <span className="text-xs font-bold text-white">
                          {pos.position}
                        </span>
                        <span
                          className={`text-[9px] font-bold px-2 py-0.5 rounded border ${tagColor}`}
                        >
                          {pos.priority}
                        </span>
                      </div>

                      <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden mb-2.5">
                        <div
                          className={`h-full rounded-full ${barColor}`}
                          style={{ width: `${Math.min(100, Math.max(6, pos.share_pct))}%` }}
                        />
                      </div>

                      <div className="flex items-center justify-between text-[11px] text-slate-400">
                        <span>
                          {pos.count.toLocaleString()} players · Avg{" "}
                          {pos.avg_age ? `${pos.avg_age}y` : "—"}
                        </span>
                        <strong className="text-slate-200">{pos.share_pct}%</strong>
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>
          </>
        ) : null}
      </div>
    </AppShell>
  );
}

export default function ClubHubPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-[#0a0d14] flex items-center justify-center text-white">
          <LoaderCircle className="animate-spin text-violet-400" size={32} />
        </div>
      }
    >
      <ClubHubContent />
    </Suspense>
  );
}

