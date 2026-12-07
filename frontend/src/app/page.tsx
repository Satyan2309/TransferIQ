"use client";

import Link from "next/link";
import {
  Activity,
  ArrowRight,
  BrainCircuit,
  Building2,
  CheckCircle2,
  KeyRound,
  Lock,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import {
  Area,
  AreaChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useAuth } from "@/components/AuthProvider";

const PREVIEW_CURVE = [
  { year: "2021", value: 35 },
  { year: "2022", value: 75 },
  { year: "2023", value: 110 },
  { year: "2024", value: 150 },
  { year: "2025", value: 180 },
  { year: "2026 (AI)", value: 214 },
];

const FEATURES = [
  {
    icon: TrendingUp,
    color: "text-violet-300 bg-violet-500/15",
    title: "Experiment C 1-Year Forecasts",
    description:
      "HistGradientBoostingRegressor calibrated with α=0.7 across 33 leakage-safe valuation, performance, and transfer features.",
  },
  {
    icon: SlidersHorizontal,
    color: "text-sky-300 bg-sky-500/15",
    title: "68,895+ Player Scouting Explorer",
    description:
      "Filter players by pitch zone, age, market value, foot, and per-90 production with instant percentile radar drawers.",
  },
  {
    icon: Building2,
    color: "text-emerald-300 bg-emerald-500/15",
    title: "Club Hub & Contract Signals",
    description:
      "Scope any club to audit total squad value, positional depth, expiring contracts, and market trajectory.",
  },
  {
    icon: BrainCircuit,
    color: "text-amber-300 bg-amber-500/15",
    title: "Watchlists & Side-by-Side AI Compare",
    description:
      "Save target players with custom price notes, compare up to 3 targets on overlaid radars, and track every prediction run.",
  },
];

export default function LandingPage() {
  const { user, logout } = useAuth();

  return (
    <div className="min-h-screen bg-[#070a11] text-white selection:bg-violet-500/30">
      {/* Navbar */}
      <header className="sticky top-0 z-30 border-b border-white/[0.07] bg-[#070a11]/85 backdrop-blur-md">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 h-16 flex items-center justify-between gap-4">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-indigo-500 via-violet-500 to-fuchsia-600 flex items-center justify-center shadow-lg shadow-indigo-950/60">
              <Activity size={18} />
            </div>
            <div>
              <span className="text-sm font-extrabold tracking-wider">
                TRANSFER<span className="text-violet-400">IQ</span>
              </span>
              <span className="hidden sm:block text-[9px] tracking-[0.16em] text-slate-400">
                FOOTBALL INTELLIGENCE
              </span>
            </div>
          </Link>

          <nav className="hidden md:flex items-center gap-7 text-xs font-medium text-slate-300">
            <a href="#features" className="hover:text-white transition">
              Platform
            </a>
            <a href="#model" className="hover:text-white transition">
              Experiment C
            </a>
            <a href="#security" className="hover:text-white transition">
              Security
            </a>
          </nav>

          <div className="flex items-center gap-2.5">
            {user ? (
              <>
                <button
                  type="button"
                  onClick={() => void logout()}
                  className="rounded-xl border border-white/10 px-3.5 py-2 text-xs font-semibold text-slate-300 hover:bg-white/5 transition"
                >
                  Sign Out
                </button>
                <Link
                  href="/hub"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 px-4 py-2 text-xs font-bold text-white shadow-lg shadow-violet-950/50 transition"
                >
                  Open Club Hub <ArrowRight size={14} />
                </Link>
              </>
            ) : (
              <>
                <Link
                  href="/login"
                  className="rounded-xl border border-white/10 px-4 py-2 text-xs font-semibold text-slate-200 hover:bg-white/5 transition"
                >
                  Sign In
                </Link>
                <Link
                  href="/register"
                  className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 px-4 py-2 text-xs font-bold text-white shadow-lg shadow-violet-950/50 transition"
                >
                  Get Started <ArrowRight size={14} />
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="relative overflow-hidden pt-14 pb-20 sm:pt-20 sm:pb-24">
        <div className="absolute top-0 left-1/4 h-96 w-96 rounded-full bg-violet-600/15 blur-[120px] pointer-events-none" />
        <div className="absolute bottom-0 right-1/4 h-80 w-80 rounded-full bg-sky-500/10 blur-[120px] pointer-events-none" />

        <div className="relative max-w-7xl mx-auto px-4 sm:px-8 grid grid-cols-1 lg:grid-cols-[1.1fr_0.9fr] gap-12 items-center">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full border border-violet-400/25 bg-violet-500/10 px-3.5 py-1.5 text-[11px] font-semibold text-violet-200 mb-6">
              <Sparkles size={13} className="text-violet-300" />
              Powered by Experiment C · Rolling R² 0.8084
            </div>

            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-black tracking-tight leading-[1.06]">
              Predict Football Market Values{" "}
              <span className="bg-gradient-to-r from-violet-400 via-indigo-300 to-sky-300 bg-clip-text text-transparent">
                Before the Window Opens.
              </span>
            </h1>

            <p className="text-sm sm:text-base text-slate-300/90 mt-5 max-w-xl leading-relaxed">
              TransferIQ unifies historical Transfermarkt valuations, per-90 season
              production, and transfer history into leakage-safe 1-year price
              forecasts for scouts, analysts, and sporting directors.
            </p>

            <div className="flex flex-wrap items-center gap-3 mt-8">
              <Link
                href={user ? "/hub" : "/register"}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 px-6 py-3.5 text-sm font-bold text-white shadow-xl shadow-violet-950/50 transition"
              >
                {user ? "Launch Club Hub" : "Create Scout Workspace"}
                <ArrowRight size={16} />
              </Link>
              <Link
                href={user ? "/scouting" : "/login"}
                className="inline-flex items-center gap-2 rounded-xl border border-white/15 bg-white/[0.04] hover:bg-white/[0.08] px-6 py-3.5 text-sm font-semibold text-slate-100 transition"
              >
                {user ? "Explore 68,895 Players" : "Sign In with Password / Google"}
              </Link>
            </div>

            <div className="grid grid-cols-3 gap-4 mt-10 pt-8 border-t border-white/10 max-w-lg">
              <div>
                <div className="text-2xl font-extrabold text-white">59,784</div>
                <div className="text-[11px] text-slate-400">Training observations</div>
              </div>
              <div>
                <div className="text-2xl font-extrabold text-emerald-400">0.8084</div>
                <div className="text-[11px] text-slate-400">Rolling test R²</div>
              </div>
              <div>
                <div className="text-2xl font-extrabold text-violet-300">33</div>
                <div className="text-[11px] text-slate-400">Leakage-safe features</div>
              </div>
            </div>
          </div>

          {/* Right Live Preview Card */}
          <div className="rounded-3xl border border-indigo-400/25 bg-gradient-to-br from-[#171d33] via-[#111626] to-[#0c101b] p-6 shadow-2xl">
            <div className="flex items-center justify-between mb-5">
              <div>
                <span className="text-[10px] font-bold tracking-wider uppercase text-violet-300">
                  SAMPLE FORECAST PREVIEW
                </span>
                <h2 className="text-lg font-extrabold text-white mt-0.5">
                  1-Year Market Value Projection
                </h2>
              </div>
              <span className="rounded-full bg-emerald-500/15 border border-emerald-400/30 px-3 py-1 text-xs font-bold text-emerald-300">
                +18.9% Est.
              </span>
            </div>

            <div className="grid grid-cols-2 gap-3 mb-5">
              <div className="rounded-2xl border border-white/10 bg-black/25 p-4">
                <div className="text-[10px] text-slate-400">Current Snapshot</div>
                <div className="text-2xl font-extrabold text-white mt-1">
                  €180.0M
                </div>
              </div>
              <div className="rounded-2xl border border-violet-400/30 bg-violet-500/10 p-4">
                <div className="text-[10px] text-violet-200">
                  Experiment C Forecast
                </div>
                <div className="text-2xl font-extrabold text-amber-300 mt-1">
                  €214.0M
                </div>
              </div>
            </div>

            <div className="h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={PREVIEW_CURVE}>
                  <defs>
                    <linearGradient id="heroCurve" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#8b5cf6" stopOpacity={0.42} />
                      <stop offset="95%" stopColor="#8b5cf6" stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <XAxis
                    dataKey="year"
                    tick={{ fill: "#94a3b8", fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    tickFormatter={(v) => `€${v}M`}
                    tick={{ fill: "#94a3b8", fontSize: 11 }}
                    axisLine={false}
                    tickLine={false}
                    width={48}
                  />
                  <Tooltip
                    contentStyle={{
                      background: "#131926",
                      border: "1px solid rgba(255,255,255,0.14)",
                      borderRadius: 12,
                      fontSize: 12,
                      color: "#fff",
                    }}
                    formatter={(val) => [`€${val}M`, "Valuation"]}
                  />
                  <Area
                    type="monotone"
                    dataKey="value"
                    stroke="#a78bfa"
                    strokeWidth={2.5}
                    fill="url(#heroCurve)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>

            <div className="mt-4 pt-4 border-t border-white/10 flex items-center justify-between text-[11px] text-slate-400">
              <span>Target horizon: ~365 days</span>
              <span className="text-violet-300 font-semibold">
                Calibration α = 0.70
              </span>
            </div>
          </div>
        </div>
      </section>

      {/* Platform Features */}
      <section id="features" className="py-16 border-t border-white/[0.06] bg-[#0a0d16]">
        <div className="max-w-7xl mx-auto px-4 sm:px-8">
          <div className="max-w-2xl mb-10">
            <span className="text-[10px] font-bold tracking-[0.16em] uppercase text-violet-400">
              PLATFORM WORKSPACE
            </span>
            <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight mt-2">
              Built for modern football recruitment teams
            </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-5">
            {FEATURES.map((f) => {
              const Icon = f.icon;
              return (
                <div
                  key={f.title}
                  className="rounded-2xl border border-white/[0.08] bg-[#111623] p-6"
                >
                  <div
                    className={`h-10 w-10 rounded-xl flex items-center justify-center mb-4 ${f.color}`}
                  >
                    <Icon size={19} />
                  </div>
                  <h3 className="text-sm font-bold text-white">{f.title}</h3>
                  <p className="text-xs text-slate-400 mt-2 leading-relaxed">
                    {f.description}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* Model & Security Architecture */}
      <section id="model" className="py-16 border-t border-white/[0.06]">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 grid grid-cols-1 lg:grid-cols-2 gap-8">
          <div className="rounded-2xl border border-white/[0.08] bg-[#111623] p-7">
            <span className="text-[10px] font-bold tracking-[0.16em] uppercase text-emerald-400">
              TEMPORAL INTEGRITY
            </span>
            <h3 className="text-xl font-extrabold mt-2">
              Zero Future Leakage by Design
            </h3>
            <p className="text-xs text-slate-400 mt-2 leading-relaxed">
              Every inference call reconstructs historical features strictly as of
              the chosen snapshot date across 4 data sources.
            </p>
            <ul className="mt-5 space-y-2.5 text-xs text-slate-300">
              <li className="flex items-center gap-2">
                <CheckCircle2 size={14} className="text-emerald-400 shrink-0" />
                Enforces 90-day valuation recency window before prediction date
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 size={14} className="text-emerald-400 shrink-0" />
                Excludes same-day and future transfer events during inference
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 size={14} className="text-emerald-400 shrink-0" />
                Reduces MAE by 5.38% vs naive baseline across 6 rolling cohorts
              </li>
            </ul>
          </div>

          <div
            id="security"
            className="rounded-2xl border border-white/[0.08] bg-[#111623] p-7"
          >
            <span className="text-[10px] font-bold tracking-[0.16em] uppercase text-sky-400">
              WORKSPACE SECURITY
            </span>
            <h3 className="text-xl font-extrabold mt-2">
              Enterprise-Grade Authentication
            </h3>
            <p className="text-xs text-slate-400 mt-2 leading-relaxed">
              Sign in with email and password or Google OAuth 2.0 while protecting
              your club watchlists and prediction logs.
            </p>
            <ul className="mt-5 space-y-2.5 text-xs text-slate-300">
              <li className="flex items-center gap-2">
                <Lock size={14} className="text-sky-400 shrink-0" />
                Memory-hard scrypt password hashing with per-user 16-byte salts
              </li>
              <li className="flex items-center gap-2">
                <KeyRound size={14} className="text-sky-400 shrink-0" />
                Google OAuth 2.0 Authorization Code flow with PKCE &amp; CSRF state
              </li>
              <li className="flex items-center gap-2">
                <ShieldCheck size={14} className="text-sky-400 shrink-0" />
                HttpOnly JWT session cookies, token revocation &amp; login rate limiting
              </li>
            </ul>
          </div>
        </div>
      </section>

      <footer className="border-t border-white/[0.06] py-8 text-center text-xs text-slate-500">
        © 2026 TransferIQ · AI-driven football player market value prediction
      </footer>
    </div>
  );
}
