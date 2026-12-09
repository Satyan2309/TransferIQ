"use client";

/* eslint-disable @next/next/no-img-element */

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import {
  Activity,
  ArrowDownLeft,
  ArrowLeft,
  ArrowRightLeft,
  ArrowUpRight,
  Bookmark,
  CalendarDays,
  Check,
  CircleHelp,
  Clock3,
  HeartPulse,
  Info,
  LoaderCircle,
  MapPin,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  Trophy,
  UserCheck,
  Wallet,
} from "lucide-react";
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceDot,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { CircularGauge } from "@/components/CircularGauge";
import { PlayerRadarChart } from "@/components/PlayerRadarChart";
import {
  PlayerDetails,
  PredictionResult,
  apiDelete,
  apiGet,
  apiPost,
  formatCompactEuro,
  formatDateShort,
  formatExactEuro,
  getInitials,
} from "@/lib/api";

function addOneYear(isoDate: string): string {
  const parts = isoDate.split("-").map(Number);
  if (parts.length !== 3 || parts.some(Number.isNaN)) return isoDate;
  const d = new Date(Date.UTC(parts[0] + 1, parts[1] - 1, parts[2]));
  return d.toISOString().slice(0, 10);
}

function PlayerProfileContent() {
  const params = useParams<{ playerId: string }>();
  const router = useRouter();
  const { user, loading: authLoading, refreshSession } = useAuth();

  const playerId = Number(params.playerId);
  const invalidPlayerId = !Number.isInteger(playerId) || playerId <= 0;

  const [details, setDetails] = useState<PlayerDetails | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState("");

  const [predictionDate, setPredictionDate] = useState("");
  const [prediction, setPrediction] = useState<PredictionResult | null>(null);
  const [loadingPrediction, setLoadingPrediction] = useState(false);
  const [predictionError, setPredictionError] = useState("");

  const [savedWatchlist, setSavedWatchlist] = useState(false);
  const [savingWatchlist, setSavingWatchlist] = useState(false);

  const [activeTab, setActiveTab] = useState<"seasons" | "transfers" | "injuries">(
    "seasons"
  );
  const [imageFailed, setImageFailed] = useState(false);

  const executePrediction = useCallback(
    async (pid: number, targetDate: string, signal?: AbortSignal) => {
      if (!targetDate) return;
      setLoadingPrediction(true);
      setPredictionError("");
      try {
        const result = await apiPost<PredictionResult>(
          "/api/v1/predictions/player",
          { player_id: pid, prediction_date: targetDate },
          signal
        );
        setPrediction(result);
        void refreshSession();
      } catch (err) {
        if (err instanceof Error && err.name === "AbortError") return;
        setPrediction(null);
        setPredictionError(
          err instanceof Error ? err.message : "Prediction unavailable for this date."
        );
      } finally {
        if (!signal?.aborted) setLoadingPrediction(false);
      }
    },
    [refreshSession]
  );

  useEffect(() => {
    if (invalidPlayerId || authLoading || !user) return;
    const controller = new AbortController();

    async function load() {
      setLoading(true);
      setLoadError("");
      setImageFailed(false);
      try {
        const [data, wl] = await Promise.all([
          apiGet<PlayerDetails>(
            `/api/v1/players/${playerId}/details`,
            controller.signal
          ),
          apiGet<{ ids: number[] }>(
            "/api/v1/workspace/watchlist",
            controller.signal
          ).catch(() => ({ ids: [] as number[] })),
        ]);
        setDetails(data);
        setSavedWatchlist((wl.ids || []).includes(playerId));

        const defaultDate =
          data.profile.suggested_prediction_date || "2024-07-01";
        setPredictionDate(defaultDate);
        if (data.profile.suggested_prediction_date) {
          void executePrediction(playerId, defaultDate, controller.signal);
        }
      } catch (err) {
        if (err instanceof Error && err.name === "AbortError") return;
        setLoadError(
          err instanceof Error ? err.message : "Unable to load player details."
        );
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }

    void load();
    return () => controller.abort();
  }, [playerId, invalidPlayerId, authLoading, user?.id, executePrediction]);

  async function toggleWatchlist() {
    if (savingWatchlist) return;
    setSavingWatchlist(true);
    try {
      if (savedWatchlist) {
        await apiDelete(`/api/v1/workspace/watchlist/${playerId}`);
        setSavedWatchlist(false);
      } else {
        await apiPost("/api/v1/workspace/watchlist", { player_id: playerId });
        setSavedWatchlist(true);
      }
      await refreshSession();
    } finally {
      setSavingWatchlist(false);
    }
  }

  // Combined historical + AI forecast chart data (Image 1 + Image 4)
  const timelineData = useMemo(() => {
    if (!details) return [];
    const base = details.valuation_history.map((pt) => ({
      date: pt.date,
      label: pt.date.slice(0, 7),
      historical: pt.market_value,
      forecast: null as number | null,
    }));

    if (prediction) {
      const forecastDate = addOneYear(prediction.prediction_date);
      const anchorIndex = base.findIndex(
        (b) => b.date === prediction.prediction_date
      );
      if (anchorIndex >= 0) {
        base[anchorIndex] = {
          ...base[anchorIndex],
          forecast: prediction.current_market_value,
        };
      } else {
        base.push({
          date: prediction.prediction_date,
          label: prediction.prediction_date.slice(0, 7),
          historical: prediction.current_market_value,
          forecast: prediction.current_market_value,
        });
      }

      base.push({
        date: forecastDate,
        label: `${forecastDate.slice(0, 7)} (AI)`,
        historical: null as unknown as number,
        forecast: prediction.predicted_market_value,
      });

      base.sort((a, b) => a.date.localeCompare(b.date));
    }

    return base;
  }, [details, prediction]);

  if (loading && !invalidPlayerId) {
    return (
      <AppShell breadcrumb="Player Profile">
        <div className="flex items-center justify-center min-h-[70vh]">
          <div className="text-center">
            <LoaderCircle className="animate-spin mx-auto mb-3 text-violet-400" size={34} />
            <p className="text-xs text-slate-400">
              Loading player profile, valuation history &amp; Experiment C features...
            </p>
          </div>
        </div>
      </AppShell>
    );
  }

  if (invalidPlayerId || loadError || !details) {
    return (
      <AppShell breadcrumb="Player Not Found">
        <div className="flex items-center justify-center min-h-[70vh] px-4">
          <div className="max-w-md w-full rounded-2xl border border-white/10 bg-[#131824] p-8 text-center">
            <CircleHelp className="mx-auto mb-3 text-violet-400" size={38} />
            <h1 className="text-xl font-bold mb-2">Player unavailable</h1>
            <p className="text-xs text-slate-400 mb-6">
              {invalidPlayerId
                ? "Invalid player ID."
                : loadError || "Could not locate player profile."}
            </p>
            <button
              onClick={() => router.push("/scouting")}
              className="rounded-xl bg-violet-600 hover:bg-violet-500 px-5 py-2.5 text-xs font-semibold transition"
            >
              Browse Scouting Explorer
            </button>
          </div>
        </div>
      </AppShell>
    );
  }

  const {
    profile,
    valuation_summary: valSummary,
    radar_traits: radarTraits,
    gauges,
    latest_season: latestSeason,
    seasons,
    transfers,
    injuries,
  } = details;

  const playerName = profile.player_name || "Unknown Player";
  const isGK = profile.main_position_group === "Goalkeeper";
  const forecastDateLabel = prediction
    ? `${addOneYear(prediction.prediction_date).slice(0, 7)} (AI)`
    : null;

  return (
    <AppShell breadcrumb={`Players / ${playerName}`}>
      <div className="max-w-[1540px] mx-auto px-4 sm:px-8 py-6 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            onClick={() => router.back()}
            className="inline-flex items-center gap-2 text-xs text-slate-400 hover:text-white transition"
          >
            <ArrowLeft size={15} /> Back
          </button>

          <div className="flex flex-wrap items-center gap-3 text-[11px] text-slate-400">
            <span>Transfermarkt ID: #{profile.player_id}</span>
            {profile.latest_season_name && (
              <>
                <span>·</span>
                <span className="rounded-md bg-white/[0.05] px-2 py-0.5 text-slate-200">
                  Latest Season: {profile.latest_season_name}
                </span>
              </>
            )}
            <button
              type="button"
              onClick={() => void toggleWatchlist()}
              disabled={savingWatchlist}
              className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-semibold transition ${
                savedWatchlist
                  ? "border-violet-400/40 bg-violet-500/20 text-violet-200"
                  : "border-white/15 bg-white/[0.04] text-slate-200 hover:bg-white/[0.08]"
              }`}
            >
              <Bookmark
                size={13}
                fill={savedWatchlist ? "currentColor" : "none"}
              />
              {savedWatchlist ? "Saved to Watchlist" : "Save to Watchlist"}
            </button>
          </div>
        </div>

        {/* ROW 1: Player Bio Hero + AI Price Prediction Card (Images 1 & 4) */}
        <section className="grid grid-cols-1 xl:grid-cols-[1.35fr_0.85fr] gap-5">
          <div className="relative overflow-hidden rounded-2xl border border-indigo-400/20 bg-gradient-to-br from-[#1b2442] via-[#13192c] to-[#0f1320] p-6 flex flex-col justify-between">
            <div className="absolute -top-24 -right-16 h-64 w-64 rounded-full bg-indigo-500/15 blur-3xl pointer-events-none" />

            <div className="relative flex flex-col sm:flex-row gap-6 items-center sm:items-start">
              <div className="relative shrink-0">
                <div className="h-32 w-32 sm:h-36 sm:w-36 rounded-2xl bg-gradient-to-br from-indigo-400/40 via-violet-500/30 to-amber-400/30 p-0.5 shadow-xl">
                  <div className="h-full w-full rounded-[14px] bg-[#141a29] overflow-hidden flex items-center justify-center">
                    {profile.player_image_url && !imageFailed ? (
                      <img
                        src={profile.player_image_url}
                        alt={playerName}
                        onError={() => setImageFailed(true)}
                        className="h-full w-full object-cover object-top"
                      />
                    ) : (
                      <span className="text-3xl font-extrabold text-violet-200">
                        {getInitials(playerName)}
                      </span>
                    )}
                  </div>
                </div>
                {profile.scouting_score !== null &&
                  profile.scouting_score !== undefined && (
                    <div className="absolute -bottom-2.5 left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full bg-emerald-500 text-slate-950 px-2.5 py-0.5 text-[10px] font-extrabold shadow-lg flex items-center gap-1">
                      <Check size={11} strokeWidth={3} />
                      Score {Math.round(profile.scouting_score)}
                    </div>
                  )}
              </div>

              <div className="flex-1 min-w-0 text-center sm:text-left">
                <div className="flex flex-wrap items-center justify-center sm:justify-start gap-2 mb-2">
                  <span className="rounded-md bg-indigo-500/20 border border-indigo-400/30 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-200">
                    {profile.main_position || profile.position || "Player"}
                  </span>
                  {profile.current_club_name && (
                    <span className="rounded-md bg-white/[0.08] border border-white/10 px-2.5 py-0.5 text-[11px] font-medium text-white">
                      {profile.current_club_name}
                    </span>
                  )}
                  {profile.citizenship && (
                    <span className="rounded-md bg-white/[0.06] px-2.5 py-0.5 text-[11px] text-slate-300">
                      {profile.citizenship}
                    </span>
                  )}
                </div>

                <h1 className="text-2xl sm:text-4xl font-extrabold tracking-tight text-white">
                  {playerName}
                </h1>
                {profile.position && profile.position !== profile.main_position && (
                  <p className="text-xs text-slate-400 mt-1">{profile.position}</p>
                )}

                <div className="grid grid-cols-2 sm:grid-cols-3 gap-x-6 gap-y-3 mt-5 text-left">
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-slate-400">
                      Age
                    </div>
                    <div className="text-xs font-semibold text-white mt-0.5">
                      {profile.age_years ? `${Math.floor(profile.age_years)} yrs` : "—"}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-slate-400">
                      Height
                    </div>
                    <div className="text-xs font-semibold text-white mt-0.5">
                      {profile.height ? `${Math.round(profile.height)} cm` : "—"}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-slate-400">
                      Preferred Foot
                    </div>
                    <div className="text-xs font-semibold text-white capitalize mt-0.5">
                      {profile.foot || "—"}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-slate-400">
                      Contract Ends
                    </div>
                    <div className="text-xs font-semibold text-white mt-0.5">
                      {formatDateShort(profile.contract_expires)}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-slate-400">
                      Joined Club
                    </div>
                    <div className="text-xs font-semibold text-white mt-0.5">
                      {formatDateShort(profile.joined)}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-slate-400">
                      Birthplace
                    </div>
                    <div className="text-xs font-semibold text-white truncate mt-0.5">
                      {profile.place_of_birth || profile.country_of_birth || "—"}
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <div className="relative mt-6 pt-4 border-t border-white/10 grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div>
                <div className="text-[10px] text-slate-400">
                  Matches ({latestSeason?.season_name || "Latest"})
                </div>
                <div className="text-lg font-extrabold text-white mt-0.5">
                  {latestSeason?.appearances ?? "—"}
                </div>
              </div>
              <div>
                <div className="text-[10px] text-slate-400">
                  {isGK ? "Clean Sheets" : "Goals"}
                </div>
                <div className="text-lg font-extrabold text-white mt-0.5">
                  {isGK ? (latestSeason?.clean_sheets ?? "—") : (latestSeason?.goals ?? "—")}
                </div>
              </div>
              <div>
                <div className="text-[10px] text-slate-400">
                  {isGK ? "Goals Conceded" : "Assists"}
                </div>
                <div className="text-lg font-extrabold text-white mt-0.5">
                  {isGK ? (latestSeason?.goals_conceded ?? "—") : (latestSeason?.assists ?? "—")}
                </div>
              </div>
              <div>
                <div className="text-[10px] text-slate-400">Latest Market Value</div>
                <div className="flex items-center gap-2 mt-0.5">
                  <span className="text-lg font-extrabold text-white">
                    {formatCompactEuro(valSummary.current_value)}
                  </span>
                  {profile.recent_value_change_pct !== null &&
                    profile.recent_value_change_pct !== undefined && (
                      <span
                        className={`text-[11px] font-bold ${
                          profile.recent_value_change_pct >= 0
                            ? "text-emerald-400"
                            : "text-rose-400"
                        }`}
                      >
                        {profile.recent_value_change_pct >= 0 ? "▲" : "▼"}{" "}
                        {Math.abs(profile.recent_value_change_pct).toFixed(1)}%
                      </span>
                    )}
                </div>
              </div>
            </div>
          </div>

          <div className="relative overflow-hidden rounded-2xl border border-violet-400/25 bg-gradient-to-br from-[#281b4b] via-[#1b1535] to-[#121322] p-6 flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between gap-2 mb-4">
                <div className="flex items-center gap-2">
                  <div className="h-8 w-8 rounded-lg bg-violet-500/20 text-violet-300 flex items-center justify-center">
                    <Sparkles size={16} />
                  </div>
                  <div>
                    <h2 className="text-sm font-bold text-white">
                      Experiment C Price Prediction
                    </h2>
                    <p className="text-[11px] text-violet-200/60">
                      1-year horizon forecast (α = 0.7)
                    </p>
                  </div>
                </div>
                {prediction && prediction.percentage_change !== null && (
                  <span
                    className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-bold ${
                      prediction.absolute_change >= 0
                        ? "bg-emerald-500/15 text-emerald-300 border border-emerald-400/25"
                        : "bg-rose-500/15 text-rose-300 border border-rose-400/25"
                    }`}
                  >
                    {prediction.absolute_change >= 0 ? (
                      <ArrowUpRight size={14} />
                    ) : (
                      <ArrowDownLeft size={14} />
                    )}
                    {prediction.percentage_change >= 0 ? "+" : ""}
                    {prediction.percentage_change.toFixed(1)}%
                  </span>
                )}
              </div>

              <div className="rounded-xl border border-white/10 bg-black/25 p-4 mb-4">
                <div className="text-[10px] uppercase tracking-wider text-violet-200/70">
                  Predicted 1-Year Market Value
                </div>
                <div className="text-3xl sm:text-4xl font-black tracking-tight text-amber-300 mt-1">
                  {loadingPrediction
                    ? "Calculating..."
                    : prediction
                      ? formatCompactEuro(prediction.predicted_market_value)
                      : "—"}
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 mt-2 text-xs text-slate-300">
                  <span>
                    Current snapshot:{" "}
                    <strong className="text-white">
                      {prediction
                        ? formatExactEuro(prediction.current_market_value)
                        : formatExactEuro(valSummary.current_value)}
                    </strong>
                  </span>
                  {prediction && (
                    <span className="text-[11px] text-slate-400">
                      {prediction.absolute_change >= 0 ? "+" : ""}
                      {formatCompactEuro(prediction.absolute_change)}
                    </span>
                  )}
                </div>
              </div>

              <div className="space-y-2.5">
                <div className="flex gap-2">
                  <input
                    type="date"
                    value={predictionDate}
                    max={new Date().toISOString().slice(0, 10)}
                    onChange={(e) => setPredictionDate(e.target.value)}
                    className="flex-1 h-10 rounded-xl border border-white/15 bg-[#0f1320] px-3 text-xs text-white outline-none focus:border-violet-400"
                  />
                  <button
                    type="button"
                    disabled={loadingPrediction || !predictionDate}
                    onClick={() => executePrediction(playerId, predictionDate)}
                    className="h-10 px-4 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 disabled:opacity-50 text-xs font-bold text-white flex items-center gap-1.5 transition"
                  >
                    {loadingPrediction ? (
                      <LoaderCircle className="animate-spin" size={14} />
                    ) : (
                      <Sparkles size={14} />
                    )}
                    Predict
                  </button>
                </div>

                {profile.preset_prediction_dates &&
                  profile.preset_prediction_dates.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-[10px] text-slate-400 mr-1">
                        Valid snapshots:
                      </span>
                      {profile.preset_prediction_dates.map((d) => (
                        <button
                          key={d}
                          type="button"
                          onClick={() => {
                            setPredictionDate(d);
                            void executePrediction(playerId, d);
                          }}
                          className={`text-[10px] px-2 py-1 rounded-md border transition ${
                            predictionDate === d
                              ? "border-violet-400 bg-violet-500/25 text-violet-100 font-semibold"
                              : "border-white/10 bg-white/[0.04] text-slate-300 hover:bg-white/10"
                          }`}
                        >
                          {d}
                        </button>
                      ))}
                    </div>
                  )}
              </div>
            </div>

            {predictionError ? (
              <div className="mt-3 rounded-xl border border-rose-400/25 bg-rose-500/10 px-3 py-2 text-[11px] text-rose-200">
                {predictionError}
              </div>
            ) : (
              <div className="mt-3 flex items-start gap-2 text-[10px] text-violet-200/60">
                <Info size={13} className="shrink-0 mt-0.5" />
                <span>
                  Requires a recorded valuation within 90 days prior to the
                  selected prediction date.
                </span>
              </div>
            )}
          </div>
        </section>

        {/* ROW 2: Transfer Value Timeline + Radar & Performance Rings */}
        <section className="grid grid-cols-1 xl:grid-cols-[1.25fr_0.95fr] gap-5">
          <div className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5 sm:p-6 min-w-0">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
              <div>
                <h2 className="text-base font-bold text-white flex items-center gap-2">
                  <TrendingUp size={17} className="text-indigo-400" />
                  Transfer Value Trajectory &amp; Forecast
                </h2>
                <p className="text-xs text-slate-400 mt-0.5">
                  Historical Transfermarkt snapshots ({valSummary.total_snapshots} records) + Experiment C projection
                </p>
              </div>
              {prediction && (
                <div className="flex items-center gap-3 text-[11px]">
                  <span className="flex items-center gap-1.5 text-indigo-300">
                    <span className="h-2 w-2 rounded-full bg-indigo-400" />
                    Historical
                  </span>
                  <span className="flex items-center gap-1.5 text-amber-300">
                    <span className="h-2 w-2 rounded-full bg-amber-400" />
                    AI Forecast
                  </span>
                </div>
              )}
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mb-5">
              <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3">
                <div className="text-[10px] text-slate-400">Current value</div>
                <div className="text-sm font-bold text-white mt-1">
                  {formatCompactEuro(valSummary.current_value)}
                </div>
                <div className="text-[10px] text-slate-500 mt-0.5">
                  {formatDateShort(valSummary.latest_valuation_date)}
                </div>
              </div>
              <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3">
                <div className="text-[10px] text-slate-400">Highest value</div>
                <div className="text-sm font-bold text-white mt-1">
                  {formatCompactEuro(valSummary.highest_value)}
                </div>
                <div className="text-[10px] text-slate-500 mt-0.5">
                  {formatDateShort(valSummary.highest_value_date)}
                </div>
              </div>
              <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3">
                <div className="text-[10px] text-slate-400">Lowest value</div>
                <div className="text-sm font-bold text-white mt-1">
                  {formatCompactEuro(valSummary.lowest_value)}
                </div>
                <div className="text-[10px] text-slate-500 mt-0.5">
                  {formatDateShort(valSummary.lowest_value_date)}
                </div>
              </div>
              <div className="rounded-xl border border-white/[0.07] bg-white/[0.02] p-3">
                <div className="text-[10px] text-slate-400">Career growth</div>
                <div
                  className={`text-sm font-bold mt-1 ${
                    (valSummary.growth_pct ?? 0) >= 0
                      ? "text-emerald-400"
                      : "text-rose-400"
                  }`}
                >
                  {valSummary.growth_pct !== null && valSummary.growth_pct !== undefined
                    ? `${valSummary.growth_pct >= 0 ? "+" : ""}${valSummary.growth_pct.toLocaleString()}%`
                    : "—"}
                </div>
                <div className="text-[10px] text-slate-500 mt-0.5">
                  Since first record
                </div>
              </div>
            </div>

            {timelineData.length > 0 ? (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart
                    data={timelineData}
                    margin={{ top: 10, right: 16, left: 0, bottom: 0 }}
                  >
                    <defs>
                      <linearGradient id="histGrad" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="0%" stopColor="#6366f1" stopOpacity={0.38} />
                        <stop offset="95%" stopColor="#6366f1" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid
                      stroke="rgba(255,255,255,0.06)"
                      strokeDasharray="3 4"
                      vertical={false}
                    />
                    <XAxis
                      dataKey="label"
                      tick={{ fill: "#8b95aa", fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                      minTickGap={22}
                    />
                    <YAxis
                      tickFormatter={(v) => formatCompactEuro(Number(v))}
                      tick={{ fill: "#8b95aa", fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                      width={58}
                    />
                    <Tooltip
                      contentStyle={{
                        background: "#161d2d",
                        border: "1px solid rgba(255,255,255,0.14)",
                        borderRadius: 12,
                        fontSize: 12,
                        color: "#fff",
                      }}
                      formatter={(val, name) => [
                        formatExactEuro(Number(val)),
                        name === "forecast" ? "Experiment C Forecast" : "Market Value",
                      ]}
                    />
                    <Area
                      type="monotone"
                      dataKey="historical"
                      stroke="#818cf8"
                      strokeWidth={2.5}
                      fill="url(#histGrad)"
                      connectNulls={false}
                      dot={{ r: 2.5, fill: "#a5b4fc" }}
                    />
                    {prediction && (
                      <Line
                        type="monotone"
                        dataKey="forecast"
                        stroke="#fbbf24"
                        strokeWidth={2.5}
                        strokeDasharray="6 4"
                        connectNulls
                        dot={{ r: 5, fill: "#fbbf24", stroke: "#121723", strokeWidth: 2 }}
                      />
                    )}
                    {prediction && forecastDateLabel && (
                      <ReferenceDot
                        x={forecastDateLabel}
                        y={prediction.predicted_market_value}
                        r={6}
                        fill="#fbbf24"
                        stroke="#fff"
                        strokeWidth={2}
                      />
                    )}
                  </ComposedChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <div className="h-64 flex items-center justify-center rounded-xl border border-dashed border-white/10 text-xs text-slate-400">
                No historical valuation snapshots recorded for this player.
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5 sm:p-6 flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between gap-2 mb-1">
                <h2 className="text-base font-bold text-white flex items-center gap-2">
                  <Activity size={17} className="text-violet-400" />
                  Player Traits Radar
                </h2>
                <span className="text-[11px] rounded-md bg-white/[0.06] px-2 py-0.5 text-slate-300">
                  vs {profile.main_position_group || "All"} peers
                </span>
              </div>
              <p className="text-xs text-slate-400 mb-2">
                Percentile rankings from{" "}
                <strong className="text-slate-200">
                  {profile.latest_season_name || "N/A"}
                </strong>
                {seasons[0] &&
                  profile.latest_season_name &&
                  seasons[0].season_name !== profile.latest_season_name && (
                    <span className="text-amber-300/85">
                      {" "}
                      ({seasons[0].season_name} is partial:{" "}
                      {seasons[0].appearances ?? 0} apps)
                    </span>
                  )}
              </p>

              <PlayerRadarChart
                traits={radarTraits}
                height={230}
                showTraitSummary
              />
            </div>

            <div className="grid grid-cols-3 gap-2.5 mt-3">
              {gauges.map((g, idx) => (
                <CircularGauge
                  key={g.label}
                  label={g.label}
                  value={g.value}
                  subtitle={g.subtitle}
                  color={idx === 0 ? "#eab308" : idx === 1 ? "#818cf8" : "#34d399"}
                />
              ))}
            </div>
          </div>
        </section>

        {/* ROW 3: Tabbed Season Stats / Transfers / Injuries + Model Spec */}
        <section className="grid grid-cols-1 xl:grid-cols-[1.5fr_0.7fr] gap-5">
          <div className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5 sm:p-6 min-w-0">
            <div className="flex flex-wrap items-center justify-between gap-3 mb-5">
              <div className="flex items-center gap-1.5 rounded-xl bg-[#0b0f18] p-1 border border-white/[0.06]">
                <button
                  type="button"
                  onClick={() => setActiveTab("seasons")}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                    activeTab === "seasons"
                      ? "bg-indigo-500/20 text-indigo-200 border border-indigo-400/30"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  <Trophy size={13} /> Seasons ({seasons.length})
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab("transfers")}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                    activeTab === "transfers"
                      ? "bg-indigo-500/20 text-indigo-200 border border-indigo-400/30"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  <ArrowRightLeft size={13} /> Transfers ({transfers.length})
                </button>
                <button
                  type="button"
                  onClick={() => setActiveTab("injuries")}
                  className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition ${
                    activeTab === "injuries"
                      ? "bg-indigo-500/20 text-indigo-200 border border-indigo-400/30"
                      : "text-slate-400 hover:text-white"
                  }`}
                >
                  <HeartPulse size={13} /> Injuries ({injuries.length})
                </button>
              </div>
            </div>

            {activeTab === "seasons" && (
              <div className="overflow-x-auto">
                {seasons.length === 0 ? (
                  <p className="text-xs text-slate-400 py-8 text-center">
                    No season performance records found.
                  </p>
                ) : (
                  <table className="w-full text-left border-collapse text-xs">
                    <thead>
                      <tr className="border-b border-white/10 text-[10px] uppercase tracking-wider text-slate-400">
                        <th className="py-2.5 pr-3">Season</th>
                        <th className="py-2.5 px-2 text-right">Apps</th>
                        <th className="py-2.5 px-2 text-right">Mins</th>
                        <th className="py-2.5 px-2 text-right">
                          {isGK ? "Clean Sh." : "Goals"}
                        </th>
                        <th className="py-2.5 px-2 text-right">
                          {isGK ? "Conceded" : "Assists"}
                        </th>
                        <th className="py-2.5 px-2 text-right">G+A / 90</th>
                        <th className="py-2.5 pl-2 text-right">Cards</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/[0.05]">
                      {seasons.slice(0, 12).map((s) => (
                        <tr key={`${s.season_name}-${s.available_from}`} className="hover:bg-white/[0.02]">
                          <td className="py-2.5 pr-3 font-semibold text-white">
                            {s.season_name}
                          </td>
                          <td className="py-2.5 px-2 text-right text-slate-200">
                            {s.appearances ?? "—"}
                          </td>
                          <td className="py-2.5 px-2 text-right text-slate-300">
                            {s.minutes_known_sum !== null
                              ? Math.round(s.minutes_known_sum).toLocaleString()
                              : "—"}
                          </td>
                          <td className="py-2.5 px-2 text-right font-semibold text-emerald-300">
                            {isGK ? (s.clean_sheets ?? 0) : (s.goals ?? 0)}
                          </td>
                          <td className="py-2.5 px-2 text-right text-sky-300">
                            {isGK ? (s.goals_conceded ?? 0) : (s.assists ?? 0)}
                          </td>
                          <td className="py-2.5 px-2 text-right text-violet-300">
                            {s.goal_contributions_per_90 !== null
                              ? s.goal_contributions_per_90.toFixed(2)
                              : "—"}
                          </td>
                          <td className="py-2.5 pl-2 text-right text-slate-400">
                            {s.yellow_cards ?? 0}Y / {s.red_cards ?? 0}R
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                )}
              </div>
            )}

            {activeTab === "transfers" && (
              <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
                {transfers.length === 0 ? (
                  <p className="text-xs text-slate-400 py-8 text-center">
                    No transfer events recorded.
                  </p>
                ) : (
                  transfers.map((t, i) => (
                    <div
                      key={`${t.transfer_date}-${i}`}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/[0.07] bg-white/[0.02] px-4 py-3 text-xs"
                    >
                      <div>
                        <div className="font-semibold text-white">
                          {t.from_team_name || "Unknown"} →{" "}
                          <span className="text-indigo-300">
                            {t.to_team_name || "Unknown"}
                          </span>
                        </div>
                        <div className="text-[11px] text-slate-400 mt-0.5">
                          {formatDateShort(t.transfer_date)} ·{" "}
                          {t.transfer_type || "Transfer"} ({t.season_name || "—"})
                        </div>
                      </div>
                      <div className="text-right">
                        <div className="font-bold text-emerald-300">
                          {t.transfer_fee && t.transfer_fee > 0
                            ? `Fee: ${formatCompactEuro(t.transfer_fee)}`
                            : "Free / Undisclosed"}
                        </div>
                        <div className="text-[10px] text-slate-400">
                          MV at move: {formatCompactEuro(t.value_at_transfer)}
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}

            {activeTab === "injuries" && (
              <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
                {injuries.length === 0 ? (
                  <p className="text-xs text-slate-400 py-8 text-center">
                    No recorded injuries in cleaned injury log.
                  </p>
                ) : (
                  injuries.map((inj, i) => (
                    <div
                      key={`${inj.from_date}-${i}`}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-white/[0.07] bg-white/[0.02] px-4 py-3 text-xs"
                    >
                      <div>
                        <div className="font-semibold text-white">
                          {inj.injury_reason || "Injury"}
                        </div>
                        <div className="text-[11px] text-slate-400 mt-0.5">
                          {formatDateShort(inj.from_date)} →{" "}
                          {formatDateShort(inj.end_date)} ({inj.season_name || "—"})
                        </div>
                      </div>
                      <div className="text-right">
                        <div className="font-bold text-amber-300">
                          {inj.days_missed ? `${Math.round(inj.days_missed)} days` : "—"}
                        </div>
                        <div className="text-[10px] text-slate-400">
                          {inj.games_missed !== null
                            ? `${Math.round(inj.games_missed)} games missed`
                            : "—"}
                        </div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-white/[0.08] bg-[#121723] p-5 sm:p-6 flex flex-col justify-between gap-4">
            <div>
              <div className="flex items-center gap-2 mb-4">
                <ShieldCheck size={18} className="text-violet-400" />
                <h2 className="text-sm font-bold text-white">
                  Model &amp; Contract Metadata
                </h2>
              </div>

              <div className="space-y-3 text-xs">
                <div className="flex justify-between py-2 border-b border-white/[0.06]">
                  <span className="text-slate-400 flex items-center gap-1.5">
                    <Wallet size={13} /> Model Engine
                  </span>
                  <span className="font-semibold text-white">
                    {prediction?.model || "Experiment C"}
                  </span>
                </div>
                <div className="flex justify-between py-2 border-b border-white/[0.06]">
                  <span className="text-slate-400 flex items-center gap-1.5">
                    <Clock3 size={13} /> Calibration α
                  </span>
                  <span className="font-semibold text-white">
                    {prediction?.calibration_alpha ?? 0.7}
                  </span>
                </div>
                <div className="flex justify-between py-2 border-b border-white/[0.06]">
                  <span className="text-slate-400 flex items-center gap-1.5">
                    <CalendarDays size={13} /> Predicted Log Δ
                  </span>
                  <span className="font-semibold text-violet-300">
                    {prediction?.predicted_log_change !== undefined
                      ? prediction.predicted_log_change.toFixed(4)
                      : "—"}
                  </span>
                </div>
                <div className="flex justify-between py-2 border-b border-white/[0.06]">
                  <span className="text-slate-400 flex items-center gap-1.5">
                    <UserCheck size={13} /> Agent
                  </span>
                  <span className="font-semibold text-white truncate max-w-[160px]">
                    {profile.player_agent_name || "—"}
                  </span>
                </div>
                <div className="flex justify-between py-2">
                  <span className="text-slate-400 flex items-center gap-1.5">
                    <MapPin size={13} /> On Loan From
                  </span>
                  <span className="font-semibold text-white truncate max-w-[160px]">
                    {profile.on_loan_from_club_name || "Permanent"}
                  </span>
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-indigo-400/20 bg-indigo-500/[0.08] p-3 text-[11px] text-slate-300 leading-relaxed">
              Predictions reconstruct 33 leakage-safe features as of the selected
              snapshot date (`expm1(max(0, log1p(V_curr) + 0.7 * ŷ))`).
            </div>
          </div>
        </section>
      </div>
    </AppShell>
  );
}

export default function PlayerProfilePage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-[#0a0d14] flex items-center justify-center text-white">
          <LoaderCircle className="animate-spin text-violet-400" size={34} />
        </div>
      }
    >
      <PlayerProfileContent />
    </Suspense>
  );
}
