"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { apiFetch, getOfflineOrders, queueOfflineOrder, syncOfflineOrders } from "@/lib/api";
import { Button, Card, DietaryMark, StatusBadge, ToastBanner } from "@/components/ui";
import { RealtimeAlerts } from "@/components/layout/RealtimeAlerts";
import { Minus, Plus, Printer, RefreshCw, Search, Wifi, WifiOff } from "lucide-react";

export default function POSPage() {
  const [branchId, setBranchId] = useState("");
  const [tables, setTables] = useState<any[]>([]);
  const [categories, setCategories] = useState<any[]>([]);
  const [items, setItems] = useState<any[]>([]);
  const [selectedCat, setSelectedCat] = useState<string>("all");
  const [search, setSearch] = useState("");
  const [selectedTableId, setSelectedTableId] = useState<string>("");
  const [orderType, setOrderType] = useState<"dine_in" | "takeaway" | "delivery">("dine_in");
  const [discount, setDiscount] = useState("0");
  const [cart, setCart] = useState<{ item: any; qty: number }[]>([]);
  const [online, setOnline] = useState(true);
  const [offlineCount, setOfflineCount] = useState(0);
  const [activeInvoice, setActiveInvoice] = useState<any>(null);
  const [payAmount, setPayAmount] = useState("");
  const [payMethod, setPayMethod] = useState("upi");
  const [toast, setToast] = useState<{ msg: string; type: "success" | "error" | "info" } | null>(null);

  useEffect(() => {
    setOnline(navigator.onLine);
    setOfflineCount(getOfflineOrders().length);
    const onUp = () => setOnline(true);
    const onDown = () => setOnline(false);
    window.addEventListener("online", onUp);
    window.addEventListener("offline", onDown);
    loadData();
    return () => {
      window.removeEventListener("online", onUp);
      window.removeEventListener("offline", onDown);
    };
  }, []);

  async function loadData() {
    try {
      const me = await apiFetch<any>("/auth/me");
      const bId = me.branches[0]?.id || "";
      setBranchId(bId);
      const [tbls, cats, mItems] = await Promise.all([
        apiFetch<any[]>(`/tables?branch_id=${bId}`),
        apiFetch<any[]>("/menu/categories"),
        apiFetch<any[]>("/menu/items"),
      ]);
      setTables(tbls);
      setCategories(cats);
      setItems(mItems);
    } catch {
      setToast({ msg: "Please sign in first to use POS.", type: "error" });
    }
  }

  function addToCart(item: any) {
    setCart((prev) => {
      const idx = prev.findIndex((c) => c.item.id === item.id);
      if (idx >= 0) {
        const copy = [...prev];
        copy[idx] = { ...copy[idx], qty: copy[idx].qty + 1 };
        return copy;
      }
      return [...prev, { item, qty: 1 }];
    });
  }

  function updateQty(itemId: string, delta: number) {
    setCart((prev) =>
      prev.map((c) => (c.item.id === itemId ? { ...c, qty: c.qty + delta } : c)).filter((c) => c.qty > 0)
    );
  }

  const subtotal = cart.reduce((acc, c) => acc + c.item.base_price * c.qty, 0);

  async function placeOrder(hold = false) {
    if (!cart.length || !branchId) return;
    const idempotency_key = `pos-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const payload = {
      branch_id: branchId,
      table_id: orderType === "dine_in" && selectedTableId ? selectedTableId : null,
      order_type: orderType,
      source: "pos",
      is_held: hold,
      discount_amount: parseFloat(discount || "0") || 0,
      items: cart.map((c) => ({ menu_item_id: c.item.id, quantity: c.qty })),
      idempotency_key,
    };

    if (!navigator.onLine) {
      queueOfflineOrder({ idempotency_key, payload, created_at: new Date().toISOString() });
      setOfflineCount(getOfflineOrders().length);
      setCart([]);
      setToast({ msg: "Offline: Draft saved locally. Sync when reconnected.", type: "info" });
      return;
    }

    const res = await apiFetch<any>("/orders", { method: "POST", body: JSON.stringify(payload) });
    setCart([]);
    setToast({
      msg: `Order ${res.order_number} ${hold ? "saved as HELD draft" : "routed to Kitchen"}`,
      type: "success",
    });

    if (!hold) {
      const inv = await apiFetch<any>("/invoices", {
        method: "POST",
        body: JSON.stringify(
          res.table_session_id ? { table_session_id: res.table_session_id } : { order_id: res.id }
        ),
      });
      setActiveInvoice(inv);
      setPayAmount(String(inv.balance_due));
    }
  }

  async function handlePayment() {
    if (!activeInvoice) return;
    const res = await apiFetch<any>("/payments/create", {
      method: "POST",
      body: JSON.stringify({
        invoice_id: activeInvoice.id,
        method: payMethod,
        amount: parseFloat(payAmount),
      }),
    });
    setActiveInvoice({ ...activeInvoice, balance_due: res.balance_due, status: res.invoice_status });
    setPayAmount(String(res.balance_due));
    setToast({ msg: `Payment recorded. Invoice: ${res.invoice_status}`, type: "success" });
    loadData();
  }

  async function handleSyncOffline() {
    const synced = await syncOfflineOrders();
    setOfflineCount(getOfflineOrders().length);
    setToast({ msg: `Synced ${synced} offline draft order(s).`, type: "success" });
  }

  const filteredItems = items.filter((i) => {
    if (selectedCat !== "all" && i.category_id !== selectedCat) return false;
    if (search && !i.name.toLowerCase().includes(search.toLowerCase())) return false;
    return true;
  });

  return (
    <div className="min-h-screen flex flex-col bg-[#F4EBDD]">
      <header className="bg-[#123D32] text-[#F4EBDD] px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link href="/dashboard" className="font-bold text-lg flex items-center gap-2">
            <span className="w-8 h-8 rounded-lg bg-[#0B2B24] border border-[#C18A50] flex items-center justify-center text-[#C18A50] text-sm">
              প
            </span>
            PAAKGHAR POS
          </Link>
          <span
            className={`flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-full ${
              online ? "bg-[#23865B]/30 text-[#F4EBDD]" : "bg-[#C74646] text-white"
            }`}
          >
            {online ? <Wifi className="w-3.5 h-3.5" /> : <WifiOff className="w-3.5 h-3.5" />}
            {online ? "Online" : "Offline"}
          </span>
          {offlineCount > 0 && (
            <Button size="sm" variant="accent" onClick={handleSyncOffline}>
              <RefreshCw className="w-3.5 h-3.5" /> Sync {offlineCount}
            </Button>
          )}
        </div>
        <div className="flex items-center gap-4 text-sm font-medium">
          <RealtimeAlerts branchId={branchId} dark onEvent={() => loadData()} />
          <Link href="/kds" className="hover:text-[#C18A50]">KDS</Link>
          <Link href="/waiter" className="hover:text-[#C18A50]">Waiter</Link>
          <Link href="/dashboard" className="hover:text-[#C18A50]">Dashboard</Link>
        </div>
      </header>

      {toast && (
        <div className="px-4 sm:px-6 pt-3">
          <ToastBanner message={toast.msg} type={toast.type} onDismiss={() => setToast(null)} />
        </div>
      )}

      {/* 3-Section POS Layout */}
      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 gap-4 p-4 sm:p-6">
        {/* Section 1: Menu & Categories (6 cols) */}
        <div className="lg:col-span-6 space-y-4">
          <div className="relative">
            <Search className="w-4 h-4 absolute left-3.5 top-3 text-[#738078]" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search menu items..."
              className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-white border border-[#202923]/15 text-sm"
            />
          </div>
          <div className="flex gap-2 overflow-x-auto pb-1 no-scrollbar">
            <button
              onClick={() => setSelectedCat("all")}
              className={`px-4 py-2 rounded-xl text-xs font-semibold whitespace-nowrap ${
                selectedCat === "all" ? "bg-[#123D32] text-[#F4EBDD]" : "bg-white border border-[#202923]/15"
              }`}
            >
              All Items
            </button>
            {categories.map((c) => (
              <button
                key={c.id}
                onClick={() => setSelectedCat(c.id)}
                className={`px-4 py-2 rounded-xl text-xs font-semibold whitespace-nowrap ${
                  selectedCat === c.id ? "bg-[#123D32] text-[#F4EBDD]" : "bg-white border border-[#202923]/15"
                }`}
              >
                {c.name}
              </button>
            ))}
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            {filteredItems.map((item) => (
              <button
                key={item.id}
                onClick={() => addToCart(item)}
                className="bg-white p-4 rounded-2xl border border-[#202923]/10 text-left hover:border-[#123D32] active:scale-[0.98] transition shadow-sm min-h-[96px] flex flex-col justify-between"
              >
                <div className="flex justify-between items-start w-full">
                  <DietaryMark type={item.dietary_type} />
                  <span className="font-bold text-sm text-[#123D32]">₹{item.base_price}</span>
                </div>
                <div className="mt-2 font-semibold text-sm text-[#202923] leading-snug">{item.name}</div>
              </button>
            ))}
          </div>
        </div>

        {/* Section 2: Cart & Order Controls (3 cols) */}
        <Card className="lg:col-span-3 p-4 flex flex-col justify-between">
          <div>
            <div className="grid grid-cols-3 gap-1.5 mb-3">
              {(["dine_in", "takeaway", "delivery"] as const).map((t) => (
                <button
                  key={t}
                  onClick={() => setOrderType(t)}
                  className={`py-2 rounded-xl text-[11px] font-bold uppercase ${
                    orderType === t ? "bg-[#123D32] text-[#F4EBDD]" : "bg-[#F4EBDD] text-[#202923]"
                  }`}
                >
                  {t.replace("_", " ")}
                </button>
              ))}
            </div>

            {orderType === "dine_in" && (
              <select
                value={selectedTableId}
                onChange={(e) => setSelectedTableId(e.target.value)}
                className="w-full mb-3 px-3 py-2 rounded-xl border border-[#202923]/20 text-sm bg-white"
              >
                <option value="">Select Table (Optional)</option>
                {tables.map((t) => (
                  <option key={t.id} value={t.id}>Table {t.table_number} ({t.status})</option>
                ))}
              </select>
            )}

            <h3 className="font-bold text-sm text-[#123D32] mb-2">Current Ticket</h3>
            <div className="space-y-2 max-h-64 overflow-y-auto">
              {cart.map((c) => (
                <div key={c.item.id} className="flex justify-between items-center text-xs py-2 border-b border-[#202923]/10">
                  <div className="min-w-0 pr-2">
                    <div className="font-semibold truncate">{c.item.name}</div>
                    <div className="text-[#738078]">₹{c.item.base_price} each</div>
                  </div>
                  <div className="flex items-center gap-1.5 bg-[#F4EBDD] rounded-lg px-2 py-1">
                    <button onClick={() => updateQty(c.item.id, -1)}><Minus className="w-3 h-3" /></button>
                    <span className="font-bold">{c.qty}</span>
                    <button onClick={() => updateQty(c.item.id, 1)}><Plus className="w-3 h-3" /></button>
                  </div>
                </div>
              ))}
              {!cart.length && <p className="text-xs text-[#738078] py-4">Tap menu items to add.</p>}
            </div>
          </div>

          <div className="pt-3 border-t border-[#202923]/10 space-y-2.5">
            <div className="flex items-center justify-between text-xs">
              <span>Discount (₹)</span>
              <input
                type="number"
                min="0"
                value={discount}
                onChange={(e) => setDiscount(e.target.value)}
                className="w-20 px-2 py-1 rounded-lg border border-[#202923]/20 text-right"
              />
            </div>
            <div className="flex justify-between font-bold text-base text-[#123D32]">
              <span>Subtotal</span>
              <span>₹{subtotal.toFixed(2)}</span>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <Button variant="secondary" size="sm" onClick={() => placeOrder(true)}>Hold</Button>
              <Button variant="primary" size="sm" onClick={() => placeOrder(false)}>Place & Bill</Button>
            </div>
          </div>
        </Card>

        {/* Section 3: Checkout & Split Payment (3 cols) */}
        <Card className="lg:col-span-3 p-4 flex flex-col justify-between">
          <div>
            <div className="flex justify-between items-center pb-3 border-b border-[#202923]/10">
              <h3 className="font-bold text-sm text-[#123D32]">Checkout & Settlement</h3>
              {activeInvoice && (
                <button onClick={() => window.print()} className="text-xs flex items-center gap-1 text-[#123D32] font-semibold">
                  <Printer className="w-3.5 h-3.5" /> Print
                </button>
              )}
            </div>

            {activeInvoice ? (
              <div className="mt-4 space-y-3">
                <div className="p-3 rounded-xl bg-[#F4EBDD] text-xs space-y-1.5">
                  <div className="flex justify-between font-bold">
                    <span>{activeInvoice.invoice_number}</span>
                    <StatusBadge status={activeInvoice.status} />
                  </div>
                  <div className="flex justify-between"><span>Grand Total</span><span>₹{activeInvoice.grand_total.toFixed(2)}</span></div>
                  <div className="flex justify-between font-bold text-sm text-[#123D32]">
                    <span>Balance Due</span>
                    <span>₹{activeInvoice.balance_due.toFixed(2)}</span>
                  </div>
                </div>

                {activeInvoice.balance_due > 0 && (
                  <div className="space-y-2.5">
                    <div className="grid grid-cols-3 gap-1.5">
                      {(["upi", "cash", "card"] as const).map((m) => (
                        <button
                          key={m}
                          onClick={() => setPayMethod(m)}
                          className={`py-2 rounded-xl text-xs font-bold uppercase border ${
                            payMethod === m ? "bg-[#123D32] text-[#F4EBDD] border-[#123D32]" : "bg-white border-[#202923]/15"
                          }`}
                        >
                          {m}
                        </button>
                      ))}
                    </div>
                    <input
                      type="number"
                      step="0.01"
                      value={payAmount}
                      onChange={(e) => setPayAmount(e.target.value)}
                      className="w-full px-3 py-2 rounded-xl border border-[#202923]/20 text-sm"
                    />
                    <Button variant="success" className="w-full" onClick={handlePayment}>
                      Record Payment
                    </Button>
                  </div>
                )}
              </div>
            ) : (
              <p className="text-xs text-[#738078] mt-6">
                Place an order to generate a GST invoice and collect full or split payments.
              </p>
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
