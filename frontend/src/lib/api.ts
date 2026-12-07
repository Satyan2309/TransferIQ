export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ?? "";

export type AuthUser = {
  id: number;
  email: string;
  full_name: string;
  auth_provider: "local" | "google" | "both";
  avatar_url?: string | null;
  role: "scout" | "analyst" | "director";
  preferred_club: string;
  has_password: boolean;
  created_at: string;
  last_login_at?: string | null;
};

export type UserWorkspaceStats = {
  watchlist_count: number;
  predictions_count: number;
  last_prediction_at?: string | null;
};

export type AuthSessionResponse = {
  user: AuthUser;
  stats: UserWorkspaceStats;
};

export type WatchlistItem = {
  player_id: number;
  player_name: string | null;
  player_image_url?: string | null;
  current_club_name?: string | null;
  position?: string | null;
  main_position_group?: string | null;
  age_years?: number | null;
  latest_market_value?: number | null;
  scouting_score?: number | null;
  contract_expires?: string | null;
  notes?: string | null;
  target_price?: number | null;
  saved_at: string;
};

export type PredictionLogItem = {
  id: number;
  player_id: number;
  player_name?: string | null;
  prediction_date: string;
  current_market_value: number;
  predicted_market_value: number;
  percentage_change?: number | null;
  created_at: string;
};

export type RadarTrait = {
  trait: string;
  score: number;
  raw: string;
};

export type PlayerSearchItem = {
  player_id: number;
  player_slug?: string | null;
  player_name: string;
  player_image_url?: string | null;
  date_of_birth?: string | null;
  position?: string | null;
  main_position?: string | null;
  current_club_name?: string | null;
  citizenship?: string | null;
};

export type PlayerProfile = PlayerSearchItem & {
  name_in_home_country?: string | null;
  place_of_birth?: string | null;
  country_of_birth?: string | null;
  height?: number | null;
  foot?: string | null;
  current_club_id?: number | null;
  joined?: string | null;
  contract_expires?: string | null;
  player_agent_name?: string | null;
  on_loan_from_club_name?: string | null;
  age_years?: number | null;
  main_position_group?: string | null;
  scouting_score?: number | null;
  latest_season_name?: string | null;
  latest_market_value?: number | null;
  latest_valuation_date?: string | null;
  recent_value_change_pct?: number | null;
  suggested_prediction_date?: string | null;
  preset_prediction_dates?: string[];
};

export type ValuationSummary = {
  current_value: number | null;
  latest_valuation_date: string | null;
  highest_value: number | null;
  highest_value_date: string | null;
  lowest_value: number | null;
  lowest_value_date: string | null;
  growth_pct: number | null;
  total_snapshots: number;
};

export type ValuationPoint = {
  date: string;
  year: number;
  market_value: number;
};

export type PerformanceGauge = {
  label: string;
  value: number;
  subtitle: string;
};

export type SeasonRow = {
  season_name: string;
  season_type: string;
  season_start_year: number;
  season_end_year: number;
  available_from: string;
  competition_count: number | null;
  team_count: number | null;
  appearances: number | null;
  squad_selections: number | null;
  goals: number | null;
  assists: number | null;
  own_goals: number | null;
  yellow_cards: number | null;
  red_cards: number | null;
  penalty_goals: number | null;
  minutes_played: number | null;
  minutes_known_sum: number | null;
  minutes_record_coverage: number | null;
  goals_conceded: number | null;
  clean_sheets: number | null;
  goal_contributions: number | null;
  goals_per_90: number | null;
  assists_per_90: number | null;
  goal_contributions_per_90: number | null;
};

export type TransferRow = {
  season_name: string | null;
  transfer_date: string | null;
  from_team_name: string | null;
  to_team_name: string | null;
  transfer_type: string | null;
  value_at_transfer: number | null;
  transfer_fee: number | null;
};

export type InjuryRow = {
  season_name: string | null;
  injury_reason: string | null;
  from_date: string | null;
  end_date: string | null;
  days_missed: number | null;
  games_missed: number | null;
};

export type PlayerDetails = {
  profile: PlayerProfile;
  valuation_summary: ValuationSummary;
  valuation_history: ValuationPoint[];
  radar_traits: RadarTrait[];
  gauges: PerformanceGauge[];
  latest_season: SeasonRow | null;
  seasons: SeasonRow[];
  transfers: TransferRow[];
  injuries: InjuryRow[];
};

export type PredictionResult = {
  player_id: number;
  prediction_date: string;
  model: string;
  current_market_value: number;
  predicted_market_value: number;
  predicted_log_change?: number;
  calibration_alpha?: number;
  absolute_change: number;
  percentage_change: number | null;
  currency?: string;
  target_definition?: string;
  prediction_reconstruction?: string;
};

