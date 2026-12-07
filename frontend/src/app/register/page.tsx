"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  Activity,
  AlertCircle,
  ArrowRight,
  Building2,
  CheckCircle2,
  Eye,
  EyeOff,
  LoaderCircle,
  Lock,
  Mail,
  UserRound,
} from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { API_BASE_URL, apiGet, apiPost } from "@/lib/api";

function GoogleIcon() {
  return (
    <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#EA4335"
        d="M12 10.2v3.9h5.4c-.2 1.3-1.5 3.8-5.4 3.8-3.3 0-6-2.7-6-6s2.7-6 6-6c1.9 0 3.1.8 3.8 1.5l2.6-2.5C16.7 3.3 14.6 2.4 12 2.4 6.7 2.4 2.4 6.7 2.4 12s4.3 9.6 9.6 9.6c5.5 0 9.2-3.9 9.2-9.4 0-.6-.1-1.1-.2-1.6H12z"
      />
      <path
        fill="#34A853"
        d="M3.5 7.4l3.2 2.3C7.6 7.9 9.6 6.6 12 6.6c1.9 0 3.1.8 3.8 1.5l2.6-2.5C16.7 3.3 14.6 2.4 12 2.4 8.3 2.4 5.1 4.5 3.5 7.4z"
      />
      <path
        fill="#FBBC05"
        d="M12 21.6c2.5 0 4.6-.8 6.2-2.3l-2.9-2.4c-.8.6-1.9 1-3.3 1-3.8 0-5.1-2.5-5.4-3.7l-3.2 2.5c1.6 3 4.8 4.9 8.6 4.9z"
      />
      <path
        fill="#4285F4"
        d="M21.2 12.2c0-.6-.1-1.1-.2-1.6H12v3.9h5.4c-.3 1.2-1 2.2-2.1 2.8l2.9 2.4c1.7-1.6 3-4 3-7.5z"
      />
    </svg>
  );
}

