"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { apiFetch, clearTokens, getToken, API_BASE } from "@/lib/api";
import { AppShell, NavItem } from "@/components/layout/AppShell";
import { RealtimeAlerts } from "@/components/layout/RealtimeAlerts";
import { MenuManager } from "@/components/dashboard/MenuManager";
import { TablesQRManager } from "@/components/dashboard/TablesQRManager";
import {
  Button,
  Card,
  EmptyState,
  Modal,
  Skeleton,
  StatusBadge,
  ToastBanner,
} from "@/components/ui";
import {
  BarChart3,
  Building2,
  ChefHat,
  CreditCard,
  Download,
  LayoutDashboard,
  Package,
  QrCode,
  Search,
  ShoppingBag,
  Sparkles,
  Users,
  Utensils,
} from "lucide-react";

type Tab =
  | "overview"
  | "orders"
  | "tables"
  | "menu"
  | "inventory"
  | "crm"
  | "analytics"
  | "staff"
  | "branches"
  | "billing";

interface MeData {
  user: { full_name: string; email: string };
  tenant: { name: string; slug: string; brand_name_assamese?: string; status: string } | null;
  branches: { id: string; name: string; code: string; city?: string }[];
}

export default function DashboardPage() {
  const router = useRouter();
  const [tab, setTab] = useState<Tab>("overview");
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" | "info" } | null>(null);

  const [me, setMe] = useState<MeData | null>(null);
  const [branchId, setBranchId] = useState<string>("");
  const [overview, setOverview] = useState<any>(null);
  const [orders, setOrders] = useState<any[]>([]);
  const [tables, setTables] = useState<any[]>([]);
  const [categories, setCategories] = useState<any[]>([]);
  const [menuItems, setMenuItems] = useState<any[]>([]);
  const [ingredients, setIngredients] = useState<any[]>([]);
  const [customers, setCustomers] = useState<any[]>([]);
  const [invoices, setInvoices] = useState<any[]>([]);
  const [staff, setStaff] = useState<any[]>([]);
  const [aiRecs, setAiRecs] = useState<any[]>([]);
  const [salesReport, setSalesReport] = useState<any>(null);

  // Filters & views
  const [orderFilter, setOrderFilter] = useState<"all" | "active" | "held" | "served">("all");
  const [orderView, setOrderView] = useState<"list" | "kanban">("list");
  const [orderSearch, setOrderSearch] = useState("");

  // Forms
  const [newTableNo, setNewTableNo] = useState("");
  const [newCatName, setNewCatName] = useState("");
  const [newItemName, setNewItemName] = useState("");
  const [newItemPrice, setNewItemPrice] = useState("150");
  const [newItemCat, setNewItemCat] = useState("");
  const [newIngName, setNewIngName] = useState("");
  const [newIngStock, setNewIngStock] = useState("1000");

  // Payment modal
  const [payInvoice, setPayInvoice] = useState<any>(null);
  const [payMethod, setPayMethod] = useState("upi");
  const [payAmount, setPayAmount] = useState("");

  useEffect(() => {
    if (!getToken()) {
      router.push("/");
      return;
    }
    loadInitial();
  }, []);

  async function loadInitial() {
    try {
      const m = await apiFetch<MeData>("/auth/me");
      setMe(m);
      const bId = m.branches[0]?.id || "";
      setBranchId(bId);
      await refreshAll(bId);
    } catch {
      clearTokens();
      router.push("/");
    } finally {
      setLoading(false);
    }
  }

  async function refreshAll(bId: string) {
    const q = bId ? `?branch_id=${bId}` : "";
    const [ov, ords, tbls, cats, items, ings, custs, invs, usrs, ai, sls] = await Promise.all([
      apiFetch(`/analytics/overview${q}`).catch(() => null),
      apiFetch<any[]>(`/orders${q}`).catch(() => []),
      apiFetch<any[]>(`/tables${q}`).catch(() => []),
      apiFetch<any[]>("/menu/categories").catch(() => []),
      apiFetch<any[]>("/menu/items").catch(() => []),
      apiFetch<any[]>(`/inventory/ingredients${q}`).catch(() => []),
      apiFetch<any[]>("/customers").catch(() => []),
      apiFetch<any[]>(`/invoices${q}`).catch(() => []),
      apiFetch<any[]>("/users").catch(() => []),
      apiFetch<{ recommendations: any[] }>("/ai/recommendations").catch(() => ({ recommendations: [] })),
      apiFetch("/analytics/sales").catch(() => null),
    ]);
    setOverview(ov);
    setOrders(ords);
    setTables(tbls);
    setCategories(cats);
    if (cats.length && !newItemCat) setNewItemCat(cats[0].id);
    setMenuItems(items);
    setIngredients(ings);
    setCustomers(custs);
    setInvoices(invs);
    setStaff(usrs);
    setAiRecs(ai.recommendations || []);
    setSalesReport(sls);
  }

  async function handleCreateTable(e: React.FormEvent) {
    e.preventDefault();
    if (!branchId || !newTableNo) return;
    await apiFetch("/tables", {
      method: "POST",
      body: JSON.stringify({ branch_id: branchId, table_number: newTableNo, capacity: 4 }),
    });
    setNewTableNo("");
    setToast({ msg: "Table & QR code created.", type: "success" });
    refreshAll(branchId);
  }

  async function handleCreateCategory(e: React.FormEvent) {
    e.preventDefault();
    if (!newCatName) return;
    await apiFetch("/menu/categories", { method: "POST", body: JSON.stringify({ name: newCatName }) });
    setNewCatName("");
    setToast({ msg: "Menu category added.", type: "success" });
    refreshAll(branchId);
  }

  async function handleCreateItem(e: React.FormEvent) {
    e.preventDefault();
    if (!newItemName || !newItemCat) return;
    await apiFetch("/menu/items", {
      method: "POST",
      body: JSON.stringify({
        category_id: newItemCat,
        name: newItemName,
        base_price: parseFloat(newItemPrice),
        dietary_type: "veg",
      }),
    });
    setNewItemName("");
    setToast({ msg: "Menu dish added.", type: "success" });
    refreshAll(branchId);
  }

  async function handleCreateIngredient(e: React.FormEvent) {
    e.preventDefault();
    if (!branchId || !newIngName) return;
    await apiFetch("/inventory/ingredients", {
      method: "POST",
      body: JSON.stringify({
        branch_id: branchId,
        name: newIngName,
        unit: "g",
        opening_stock: parseFloat(newIngStock),
        reorder_level: 250,
      }),
    });
    setNewIngName("");
    setToast({ msg: "Ingredient added to inventory.", type: "success" });
    refreshAll(branchId);
  }

  async function handleGenerateTableBill(sessionId: string) {
    try {
      const inv = await apiFetch<any>("/invoices", {
        method: "POST",
        body: JSON.stringify({ table_session_id: sessionId }),
      });
      setPayInvoice(inv);
      setPayAmount(String(inv.balance_due));
      await refreshAll(branchId);
    } catch (err: unknown) {
      setToast({ msg: err instanceof Error ? err.message : "Could not generate bill", type: "error" });
    }
  }

  async function handleRecordPayment(e: React.FormEvent) {
    e.preventDefault();
    if (!payInvoice) return;
    try {
      const res = await apiFetch<any>("/payments/create", {
        method: "POST",
        body: JSON.stringify({
          invoice_id: payInvoice.id,
          method: payMethod,
          amount: parseFloat(payAmount),
        }),
      });
      setPayInvoice({
        ...payInvoice,
        balance_due: res.balance_due,
        status: res.invoice_status,
      });
      setPayAmount(String(res.balance_due));
      setToast({
        msg:
          res.balance_due <= 0
            ? `Invoice ${payInvoice.invoice_number} settled & table closed.`
            : `Partial payment recorded. Balance due: ₹${res.balance_due.toFixed(2)}`,
        type: "success",
      });
      await refreshAll(branchId);
    } catch (err: unknown) {
      setToast({ msg: err instanceof Error ? err.message : "Payment failed", type: "error" });
    }
  }

  const navItems: NavItem[] = [
    { id: "overview", label: "Overview", icon: LayoutDashboard },
    { id: "orders", label: "Live Orders", icon: ShoppingBag },
    { id: "tables", label: "Tables & QR", icon: QrCode },
    { id: "menu", label: "Menu", icon: Utensils },
    { id: "inventory", label: "Inventory", icon: Package },
    { id: "crm", label: "CRM & Loyalty", icon: Users },
    { id: "analytics", label: "Analytics & AI", icon: BarChart3 },
    { id: "staff", label: "Staff", icon: Users },
    { id: "branches", label: "Branches", icon: Building2 },
    { id: "billing", label: "Invoices", icon: CreditCard },
  ];

  const filteredOrders = orders.filter((o) => {
    if (orderSearch && !o.order_number.toLowerCase().includes(orderSearch.toLowerCase())) return false;
    if (orderFilter === "held") return o.is_held;
    if (orderFilter === "active") return !o.is_held && o.status !== "SERVED" && o.status !== "CANCELLED";
    if (orderFilter === "served") return !o.is_held && o.status === "SERVED";
    return true;
  });

  const paymentEntries = Object.entries((overview?.payment_breakdown || {}) as Record<string, number>);
  const totalPayVol = paymentEntries.reduce((a, [, v]) => a + v, 0) || 1;
  const maxDishRev = Math.max(
    ...(overview?.top_selling_dishes?.map((d: any) => d.revenue) || [1]),
    1
  );

  return (
    <AppShell
      brandTitle="PAAKGHAR"
      brandSubtitle={
        me?.tenant
          ? `${me.tenant.name}${me.tenant.brand_name_assamese ? ` (${me.tenant.brand_name_assamese})` : ""}`
          : "Loading..."
      }
      navItems={navItems}
      activeId={tab}
      onSelect={(id) => setTab(id as Tab)}
      footerLinks={[
        { href: "/pos", label: "POS Terminal", icon: CreditCard },
        { href: "/kds", label: "Kitchen KDS", icon: ChefHat },
        { href: "/waiter", label: "Waiter Floor", icon: Utensils },
      ]}
      onSignOut={() => {
        clearTokens();
        router.push("/");
      }}
      pageTitle={tab.replace("_", " ")}
      pageSubtitle="Live multi-branch restaurant operations"
      headerRight={
        <div className="flex items-center gap-2">
          <RealtimeAlerts branchId={branchId} onEvent={() => refreshAll(branchId)} />
          {me && me.branches.length > 0 && (
            <select
              aria-label="Select Branch"
              value={branchId}
              onChange={(e) => {
                setBranchId(e.target.value);
                refreshAll(e.target.value);
              }}
              className="px-3 py-2 rounded-xl bg-white border border-[#202923]/15 text-xs sm:text-sm font-medium min-h-[40px]"
            >
              {me.branches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.name} ({b.code})
                </option>
              ))}
            </select>
          )}
          <Link href="/pos">
            <Button variant="primary" size="sm">Open POS</Button>
          </Link>
        </div>
      }
    >
      <div className="space-y-6">
        {toast && <ToastBanner message={toast.msg} type={toast.type} onDismiss={() => setToast(null)} />}

        {loading && (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Skeleton className="h-28" /><Skeleton className="h-28" /><Skeleton className="h-28" /><Skeleton className="h-28" />
          </div>
        )}

        {!loading && tab === "overview" && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
              {[
                {
                  label: "Active Orders Revenue",
                  val: `₹${overview?.total_revenue?.toFixed(2) ?? "0.00"}`,
                  sub: `Collected: ₹${overview?.collected_revenue?.toFixed(2) ?? "0.00"} • Excl. held & cancelled`,
                },
                {
                  label: "Active Orders",
                  val: overview?.total_orders ?? 0,
                  sub: overview?.held_orders
                    ? `Plus ${overview.held_orders} held POS draft(s)`
                    : "All non-held orders",
                },
                {
                  label: "Occupied Tables",
                  val: `${overview?.occupied_tables ?? 0} / ${overview?.total_tables ?? 0}`,
                  sub: "Live dining floor occupancy",
                },
                {
                  label: "Pending Kitchen",
                  val: overview?.pending_kitchen_orders ?? 0,
                  sub: "NEW / ACCEPTED / PREPARING (excl. held)",
                },
              ].map((kpi) => (
                <Card key={kpi.label} className="p-5">
                  <div className="text-xs font-semibold uppercase tracking-wide text-[#738078]">{kpi.label}</div>
                  <div className="mt-2 text-2xl font-bold text-[#123D32]">{kpi.val}</div>
                  <div className="mt-1 text-[11px] text-[#738078]">{kpi.sub}</div>
                </Card>
              ))}
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {/* Top Selling Dishes Chart */}
              <Card className="p-5">
                <h3 className="font-bold text-sm text-[#123D32] mb-4">Top-Selling Dishes</h3>
                {overview?.top_selling_dishes?.length ? (
                  <div className="space-y-3">
                    {overview.top_selling_dishes.map((d: any) => (
                      <div key={d.name} className="space-y-1">
                        <div className="flex justify-between text-xs font-medium">
                          <span>{d.name} ({d.quantity})</span>
                          <span className="font-bold text-[#123D32]">₹{d.revenue.toFixed(2)}</span>
                        </div>
                        <div className="h-2 rounded-full bg-[#F4EBDD] overflow-hidden">
                          <div
                            className="h-full bg-[#123D32] rounded-full"
                            style={{ width: `${Math.max(8, (d.revenue / maxDishRev) * 100)}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-[#738078]">No dish sales yet.</p>
                )}
              </Card>

              {/* Payment Method Distribution */}
              <Card className="p-5">
                <h3 className="font-bold text-sm text-[#123D32] mb-4">Payment Method Distribution</h3>
                {paymentEntries.length ? (
                  <div className="space-y-3">
                    {paymentEntries.map(([method, amt]) => (
                      <div key={method} className="space-y-1">
                        <div className="flex justify-between text-xs font-medium">
                          <span className="uppercase">{method}</span>
                          <span className="font-bold">₹{amt.toFixed(2)}</span>
                        </div>
                        <div className="h-2 rounded-full bg-[#F4EBDD] overflow-hidden">
                          <div
                            className="h-full bg-[#C18A50] rounded-full"
                            style={{ width: `${Math.max(8, (amt / totalPayVol) * 100)}%` }}
                          />
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-[#738078]">No settled payments yet.</p>
                )}
              </Card>

              {/* AI Operational Insights */}
              <Card className="p-5">
                <h3 className="font-bold text-sm text-[#123D32] mb-4 flex items-center gap-2">
                  <Sparkles className="w-4 h-4 text-[#C18A50]" /> AI Operational Insights
                </h3>
                {aiRecs.length ? (
                  <div className="space-y-2.5">
                    {aiRecs.map((r, i) => (
                      <div key={i} className="p-3 rounded-xl bg-[#F4EBDD]/70 text-xs">
                        <div className="font-bold text-[#123D32]">{r.title}</div>
                        <div className="text-[#738078] mt-1">{r.explanation}</div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-[#738078]">Recommendations appear as order history grows.</p>
                )}
              </Card>
            </div>
          </div>
        )}

        {!loading && tab === "orders" && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap gap-2">
                {(["all", "active", "held", "served"] as const).map((f) => (
                  <button
                    key={f}
                    onClick={() => setOrderFilter(f)}
                    className={`px-3.5 py-1.5 rounded-full text-xs font-semibold capitalize transition ${
                      orderFilter === f
                        ? "bg-[#123D32] text-[#F4EBDD]"
                        : "bg-white border border-[#202923]/15 text-[#202923]"
                    }`}
                  >
                    {f}
                  </button>
                ))}
              </div>
              <div className="flex items-center gap-2">
                <div className="relative">
                  <Search className="w-4 h-4 absolute left-3 top-2.5 text-[#738078]" />
                  <input
                    value={orderSearch}
                    onChange={(e) => setOrderSearch(e.target.value)}
                    placeholder="Search order #..."
                    className="pl-9 pr-3 py-1.5 rounded-xl bg-white border border-[#202923]/15 text-sm"
                  />
                </div>
                <div className="flex rounded-xl bg-white border border-[#202923]/15 p-0.5 text-xs font-semibold">
                  <button
                    onClick={() => setOrderView("list")}
                    className={`px-3 py-1.5 rounded-lg ${orderView === "list" ? "bg-[#123D32] text-[#F4EBDD]" : ""}`}
                  >
                    List
                  </button>
                  <button
                    onClick={() => setOrderView("kanban")}
                    className={`px-3 py-1.5 rounded-lg ${orderView === "kanban" ? "bg-[#123D32] text-[#F4EBDD]" : ""}`}
                  >
                    Kanban
                  </button>
                </div>
              </div>
            </div>

            {filteredOrders.length === 0 ? (
              <EmptyState icon={ShoppingBag} title="No matching orders" description="Orders from QR menus and POS will appear here in real time." />
            ) : orderView === "list" ? (
              <Card className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="bg-[#123D32] text-[#F4EBDD] text-left">
                    <tr>
                      <th className="p-3.5">Order #</th>
                      <th className="p-3.5">Channel</th>
                      <th className="p-3.5">Type</th>
                      <th className="p-3.5">Status</th>
                      <th className="p-3.5">Total</th>
                      <th className="p-3.5">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredOrders.map((o) => (
                      <tr key={o.id} className="border-b border-[#202923]/10">
                        <td className="p-3.5 font-semibold">{o.order_number}</td>
                        <td className="p-3.5 uppercase text-xs">{o.source}</td>
                        <td className="p-3.5 capitalize">{o.order_type.replace("_", " ")}</td>
                        <td className="p-3.5"><StatusBadge status={o.status} held={o.is_held} /></td>
                        <td className="p-3.5 font-bold text-[#123D32]">₹{o.total_amount.toFixed(2)}</td>
                        <td className="p-3.5">
                          {o.is_held ? (
                            <Button
                              size="sm"
                              onClick={async () => {
                                await apiFetch(`/pos/orders/${o.id}/resume`, { method: "POST" });
                                setToast({ msg: `Order ${o.order_number} resumed.`, type: "success" });
                                refreshAll(branchId);
                              }}
                            >
                              Resume
                            </Button>
                          ) : (
                            <span className="text-xs text-[#738078]">—</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
                {(["NEW", "PREPARING", "READY", "SERVED"] as const).map((col) => {
                  const colOrders = filteredOrders.filter((o) =>
                    col === "PREPARING" ? ["ACCEPTED", "PREPARING"].includes(o.status) : o.status === col
                  );
                  return (
                    <div key={col} className="bg-white/60 rounded-2xl p-3 border border-[#202923]/10 space-y-2.5">
                      <div className="flex justify-between items-center px-1">
                        <span className="text-xs font-bold text-[#123D32]">{col}</span>
                        <span className="text-xs font-semibold text-[#738078]">{colOrders.length}</span>
                      </div>
                      {colOrders.map((o) => (
                        <Card key={o.id} className="p-3 space-y-1.5">
                          <div className="flex justify-between items-center">
                            <span className="font-bold text-xs">{o.order_number}</span>
                            <StatusBadge status={o.status} held={o.is_held} />
                          </div>
                          <div className="text-[11px] text-[#738078] uppercase">{o.source} • {o.items.length} items</div>
                          <div className="font-bold text-sm text-[#123D32]">₹{o.total_amount.toFixed(2)}</div>
                        </Card>
                      ))}
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        )}

        {!loading && tab === "tables" && (
          <TablesQRManager
            branchId={branchId}
            tables={tables}
            onRefresh={() => refreshAll(branchId)}
            onBillAndPay={handleGenerateTableBill}
            onToast={(msg, type) => setToast({ msg, type })}
          />
        )}

        {!loading && tab === "menu" && (
          <MenuManager
            categories={categories}
            items={menuItems}
            onRefresh={() => refreshAll(branchId)}
            onToast={(msg, type) => setToast({ msg, type })}
          />
        )}

        {!loading && tab === "inventory" && (
          <div className="space-y-6">
            <Card className="p-4">
              <form onSubmit={handleCreateIngredient} className="flex flex-wrap gap-2">
                <input
                  value={newIngName}
                  onChange={(e) => setNewIngName(e.target.value)}
                  placeholder="Ingredient (e.g. Joha Rice)"
                  className="flex-1 px-3 py-2 rounded-xl border border-[#202923]/20 text-sm"
                />
                <input
                  type="number"
                  value={newIngStock}
                  onChange={(e) => setNewIngStock(e.target.value)}
                  placeholder="Opening Stock (g)"
                  className="w-40 px-3 py-2 rounded-xl border border-[#202923]/20 text-sm"
                />
                <Button type="submit">Add Ingredient</Button>
              </form>
            </Card>
            <Card className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-[#123D32] text-[#F4EBDD] text-left">
                  <tr><th className="p-3.5">Ingredient</th><th className="p-3.5">Stock</th><th className="p-3.5">Reorder Level</th><th className="p-3.5">Status</th></tr>
                </thead>
                <tbody>
                  {ingredients.map((i) => (
                    <tr key={i.id} className="border-b border-[#202923]/10">
                      <td className="p-3.5 font-semibold">{i.name}</td>
                      <td className="p-3.5">{i.current_stock} {i.unit}</td>
                      <td className="p-3.5">{i.reorder_level} {i.unit}</td>
                      <td className="p-3.5"><StatusBadge status={i.is_low_stock ? "Low Stock" : "Healthy"} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </Card>
          </div>
        )}

        {!loading && tab === "crm" && (
          <Card className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-[#123D32] text-[#F4EBDD] text-left">
                <tr><th className="p-3.5">Customer</th><th className="p-3.5">Phone</th><th className="p-3.5">Orders</th><th className="p-3.5">LTV</th><th className="p-3.5">Points</th><th className="p-3.5">Action</th></tr>
              </thead>
              <tbody>
                {customers.map((c) => (
                  <tr key={c.id} className="border-b border-[#202923]/10">
                    <td className="p-3.5 font-semibold">{c.full_name}</td>
                    <td className="p-3.5">{c.phone}</td>
                    <td className="p-3.5">{c.total_orders}</td>
                    <td className="p-3.5">₹{c.lifetime_value.toFixed(2)}</td>
                    <td className="p-3.5 font-bold text-[#123D32]">{c.loyalty_points}</td>
                    <td className="p-3.5">
                      {c.loyalty_points >= 50 ? (
                        <Button
                          size="sm"
                          variant="accent"
                          onClick={async () => {
                            await apiFetch(`/customers/${c.id}/loyalty/redeem`, {
                              method: "POST",
                              body: JSON.stringify({ points: 50, reason: "Dashboard redemption" }),
                            });
                            setToast({ msg: `Redeemed 50 points for ${c.full_name}.`, type: "success" });
                            refreshAll(branchId);
                          }}
                        >
                          Redeem 50 pts
                        </Button>
                      ) : (
                        <span className="text-xs text-[#738078]">—</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}

        {!loading && tab === "analytics" && salesReport && (
          <div className="space-y-4">
            <div className="flex justify-end">
              <a href={`${API_BASE}/analytics/sales/export`} target="_blank" rel="noreferrer">
                <Button variant="secondary" size="sm">
                  <Download className="w-4 h-4" /> Export Sales CSV
                </Button>
              </a>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
              {[
                { label: "Gross Sales", val: `₹${salesReport.gross_sales.toFixed(2)}` },
                { label: "Net Sales", val: `₹${salesReport.net_sales.toFixed(2)}` },
                { label: "Tax Collected (GST)", val: `₹${salesReport.tax_collected.toFixed(2)}` },
                { label: "Actual Payments", val: `₹${salesReport.actual_payments_received.toFixed(2)}` },
                { label: "Ingredient Cost", val: `₹${salesReport.ingredient_cost.toFixed(2)}` },
                { label: "Gross Margin (Pre-OpEx)", val: `₹${salesReport.gross_margin_before_operating_expenses.toFixed(2)}` },
              ].map((s) => (
                <Card key={s.label} className="p-5">
                  <div className="text-xs font-semibold uppercase text-[#738078]">{s.label}</div>
                  <div className="mt-2 text-2xl font-bold text-[#123D32]">{s.val}</div>
                </Card>
              ))}
            </div>
          </div>
        )}

        {!loading && tab === "staff" && (
          <Card className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-[#123D32] text-[#F4EBDD] text-left">
                <tr><th className="p-3.5">Name</th><th className="p-3.5">Email</th><th className="p-3.5">Roles</th><th className="p-3.5">Status</th></tr>
              </thead>
              <tbody>
                {staff.map((u) => (
                  <tr key={u.id} className="border-b border-[#202923]/10">
                    <td className="p-3.5 font-semibold">{u.full_name}</td>
                    <td className="p-3.5">{u.email}</td>
                    <td className="p-3.5">{u.roles.join(", ")}</td>
                    <td className="p-3.5"><StatusBadge status={u.is_active ? "active" : "suspended"} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}

        {!loading && tab === "branches" && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {me?.branches.map((b) => (
              <Card key={b.id} className="p-5">
                <div className="font-bold text-lg text-[#123D32]">{b.name}</div>
                <div className="text-xs text-[#738078]">Code: {b.code} • {b.city || "Assam"}</div>
              </Card>
            ))}
          </div>
        )}

        {!loading && tab === "billing" && (
          <Card className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-[#123D32] text-[#F4EBDD] text-left">
                <tr><th className="p-3.5">Invoice #</th><th className="p-3.5">Grand Total</th><th className="p-3.5">Paid</th><th className="p-3.5">Balance</th><th className="p-3.5">Status</th><th className="p-3.5">Action</th></tr>
              </thead>
              <tbody>
                {invoices.map((i) => (
                  <tr key={i.id} className="border-b border-[#202923]/10">
                    <td className="p-3.5 font-semibold">{i.invoice_number}</td>
                    <td className="p-3.5">₹{i.grand_total.toFixed(2)}</td>
                    <td className="p-3.5">₹{i.paid_total.toFixed(2)}</td>
                    <td className="p-3.5 font-bold">₹{i.balance_due.toFixed(2)}</td>
                    <td className="p-3.5"><StatusBadge status={i.status} /></td>
                    <td className="p-3.5">
                      {i.balance_due > 0 ? (
                        <Button
                          size="sm"
                          variant="success"
                          onClick={() => {
                            setPayInvoice(i);
                            setPayAmount(String(i.balance_due));
                          }}
                        >
                          Pay
                        </Button>
                      ) : (
                        <StatusBadge status="Settled" />
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </Card>
        )}

        <Modal
          open={!!payInvoice}
          onClose={() => setPayInvoice(null)}
          title="Settle Payment"
          subtitle={payInvoice?.invoice_number}
        >
          {payInvoice && (
            <div className="space-y-4">
              <div className="space-y-1 text-sm bg-[#F4EBDD]/70 p-3.5 rounded-xl">
                <div className="flex justify-between"><span>Grand Total</span><span className="font-semibold">₹{Number(payInvoice.grand_total).toFixed(2)}</span></div>
                <div className="flex justify-between"><span>Balance Due</span><span className="font-bold text-[#123D32]">₹{Number(payInvoice.balance_due).toFixed(2)}</span></div>
                <div className="flex justify-between items-center pt-1"><span>Status</span><StatusBadge status={payInvoice.status} /></div>
              </div>

              {Number(payInvoice.balance_due) > 0 && (
                <form onSubmit={handleRecordPayment} className="space-y-3">
                  <div>
                    <label className="block text-xs font-semibold mb-1">Payment Method</label>
                    <select
                      value={payMethod}
                      onChange={(e) => setPayMethod(e.target.value)}
                      className="w-full px-3 py-2.5 rounded-xl border border-[#202923]/20 text-sm bg-white"
                    >
                      <option value="upi">UPI</option>
                      <option value="cash">Cash</option>
                      <option value="card">Card</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-semibold mb-1">Amount (Split payment supported)</label>
                    <input
                      type="number"
                      step="0.01"
                      min="0.01"
                      max={payInvoice.balance_due}
                      required
                      value={payAmount}
                      onChange={(e) => setPayAmount(e.target.value)}
                      className="w-full px-3 py-2.5 rounded-xl border border-[#202923]/20 text-sm"
                    />
                  </div>
                  <Button type="submit" variant="success" className="w-full">
                    Record Payment
                  </Button>
                </form>
              )}
            </div>
          )}
        </Modal>
      </div>
    </AppShell>
  );
}