export type ExplorePlayerItem = {
  player_id: number;
  player_name: string;
  player_image_url?: string | null;
  current_club_name?: string | null;
  position?: string | null;
  main_position?: string | null;
  main_position_group?: string | null;
  age_years?: number | null;
  citizenship?: string | null;
  foot?: string | null;
  height?: number | null;
  contract_expires?: string | null;
  latest_market_value?: number | null;
  latest_valuation_date?: string | null;
  peak_market_value?: number | null;
  recent_value_change_pct?: number | null;
  latest_season_name?: string | null;
  appearances?: number | null;
  minutes_known_sum?: number | null;
  goals?: number | null;
  assists?: number | null;
  goals_per_90?: number | null;
  assists_per_90?: number | null;
  goal_contributions_per_90?: number | null;
  clean_sheets?: number | null;
  scouting_score?: number | null;
  radar_traits: RadarTrait[];
};

export type ExploreResponse = {
  items: ExplorePlayerItem[];
  total: number;
  page: number;
  limit: number;
  total_pages: number;
  facets: {
    positions: string[];
    top_clubs: string[];
  };
};

export type ClubHubResponse = {
  scope: string;
  is_club_filtered: boolean;
  kpis: {
    total_market_value: number;
    average_market_value: number;
    players_tracked: number;
    average_age: number | null;
    expiring_contracts: number;
    model_r2: number;
    model_mae: number;
    mae_improvement_pct: number;
  };
  alerts: Array<{
    type: string;
    color: "green" | "orange" | "blue";
    player_id: number;
    title: string;
    description: string;
    tag_time: string;
  }>;
  market_trend: Array<{
    year: string;
    total_value: number;
    avg_value: number;
    players: number;
  }>;
  watchlist: Array<{
    player_id: number;
    player_name: string;
    player_image_url?: string | null;
    position?: string | null;
    main_position_group?: string | null;
    current_club_name?: string | null;
    age_years?: number | null;
    latest_market_value?: number | null;
    scouting_score?: number | null;
    goals_per_90?: number | null;
    assists_per_90?: number | null;
    appearances?: number | null;
    recent_value_change_pct?: number | null;
  }>;
  position_needs: Array<{
    position: string;
    count: number;
    total_value: number;
    share_pct: number;
    avg_age: number | null;
    priority: "CRITICAL" | "HIGH" | "BALANCED";
  }>;
  available_clubs: Array<{
    club_name: string;
    total_value: number;
    player_count: number;
  }>;
};

export type ModelAnalyticsResponse = {
  metadata: Record<string, unknown>;
  rolling_summary: Array<{
    model: string;
    MAE: number;
    RMSE: number;
    R2: number;
    Median_AE: number;
    MAE_improvement_vs_naive_pct: number;
  }>;
  rolling_by_date: Array<{
    prediction_date: string;
    training_examples: number;
    test_examples: number;
    naive_MAE: number;
    model_MAE: number;
    naive_R2: number;
    model_R2: number;
    naive_Median_AE: number;
    model_Median_AE: number;
    MAE_improvement_pct: number;
    calibration_alpha: number;
  }>;
  calibration_metrics: Array<Record<string, unknown>>;
  baseline_metrics: Array<Record<string, unknown>>;
};

export function formatCompactEuro(value?: number | null): string {
  if (value === undefined || value === null || !Number.isFinite(value)) {
    return "—";
  }
  const abs = Math.abs(value);
  const sign = value < 0 ? "-" : "";
  if (abs >= 1_000_000_000) {
    return `${sign}€${(abs / 1_000_000_000).toFixed(2)}B`;
  }
  if (abs >= 1_000_000) {
    return `${sign}€${(abs / 1_000_000).toFixed(1)}M`;
  }
  if (abs >= 1_000) {
    return `${sign}€${Math.round(abs / 1_000)}K`;
  }
  return `${sign}€${Math.round(abs)}`;
}

export function formatExactEuro(value?: number | null): string {
  if (value === undefined || value === null || !Number.isFinite(value)) {
    return "—";
  }
  return new Intl.NumberFormat("en-GB", {
    style: "currency",
    currency: "EUR",
    maximumFractionDigits: 0,
  }).format(value);
}

export function formatDateShort(value?: string | null): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

export function getInitials(name?: string | null): string {
  if (!name) return "PL";
  return name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0])
    .join("")
    .toUpperCase();
}

export async function apiGet<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "GET",
    headers: { Accept: "application/json" },
    credentials: "include",
    signal,
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload?.detail || `API error (${response.status})`);
  }
  return (payload?.data ?? payload) as T;
}

export async function apiPost<T>(
  path: string,
  body: unknown,
  signal?: AbortSignal
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    credentials: "include",
    body: JSON.stringify(body),
    signal,
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload?.detail || `API error (${response.status})`);
  }
  return (payload?.data ?? payload) as T;
}

export async function apiPatch<T>(
  path: string,
  body: unknown,
  signal?: AbortSignal
): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
    },
    credentials: "include",
    body: JSON.stringify(body),
    signal,
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload?.detail || `API error (${response.status})`);
  }
  return (payload?.data ?? payload) as T;
}

export async function apiDelete<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "DELETE",
    headers: { Accept: "application/json" },
    credentials: "include",
    signal,
  });
  const payload = await response.json();
  if (!response.ok) {
    throw new Error(payload?.detail || `API error (${response.status})`);
  }
  return (payload?.data ?? payload) as T;
}