export default function RegisterPage() {
  const router = useRouter();
  const { user, loading: authLoading, refreshSession } = useAuth();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<"scout" | "analyst" | "director">("scout");
  const [preferredClub, setPreferredClub] = useState("Global Market");
  const [showPassword, setShowPassword] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [googleEnabled, setGoogleEnabled] = useState(true);

  useEffect(() => {
    if (!authLoading && user) {
      router.replace("/hub");
    }
  }, [authLoading, user, router]);

  useEffect(() => {
    apiGet<{ password: boolean; google: boolean }>("/api/v1/auth/providers")
      .then((p) => setGoogleEnabled(Boolean(p.google)))
      .catch(() => {});
  }, []);

  const hasLength = password.length >= 8;
  const hasLetter = /[A-Za-z]/.test(password);
  const hasDigit = /\d/.test(password);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await apiPost("/api/v1/auth/register", {
        full_name: fullName,
        email,
        password,
        role,
        preferred_club: preferredClub,
      });
      await refreshSession();
      router.push("/hub");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#0a0d14] text-white flex flex-col justify-between px-4 py-8">
      <header className="max-w-5xl w-full mx-auto flex items-center justify-between">
        <Link href="/" className="flex items-center gap-2.5">
          <div className="h-9 w-9 rounded-xl bg-gradient-to-br from-indigo-500 via-violet-500 to-fuchsia-600 flex items-center justify-center shadow-lg shadow-indigo-950/50">
            <Activity size={18} />
          </div>
          <span className="text-base font-extrabold tracking-wider">
            TRANSFER<span className="text-violet-400">IQ</span>
          </span>
        </Link>
        <Link
          href="/login"
          className="text-xs font-semibold text-slate-300 hover:text-white transition"
        >
          Already have an account? Sign in →
        </Link>
      </header>

      <main className="max-w-lg w-full mx-auto my-8">
        <div className="rounded-3xl border border-white/[0.09] bg-[#111623] p-7 sm:p-8 shadow-2xl">
          <h1 className="text-2xl font-extrabold tracking-tight">
            Create your TransferIQ workspace
          </h1>
          <p className="text-xs text-slate-400 mt-1.5">
            Save scouting watchlists, track Experiment C forecasts, and configure your club scope.
          </p>

          {error && (
            <div className="mt-5 flex items-start gap-2 rounded-xl border border-rose-400/30 bg-rose-500/10 p-3 text-xs text-rose-200">
              <AlertCircle size={15} className="shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          <div className="mt-6">
            <a
              href={`${API_BASE_URL}/api/v1/auth/google/login`}
              className="w-full h-11 rounded-xl border border-white/15 bg-white/[0.04] hover:bg-white/[0.08] flex items-center justify-center gap-2.5 text-xs font-semibold text-white transition"
            >
              <GoogleIcon />
              Sign up with Google
            </a>
            {!googleEnabled && (
              <p className="text-[10px] text-amber-300/80 mt-1.5 text-center">
                Google OAuth requires <code className="text-amber-200">GOOGLE_CLIENT_ID</code> &amp;{" "}
                <code className="text-amber-200">GOOGLE_CLIENT_SECRET</code> in{" "}
                <code className="text-amber-200">.env</code>.
              </p>
            )}
          </div>

          <div className="flex items-center gap-3 my-5">
            <div className="h-px flex-1 bg-white/10" />
            <span className="text-[10px] uppercase tracking-wider text-slate-500">
              or register with email
            </span>
            <div className="h-px flex-1 bg-white/10" />
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-300 mb-1.5">
                  Full Name
                </label>
                <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-[#0a0e17] px-3 h-11 focus-within:border-violet-400">
                  <UserRound size={15} className="text-slate-400" />
                  <input
                    type="text"
                    required
                    minLength={2}
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Alex Mercer"
                    className="w-full bg-transparent text-xs text-white placeholder:text-slate-500 outline-none"
                  />
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-300 mb-1.5">
                  Work Email
                </label>
                <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-[#0a0e17] px-3 h-11 focus-within:border-violet-400">
                  <Mail size={15} className="text-slate-400" />
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="alex@club.com"
                    className="w-full bg-transparent text-xs text-white placeholder:text-slate-500 outline-none"
                  />
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-300 mb-1.5">
                  Role
                </label>
                <select
                  value={role}
                  onChange={(e) =>
                    setRole(e.target.value as "scout" | "analyst" | "director")
                  }
                  className="w-full h-11 rounded-xl border border-white/10 bg-[#0a0e17] px-3 text-xs text-white outline-none focus:border-violet-400"
                >
                  <option value="scout">Recruitment Scout</option>
                  <option value="analyst">Data Analyst</option>
                  <option value="director">Sporting Director</option>
                </select>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-300 mb-1.5">
                  Default Club Workspace
                </label>
                <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-[#0a0e17] px-3 h-11 focus-within:border-violet-400">
                  <Building2 size={15} className="text-slate-400" />
                  <input
                    type="text"
                    value={preferredClub}
                    onChange={(e) => setPreferredClub(e.target.value)}
                    placeholder="Global Market or Real Madrid"
                    className="w-full bg-transparent text-xs text-white placeholder:text-slate-500 outline-none"
                  />
                </div>
              </div>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-300 mb-1.5">
                Password
              </label>
              <div className="flex items-center gap-2 rounded-xl border border-white/10 bg-[#0a0e17] px-3 h-11 focus-within:border-violet-400">
                <Lock size={15} className="text-slate-400" />
                <input
                  type={showPassword ? "text" : "password"}
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Min 8 chars, letter + number"
                  className="w-full bg-transparent text-xs text-white placeholder:text-slate-500 outline-none"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((v) => !v)}
                  className="text-slate-400 hover:text-white"
                  aria-label="Toggle password visibility"
                >
                  {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                </button>
              </div>

              <div className="flex flex-wrap gap-3 mt-2 text-[10px]">
                <span
                  className={`inline-flex items-center gap-1 ${
                    hasLength ? "text-emerald-400" : "text-slate-500"
                  }`}
                >
                  <CheckCircle2 size={11} /> 8+ characters
                </span>
                <span
                  className={`inline-flex items-center gap-1 ${
                    hasLetter ? "text-emerald-400" : "text-slate-500"
                  }`}
                >
                  <CheckCircle2 size={11} /> At least 1 letter
                </span>
                <span
                  className={`inline-flex items-center gap-1 ${
                    hasDigit ? "text-emerald-400" : "text-slate-500"
                  }`}
                >
                  <CheckCircle2 size={11} /> At least 1 number
                </span>
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting || !hasLength || !hasLetter || !hasDigit}
              className="w-full h-11 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 hover:from-violet-500 hover:to-indigo-500 disabled:opacity-50 text-xs font-bold text-white flex items-center justify-center gap-2 shadow-lg shadow-violet-950/40 transition"
            >
              {submitting ? (
                <LoaderCircle className="animate-spin" size={16} />
              ) : (
                <>
                  Create Workspace <ArrowRight size={14} />
                </>
              )}
            </button>
          </form>
        </div>
      </main>

      <footer className="text-center text-[11px] text-slate-500">
        Your password is salted and hashed with scrypt before storage
      </footer>
    </div>
  );
}

