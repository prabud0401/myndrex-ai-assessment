import React, { useEffect, useState } from "react";
import { Building2, ChevronDown, ChevronUp, Lock, ShieldCheck, ArrowRight } from "lucide-react";
import { apiRequest, setToken } from "../api";
import type { DemoAccount, UserProfile } from "../types";
import { WahaLogo } from "./Logo";

interface Props {
  onAuthenticated: (user: UserProfile) => void;
}

export const LoginPage: React.FC<Props> = ({ onAuthenticated }) => {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showQuickAccess, setShowQuickAccess] = useState(false);
  const [accounts, setAccounts] = useState<DemoAccount[]>([]);

  useEffect(() => {
    apiRequest<{ accounts: DemoAccount[] }>("/api/auth/demo-accounts")
      .then((res) => setAccounts(res.accounts))
      .catch(() => {});
  }, []);

  const submitCredentials = async (em: string, pwd: string) => {
    setError(null);
    setLoading(true);
    try {
      const res = await apiRequest<{ access_token: string; user: UserProfile }>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ email: em.trim(), password: pwd }),
      });
      setToken(res.access_token);
      onAuthenticated(res.user);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    submitCredentials(email, password);
  };

  return (
    <div className="min-h-screen grid lg:grid-cols-12 bg-[#F8FAFC]">
      {/* Left Architectural Brand Column */}
      <div className="hidden lg:flex lg:col-span-6 bg-[#0F172A] text-white flex-col justify-between p-12 border-r border-slate-800">
        <div className="flex items-center gap-3">
          <WahaLogo size={38} dark />
          <div>
            <div className="text-lg font-semibold tracking-tight">Waha Residences</div>
            <div className="text-xs text-slate-400">Property Management ERP · Dubai, UAE</div>
          </div>
        </div>

        <div className="max-w-lg space-y-6">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-slate-800/80 border border-slate-700 text-xs font-medium text-slate-300">
            <ShieldCheck className="w-3.5 h-3.5 text-teal-400" />
            Role-Based Access Control · UAE North Cloud
          </div>
          <h1 className="text-3xl font-semibold tracking-tight leading-snug text-white">
            Unified residential operations across nine Dubai towers.
          </h1>
          <p className="text-sm text-slate-400 leading-relaxed">
            Real-time occupancy analytics, conflict-proof lease administration, rent collections,
            maintenance cost control, and executive portfolio intelligence in a single platform.
          </p>

          <div className="grid grid-cols-3 gap-4 pt-4 border-t border-slate-800">
            <div>
              <div className="text-2xl font-semibold tabular-nums text-white">9</div>
              <div className="text-xs text-slate-400 mt-0.5">Residential Towers</div>
            </div>
            <div>
              <div className="text-2xl font-semibold tabular-nums text-white">5,850</div>
              <div className="text-xs text-slate-400 mt-0.5">Managed Units</div>
            </div>
            <div>
              <div className="text-2xl font-semibold tabular-nums text-white">AED</div>
              <div className="text-xs text-slate-400 mt-0.5">Live Financial Ledger</div>
            </div>
          </div>
        </div>

        <div className="text-xs text-slate-500 flex items-center justify-between">
          <span>Waha Residences Operations Platform</span>
          <span>Dubai, United Arab Emirates</span>
        </div>
      </div>

      {/* Right Corporate Sign-In Form */}
      <div className="lg:col-span-6 flex items-center justify-center p-6 sm:p-12">
        <div className="w-full max-w-md space-y-6">
          <div className="lg:hidden flex items-center gap-3 mb-2">
            <WahaLogo size={34} />
            <div>
              <div className="font-semibold text-slate-900">Waha Residences</div>
              <div className="text-xs text-slate-500">Property Management ERP</div>
            </div>
          </div>

          <div className="bg-white border border-slate-200 rounded-xl p-8 shadow-xs space-y-6">
            <div>
              <h2 className="text-xl font-semibold text-slate-900 tracking-tight">Sign in to your account</h2>
              <p className="text-sm text-slate-500 mt-1">
                Access is strictly scoped to your assigned portfolio permissions.
              </p>
            </div>

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1.5">Work Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@waharesidences.ae"
                  className="w-full px-3 py-2 text-sm bg-white border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#0F4C5C]/20 focus:border-[#0F4C5C]"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-700 mb-1.5">Password</label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full px-3 py-2 text-sm bg-white border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-[#0F4C5C]/20 focus:border-[#0F4C5C]"
                />
              </div>

              {error && (
                <div className="px-3 py-2 rounded-lg bg-red-50 border border-red-200 text-xs font-medium text-red-700">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-[#0F172A] hover:bg-slate-800 text-white text-sm font-medium transition-colors disabled:opacity-60 cursor-pointer"
              >
                <Lock className="w-4 h-4" />
                {loading ? "Signing in..." : "Sign In"}
              </button>
            </form>

            {/* Minimal Collapsible Quick Access */}
            <div className="pt-4 border-t border-slate-100">
              <button
                type="button"
                onClick={() => setShowQuickAccess((v) => !v)}
                className="w-full flex items-center justify-between text-xs font-medium text-slate-500 hover:text-slate-800 cursor-pointer"
              >
                <span>Quick Access</span>
                {showQuickAccess ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
              </button>

              {showQuickAccess && (
                <div className="mt-3 space-y-2">
                  {accounts.map((acc) => (
                    <button
                      key={acc.user_id}
                      type="button"
                      onClick={() => {
                        setEmail(acc.email);
                        setPassword(acc.password);
                        submitCredentials(acc.email, acc.password);
                      }}
                      className="w-full text-left p-2.5 rounded-lg border border-slate-200 hover:border-[#0F4C5C] hover:bg-slate-50 transition-colors cursor-pointer group"
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <Building2 className="w-3.5 h-3.5 text-slate-400 group-hover:text-[#0F4C5C]" />
                          <span className="text-xs font-semibold text-slate-900">{acc.full_name}</span>
                          <span className="text-[11px] px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 font-medium">
                            {acc.role === "Owner" ? "Owner" : "Manager"}
                          </span>
                        </div>
                        <ArrowRight className="w-3.5 h-3.5 text-slate-300 group-hover:text-[#0F4C5C]" />
                      </div>
                      <div className="mt-1 text-[11px] font-mono text-slate-500">
                        {acc.email} · {acc.password}
                      </div>
                      <div className="mt-0.5 text-[11px] text-slate-400 truncate">
                        {acc.assigned_buildings.join(", ")}
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
