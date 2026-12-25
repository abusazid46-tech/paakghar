"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { apiFetch, setTokens } from "@/lib/api";
import { ChefHat, QrCode, ShieldCheck, Store, UtensilsCrossed } from "lucide-react";

export default function HomePage() {
  const router = useRouter();
  const [mode, setMode] = useState<"login" | "register">("login");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Login state
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  // Register state
  const [restaurantName, setRestaurantName] = useState("");
  const [assameseName, setAssameseName] = useState("");
  const [ownerName, setOwnerName] = useState("");
  const [phone, setPhone] = useState("");
  const [city, setCity] = useState("Guwahati");
  const [planCode, setPlanCode] = useState("PROFESSIONAL");

  useEffect(() => {
    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
  }, []);

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiFetch<{
        access_token: string;
        refresh_token: string;
        user: { is_super_admin: boolean; roles: string[] };
      }>("/auth/login", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      setTokens(res.access_token, res.refresh_token);
      if (res.user.is_super_admin) {
        router.push("/admin");
      } else if (res.user.roles.includes("kitchen")) {
        router.push("/kds");
      } else if (res.user.roles.includes("waiter")) {
        router.push("/waiter");
      } else if (res.user.roles.includes("cashier")) {
        router.push("/pos");
      } else {
        router.push("/dashboard");
      }
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  }

  async function handleRegister(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await apiFetch<{
        access_token: string;
        refresh_token: string;
      }>("/auth/register-restaurant", {
        method: "POST",
        body: JSON.stringify({
          restaurant_name: restaurantName,
          brand_name_assamese: assameseName || null,
          owner_name: ownerName,
          email,
          phone: phone || null,
          password,
          city,
          state: "Assam",
          plan_code: planCode,
        }),
      });
      setTokens(res.access_token, res.refresh_token);
      router.push("/dashboard");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Registration failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex flex-col lg:flex-row">
      {/* Left Brand Panel */}
      <div className="lg:w-1/2 bg-[#123D32] text-[#F4EBDD] p-8 lg:p-14 flex flex-col justify-between">
        <div>
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-xl border border-[#C18A50] flex items-center justify-center text-xl font-bold text-[#C18A50]">
              প
            </div>
            <div>
              <h1 className="text-2xl font-bold tracking-wide">PAAKGHAR</h1>
              <p className="text-xs text-[#C18A50] tracking-widest uppercase">
                পাকঘৰ • By Jajabor AI
              </p>
            </div>
          </div>

          <h2 className="mt-12 text-3xl lg:text-4xl font-bold leading-tight">
            The Complete Restaurant Operating System.
          </h2>
          <p className="mt-4 text-[#F4EBDD]/80 text-base max-w-lg">
            From the First Order to the Final Payment. Unified QR Self-Ordering, Touch POS, Kitchen Display (KDS), GST Billing, Recipe Inventory & AI Insights.
          </p>

          <div className="mt-10 grid grid-cols-1 sm:grid-cols-2 gap-4">
            {[
              { icon: QrCode, title: "QR Table Ordering", desc: "Zero-install PWA menu & live tracking" },
              { icon: UtensilsCrossed, title: "Touch POS & Split Bill", desc: "Offline-safe drafts & GST invoices" },
              { icon: ChefHat, title: "Multi-Station KDS", desc: "Main, Tandoor, Chinese & Beverage routing" },
              { icon: ShieldCheck, title: "Multi-Tenant SaaS", desc: "Built for Assam & Pan-India chains" },
            ].map((item) => (
              <div key={item.title} className="bg-white/5 border border-white/10 rounded-xl p-4">
                <item.icon className="w-5 h-5 text-[#C18A50] mb-2" />
                <div className="font-semibold text-sm">{item.title}</div>
                <div className="text-xs text-[#F4EBDD]/70 mt-1">{item.desc}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="mt-10 pt-6 border-t border-white/10 flex items-center justify-between text-xs text-[#F4EBDD]/70">
          <span>© 2026 Jajabor AI • Assam, India</span>
          <a href="/admin" className="text-[#C18A50] hover:underline">
            Super Admin Portal →
          </a>
        </div>
      </div>

      {/* Right Auth Panel */}
      <div className="lg:w-1/2 p-8 lg:p-14 flex items-center justify-center bg-[#F4EBDD]">
        <div className="w-full max-w-md bg-white rounded-2xl shadow-sm border border-[#202923]/10 p-8">
          <div className="flex rounded-lg bg-[#F4EBDD] p-1 mb-6">
            <button
              type="button"
              onClick={() => { setMode("login"); setError(null); }}
              className={`flex-1 py-2 text-sm font-medium rounded-md transition ${
                mode === "login" ? "bg-[#123D32] text-[#F4EBDD]" : "text-[#202923]"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => { setMode("register"); setError(null); }}
              className={`flex-1 py-2 text-sm font-medium rounded-md transition ${
                mode === "register" ? "bg-[#123D32] text-[#F4EBDD]" : "text-[#202923]"
              }`}
            >
              Onboard Restaurant
            </button>
          </div>

          {error && (
            <div className="mb-4 p-3 rounded-lg bg-[#C74646]/10 border border-[#C74646]/30 text-[#C74646] text-sm">
              {error}
            </div>
          )}

          {mode === "login" ? (
            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wide mb-1">Email</label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="owner@restaurant.in"
                  className="w-full px-3.5 py-2.5 rounded-lg border border-[#202923]/20 focus:outline-none focus:border-[#123D32]"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold uppercase tracking-wide mb-1">Password</label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full px-3.5 py-2.5 rounded-lg border border-[#202923]/20 focus:outline-none focus:border-[#123D32]"
                />
              </div>
              <button
                type="submit"
                disabled={loading}
                className="w-full py-3 rounded-lg bg-[#123D32] text-[#F4EBDD] font-semibold hover:bg-[#123D32]/90 transition disabled:opacity-50"
              >
                {loading ? "Signing in..." : "Sign In to PAAKGHAR"}
              </button>
            </form>
          ) : (
            <form onSubmit={handleRegister} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Restaurant Name *</label>
                  <input
                    required
                    value={restaurantName}
                    onChange={(e) => setRestaurantName(e.target.value)}
                    placeholder="Khorikaa Kitchen"
                    className="w-full px-3 py-2 rounded-lg border border-[#202923]/20 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Assamese Name</label>
                  <input
                    value={assameseName}
                    onChange={(e) => setAssameseName(e.target.value)}
                    placeholder="খৰিকা"
                    className="w-full px-3 py-2 rounded-lg border border-[#202923]/20 text-sm"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Owner Name *</label>
                  <input
                    required
                    value={ownerName}
                    onChange={(e) => setOwnerName(e.target.value)}
                    placeholder="Pranjal Bora"
                    className="w-full px-3 py-2 rounded-lg border border-[#202923]/20 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">City</label>
                  <input
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                    placeholder="Guwahati"
                    className="w-full px-3 py-2 rounded-lg border border-[#202923]/20 text-sm"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Email *</label>
                  <input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="owner@khorikaa.in"
                    className="w-full px-3 py-2 rounded-lg border border-[#202923]/20 text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold mb-1">Phone</label>
                  <input
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="+919864000000"
                    className="w-full px-3 py-2 rounded-lg border border-[#202923]/20 text-sm"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">Password (min 8 chars) *</label>
                <input
                  type="password"
                  required
                  minLength={8}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-[#202923]/20 text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold mb-1">14-Day Free Trial Plan</label>
                <select
                  value={planCode}
                  onChange={(e) => setPlanCode(e.target.value)}
                  className="w-full px-3 py-2 rounded-lg border border-[#202923]/20 text-sm bg-white"
                >
                  <option value="STARTER">Starter — ₹499/mo (1 Branch, 10 Staff)</option>
                  <option value="PROFESSIONAL">Professional — ₹999/mo (3 Branches, Inventory, AI)</option>
                  <option value="ENTERPRISE">Enterprise — ₹2,499/mo (50 Branches, Full Suite)</option>
                </select>
              </div>
              <button
                type="submit"
                disabled={loading}
                className="w-full py-3 rounded-lg bg-[#123D32] text-[#F4EBDD] font-semibold hover:bg-[#123D32]/90 transition flex items-center justify-center gap-2"
              >
                <Store className="w-4 h-4 text-[#C18A50]" />
                {loading ? "Creating Restaurant..." : "Start 14-Day Free Trial"}
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}

