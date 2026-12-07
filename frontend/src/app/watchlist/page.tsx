"use client";

/* eslint-disable @next/next/no-img-element */

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  ArrowRight,
  Bookmark,
  Check,
  Clock3,
  LoaderCircle,
  Settings2,
  Sparkles,
  Trash2,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import {
  PredictionLogItem,
  WatchlistItem,
  apiDelete,
  apiGet,
  apiPatch,
  formatCompactEuro,
  formatDateShort,
  getInitials,
} from "@/lib/api";

export default function WatchlistPage() {
  const { user, refreshSession } = useAuth();

  const [watchlist, setWatchlist] = useState<WatchlistItem[]>([]);
  const [predictions, setPredictions] = useState<PredictionLogItem[]>([]);
  const [loading, setLoading] = useState(true);

  const [fullNameDraft, setFullNameDraft] = useState<string | null>(null);
  const [preferredClubDraft, setPreferredClubDraft] = useState<string | null>(null);
  const [roleDraft, setRoleDraft] = useState<"scout" | "analyst" | "director" | null>(
    null
  );
  const [savingProfile, setSavingProfile] = useState(false);
  const [savedBanner, setSavedBanner] = useState("");

  const fullName = fullNameDraft ?? user?.full_name ?? "";
  const preferredClub = preferredClubDraft ?? user?.preferred_club ?? "Global Market";
  const role = roleDraft ?? user?.role ?? "scout";

  useEffect(() => {
    if (!user) return;
    const controller = new AbortController();
    async function load() {
      setLoading(true);
      try {
        const [wl, preds] = await Promise.all([
          apiGet<{ items: WatchlistItem[] }>(
            "/api/v1/workspace/watchlist",
            controller.signal
          ),
          apiGet<PredictionLogItem[]>(
            "/api/v1/workspace/predictions",
            controller.signal
          ),
        ]);
        setWatchlist(wl.items || []);
        setPredictions(Array.isArray(preds) ? preds : []);
      } catch {
        // Ignore abort
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }
    void load();
    return () => controller.abort();
  }, [user]);

  async function removeFromWatchlist(pid: number) {
    await apiDelete(`/api/v1/workspace/watchlist/${pid}`);
    setWatchlist((prev) => prev.filter((item) => item.player_id !== pid));
    await refreshSession();
  }

  async function handleSaveSettings(e: React.FormEvent) {
    e.preventDefault();
    setSavingProfile(true);
    setSavedBanner("");
    try {
      await apiPatch("/api/v1/auth/me", {
        full_name: fullName,
        preferred_club: preferredClub,
        role,
      });
      await refreshSession();
      setSavedBanner("Workspace preferences updated.");
    } finally {
      setSavingProfile(false);
    }
  }

  return (
    <AppShell breadcrumb="Watchlist & Workspace">
      <div className="max-w-[1540px] mx-auto px-4 sm:px-8 py-6 space-y-6">
        <div>
          <h1 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white flex items-center gap-2.5">
            <Bookmark size={22} className="text-violet-400" />
            Saved Watchlist &amp; Prediction History
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Manage your shortlisted recruitment targets, review past Experiment C forecasts, and configure your club scope.
          </p>
        </div>

        <div className="grid grid-cols-1 xl:grid-cols-[1.4fr_0.8fr] gap-5 items-start">
          {/* Left: Watchlist + Prediction History */}
          <div className="space-y-5">
            <section className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5">
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-sm font-bold text-white">
                  Shortlisted Players ({watchlist.length})
                </h2>
                <Link
                  href="/scouting"
                  className="text-xs font-semibold text-violet-300 hover:text-violet-200"
                >
                  + Find players in Scouting
                </Link>
              </div>

              {loading ? (
                <div className="py-12 flex justify-center">
                  <LoaderCircle className="animate-spin text-violet-400" size={24} />
                </div>
              ) : watchlist.length === 0 ? (
                <div className="py-12 text-center rounded-xl border border-dashed border-white/10 text-xs text-slate-400">
                  No players saved yet. Click &ldquo;Save to Watchlist&rdquo; on any player profile.
                </div>
              ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
                  {watchlist.map((p) => (
                    <div
                      key={p.player_id}
                      className="rounded-xl border border-white/[0.08] bg-[#161c2b] p-4 flex flex-col justify-between gap-3"
                    >
                      <div className="flex items-center gap-3">
                        {p.player_image_url ? (
                          <img
                            src={p.player_image_url}
                            alt={p.player_name || "Player"}
                            className="h-11 w-11 rounded-xl object-cover bg-slate-800 shrink-0"
                          />
                        ) : (
                          <div className="h-11 w-11 rounded-xl bg-violet-500/20 text-violet-300 flex items-center justify-center text-xs font-bold shrink-0">
                            {getInitials(p.player_name)}
                          </div>
                        )}
                        <div className="min-w-0 flex-1">
                          <Link
                            href={`/players/${p.player_id}`}
                            className="text-sm font-bold text-white hover:text-violet-300 truncate block"
                          >
                            {p.player_name}
                          </Link>
                          <div className="text-[11px] text-slate-400 truncate">
                            {p.position || p.main_position_group} · {p.current_club_name || "—"}
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() => void removeFromWatchlist(p.player_id)}
                          className="p-1.5 rounded-lg text-slate-500 hover:text-rose-400 hover:bg-white/5"
                          title="Remove from watchlist"
                        >
                          <Trash2 size={15} />
                        </button>
                      </div>

                      <div className="flex items-center justify-between pt-2.5 border-t border-white/[0.06] text-xs">
                        <div>
                          <span className="text-[10px] text-slate-400 block">
                            Latest Value
                          </span>
                          <strong className="text-white">
                            {formatCompactEuro(p.latest_market_value)}
                          </strong>
                        </div>
                        <Link
                          href={`/players/${p.player_id}`}
                          className="inline-flex items-center gap-1 text-xs font-semibold text-violet-300 hover:text-violet-200"
                        >
                          Forecast <ArrowRight size={13} />
                        </Link>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {/* Prediction History */}
            <section className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5">
              <div className="flex items-center gap-2 mb-4">
                <Sparkles size={16} className="text-amber-300" />
                <h2 className="text-sm font-bold text-white">
                  Recent AI Valuation Runs ({predictions.length})
                </h2>
              </div>

              {predictions.length === 0 ? (
                <p className="text-xs text-slate-400 py-8 text-center">
                  No predictions run yet. Open any player profile to generate a 1-year Experiment C forecast.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left border-collapse text-xs">
                    <thead>
                      <tr className="border-b border-white/10 text-[10px] uppercase tracking-wider text-slate-400">
                        <th className="py-2 pr-3">Player</th>
                        <th className="py-2 px-2">Snapshot</th>
                        <th className="py-2 px-2 text-right">Current</th>
                        <th className="py-2 px-2 text-right">Predicted</th>
                        <th className="py-2 pl-2 text-right">Delta</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/[0.05]">
                      {predictions.map((log) => (
                        <tr key={log.id} className="hover:bg-white/[0.02]">
                          <td className="py-2.5 pr-3">
                            <Link
                              href={`/players/${log.player_id}`}
                              className="font-semibold text-white hover:text-violet-300"
                            >
                              {log.player_name || `Player #${log.player_id}`}
                            </Link>
                          </td>
                          <td className="py-2.5 px-2 text-slate-400">
                            {formatDateShort(log.prediction_date)}
                          </td>
                          <td className="py-2.5 px-2 text-right text-slate-300">
                            {formatCompactEuro(log.current_market_value)}
                          </td>
                          <td className="py-2.5 px-2 text-right font-bold text-amber-300">
                            {formatCompactEuro(log.predicted_market_value)}
                          </td>
                          <td
                            className={`py-2.5 pl-2 text-right font-semibold ${
                              (log.percentage_change ?? 0) >= 0
                                ? "text-emerald-400"
                                : "text-rose-400"
                            }`}
                          >
                            {log.percentage_change !== null &&
                            log.percentage_change !== undefined
                              ? `${log.percentage_change >= 0 ? "+" : ""}${log.percentage_change.toFixed(1)}%`
                              : "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>

          {/* Right: Workspace Preferences */}
          <aside className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5 space-y-4">
            <div className="flex items-center gap-2">
              <Settings2 size={17} className="text-sky-400" />
              <h2 className="text-sm font-bold text-white">
                Account &amp; Club Workspace
              </h2>
            </div>

            {savedBanner && (
              <div className="rounded-xl border border-emerald-400/25 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300 flex items-center gap-2">
                <Check size={14} /> {savedBanner}
              </div>
            )}

            <form onSubmit={handleSaveSettings} className="space-y-3.5 text-xs">
              <div>
                <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1">
                  Full Name
                </label>
                <input
                  value={fullName}
                  onChange={(e) => setFullNameDraft(e.target.value)}
                  className="w-full h-10 rounded-xl border border-white/10 bg-[#0a0e17] px-3 text-white outline-none focus:border-violet-400"
                />
              </div>

              <div>
                <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1">
                  Role
                </label>
                <select
                  value={role}
                  onChange={(e) =>
                    setRoleDraft(e.target.value as "scout" | "analyst" | "director")
                  }
                  className="w-full h-10 rounded-xl border border-white/10 bg-[#0a0e17] px-3 text-white outline-none focus:border-violet-400"
                >
                  <option value="scout">Recruitment Scout</option>
                  <option value="analyst">Data Analyst</option>
                  <option value="director">Sporting Director</option>
                </select>
              </div>

              <div>
                <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1">
                  Default Club Hub Scope
                </label>
                <input
                  value={preferredClub}
                  onChange={(e) => setPreferredClubDraft(e.target.value)}
                  placeholder="Global Market or Real Madrid"
                  className="w-full h-10 rounded-xl border border-white/10 bg-[#0a0e17] px-3 text-white outline-none focus:border-violet-400"
                />
              </div>

              <button
                type="submit"
                disabled={savingProfile}
                className="w-full h-10 rounded-xl bg-violet-600 hover:bg-violet-500 font-bold text-white transition"
              >
                {savingProfile ? "Saving..." : "Save Workspace Preferences"}
              </button>
            </form>

            <div className="pt-3 border-t border-white/[0.06] text-[11px] text-slate-400 space-y-1">
              <div className="flex justify-between">
                <span>Signed in as</span>
                <strong className="text-slate-200">{user?.email}</strong>
              </div>
              <div className="flex justify-between">
                <span>Auth provider</span>
                <strong className="text-violet-300 capitalize">
                  {user?.auth_provider}
                </strong>
              </div>
              <div className="flex justify-between items-center">
                <span className="flex items-center gap-1">
                  <Clock3 size={11} /> Last login
                </span>
                <span>{formatDateShort(user?.last_login_at)}</span>
              </div>
            </div>
          </aside>
        </div>
      </div>
    </AppShell>
  );
}
