"use client";

/* eslint-disable @next/next/no-img-element */

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import {
  ArrowDown,
  ArrowRight,
  ArrowUp,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Download,
  Filter,
  LoaderCircle,
  RotateCcw,
  Search,
  SlidersHorizontal,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { PlayerRadarChart } from "@/components/PlayerRadarChart";
import {
  ExplorePlayerItem,
  ExploreResponse,
  apiGet,
  formatCompactEuro,
  formatDateShort,
  getInitials,
} from "@/lib/api";

const PITCH_ZONES = [
  { key: "Goalkeeper", short: "GK", label: "Goalkeeper" },
  { key: "Defender", short: "DEF", label: "Defender" },
  { key: "Midfield", short: "MID", label: "Midfield" },
  { key: "Attack", short: "ATT", label: "Attack" },
];

function ScoutingExplorerContent() {
  const searchParams = useSearchParams();
  const initialQ = searchParams.get("q") || "";
  const { user, loading: authLoading } = useAuth();

  const [q, setQ] = useState(initialQ);
  const [position, setPosition] = useState("All");
  const [club, setClub] = useState("All");
  const [foot, setFoot] = useState("All");
  const [minAge, setMinAge] = useState("");
  const [maxAge, setMaxAge] = useState("");
  const [minValueM, setMinValueM] = useState("");
  const [maxValueM, setMaxValueM] = useState("");
  const [minApps, setMinApps] = useState("");
  const [minGoals90, setMinGoals90] = useState("");
  const [minAssists90, setMinAssists90] = useState("");

  const [sortBy, setSortBy] = useState("latest_market_value");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);

  const [data, setData] = useState<ExploreResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expandedId, setExpandedId] = useState<number | null>(null);

  useEffect(() => {
    if (authLoading || !user) return;
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setLoading(true);
      setError("");
      try {
        const params = new URLSearchParams();
        if (q.trim()) params.set("q", q.trim());
        if (position !== "All") params.set("main_position", position);
        if (club !== "All") params.set("club", club);
        if (foot !== "All") params.set("foot", foot);
        if (minAge) params.set("min_age", minAge);
        if (maxAge) params.set("max_age", maxAge);
        if (minValueM) params.set("min_value", String(Number(minValueM) * 1_000_000));
        if (maxValueM) params.set("max_value", String(Number(maxValueM) * 1_000_000));
        if (minApps) params.set("min_appearances", minApps);
        if (minGoals90) params.set("min_goals_per_90", minGoals90);
        if (minAssists90) params.set("min_assists_per_90", minAssists90);
        params.set("sort_by", sortBy);
        params.set("sort_order", sortOrder);
        params.set("page", String(page));
        params.set("limit", "15");

        const res = await apiGet<ExploreResponse>(
          `/api/v1/players/explore?${params.toString()}`,
          controller.signal
        );
        setData(res);
      } catch (err) {
        if (err instanceof Error && err.name === "AbortError") return;
        setError(err instanceof Error ? err.message : "Failed to load players.");
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, 240);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [
    q,
    position,
    club,
    foot,
    minAge,
    maxAge,
    minValueM,
    maxValueM,
    minApps,
    minGoals90,
    minAssists90,
    sortBy,
    sortOrder,
    page,
    authLoading,
    user,
  ]);

  function toggleSort(col: string) {
    setPage(1);
    if (sortBy === col) {
      setSortOrder((prev) => (prev === "desc" ? "asc" : "desc"));
    } else {
      setSortBy(col);
      setSortOrder("desc");
    }
  }

  function resetFilters() {
    setQ("");
    setPosition("All");
    setClub("All");
    setFoot("All");
    setMinAge("");
    setMaxAge("");
    setMinValueM("");
    setMaxValueM("");
    setMinApps("");
    setMinGoals90("");
    setMinAssists90("");
    setSortBy("latest_market_value");
    setSortOrder("desc");
    setPage(1);
    setExpandedId(null);
  }

  function exportCsv() {
    if (!data?.items?.length) return;
    const headers = [
      "player_id",
      "player_name",
      "current_club_name",
      "position",
      "age_years",
      "latest_market_value",
      "contract_expires",
      "appearances",
      "minutes_known_sum",
      "goals",
      "assists",
      "goals_per_90",
      "assists_per_90",
      "scouting_score",
    ];
    const rows = data.items.map((item) =>
      headers
        .map((h) => {
          const v = item[h as keyof ExplorePlayerItem];
          return `"${String(v ?? "").replace(/"/g, '""')}"`;
        })
        .join(",")
    );
    const csv = [headers.join(","), ...rows].join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `transferiq_scouting_page_${data.page}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <AppShell breadcrumb="Scouting Explorer">
      <div className="max-w-[1620px] mx-auto px-4 sm:px-6 py-6">
        <div className="flex flex-wrap items-center justify-between gap-4 mb-5">
          <div>
            <h1 className="text-2xl font-extrabold tracking-tight text-white flex items-center gap-2.5">
              <SlidersHorizontal size={21} className="text-sky-400" />
              Advanced Scouting Explorer
            </h1>
            <p className="text-xs text-slate-400 mt-1">
              Filter {data ? data.total.toLocaleString() : "—"} active players across valuation, position, age &amp; per-90 production. Click any row to inspect radar traits.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={resetFilters}
              className="inline-flex items-center gap-1.5 rounded-xl border border-white/10 bg-[#141926] hover:bg-white/5 px-3 py-2 text-xs text-slate-300 transition"
            >
              <RotateCcw size={13} /> Reset
            </button>
            <button
              type="button"
              onClick={exportCsv}
              disabled={!data?.items?.length}
              className="inline-flex items-center gap-1.5 rounded-xl border border-sky-400/30 bg-sky-500/15 hover:bg-sky-500/25 disabled:opacity-40 px-3.5 py-2 text-xs font-semibold text-sky-200 transition"
            >
              <Download size={13} /> Export CSV
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-[290px_1fr] gap-5 items-start">
          {/* LEFT FILTER SIDEBAR (Image 2 style) */}
          <aside className="rounded-2xl border border-white/[0.08] bg-[#111622] p-4 space-y-5">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-300 flex items-center gap-1.5">
                <Filter size={13} className="text-sky-400" /> Filters
              </span>
              {data && (
                <span className="text-[11px] text-sky-300 font-semibold">
                  {data.total.toLocaleString()} matches
                </span>
              )}
            </div>

            {/* Text search */}
            <div>
              <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1.5">
                Player / Club / Country
              </label>
              <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-[#0b0f18] px-3 py-2">
                <Search size={14} className="text-slate-400" />
                <input
                  value={q}
                  onChange={(e) => {
                    setQ(e.target.value);
                    setPage(1);
                  }}
                  placeholder="e.g. Bellingham, Arsenal..."
                  className="w-full bg-transparent text-xs text-white placeholder:text-slate-500 outline-none"
                />
              </div>
            </div>

            {/* Interactive Pitch Position Selector (Image 2 style) */}
            <div>
              <div className="flex items-center justify-between mb-2">
                <span className="text-[10px] uppercase tracking-wider text-slate-400">
                  Pitch Position
                </span>
                {position !== "All" && (
                  <button
                    type="button"
                    onClick={() => {
                      setPosition("All");
                      setPage(1);
                    }}
                    className="text-[10px] text-sky-400 hover:underline"
                  >
                    Clear
                  </button>
                )}
              </div>

              <div className="rounded-xl border border-white/10 bg-[#0d1422] p-2.5">
                <div className="grid grid-cols-4 gap-1.5 h-24 rounded-lg border border-emerald-400/20 bg-gradient-to-r from-emerald-950/30 via-emerald-900/20 to-emerald-950/30 p-1.5">
                  {PITCH_ZONES.map((z) => {
                    const active = position === z.key;
                    return (
                      <button
                        key={z.key}
                        type="button"
                        onClick={() => {
                          setPosition(active ? "All" : z.key);
                          setPage(1);
                        }}
                        className={`rounded-md border text-[11px] font-bold flex flex-col items-center justify-center transition ${
                          active
                            ? "border-sky-400 bg-sky-500/35 text-white shadow-inner"
                            : "border-white/10 bg-white/[0.03] text-slate-300 hover:bg-white/[0.08]"
                        }`}
                      >
                        <span>{z.short}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>

            {/* Club & Foot */}
            <div className="space-y-3">
              <div>
                <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1.5">
                  Club Scope
                </label>
                <select
                  value={club}
                  onChange={(e) => {
                    setClub(e.target.value);
                    setPage(1);
                  }}
                  className="w-full h-9 rounded-xl border border-white/10 bg-[#0b0f18] px-2.5 text-xs text-white outline-none focus:border-sky-400"
                >
                  <option value="All">All Clubs</option>
                  {data?.facets.top_clubs.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1.5">
                  Preferred Foot
                </label>
                <div className="grid grid-cols-4 gap-1">
                  {["All", "right", "left", "both"].map((f) => (
                    <button
                      key={f}
                      type="button"
                      onClick={() => {
                        setFoot(f);
                        setPage(1);
                      }}
                      className={`py-1.5 rounded-lg text-[11px] capitalize border transition ${
                        foot === f
                          ? "border-sky-400 bg-sky-500/20 text-sky-200 font-semibold"
                          : "border-white/10 bg-[#0b0f18] text-slate-400 hover:text-white"
                      }`}
                    >
                      {f}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            {/* Numeric Ranges */}
            <div className="space-y-3 pt-1 border-t border-white/[0.07]">
              <div>
                <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1.5">
                  Age Range
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="number"
                    min={15}
                    max={45}
                    placeholder="Min (e.g. 18)"
                    value={minAge}
                    onChange={(e) => {
                      setMinAge(e.target.value);
                      setPage(1);
                    }}
                    className="h-9 rounded-lg border border-white/10 bg-[#0b0f18] px-2.5 text-xs text-white outline-none"
                  />
                  <input
                    type="number"
                    min={15}
                    max={45}
                    placeholder="Max (e.g. 24)"
                    value={maxAge}
                    onChange={(e) => {
                      setMaxAge(e.target.value);
                      setPage(1);
                    }}
                    className="h-9 rounded-lg border border-white/10 bg-[#0b0f18] px-2.5 text-xs text-white outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1.5">
                  Market Value (€ Millions)
                </label>
                <div className="grid grid-cols-2 gap-2">
                  <input
                    type="number"
                    min={0}
                    step="0.5"
                    placeholder="Min €M"
                    value={minValueM}
                    onChange={(e) => {
                      setMinValueM(e.target.value);
                      setPage(1);
                    }}
                    className="h-9 rounded-lg border border-white/10 bg-[#0b0f18] px-2.5 text-xs text-white outline-none"
                  />
                  <input
                    type="number"
                    min={0}
                    step="0.5"
                    placeholder="Max €M"
                    value={maxValueM}
                    onChange={(e) => {
                      setMaxValueM(e.target.value);
                      setPage(1);
                    }}
                    className="h-9 rounded-lg border border-white/10 bg-[#0b0f18] px-2.5 text-xs text-white outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[10px] uppercase tracking-wider text-slate-400 mb-1.5">
                  Min Season Output
                </label>
                <div className="grid grid-cols-3 gap-1.5">
                  <input
                    type="number"
                    min={0}
                    placeholder="Apps"
                    value={minApps}
                    onChange={(e) => {
                      setMinApps(e.target.value);
                      setPage(1);
                    }}
                    className="h-9 rounded-lg border border-white/10 bg-[#0b0f18] px-2 text-xs text-white outline-none"
                  />
                  <input
                    type="number"
                    min={0}
                    step="0.1"
                    placeholder="G/90"
                    value={minGoals90}
                    onChange={(e) => {
                      setMinGoals90(e.target.value);
                      setPage(1);
                    }}
                    className="h-9 rounded-lg border border-white/10 bg-[#0b0f18] px-2 text-xs text-white outline-none"
                  />
                  <input
                    type="number"
                    min={0}
                    step="0.1"
                    placeholder="A/90"
                    value={minAssists90}
                    onChange={(e) => {
                      setMinAssists90(e.target.value);
                      setPage(1);
                    }}
                    className="h-9 rounded-lg border border-white/10 bg-[#0b0f18] px-2 text-xs text-white outline-none"
                  />
                </div>
              </div>
            </div>
          </aside>

          {/* MAIN SCOUTING TABLE (Image 2 style) */}
          <section className="rounded-2xl border border-white/[0.08] bg-[#111622] overflow-hidden min-w-0">
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-white/10 bg-[#151b2a] text-[10px] uppercase tracking-wider text-slate-400">
                    <th className="py-3 pl-4 pr-2">Player</th>
                    <th className="py-3 px-2">Club</th>
                    <th className="py-3 px-2">Pos</th>
                    <th className="py-3 px-2 text-right">
                      <button
                        type="button"
                        onClick={() => toggleSort("age_years")}
                        className="inline-flex items-center gap-1 hover:text-white"
                      >
                        Age
                        {sortBy === "age_years" &&
                          (sortOrder === "desc" ? <ArrowDown size={11} /> : <ArrowUp size={11} />)}
                      </button>
                    </th>
                    <th className="py-3 px-2 text-right">
                      <button
                        type="button"
                        onClick={() => toggleSort("latest_market_value")}
                        className="inline-flex items-center gap-1 hover:text-white"
                      >
                        Market Value
                        {sortBy === "latest_market_value" &&
                          (sortOrder === "desc" ? <ArrowDown size={11} /> : <ArrowUp size={11} />)}
                      </button>
                    </th>
                    <th className="py-3 px-2">Contract</th>
                    <th className="py-3 px-2 text-right">
                      <button
                        type="button"
                        onClick={() => toggleSort("appearances")}
                        className="inline-flex items-center gap-1 hover:text-white"
                      >
                        Apps
                        {sortBy === "appearances" &&
                          (sortOrder === "desc" ? <ArrowDown size={11} /> : <ArrowUp size={11} />)}
                      </button>
                    </th>
                    <th className="py-3 px-2 text-right">
                      <button
                        type="button"
                        onClick={() => toggleSort("goals")}
                        className="inline-flex items-center gap-1 hover:text-white"
                      >
                        G
                        {sortBy === "goals" &&
                          (sortOrder === "desc" ? <ArrowDown size={11} /> : <ArrowUp size={11} />)}
                      </button>
                    </th>
                    <th className="py-3 px-2 text-right">
                      <button
                        type="button"
                        onClick={() => toggleSort("assists")}
                        className="inline-flex items-center gap-1 hover:text-white"
                      >
                        A
                        {sortBy === "assists" &&
                          (sortOrder === "desc" ? <ArrowDown size={11} /> : <ArrowUp size={11} />)}
                      </button>
                    </th>
                    <th className="py-3 px-2 text-right">
                      <button
                        type="button"
                        onClick={() => toggleSort("goal_contributions_per_90")}
                        className="inline-flex items-center gap-1 hover:text-white"
                      >
                        G+A/90
                        {sortBy === "goal_contributions_per_90" &&
                          (sortOrder === "desc" ? <ArrowDown size={11} /> : <ArrowUp size={11} />)}
                      </button>
                    </th>
                    <th className="py-3 pl-2 pr-4 text-right">
                      <button
                        type="button"
                        onClick={() => toggleSort("scouting_score")}
                        className="inline-flex items-center gap-1 hover:text-white"
                      >
                        Score
                        {sortBy === "scouting_score" &&
                          (sortOrder === "desc" ? <ArrowDown size={11} /> : <ArrowUp size={11} />)}
                      </button>
                    </th>
                  </tr>
                </thead>

                <tbody className="divide-y divide-white/[0.05]">
                  {loading ? (
                    <tr>
                      <td colSpan={11} className="py-16 text-center text-slate-400">
                        <LoaderCircle className="animate-spin mx-auto mb-2 text-sky-400" size={26} />
                        Loading scouting dataset...
                      </td>
                    </tr>
                  ) : error ? (
                    <tr>
                      <td colSpan={11} className="py-16 text-center text-rose-300">
                        {error}
                      </td>
                    </tr>
                  ) : !data?.items?.length ? (
                    <tr>
                      <td colSpan={11} className="py-16 text-center text-slate-400">
                        No players match these filters. Try relaxing your age or value bounds.
                      </td>
                    </tr>
                  ) : (
                    data.items.map((p) => {
                      const isExpanded = expandedId === p.player_id;
                      return (
                        <FragmentRow
                          key={p.player_id}
                          player={p}
                          isExpanded={isExpanded}
                          onToggle={() =>
                            setExpandedId(isExpanded ? null : p.player_id)
                          }
                        />
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>

            {/* Pagination Footer */}
            {data && (
              <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/10 bg-[#151b2a] px-4 py-3 text-xs text-slate-400">
                <div>
                  Showing page <strong className="text-white">{data.page}</strong> of{" "}
                  <strong className="text-white">{data.total_pages.toLocaleString()}</strong> (
                  {data.total.toLocaleString()} players)
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    disabled={page <= 1 || loading}
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    className="inline-flex items-center gap-1 rounded-lg border border-white/10 px-3 py-1.5 hover:bg-white/5 disabled:opacity-40 text-white transition"
                  >
                    <ChevronLeft size={14} /> Prev
                  </button>
                  <button
                    type="button"
                    disabled={page >= data.total_pages || loading}
                    onClick={() => setPage((p) => p + 1)}
                    className="inline-flex items-center gap-1 rounded-lg border border-white/10 px-3 py-1.5 hover:bg-white/5 disabled:opacity-40 text-white transition"
                  >
                    Next <ChevronRight size={14} />
                  </button>
                </div>
              </div>
            )}
          </section>
        </div>
      </div>
    </AppShell>
  );
}

function FragmentRow({
  player: p,
  isExpanded,
  onToggle,
}: {
  player: ExplorePlayerItem;
  isExpanded: boolean;
  onToggle: () => void;
}) {
  return (
    <>
      <tr
        onClick={onToggle}
        className={`cursor-pointer transition ${
          isExpanded ? "bg-sky-500/[0.08]" : "hover:bg-white/[0.03]"
        }`}
      >
        <td className="py-3 pl-4 pr-2">
          <div className="flex items-center gap-2.5">
            <ChevronDown
              size={14}
              className={`text-slate-500 transition-transform shrink-0 ${
                isExpanded ? "rotate-180 text-sky-400" : ""
              }`}
            />
            {p.player_image_url ? (
              <img
                src={p.player_image_url}
                alt={p.player_name}
                className="h-8 w-8 rounded-full object-cover bg-slate-800 shrink-0"
              />
            ) : (
              <div className="h-8 w-8 rounded-full bg-indigo-500/20 text-indigo-300 flex items-center justify-center text-[10px] font-bold shrink-0">
                {getInitials(p.player_name)}
              </div>
            )}
            <div className="min-w-0">
              <div className="font-semibold text-white truncate max-w-[180px]">
                {p.player_name}
              </div>
              <div className="text-[10px] text-slate-400 truncate">
                {p.citizenship || "—"}
              </div>
            </div>
          </div>
        </td>
        <td className="py-3 px-2 text-slate-300 max-w-[140px] truncate">
          {p.current_club_name || "—"}
        </td>
        <td className="py-3 px-2">
          <span className="rounded bg-white/[0.06] px-2 py-0.5 text-[10px] text-slate-200">
            {p.main_position_group || "—"}
          </span>
        </td>
        <td className="py-3 px-2 text-right text-slate-200">
          {p.age_years ? Math.floor(p.age_years) : "—"}
        </td>
        <td className="py-3 px-2 text-right font-bold text-white">
          {formatCompactEuro(p.latest_market_value)}
        </td>
        <td className="py-3 px-2 text-slate-400">
          {formatDateShort(p.contract_expires)}
        </td>
        <td className="py-3 px-2 text-right text-slate-200">
          {p.appearances ?? "—"}
        </td>
        <td className="py-3 px-2 text-right text-emerald-300 font-semibold">
          {p.goals ?? "—"}
        </td>
        <td className="py-3 px-2 text-right text-sky-300">
          {p.assists ?? "—"}
        </td>
        <td className="py-3 px-2 text-right text-violet-300">
          {p.goal_contributions_per_90 !== null &&
          p.goal_contributions_per_90 !== undefined
            ? p.goal_contributions_per_90.toFixed(2)
            : "—"}
        </td>
        <td className="py-3 pl-2 pr-4 text-right">
          <span className="inline-block rounded-md bg-emerald-500/15 text-emerald-300 px-2 py-0.5 font-bold">
            {p.scouting_score !== null && p.scouting_score !== undefined
              ? Math.round(p.scouting_score)
              : "—"}
          </span>
        </td>
      </tr>

      {/* Inline Expanded Player Drawer (Image 2 signature layout) */}
      {isExpanded && (
        <tr className="bg-[#0c111c] border-b border-sky-400/20">
          <td colSpan={11} className="p-5">
            <div className="grid grid-cols-1 lg:grid-cols-[260px_1fr_320px] gap-6 items-center">
              {/* Left Info */}
              <div className="flex flex-col items-center text-center border-r border-white/[0.06] pr-4">
                {p.player_image_url ? (
                  <img
                    src={p.player_image_url}
                    alt={p.player_name}
                    className="h-20 w-20 rounded-2xl object-cover border border-white/15 mb-3"
                  />
                ) : (
                  <div className="h-20 w-20 rounded-2xl bg-indigo-500/20 text-indigo-300 flex items-center justify-center text-xl font-bold mb-3">
                    {getInitials(p.player_name)}
                  </div>
                )}
                <div className="text-sm font-bold text-white">{p.player_name}</div>
                <div className="text-[11px] text-slate-400 mt-0.5">
                  {p.position || p.main_position} · {p.current_club_name || "No club"}
                </div>

                <Link
                  href={`/players/${p.player_id}`}
                  className="mt-4 w-full inline-flex items-center justify-center gap-1.5 rounded-xl bg-sky-600 hover:bg-sky-500 px-4 py-2 text-xs font-bold text-white transition"
                >
                  Open Profile &amp; AI Forecast <ArrowRight size={13} />
                </Link>
              </div>

              {/* Center Metrics */}
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-4 text-xs">
                <div>
                  <div className="text-[10px] text-slate-400">Latest Valuation</div>
                  <div className="text-sm font-bold text-white mt-0.5">
                    {formatCompactEuro(p.latest_market_value)}
                  </div>
                  <div className="text-[10px] text-slate-500">
                    {formatDateShort(p.latest_valuation_date)}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">Career Peak Value</div>
                  <div className="text-sm font-bold text-amber-300 mt-0.5">
                    {formatCompactEuro(p.peak_market_value)}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">Minutes ({p.latest_season_name || "Season"})</div>
                  <div className="text-sm font-bold text-white mt-0.5">
                    {p.minutes_known_sum !== null && p.minutes_known_sum !== undefined
                      ? `${Math.round(p.minutes_known_sum).toLocaleString()}m`
                      : "—"}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">Height &amp; Foot</div>
                  <div className="text-sm font-semibold text-white capitalize mt-0.5">
                    {p.height ? `${Math.round(p.height)} cm` : "—"} · {p.foot || "—"}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">Goals / 90</div>
                  <div className="text-sm font-bold text-emerald-300 mt-0.5">
                    {p.goals_per_90 !== null && p.goals_per_90 !== undefined
                      ? p.goals_per_90.toFixed(2)
                      : "—"}
                  </div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-400">Assists / 90</div>
                  <div className="text-sm font-bold text-sky-300 mt-0.5">
                    {p.assists_per_90 !== null && p.assists_per_90 !== undefined
                      ? p.assists_per_90.toFixed(2)
                      : "—"}
                  </div>
                </div>
              </div>

              {/* Right Radar */}
              <div className="rounded-xl border border-white/[0.06] bg-[#111622] p-2">
                <PlayerRadarChart
                  traits={p.radar_traits}
                  height={200}
                  accentColor="#38bdf8"
                />
              </div>
            </div>
          </td>
        </tr>
      )}
    </>
  );
}

export default function ScoutingPage() {
  return (
    <Suspense
      fallback={
        <div className="min-h-screen bg-[#0a0d14] flex items-center justify-center text-white">
          <LoaderCircle className="animate-spin text-sky-400" size={32} />
        </div>
      }
    >
      <ScoutingExplorerContent />
    </Suspense>
  );
}

