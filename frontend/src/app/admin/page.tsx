"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { Button, Card, StatusBadge, ToastBanner } from "@/components/ui";
import { Shield } from "lucide-react";

export default function SuperAdminPage() {
  const [overview, setOverview] = useState<any>(null);
  const [tenants, setTenants] = useState<any[]>([]);
  const [plans, setPlans] = useState<any[]>([]);
  const [error, setError] = useState("");
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    loadAdmin();
  }, []);

  async function loadAdmin() {
    try {
      const [ov, tns, pls] = await Promise.all([
        apiFetch("/admin/overview"),
        apiFetch<any[]>("/admin/tenants"),
        apiFetch<any[]>("/admin/plans"),
      ]);
      setOverview(ov);
      setTenants(tns);
      setPlans(pls);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Super Admin login required");
    }
  }

  async function setTenantStatus(id: string, name: string, status: string) {
    await apiFetch(`/admin/tenants/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    setToast(`${name} updated to ${status}.`);
    loadAdmin();
  }

  return (
    <div className="min-h-screen bg-[#F4EBDD] p-4 sm:p-8">
      <header className="flex flex-wrap items-center justify-between gap-4 pb-5 border-b border-[#202923]/10 mb-6">
        <div className="flex items-center gap-3">
          <div className="w-11 h-11 rounded-xl bg-[#123D32] text-[#C18A50] flex items-center justify-center">
            <Shield className="w-6 h-6" />
          </div>
          <div>
            <h1 className="text-xl sm:text-2xl font-bold text-[#123D32]">Jajabor AI — Super Admin</h1>
            <p className="text-xs text-[#738078]">PAAKGHAR Multi-Tenant SaaS Control Centre</p>
          </div>
        </div>
        <Link href="/"><Button size="sm">Sign In / Home</Button></Link>
      </header>

      {error && (
        <div className="mb-6">
          <ToastBanner
            type="error"
            message={`${error} — Sign in with Super Admin credentials (admin@jajabor.ai).`}
          />
        </div>
      )}
      {toast && <div className="mb-6"><ToastBanner type="success" message={toast} onDismiss={() => setToast(null)} /></div>}

      {overview && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
          {[
            { label: "Total Restaurants", val: overview.total_tenants },
            { label: "Active Tenants", val: overview.active_tenants },
            { label: "Trial Tenants", val: overview.trial_tenants },
            { label: "System Health", val: overview.system_health.toUpperCase() },
          ].map((k) => (
            <Card key={k.label} className="p-5">
              <div className="text-xs font-semibold uppercase text-[#738078]">{k.label}</div>
              <div className="mt-2 text-2xl font-bold text-[#123D32]">{k.val}</div>
            </Card>
          ))}
        </div>
      )}

      <Card className="overflow-x-auto mb-8">
        <div className="p-4 font-bold text-[#123D32] border-b border-[#202923]/10">
          Registered Restaurants (Tenants)
        </div>
        <table className="w-full text-sm">
          <thead className="bg-[#123D32] text-[#F4EBDD] text-left">
            <tr>
              <th className="p-3.5">Restaurant</th>
              <th className="p-3.5">Plan</th>
              <th className="p-3.5">Branches</th>
              <th className="p-3.5">Status</th>
              <th className="p-3.5">Actions</th>
            </tr>
          </thead>
          <tbody>
            {tenants.map((t) => (
              <tr key={t.id} className="border-b border-[#202923]/10">
                <td className="p-3.5 font-semibold">{t.name}</td>
                <td className="p-3.5">{t.plan || "—"}</td>
                <td className="p-3.5">{t.branch_count}</td>
                <td className="p-3.5"><StatusBadge status={t.status} /></td>
                <td className="p-3.5 flex gap-2">
                  <Button size="sm" variant="success" onClick={() => setTenantStatus(t.id, t.name, "active")}>
                    Activate
                  </Button>
                  <Button size="sm" variant="danger" onClick={() => setTenantStatus(t.id, t.name, "suspended")}>
                    Suspend
                  </Button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {plans.map((p) => (
          <Card key={p.id} className="p-5">
            <div className="text-xs font-bold text-[#C18A50]">{p.code}</div>
            <div className="text-xl font-bold text-[#123D32]">{p.name}</div>
            <div className="mt-2 text-2xl font-bold">₹{p.price_monthly}/mo</div>
            <div className="text-xs text-[#738078] mt-1">
              ₹{p.price_yearly}/yr • {p.max_branches} branches • {p.max_users} users
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
