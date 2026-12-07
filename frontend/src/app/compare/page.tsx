"use client";

/* eslint-disable @next/next/no-img-element */

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  BrainCircuit,
  LoaderCircle,
  Plus,
  Search,
  Sparkles,
  X,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { PlayerRadarChart } from "@/components/PlayerRadarChart";
import {
  PlayerDetails,
  PlayerSearchItem,
  PredictionResult,
  apiGet,
  apiPost,
  formatCompactEuro,
  getInitials,
} from "@/lib/api";

type ComparedEntry = {
  player_id: number;
  details: PlayerDetails;
  prediction: PredictionResult | null;
  prediction_error: string | null;
};

export default function ComparePage() {
  const { user, loading: authLoading } = useAuth();
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [entries, setEntries] = useState<ComparedEntry[]>([]);
  const [loadingCompare, setLoadingCompare] = useState(false);

  const [query, setQuery] = useState("");
  const [candidates, setCandidates] = useState<PlayerSearchItem[]>([]);
  const [searching, setSearching] = useState(false);

  // Load default top 2 players on first visit so the view is immediately useful
  useEffect(() => {
    if (authLoading || !user) return;
    const controller = new AbortController();
    async function loadDefaults() {
      try {
        const res = await apiGet<{ items: Array<{ player_id: number }> }>(
          "/api/v1/players/explore?limit=2&sort_by=latest_market_value&sort_order=desc",
          controller.signal
        );
        if (res.items?.length) {
          setSelectedIds(res.items.map((i) => i.player_id));
        }
      } catch {
        // Ignore if backend offline
      }
    }
    void loadDefaults();
    return () => controller.abort();
  }, [authLoading, user]);

  useEffect(() => {
    if (authLoading || !user || selectedIds.length === 0) {
      return;
    }
    const controller = new AbortController();
    async function runCompare() {
      setLoadingCompare(true);
      try {
        const data = await apiPost<ComparedEntry[]>(
          "/api/v1/analytics/compare",
          { player_ids: selectedIds },
          controller.signal
        );
        setEntries(data);
      } catch {
        if (!controller.signal.aborted) setEntries([]);
      } finally {
        if (!controller.signal.aborted) setLoadingCompare(false);
      }
    }
    void runCompare();
    return () => controller.abort();
  }, [selectedIds, authLoading, user]);

  useEffect(() => {
    const q = query.trim();
    if (q.length < 2) {
      return;
    }
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setSearching(true);
      try {
        const res = await apiGet<PlayerSearchItem[]>(
          `/api/v1/players/?q=${encodeURIComponent(q)}&limit=6`,
          controller.signal
        );
        setCandidates(Array.isArray(res) ? res : []);
      } catch {
        if (!controller.signal.aborted) setCandidates([]);
      } finally {
        if (!controller.signal.aborted) setSearching(false);
      }
    }, 240);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [query]);

  function addPlayer(pid: number) {
    if (selectedIds.includes(pid) || selectedIds.length >= 3) return;
    setSelectedIds((prev) => [...prev, pid]);
    setQuery("");
    setCandidates([]);
  }

  function removePlayer(pid: number) {
    setSelectedIds((prev) => {
      const next = prev.filter((id) => id !== pid);
      if (next.length === 0) setEntries([]);
      return next;
    });
  }

  const primary = entries[0];
  const secondary = entries[1];

  return (
    <AppShell breadcrumb="AI Player Compare">
      <div className="max-w-[1540px] mx-auto px-4 sm:px-8 py-6 space-y-6">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white flex items-center gap-2.5">
              <BrainCircuit size={22} className="text-violet-400" />
              AI Player Comparison &amp; Valuation Bench
            </h1>
            <p className="text-xs text-slate-400 mt-1">
              Compare up to 3 players side-by-side with overlaid percentile radars and Experiment C 1-year predictions.
            </p>
          </div>

          {/* Add Player Search */}
          <div className="relative w-full sm:w-80">
            <div className="flex items-center gap-2 rounded-xl border border-white/15 bg-[#121723] px-3 py-2.5">
              <Search size={15} className="text-slate-400" />
              <input
                value={query}
                onChange={(e) => {
                  const next = e.target.value;
                  setQuery(next);
                  if (next.trim().length < 2) setCandidates([]);
                }}
                disabled={selectedIds.length >= 3}
                placeholder={
                  selectedIds.length >= 3
                    ? "Max 3 players selected"
                    : "Add player to compare..."
                }
                className="w-full bg-transparent text-xs text-white placeholder:text-slate-500 outline-none"
              />
              {searching && <LoaderCircle className="animate-spin text-violet-400" size={14} />}
            </div>

            {candidates.length > 0 && (
              <div className="absolute left-0 right-0 mt-1.5 rounded-xl border border-white/15 bg-[#151c2c] shadow-2xl z-30 divide-y divide-white/[0.06] overflow-hidden">
                {candidates.map((c) => (
                  <button
                    key={c.player_id}
                    type="button"
                    onClick={() => addPlayer(c.player_id)}
                    className="w-full flex items-center justify-between px-3 py-2.5 text-left hover:bg-white/[0.05] text-xs transition"
                  >
                    <div className="min-w-0">
                      <div className="font-semibold text-white truncate">
                        {c.player_name}
                      </div>
                      <div className="text-[10px] text-slate-400 truncate">
                        {c.main_position || c.position} · {c.current_club_name || "—"}
                      </div>
                    </div>
                    <Plus size={14} className="text-violet-400 shrink-0" />
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>

        {loadingCompare ? (
          <div className="flex items-center justify-center py-24 rounded-2xl border border-white/[0.07] bg-[#121723]">
            <LoaderCircle className="animate-spin text-violet-400 mr-2" size={24} />
            <span className="text-xs text-slate-300">
              Running Experiment C predictions &amp; building comparison...
            </span>
          </div>
        ) : entries.length === 0 ? (
          <div className="py-20 text-center rounded-2xl border border-dashed border-white/10 text-xs text-slate-400">
            Search above to add up to 3 players to compare.
          </div>
        ) : (
          <>
            {/* Player Cards Row */}
            <section className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
              {entries.map((entry, idx) => {
                const p = entry.details.profile;
                const val = entry.details.valuation_summary;
                const pred = entry.prediction;
                return (
                  <div
                    key={entry.player_id}
                    className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5 flex flex-col justify-between"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex items-center gap-3 min-w-0">
                          {p.player_image_url ? (
                            <img
                              src={p.player_image_url}
                              alt={p.player_name || "Player"}
                              className="h-12 w-12 rounded-xl object-cover bg-slate-800 shrink-0"
                            />
                          ) : (
                            <div className="h-12 w-12 rounded-xl bg-violet-500/20 text-violet-300 flex items-center justify-center font-bold shrink-0">
                              {getInitials(p.player_name)}
                            </div>
                          )}
                          <div className="min-w-0">
                            <div className="text-sm font-bold text-white truncate">
                              {p.player_name}
                            </div>
                            <div className="text-[11px] text-slate-400 truncate">
                              {p.main_position_group} · {p.current_club_name || "—"}
                            </div>
                          </div>
                        </div>

                        <button
                          type="button"
                          onClick={() => removePlayer(entry.player_id)}
                          className="text-slate-500 hover:text-rose-400 p-1"
                          aria-label="Remove player"
                        >
                          <X size={16} />
                        </button>
                      </div>

                      <div className="grid grid-cols-2 gap-3 mt-4">
                        <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3">
                          <div className="text-[10px] text-slate-400">Latest Value</div>
                          <div className="text-lg font-extrabold text-white mt-0.5">
                            {formatCompactEuro(val.current_value)}
                          </div>
                        </div>
                        <div className="rounded-xl border border-violet-400/25 bg-violet-500/[0.08] p-3">
                          <div className="text-[10px] text-violet-200/80 flex items-center gap-1">
                            <Sparkles size={11} /> 1-Yr Forecast
                          </div>
                          <div className="text-lg font-extrabold text-amber-300 mt-0.5">
                            {pred
                              ? formatCompactEuro(pred.predicted_market_value)
                              : "N/A"}
                          </div>
                          {pred?.percentage_change !== null &&
                            pred?.percentage_change !== undefined && (
                              <div
                                className={`text-[10px] font-bold ${
                                  pred.percentage_change >= 0
                                    ? "text-emerald-400"
                                    : "text-rose-400"
                                }`}
                              >
                                {pred.percentage_change >= 0 ? "+" : ""}
                                {pred.percentage_change.toFixed(1)}%
                              </div>
                            )}
                        </div>
                      </div>

                      <div className="mt-4 space-y-2 text-xs">
                        <div className="flex justify-between text-slate-300">
                          <span className="text-slate-400">Age</span>
                          <strong>
                            {p.age_years ? `${Math.floor(p.age_years)} yrs` : "—"}
                          </strong>
                        </div>
                        <div className="flex justify-between text-slate-300">
                          <span className="text-slate-400">Career Peak</span>
                          <strong>{formatCompactEuro(val.highest_value)}</strong>
                        </div>
                        <div className="flex justify-between text-slate-300">
                          <span className="text-slate-400">Apps / Season</span>
                          <strong>{entry.details.latest_season?.appearances ?? "—"}</strong>
                        </div>
                        <div className="flex justify-between text-slate-300">
                          <span className="text-slate-400">G+A / 90</span>
                          <strong className="text-violet-300">
                            {entry.details.latest_season?.goal_contributions_per_90 !== null &&
                            entry.details.latest_season?.goal_contributions_per_90 !== undefined
                              ? entry.details.latest_season.goal_contributions_per_90.toFixed(2)
                              : "—"}
                          </strong>
                        </div>
                      </div>
                    </div>

                    <Link
                      href={`/players/${entry.player_id}`}
                      className="mt-4 pt-3 border-t border-white/[0.07] inline-flex items-center justify-between text-xs font-semibold text-indigo-300 hover:text-indigo-200"
                    >
                      <span>
                        {idx === 0 ? "Primary (Indigo)" : idx === 1 ? "Comparison (Emerald)" : "Player #3"} · Open profile
                      </span>
                      <ArrowRight size={14} />
                    </Link>
                  </div>
                );
              })}
            </section>

            {/* Overlaid Radar Comparison */}
            {primary && (
              <section className="rounded-2xl border border-white/[0.08] bg-[#121723] p-6">
                <div className="flex flex-wrap items-center justify-between gap-3 mb-2">
                  <div>
                    <h2 className="text-base font-bold text-white">
                      Overlaid Trait Radar
                    </h2>
                    <p className="text-xs text-slate-400">
                      Comparing {primary.details.profile.player_name}
                      {secondary ? ` vs ${secondary.details.profile.player_name}` : ""}
                    </p>
                  </div>
                  <div className="flex items-center gap-4 text-xs">
                    <span className="flex items-center gap-1.5 text-indigo-300">
                      <span className="h-2.5 w-2.5 rounded-full bg-indigo-500" />
                      {primary.details.profile.player_name}
                    </span>
                    {secondary && (
                      <span className="flex items-center gap-1.5 text-emerald-300">
                        <span className="h-2.5 w-2.5 rounded-full bg-emerald-400" />
                        {secondary.details.profile.player_name}
                      </span>
                    )}
                  </div>
                </div>

                <PlayerRadarChart
                  traits={primary.details.radar_traits}
                  secondaryTraits={secondary?.details.radar_traits}
                  primaryLabel={primary.details.profile.player_name || "Player 1"}
                  secondaryLabel={secondary?.details.profile.player_name || "Player 2"}
                  height={340}
                />
              </section>
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}
