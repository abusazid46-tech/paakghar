"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { Button, Card, EmptyState, StatusBadge, ToastBanner } from "@/components/ui";
import { RealtimeAlerts } from "@/components/layout/RealtimeAlerts";
import { Bell, CheckCircle2, Utensils } from "lucide-react";

export default function WaiterPage() {
  const [tables, setTables] = useState<any[]>([]);
  const [orders, setOrders] = useState<any[]>([]);
  const [notifs, setNotifs] = useState<any[]>([]);
  const [branchId, setBranchId] = useState<string>("");
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    loadWaiter();
    const timer = setInterval(loadWaiter, 8000);
    return () => clearInterval(timer);
  }, []);

  async function loadWaiter() {
    try {
      const me = await apiFetch<any>("/auth/me");
      const bId = me.branches[0]?.id || "";
      setBranchId(bId);
      const [tbls, ords, nts] = await Promise.all([
        apiFetch<any[]>(`/tables?branch_id=${bId}`),
        apiFetch<any[]>(`/orders?branch_id=${bId}`),
        apiFetch<any[]>(`/waiters/notifications?branch_id=${bId}`),
      ]);
      setTables(tbls);
      setOrders(ords.filter((o) => o.status === "READY"));
      setNotifs(nts);
    } catch {
      // unauthenticated
    }
  }

  async function serveOrder(id: string, orderNo: string) {
    await apiFetch(`/waiters/orders/${id}/serve`, { method: "POST" });
    setToast(`Order ${orderNo} marked as SERVED.`);
    loadWaiter();
  }

  return (
    <div className="min-h-screen bg-[#F4EBDD] p-4 sm:p-6">
      <header className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-[#202923]/10 mb-6">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-[#123D32]">Waiter Floor & Service</h1>
          <p className="text-xs text-[#738078]">Mobile-first table map, ready dishes & guest alerts</p>
        </div>
        <div className="flex items-center gap-2">
          <RealtimeAlerts branchId={branchId} onEvent={() => loadWaiter()} />
          <Link href="/pos"><Button size="sm" variant="primary">POS</Button></Link>
          <Link href="/dashboard"><Button size="sm" variant="secondary">Dashboard</Button></Link>
        </div>
      </header>

      {toast && <div className="mb-4"><ToastBanner message={toast} type="success" onDismiss={() => setToast(null)} /></div>}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 space-y-6">
          <section>
            <h2 className="font-bold text-base text-[#123D32] mb-3">Floor Plan</h2>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              {tables.map((t) => (
                <Card
                  key={t.id}
                  className={`p-4 ${
                    t.status === "bill_requested"
                      ? "border-[#C74646] ring-2 ring-[#C74646]/20"
                      : t.status === "occupied"
                      ? "border-[#C18A50]"
                      : ""
                  }`}
                >
                  <div className="text-xl font-bold text-[#123D32]">Table {t.table_number}</div>
                  <div className="text-xs text-[#738078] mt-0.5 mb-3">Seats: {t.capacity}</div>
                  <StatusBadge status={t.status} />
                </Card>
              ))}
            </div>
          </section>

          <section>
            <h2 className="font-bold text-base text-[#123D32] mb-3">Ready for Service</h2>
            {orders.length ? (
              <div className="space-y-3">
                {orders.map((o) => (
                  <Card key={o.id} className="p-4 border-[#23865B]/40 flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <div className="font-bold text-[#123D32]">{o.order_number}</div>
                      <div className="text-xs text-[#738078]">{o.items.length} items • ₹{o.total_amount.toFixed(2)}</div>
                    </div>
                    <Button variant="success" onClick={() => serveOrder(o.id, o.order_number)} className="min-h-[44px]">
                      <CheckCircle2 className="w-4 h-4" /> Mark Served
                    </Button>
                  </Card>
                ))}
              </div>
            ) : (
              <EmptyState icon={Utensils} title="All caught up" description="No orders are currently waiting to be served." />
            )}
          </section>
        </div>

        <Card className="p-5 h-fit">
          <h2 className="font-bold text-base text-[#123D32] mb-4 flex items-center gap-2">
            <Bell className="w-5 h-5 text-[#C18A50]" /> Live Guest & Kitchen Alerts
          </h2>
          <div className="space-y-2.5">
            {notifs.map((n) => (
              <div key={n.id} className="p-3 rounded-xl bg-[#F4EBDD]/70 text-sm">
                <div className="font-bold text-[#123D32] text-xs">{n.title}</div>
                <div className="text-xs text-[#738078] mt-0.5">{n.body}</div>
              </div>
            ))}
            {!notifs.length && <p className="text-xs text-[#738078]">No alerts yet.</p>}
          </div>
        </Card>
      </div>
    </div>
  );
}
