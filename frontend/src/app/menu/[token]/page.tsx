"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { apiFetch, resolveMediaUrl } from "@/lib/api";
import {
  BellRing,
  CheckCircle2,
  ChefHat,
  Clock,
  Droplets,
  Minus,
  Plus,
  Receipt,
  Search,
  ShoppingBag,
  Utensils,
  X,
} from "lucide-react";

interface CartEntry {
  key: string;
  item: any;
  variant?: any;
  qty: number;
  notes?: string;
}

const STEPS = ["NEW", "ACCEPTED", "PREPARING", "READY", "SERVED"];

export default function CustomerQRMenuPage() {
  const params = useParams<{ token: string }>();
  const qrToken = params.token;

  const [session, setSession] = useState<any>(null);
  const [menu, setMenu] = useState<any>(null);
  const [cart, setCart] = useState<CartEntry[]>([]);
  const [orders, setOrders] = useState<any[]>([]);
  const [statusMsg, setStatusMsg] = useState("");
  const [error, setError] = useState("");

  // UX state
  const [activeCat, setActiveCat] = useState<string>("all");
  const [vegOnly, setVegOnly] = useState(false);
  const [search, setSearch] = useState("");
  const [customItem, setCustomItem] = useState<any>(null);
  const [selectedVariant, setSelectedVariant] = useState<any>(null);
  const [itemNotes, setItemNotes] = useState("");
  const [cartOpen, setCartOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  // Online UPI Payment state
  const [billOpen, setBillOpen] = useState(false);
  const [billData, setBillData] = useState<any>(null);
  const [upiAmount, setUpiAmount] = useState("");
  const [upiSession, setUpiSession] = useState<any>(null);
  const [paying, setPaying] = useState(false);

  useEffect(() => {
    initQR();
  }, [qrToken]);

  useEffect(() => {
    if (!session?.session_token) return;
    const t = setInterval(refreshOrders, 8000);
    return () => clearInterval(t);
  }, [session?.session_token]);

  async function initQR() {
    try {
      const res = await apiFetch<any>("/qr/resolve", {
        method: "POST",
        body: JSON.stringify({ token: qrToken, guest_count: 2 }),
      });
      setSession(res);
      const [m, o] = await Promise.all([
        apiFetch<any>(`/public/menu/${res.restaurant.slug}`),
        apiFetch<any>(`/public/sessions/${res.session_token}/orders`),
      ]);
      setMenu(m);
      setOrders(o.orders || []);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Invalid QR code");
    }
  }

  async function refreshOrders() {
    if (!session?.session_token) return;
    const o = await apiFetch<any>(`/public/sessions/${session.session_token}/orders`).catch(() => null);
    if (o) setOrders(o.orders || []);
  }

  function addEntry(item: any, variant?: any, notes?: string) {
    const key = `${item.id}:${variant?.id || "base"}:${notes || ""}`;
    setCart((prev) => {
      const idx = prev.findIndex((c) => c.key === key);
      if (idx >= 0) {
        const copy = [...prev];
        copy[idx] = { ...copy[idx], qty: copy[idx].qty + 1 };
        return copy;
      }
      return [...prev, { key, item, variant, qty: 1, notes }];
    });
  }

  function updateQty(key: string, delta: number) {
    setCart((prev) =>
      prev
        .map((c) => (c.key === key ? { ...c, qty: c.qty + delta } : c))
        .filter((c) => c.qty > 0)
    );
  }

  function itemCartQty(itemId: string): number {
    return cart.filter((c) => c.item.id === itemId).reduce((a, c) => a + c.qty, 0);
  }

  async function submitOrder() {
    if (!session || !cart.length) return;
    setSubmitting(true);
    try {
      const res = await apiFetch<any>("/public/orders", {
        method: "POST",
        body: JSON.stringify({
          session_token: session.session_token,
          items: cart.map((c) => ({
            menu_item_id: c.item.id,
            variant_id: c.variant?.id || null,
            quantity: c.qty,
            notes: c.notes || null,
          })),
          idempotency_key: `qr-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        }),
      });
      setCart([]);
      setCartOpen(false);
      setStatusMsg(`Order ${res.order_number} confirmed & sent to kitchen!`);
      await refreshOrders();
    } catch (err: unknown) {
      setStatusMsg(err instanceof Error ? err.message : "Could not place order");
    } finally {
      setSubmitting(false);
    }
  }

  async function sendAssistance(type: "waiter" | "water" | "bill") {
    if (!session) return;
    await apiFetch(`/public/sessions/${session.session_token}/assistance`, {
      method: "POST",
      body: JSON.stringify({ request_type: type }),
    });
    if (type === "bill") {
      await openBillAndPay();
    } else {
      setStatusMsg(`Your request (${type}) has been sent to your waiter.`);
    }
  }

  async function openBillAndPay() {
    if (!session) return;
    try {
      const b = await apiFetch<any>(`/payments/public/sessions/${session.session_token}/bill`, {
        method: "POST",
      });
      setBillData(b);
      setUpiAmount(String(b.balance_due));
      setUpiSession(null);
      setBillOpen(true);
    } catch (err: unknown) {
      setStatusMsg(err instanceof Error ? err.message : "No billable orders yet.");
    }
  }

  async function initiateUpiPayment() {
    if (!session) return;
    setPaying(true);
    try {
      const res = await apiFetch<any>(`/payments/public/sessions/${session.session_token}/pay-upi`, {
        method: "POST",
        body: JSON.stringify({ amount: parseFloat(upiAmount) }),
      });
      setUpiSession(res);
    } catch (err: unknown) {
      setStatusMsg(err instanceof Error ? err.message : "Could not initiate UPI");
    } finally {
      setPaying(false);
    }
  }

  async function verifySandboxUpi() {
    if (!session || !upiSession) return;
    setPaying(true);
    try {
      const res = await apiFetch<any>(
        `/payments/public/sessions/${session.session_token}/sandbox-verify/${upiSession.payment_id}`,
        { method: "POST" }
      );
      setUpiSession(null);
      setStatusMsg(
        res.balance_due <= 0
          ? "UPI Payment verified! Thank you for dining with us."
          : `UPI Payment verified! Remaining balance: ₹${res.balance_due.toFixed(2)}`
      );
      await openBillAndPay();
      await refreshOrders();
    } catch (err: unknown) {
      setStatusMsg(err instanceof Error ? err.message : "Verification failed");
    } finally {
      setPaying(false);
    }
  }

  if (error) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6 text-center bg-[#F4EBDD]">
        <div className="bg-white p-8 rounded-2xl shadow-lg max-w-sm border border-[#202923]/10">
          <h1 className="text-xl font-bold text-[#C74646]">QR Session Unavailable</h1>
          <p className="text-sm mt-2 text-[#202923]/70">{error}</p>
        </div>
      </div>
    );
  }

  if (!session || !menu) {
    return (
      <div className="min-h-screen flex flex-col items-center justify-center bg-[#F4EBDD] text-[#123D32] gap-3">
        <div className="w-10 h-10 rounded-full border-4 border-[#123D32]/20 border-t-[#123D32] animate-spin" />
        <span className="text-sm font-medium">Loading {`PAAKGHAR`} menu...</span>
      </div>
    );
  }

  const cartSubtotal = cart.reduce(
    (acc, c) => acc + (c.item.base_price + (c.variant?.price_delta || 0)) * c.qty,
    0
  );
  const estTax = +(cartSubtotal * 0.05).toFixed(2);
  const cartCount = cart.reduce((a, c) => a + c.qty, 0);

  const visibleCategories = menu.categories
    .filter((c: any) => activeCat === "all" || c.id === activeCat)
    .map((c: any) => ({
      ...c,
      items: c.items.filter((it: any) => {
        if (vegOnly && it.dietary_type !== "veg") return false;
        if (search && !it.name.toLowerCase().includes(search.toLowerCase())) return false;
        return true;
      }),
    }))
    .filter((c: any) => c.items.length > 0);

  return (
    <div className="min-h-screen bg-[#F4EBDD] pb-32">
      {/* Branded Sticky Header */}
      <header className="bg-[#123D32] text-[#F4EBDD] sticky top-0 z-20 shadow-md">
        <div className="max-w-2xl mx-auto px-4 py-3.5 flex justify-between items-center">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg border border-[#C18A50] flex items-center justify-center font-bold text-[#C18A50]">
              প
            </div>
            <div>
              <h1 className="text-base sm:text-lg font-bold leading-tight">
                {session.restaurant.name}
              </h1>
              <p className="text-[11px] text-[#C18A50] font-medium">
                {session.branch.name} • Table {session.table.table_number}
              </p>
            </div>
          </div>
          <div className="flex gap-1.5">
            <button
              onClick={() => sendAssistance("water")}
              className="p-2 rounded-lg bg-white/10 hover:bg-white/20 transition"
              title="Request Water"
            >
              <Droplets className="w-4 h-4" />
            </button>
            <button
              onClick={() => sendAssistance("waiter")}
              className="p-2 rounded-lg bg-white/10 hover:bg-white/20 transition"
              title="Call Waiter"
            >
              <BellRing className="w-4 h-4" />
            </button>
            <button
              onClick={() => sendAssistance("bill")}
              className="px-3 py-1.5 rounded-lg bg-[#C18A50] text-[#202923] text-xs font-bold flex items-center gap-1 shadow-sm"
            >
              <Receipt className="w-3.5 h-3.5" /> Bill
            </button>
          </div>
        </div>

        {/* Search & Filter Bar */}
        <div className="bg-[#123D32]/95 border-t border-white/10 px-4 py-2.5">
          <div className="max-w-2xl mx-auto flex gap-2 items-center">
            <div className="relative flex-1">
              <Search className="w-4 h-4 absolute left-3 top-2.5 text-[#F4EBDD]/50" />
              <input
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search dishes..."
                className="w-full pl-9 pr-3 py-1.5 rounded-lg bg-white/10 text-sm text-[#F4EBDD] placeholder:text-[#F4EBDD]/50 focus:outline-none focus:ring-1 focus:ring-[#C18A50]"
              />
            </div>
            <button
              onClick={() => setVegOnly(!vegOnly)}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold border transition ${
                vegOnly
                  ? "bg-[#23865B] border-[#23865B] text-white"
                  : "border-white/20 text-[#F4EBDD]/80"
              }`}
            >
              Veg Only
            </button>
          </div>

          <div className="max-w-2xl mx-auto flex gap-2 overflow-x-auto pt-2.5 pb-1 no-scrollbar">
            <button
              onClick={() => setActiveCat("all")}
              className={`px-3 py-1 rounded-full text-xs font-semibold whitespace-nowrap transition ${
                activeCat === "all"
                  ? "bg-[#C18A50] text-[#202923]"
                  : "bg-white/10 text-[#F4EBDD]/80"
              }`}
            >
              All
            </button>
            {menu.categories.map((c: any) => (
              <button
                key={c.id}
                onClick={() => setActiveCat(c.id)}
                className={`px-3 py-1 rounded-full text-xs font-semibold whitespace-nowrap transition ${
                  activeCat === c.id
                    ? "bg-[#C18A50] text-[#202923]"
                    : "bg-white/10 text-[#F4EBDD]/80"
                }`}
              >
                {c.name}
              </button>
            ))}
          </div>
        </div>
      </header>

      <main className="max-w-2xl mx-auto p-4 space-y-5">
        {statusMsg && (
          <div className="p-3.5 rounded-xl bg-[#23865B]/15 border border-[#23865B]/30 text-[#123D32] text-sm font-medium flex items-center justify-between">
            <span className="flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4 text-[#23865B] shrink-0" />
              {statusMsg}
            </span>
            <button onClick={() => setStatusMsg("")} className="text-xs opacity-60">✕</button>
          </div>
        )}

        {/* Live Order Tracking Timeline */}
        {orders.length > 0 && (
          <div className="bg-white rounded-2xl p-4 border border-[#202923]/10 shadow-sm space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-bold text-sm text-[#123D32] flex items-center gap-2">
                <ChefHat className="w-4 h-4 text-[#C18A50]" /> Live Order Tracker
              </h2>
              <span className="text-[11px] text-[#202923]/60 flex items-center gap-1">
                <Clock className="w-3 h-3" /> Auto-updating
              </span>
            </div>
            {orders.map((o) => {
              const stepIdx = Math.max(0, STEPS.indexOf(o.status));
              return (
                <div key={o.id} className="p-3 rounded-xl bg-[#F4EBDD]/50 border border-[#202923]/5">
                  <div className="flex justify-between items-center text-xs mb-2">
                    <span className="font-bold">{o.order_number}</span>
                    <span className="px-2 py-0.5 rounded-full bg-[#123D32] text-[#F4EBDD] font-semibold text-[10px]">
                      {o.status} • ₹{o.total_amount.toFixed(2)}
                    </span>
                  </div>
                  <div className="grid grid-cols-5 gap-1 mt-2">
                    {STEPS.map((st, idx) => (
                      <div key={st} className="text-center">
                        <div
                          className={`h-1.5 rounded-full ${
                            idx <= stepIdx ? "bg-[#23865B]" : "bg-[#202923]/15"
                          }`}
                        />
                        <div className="text-[9px] mt-1 font-medium text-[#202923]/70">{st}</div>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        )}

        {/* Menu Sections */}
        {visibleCategories.map((cat: any) => (
          <section key={cat.id} className="space-y-3">
            <div className="flex items-baseline justify-between">
              <h2 className="font-bold text-lg text-[#123D32]">{cat.name}</h2>
              {cat.name_assamese && (
                <span className="text-xs text-[#C18A50] font-medium">{cat.name_assamese}</span>
              )}
            </div>
            <div className="space-y-3">
              {cat.items.map((item: any) => {
                const qtyInCart = itemCartQty(item.id);
                const firstKey = cart.find((c) => c.item.id === item.id)?.key;
                return (
                  <div
                    key={item.id}
                    className="bg-white p-3.5 rounded-2xl border border-[#202923]/10 shadow-sm flex gap-3.5 items-center justify-between"
                  >
                    {/* Food Thumbnail */}
                    <div className="w-20 h-20 rounded-xl bg-gradient-to-br from-[#123D32]/10 to-[#C18A50]/20 flex items-center justify-center shrink-0 overflow-hidden border border-[#202923]/5">
                      {resolveMediaUrl(item.image_url) ? (
                        <img src={resolveMediaUrl(item.image_url)!} alt={item.name} className="w-full h-full object-cover" />
                      ) : (
                        <Utensils className="w-7 h-7 text-[#123D32]/40" />
                      )}
                    </div>

                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-1.5">
                        <span
                          className={`w-3.5 h-3.5 rounded-sm border flex items-center justify-center shrink-0 ${
                            item.dietary_type === "veg"
                              ? "border-[#23865B]"
                              : "border-[#C74646]"
                          }`}
                        >
                          <span
                            className={`w-1.5 h-1.5 rounded-full ${
                              item.dietary_type === "veg" ? "bg-[#23865B]" : "bg-[#C74646]"
                            }`}
                          />
                        </span>
                        <h3 className="font-semibold text-sm text-[#202923] truncate">{item.name}</h3>
                      </div>
                      {item.name_assamese && (
                        <div className="text-[11px] text-[#C18A50] font-medium">{item.name_assamese}</div>
                      )}
                      {item.description && (
                        <p className="text-xs text-[#202923]/60 mt-0.5 line-clamp-2">{item.description}</p>
                      )}
                      <div className="mt-2 font-bold text-sm text-[#123D32]">
                        ₹{item.base_price.toFixed(2)}
                      </div>
                    </div>

                    <div className="flex flex-col items-end gap-1.5 shrink-0">
                      {qtyInCart > 0 && firstKey ? (
                        <div className="flex items-center gap-2 bg-[#123D32] text-[#F4EBDD] rounded-xl px-2 py-1.5">
                          <button onClick={() => updateQty(firstKey, -1)} className="p-0.5">
                            <Minus className="w-3.5 h-3.5" />
                          </button>
                          <span className="text-xs font-bold min-w-[16px] text-center">{qtyInCart}</span>
                          <button onClick={() => addEntry(item)} className="p-0.5">
                            <Plus className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      ) : (
                        <button
                          onClick={() => {
                            setCustomItem(item);
                            setSelectedVariant(item.variants?.[0] || null);
                            setItemNotes("");
                          }}
                          className="px-4 py-2 rounded-xl bg-[#123D32] text-[#F4EBDD] text-xs font-bold shadow-sm hover:bg-[#123D32]/90"
                        >
                          + Add
                        </button>
                      )}
                      <button
                        onClick={() => {
                          setCustomItem(item);
                          setSelectedVariant(item.variants?.[0] || null);
                          setItemNotes("");
                        }}
                        className="text-[10px] text-[#202923]/50 hover:text-[#123D32]"
                      >
                        Customize
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </section>
        ))}
      </main>

      {/* Item Customization Modal */}
      {customItem && (
        <div className="fixed inset-0 z-40 bg-black/50 flex items-end sm:items-center justify-center">
          <div className="bg-white w-full sm:max-w-md rounded-t-2xl sm:rounded-2xl p-5 space-y-4">
            <div className="flex justify-between items-start">
              <div>
                <h3 className="font-bold text-lg text-[#123D32]">{customItem.name}</h3>
                <p className="text-xs text-[#202923]/60">Base Price: ₹{customItem.base_price.toFixed(2)}</p>
              </div>
              <button onClick={() => setCustomItem(null)} className="p-1 text-[#202923]/60">
                <X className="w-5 h-5" />
              </button>
            </div>

            {customItem.variants?.length > 0 && (
              <div>
                <div className="text-xs font-bold uppercase text-[#202923]/60 mb-2">Choose Portion / Variant</div>
                <div className="space-y-2">
                  {customItem.variants.map((v: any) => (
                    <button
                      key={v.id}
                      onClick={() => setSelectedVariant(v)}
                      className={`w-full p-2.5 rounded-xl border text-left flex justify-between text-sm ${
                        selectedVariant?.id === v.id ? "border-[#123D32] bg-[#123D32]/5 font-semibold" : "border-[#202923]/15"
                      }`}
                    >
                      <span>{v.name}</span>
                      <span>+₹{v.price_delta.toFixed(2)}</span>
                    </button>
                  ))}
                </div>
              </div>
            )}

            <div>
              <label className="block text-xs font-bold uppercase text-[#202923]/60 mb-1.5">
                Special Cooking Instructions
              </label>
              <input
                value={itemNotes}
                onChange={(e) => setItemNotes(e.target.value)}
                placeholder="e.g., Less spicy, no onion, extra lemon"
                className="w-full px-3 py-2 rounded-xl border border-[#202923]/20 text-sm"
              />
            </div>

            <button
              onClick={() => {
                addEntry(customItem, selectedVariant, itemNotes.trim());
                setCustomItem(null);
              }}
              className="w-full py-3 rounded-xl bg-[#123D32] text-[#F4EBDD] font-bold text-sm"
            >
              Add to Cart • ₹{(customItem.base_price + (selectedVariant?.price_delta || 0)).toFixed(2)}
            </button>
          </div>
        </div>
      )}

      {/* Persistent Floating Cart Bar */}
      {cartCount > 0 && (
        <div className="fixed bottom-4 left-4 right-4 max-w-2xl mx-auto z-30">
          <button
            onClick={() => setCartOpen(true)}
            className="w-full bg-[#123D32] text-[#F4EBDD] p-4 rounded-2xl shadow-xl flex items-center justify-between"
          >
            <div className="flex items-center gap-3">
              <div className="w-9 h-9 rounded-xl bg-[#C18A50] text-[#202923] flex items-center justify-center font-bold">
                <ShoppingBag className="w-4 h-4" />
              </div>
              <div className="text-left">
                <div className="font-bold text-sm">{cartCount} item{cartCount > 1 ? "s" : ""} in cart</div>
                <div className="text-xs text-[#F4EBDD]/80">Subtotal ₹{cartSubtotal.toFixed(2)} + GST</div>
              </div>
            </div>
            <span className="px-4 py-2 rounded-xl bg-[#C18A50] text-[#202923] font-bold text-xs">
              View Cart & Order →
            </span>
          </button>
        </div>
      )}

      {/* Mobile Cart & Checkout Drawer */}
      {cartOpen && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-end sm:items-center justify-center">
          <div className="bg-white w-full sm:max-w-md rounded-t-2xl sm:rounded-2xl p-5 max-h-[85vh] flex flex-col">
            <div className="flex justify-between items-center pb-3 border-b border-[#202923]/10">
              <h3 className="font-bold text-lg text-[#123D32]">Your Table Cart</h3>
              <button onClick={() => setCartOpen(false)} className="p-1 text-[#202923]/60">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto py-3 space-y-3">
              {cart.map((c) => {
                const unitPrice = c.item.base_price + (c.variant?.price_delta || 0);
                return (
                  <div key={c.key} className="flex items-center justify-between gap-3 py-2 border-b border-[#202923]/5">
                    <div className="min-w-0">
                      <div className="font-semibold text-sm">{c.item.name}</div>
                      {c.variant && <div className="text-xs text-[#202923]/60">{c.variant.name}</div>}
                      {c.notes && <div className="text-xs text-[#C18A50]">Note: {c.notes}</div>}
                      <div className="text-xs font-bold text-[#123D32] mt-0.5">₹{(unitPrice * c.qty).toFixed(2)}</div>
                    </div>
                    <div className="flex items-center gap-2 bg-[#F4EBDD] rounded-lg px-2 py-1">
                      <button onClick={() => updateQty(c.key, -1)}><Minus className="w-3.5 h-3.5" /></button>
                      <span className="text-xs font-bold">{c.qty}</span>
                      <button onClick={() => updateQty(c.key, 1)}><Plus className="w-3.5 h-3.5" /></button>
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="pt-3 border-t border-[#202923]/10 space-y-2 text-sm">
              <div className="flex justify-between text-[#202923]/70"><span>Subtotal</span><span>₹{cartSubtotal.toFixed(2)}</span></div>
              <div className="flex justify-between text-[#202923]/70"><span>Est. GST (5%)</span><span>₹{estTax.toFixed(2)}</span></div>
              <div className="flex justify-between font-bold text-base text-[#123D32]">
                <span>Estimated Total</span>
                <span>₹{(cartSubtotal + estTax).toFixed(2)}</span>
              </div>
              <button
                disabled={submitting}
                onClick={submitOrder}
                className="w-full mt-2 py-3.5 rounded-xl bg-[#123D32] text-[#F4EBDD] font-bold text-sm disabled:opacity-50"
              >
                {submitting ? "Sending to Kitchen..." : "Confirm & Place Order"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Bill & Online UPI Payment Modal */}
      {billOpen && billData && (
        <div className="fixed inset-0 z-50 bg-black/50 flex items-end sm:items-center justify-center">
          <div className="bg-white w-full sm:max-w-md rounded-t-2xl sm:rounded-2xl p-5 max-h-[90vh] overflow-y-auto space-y-4">
            <div className="flex justify-between items-center pb-3 border-b border-[#202923]/10">
              <div>
                <h3 className="font-bold text-lg text-[#123D32]">Bill & Online UPI</h3>
                <p className="text-xs text-[#738078]">{billData.invoice_number}</p>
              </div>
              <button onClick={() => setBillOpen(false)} className="p-1 text-[#202923]/60">
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-1.5 text-xs bg-[#F4EBDD]/60 p-3.5 rounded-xl">
              {billData.items.map((it: any, idx: number) => (
                <div key={idx} className="flex justify-between">
                  <span>{it.quantity}× {it.description}</span>
                  <span>₹{it.line_total.toFixed(2)}</span>
                </div>
              ))}
              <div className="pt-2 border-t border-[#202923]/10 flex justify-between"><span>Subtotal</span><span>₹{billData.subtotal.toFixed(2)}</span></div>
              <div className="flex justify-between"><span>CGST + SGST</span><span>₹{(billData.cgst_total + billData.sgst_total).toFixed(2)}</span></div>
              <div className="flex justify-between font-bold text-sm text-[#123D32]">
                <span>Balance Due</span>
                <span>₹{billData.balance_due.toFixed(2)}</span>
              </div>
            </div>

            {billData.balance_due <= 0 ? (
              <div className="p-4 rounded-xl bg-[#23865B]/15 text-[#123D32] text-sm font-bold text-center">
                ✓ Bill Fully Paid ({billData.status.toUpperCase()})
              </div>
            ) : !upiSession ? (
              <div className="space-y-3">
                <div>
                  <label className="block text-xs font-semibold mb-1">Amount to Pay via UPI (Split Supported)</label>
                  <input
                    type="number"
                    step="0.01"
                    min="1"
                    max={billData.balance_due}
                    value={upiAmount}
                    onChange={(e) => setUpiAmount(e.target.value)}
                    className="w-full px-3 py-2.5 rounded-xl border border-[#202923]/20 text-sm"
                  />
                </div>
                <button
                  disabled={paying}
                  onClick={initiateUpiPayment}
                  className="w-full py-3 rounded-xl bg-[#123D32] text-[#F4EBDD] font-bold text-sm"
                >
                  {paying ? "Generating UPI QR..." : `Pay ₹${Number(upiAmount || 0).toFixed(2)} via UPI`}
                </button>
              </div>
            ) : (
              <div className="space-y-3 text-center">
                <div className="bg-[#F4EBDD] p-4 rounded-2xl inline-block">
                  <img src={upiSession.upi_qr_data_url} alt="UPI Payment QR" className="w-44 h-44 mx-auto" />
                  <div className="text-xs font-bold text-[#123D32] mt-2">Scan with GPay / PhonePe / Paytm</div>
                </div>
                <a
                  href={upiSession.upi_uri}
                  className="block w-full py-3 rounded-xl bg-[#C18A50] text-[#202923] font-bold text-sm"
                >
                  Open UPI App (₹{upiSession.amount.toFixed(2)})
                </a>
                {upiSession.sandbox_enabled && (
                  <button
                    disabled={paying}
                    onClick={verifySandboxUpi}
                    className="w-full py-2.5 rounded-xl bg-[#23865B] text-white font-bold text-xs"
                  >
                    {paying ? "Verifying..." : "Complete Sandbox UPI Payment (Dev Mode)"}
                  </button>
                )}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
