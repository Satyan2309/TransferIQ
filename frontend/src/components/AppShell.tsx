"use client";

/* eslint-disable @next/next/no-img-element */

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  Activity,
  Bookmark,
  BrainCircuit,
  Building2,
  ChevronDown,
  ChevronRight,
  Compass,
  FileBarChart,
  LayoutDashboard,
  LoaderCircle,
  LogOut,
  Menu,
  Search,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import {
  API_BASE_URL,
  PlayerSearchItem,
  apiGet,
  getInitials,
} from "@/lib/api";

type ClubOption = {
  club_name: string;
  total_value: number;
  player_count: number;
};

type AppShellProps = {
  children: React.ReactNode;
  breadcrumb: string;
  selectedClub?: string;
  onSelectClub?: (club: string) => void;
  availableClubs?: ClubOption[];
};

export function AppShell({
  children,
  breadcrumb,
  selectedClub,
  onSelectClub,
  availableClubs = [],
}: AppShellProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, stats, loading: authLoading, logout } = useAuth();

  const effectiveClub = selectedClub || user?.preferred_club || "Global Market";

  const [mobileOpen, setMobileOpen] = useState(false);
  const [clubMenuOpen, setClubMenuOpen] = useState(false);
  const [apiOnline, setApiOnline] = useState<boolean | null>(null);

  const [searchTerm, setSearchTerm] = useState("");
  const [searchResults, setSearchResults] = useState<PlayerSearchItem[]>([]);
  const [searchLoading, setSearchLoading] = useState(false);
  const [dropdownOpen, setDropdownOpen] = useState(false);

  const searchInputRef = useRef<HTMLInputElement>(null);
  const searchBoxRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!authLoading && !user) {
      const target = pathname || "/hub";
      router.replace(`/login?next=${encodeURIComponent(target)}`);
    }
  }, [authLoading, user, pathname, router]);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${API_BASE_URL}/health`, {
      signal: controller.signal,
      credentials: "include",
    })
      .then((res) => setApiOnline(res.ok))
      .catch(() => {
        if (!controller.signal.aborted) setApiOnline(false);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchInputRef.current?.focus();
        setDropdownOpen(true);
      } else if (e.key === "Escape") {
        setDropdownOpen(false);
        setClubMenuOpen(false);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (
        searchBoxRef.current &&
        !searchBoxRef.current.contains(e.target as Node)
      ) {
        setDropdownOpen(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  useEffect(() => {
    const q = searchTerm.trim();
    if (q.length < 2 || !user) {
      return;
    }

    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setSearchLoading(true);
      try {
        const data = await apiGet<PlayerSearchItem[]>(
          `/api/v1/players/?q=${encodeURIComponent(q)}&limit=7`,
          controller.signal
        );
        setSearchResults(Array.isArray(data) ? data : []);
      } catch {
        if (!controller.signal.aborted) setSearchResults([]);
      } finally {
        if (!controller.signal.aborted) setSearchLoading(false);
      }
    }, 260);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [searchTerm, user]);

  function handleSelectClub(club: string) {
    setClubMenuOpen(false);
    if (onSelectClub) {
      onSelectClub(club);
    } else {
      const target =
        club === "Global Market"
          ? "/hub?club=Global+Market"
          : `/hub?club=${encodeURIComponent(club)}`;
      router.push(target);
    }
  }

  async function handleLogout() {
    await logout();
    router.push("/");
  }

  if (authLoading || !user) {
    return (
      <div className="min-h-screen bg-[#0a0d14] text-white flex items-center justify-center">
        <div className="text-center">
          <LoaderCircle className="animate-spin mx-auto mb-3 text-violet-400" size={32} />
          <p className="text-xs text-slate-400">
            Verifying TransferIQ workspace session...
          </p>
        </div>
      </div>
    );
  }

  const navItems = [
    { href: "/hub", label: "Club Hub", icon: LayoutDashboard, section: "INTELLIGENCE" },
    { href: "/scouting", label: "Scouting Explorer", icon: Users, badge: "DB" },
    {
      href: "/watchlist",
      label: "Watchlist & Logs",
      icon: Bookmark,
      badge: stats ? String(stats.watchlist_count) : undefined,
    },
    { href: "/compare", label: "AI Compare", icon: BrainCircuit, badge: "AI" },
    {
      href: "/analytics",
      label: "Model & ROI",
      icon: FileBarChart,
      section: "EXPERIMENT C",
    },
  ];

  return (
    <div className="min-h-screen bg-[#0a0d14] text-[#f1f4fb] flex">
      {mobileOpen && (
        <button
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
          className="fixed inset-0 z-30 bg-black/70 lg:hidden"
        />
      )}

      <aside
        className={`fixed lg:sticky top-0 left-0 z-40 h-screen w-[252px] shrink-0 bg-[#0d111b] border-r border-white/[0.07] flex flex-col px-4 py-6 transition-transform duration-200 ${
          mobileOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        }`}
      >
        <div className="flex items-center gap-3 px-2 pb-6">
          <Link
            href="/"
            className="h-10 w-10 rounded-xl bg-gradient-to-br from-indigo-500 via-violet-500 to-fuchsia-600 flex items-center justify-center shadow-lg shadow-indigo-950/50"
          >
            <Activity size={20} className="text-white" strokeWidth={2.4} />
          </Link>
          <div className="min-w-0">
            <div className="text-[15px] font-extrabold tracking-wider">
              TRANSFER<span className="text-violet-400">IQ</span>
            </div>
            <div className="text-[9px] font-semibold tracking-[0.16em] text-slate-400">
              FOOTBALL INTELLIGENCE
            </div>
          </div>
          <button
            onClick={() => setMobileOpen(false)}
            className="ml-auto lg:hidden text-slate-400 hover:text-white"
            aria-label="Close menu"
          >
            <X size={18} />
          </button>
        </div>

        {/* Workspace / Club Switcher */}
        <div className="relative mb-6">
          <button
            type="button"
            onClick={() => setClubMenuOpen((v) => !v)}
            className="w-full flex items-center gap-2.5 rounded-xl border border-white/10 bg-[#141927] hover:border-violet-400/40 px-3 py-2.5 text-left transition"
          >
            <div className="h-8 w-8 rounded-lg bg-violet-500/15 text-violet-300 flex items-center justify-center shrink-0">
              <Building2 size={16} />
            </div>
            <div className="min-w-0 flex-1">
              <div className="text-[9px] font-bold tracking-wider text-slate-400">
                CLUB SCOPE
              </div>
              <div className="text-xs font-semibold truncate text-white">
                {effectiveClub}
              </div>
            </div>
            <ChevronDown size={14} className="text-slate-400 shrink-0" />
          </button>

          {clubMenuOpen && (
            <div className="absolute left-0 right-0 mt-1.5 z-50 max-h-72 overflow-y-auto rounded-xl border border-white/15 bg-[#151b2a] shadow-2xl p-1.5">
              <button
                type="button"
                onClick={() => handleSelectClub("Global Market")}
                className={`w-full text-left px-3 py-2 rounded-lg text-xs font-medium transition ${
                  effectiveClub === "Global Market"
                    ? "bg-violet-500/20 text-violet-200"
                    : "text-slate-300 hover:bg-white/5"
                }`}
              >
                Global Market (All Active Clubs)
              </button>
              {availableClubs.map((club) => (
                <button
                  key={club.club_name}
                  type="button"
                  onClick={() => handleSelectClub(club.club_name)}
                  className={`w-full flex items-center justify-between text-left px-3 py-2 rounded-lg text-xs transition ${
                    effectiveClub === club.club_name
                      ? "bg-violet-500/20 text-violet-200 font-semibold"
                      : "text-slate-300 hover:bg-white/5"
                  }`}
                >
                  <span className="truncate pr-2">{club.club_name}</span>
                  <span className="text-[10px] text-slate-500 shrink-0">
                    {club.player_count}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Navigation */}
        <nav className="flex flex-col gap-1 flex-1 overflow-y-auto">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = pathname.startsWith(item.href);

            return (
              <div key={item.href}>
                {item.section && (
                  <div className="text-[9px] font-bold tracking-[0.16em] text-slate-500 px-3 pt-2 pb-1.5">
                    {item.section}
                  </div>
                )}
                <Link
                  href={item.href}
                  onClick={() => setMobileOpen(false)}
                  className={`flex items-center gap-3 px-3 py-2.5 rounded-xl text-xs font-medium border transition ${
                    isActive
                      ? "bg-gradient-to-r from-violet-500/20 to-indigo-500/5 border-violet-400/30 text-violet-200 shadow-[inset_2px_0_0_#a78bfa]"
                      : "border-transparent text-slate-400 hover:text-white hover:bg-white/[0.04]"
                  }`}
                >
                  <Icon
                    size={16}
                    className={isActive ? "text-violet-300" : "text-slate-400"}
                  />
                  <span className="flex-1">{item.label}</span>
                  {item.badge && (
                    <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-violet-500/20 text-violet-300">
                      {item.badge}
                    </span>
                  )}
                </Link>
              </div>
            );
          })}

          {pathname.startsWith("/players/") && (
            <div className="mt-2">
              <div className="text-[9px] font-bold tracking-[0.16em] text-slate-500 px-3 pt-2 pb-1.5">
                ACTIVE VIEW
              </div>
              <div className="flex items-center gap-3 px-3 py-2.5 rounded-xl text-xs font-medium bg-gradient-to-r from-blue-500/20 to-indigo-500/5 border border-blue-400/30 text-blue-200">
                <Compass size={16} className="text-blue-300" />
                <span>Player Profile</span>
              </div>
            </div>
          )}
        </nav>

        {/* Bottom User Profile & Sign Out */}
        <div className="mt-auto pt-4 space-y-3">
          <div className="rounded-xl border border-white/[0.08] bg-[#131825] p-3">
            <div className="flex items-center gap-2 text-[9px] font-bold tracking-wider text-slate-400">
              <span
                className={`h-2 w-2 rounded-full ${
                  apiOnline === false
                    ? "bg-rose-400"
                    : "bg-emerald-400 shadow-[0_0_8px_#34d399]"
                }`}
              />
              EXPERIMENT C
              <span
                className={`ml-auto ${
                  apiOnline === false ? "text-rose-400" : "text-emerald-400"
                }`}
              >
                {apiOnline === false ? "OFFLINE" : "READY"}
              </span>
            </div>
            <div className="flex justify-between text-[10px] text-slate-400 mt-2">
              <span>Forecasts run</span>
              <strong className="text-violet-300">
                {stats?.predictions_count ?? 0}
              </strong>
            </div>
          </div>

          <div className="flex items-center gap-2.5 pt-2 border-t border-white/[0.06] px-1">
            {user.avatar_url ? (
              <img
                src={user.avatar_url}
                alt={user.full_name}
                className="h-8 w-8 rounded-full object-cover shrink-0"
              />
            ) : (
              <div className="h-8 w-8 rounded-full bg-gradient-to-br from-violet-500 to-indigo-700 flex items-center justify-center text-xs font-bold shrink-0">
                {getInitials(user.full_name)}
              </div>
            )}
            <div className="min-w-0 flex-1">
              <div className="text-xs font-semibold truncate text-white">
                {user.full_name}
              </div>
              <div className="text-[10px] text-slate-400 capitalize truncate">
                {user.role} · {user.auth_provider}
              </div>
            </div>
            <button
              type="button"
              onClick={handleLogout}
              title="Sign out"
              aria-label="Sign out"
              className="p-1.5 rounded-lg text-slate-400 hover:text-rose-300 hover:bg-white/5 transition"
            >
              <LogOut size={15} />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-20 h-16 border-b border-white/[0.07] bg-[#0c1019]/90 backdrop-blur-md px-4 sm:px-8 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-1.5 rounded-lg text-slate-300 hover:bg-white/5"
              aria-label="Open menu"
            >
              <Menu size={20} />
            </button>

            <div className="flex items-center gap-2 text-xs text-slate-400 truncate">
              <Link href="/hub" className="hover:text-white transition">
                TransferIQ
              </Link>
              <ChevronRight size={13} />
              <span className="text-slate-100 font-semibold truncate">
                {breadcrumb}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div ref={searchBoxRef} className="relative w-56 sm:w-72 md:w-80">
              <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-[#151b29] px-3 py-2 focus-within:border-violet-400/60 transition">
                <Search size={15} className="text-slate-400 shrink-0" />
                <input
                  ref={searchInputRef}
                  value={searchTerm}
                  onFocus={() => setDropdownOpen(true)}
                  onChange={(e) => {
                    const next = e.target.value;
                    setSearchTerm(next);
                    if (next.trim().length < 2) {
                      setSearchResults([]);
                      setSearchLoading(false);
                    }
                    setDropdownOpen(true);
                  }}
                  placeholder="Search any player..."
                  aria-label="Search any player"
                  className="w-full bg-transparent text-xs text-white placeholder:text-slate-500 outline-none"
                />
                {searchTerm ? (
                  <button
                    type="button"
                    onClick={() => {
                      setSearchTerm("");
                      setSearchResults([]);
                    }}
                    className="text-slate-400 hover:text-white"
                    aria-label="Clear search"
                  >
                    <X size={14} />
                  </button>
                ) : (
                  <kbd className="hidden sm:inline-block text-[10px] text-slate-400 border border-white/10 rounded px-1.5 py-0.5">
                    ⌘K
                  </kbd>
                )}
              </div>

              {dropdownOpen && searchTerm.trim().length >= 2 && (
                <div className="absolute right-0 left-0 mt-2 rounded-2xl border border-white/15 bg-[#141a28] shadow-2xl overflow-hidden z-50">
                  {searchLoading ? (
                    <div className="p-4 text-xs text-slate-400 text-center">
                      Searching TransferIQ database...
                    </div>
                  ) : searchResults.length === 0 ? (
                    <div className="p-4 text-xs text-slate-400 text-center">
                      No players found for &ldquo;{searchTerm.trim()}&rdquo;
                    </div>
                  ) : (
                    <div className="divide-y divide-white/[0.06]">
                      {searchResults.map((p) => (
                        <button
                          key={p.player_id}
                          type="button"
                          onClick={() => {
                            setDropdownOpen(false);
                            setSearchTerm("");
                            router.push(`/players/${p.player_id}`);
                          }}
                          className="w-full flex items-center gap-3 px-3.5 py-2.5 hover:bg-white/[0.05] text-left transition"
                        >
                          {p.player_image_url ? (
                            <img
                              src={p.player_image_url}
                              alt={p.player_name}
                              className="h-9 w-9 rounded-lg object-cover bg-slate-800 shrink-0"
                            />
                          ) : (
                            <div className="h-9 w-9 rounded-lg bg-violet-500/20 text-violet-300 flex items-center justify-center text-xs font-bold shrink-0">
                              {getInitials(p.player_name)}
                            </div>
                          )}
                          <div className="min-w-0 flex-1">
                            <div className="text-xs font-semibold text-white truncate">
                              {p.player_name}
                            </div>
                            <div className="text-[11px] text-slate-400 truncate">
                              {p.main_position || p.position || "Player"} ·{" "}
                              {p.current_club_name || "No club"}
                            </div>
                          </div>
                          <ChevronRight size={14} className="text-slate-500" />
                        </button>
                      ))}
                      <Link
                        href={`/scouting?q=${encodeURIComponent(searchTerm.trim())}`}
                        onClick={() => setDropdownOpen(false)}
                        className="block px-3.5 py-2 text-[11px] font-semibold text-violet-300 hover:bg-violet-500/10 text-center"
                      >
                        Open full Scouting Explorer for &ldquo;{searchTerm.trim()}&rdquo; →
                      </Link>
                    </div>
                  )}
                </div>
              )}
            </div>

            <div className="hidden md:flex items-center gap-2 rounded-full border border-emerald-400/20 bg-emerald-500/10 px-3 py-1.5 text-[11px] font-semibold text-emerald-300">
              <Sparkles size={12} />
              <span>{apiOnline === false ? "API Offline" : "ML API Live"}</span>
            </div>
          </div>
        </header>

        <main className="flex-1 min-w-0">{children}</main>
      </div>
    </div>
  );
}
