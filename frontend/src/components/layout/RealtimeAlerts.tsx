"use client";

import React, { useEffect, useRef, useState } from "react";
import { apiFetch, getToken, WS_BASE } from "@/lib/api";
import { Bell, CheckCheck, Volume2, VolumeX } from "lucide-react";

export function playAlertChime() {
  if (typeof window === "undefined") return;
  try {
    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(880, ctx.currentTime);
    osc.frequency.setValueAtTime(1174.66, ctx.currentTime + 0.12);
    gain.gain.setValueAtTime(0.12, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.35);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.35);
  } catch {
    // ignore autoplay restrictions
  }
}

function formatEventTitle(evt: any): { title: string; body: string } {
  const p = evt.payload || {};
  switch (evt.event_type) {
    case "order.created":
      return { title: `New Order ${p.order_number || ""}`, body: `Source: ${(p.source || "pos").toUpperCase()} • ₹${Number(p.total_amount || 0).toFixed(2)}` };
    case "order.ready":
      return { title: `Order ${p.order_number || ""} Ready`, body: "Kitchen marked all items ready for service." };
    case "table.bill_requested":
      return { title: `Bill Requested — Table ${p.table_number || ""}`, body: "Customer requested the consolidated bill." };
    case "waiter.assistance_requested":
      return { title: `Table ${p.table_number || ""}: ${(p.request_type || "Assistance").toUpperCase()}`, body: p.notes || "Customer needs waiter assistance." };
    case "payment.completed":
      return { title: "Payment Received", body: `₹${Number(p.amount || 0).toFixed(2)} • Balance: ₹${Number(p.balance_due || 0).toFixed(2)}` };
    default:
      return { title: evt.event_type, body: "Live restaurant update" };
  }
}

export function RealtimeAlerts({
  branchId,
  onEvent,
  dark = false,
}: {
  branchId?: string;
  onEvent?: (evt: any) => void;
  dark?: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [soundOn, setSoundOn] = useState(true);
  const [unreadCount, setUnreadCount] = useState(0);
  const [items, setItems] = useState<any[]>([]);
  const [liveToast, setLiveToast] = useState<{ title: string; body: string } | null>(null);
  const [wsConnected, setWsConnected] = useState(false);

  const seenEvents = useRef<Set<string>>(new Set());
  const soundRef = useRef(soundOn);
  soundRef.current = soundOn;
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  async function fetchNotifications() {
    try {
      const q = branchId ? `?branch_id=${branchId}` : "";
      const res = await apiFetch<{ unread_count: number; items: any[] }>(`/notifications${q}`);
      setUnreadCount(res.unread_count);
      setItems(res.items);
    } catch {
      // ignore if unauthenticated
    }
  }

  useEffect(() => {
    fetchNotifications();
  }, [branchId]);

  useEffect(() => {
    const token = getToken();
    if (!token) return;

    let ws: WebSocket | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let closed = false;

    function connect() {
      if (closed) return;
      const bQuery = branchId ? `&branch_id=${branchId}` : "";
      ws = new WebSocket(`${WS_BASE}?token=${token}${bQuery}`);
      ws.onopen = () => setWsConnected(true);
      ws.onclose = () => {
        setWsConnected(false);
        if (!closed) {
          reconnectTimer = setTimeout(connect, 3000);
        }
      };
      ws.onmessage = (msg) => {
        try {
          const evt = JSON.parse(msg.data);
          if (evt.event_id && seenEvents.current.has(evt.event_id)) return;
          if (evt.event_id) seenEvents.current.add(evt.event_id);

          const formatted = formatEventTitle(evt);
          setLiveToast(formatted);
          setTimeout(() => setLiveToast(null), 5000);
          if (soundRef.current) playAlertChime();

          fetchNotifications();
          onEventRef.current?.(evt);
        } catch {
          // ignore non-json pong
        }
      };
    }

    connect();
    return () => {
      closed = true;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      ws?.close();
    };
  }, [branchId]);

  async function markAllRead() {
    const q = branchId ? `?branch_id=${branchId}` : "";
    await apiFetch(`/notifications/read-all${q}`, { method: "POST" });
    fetchNotifications();
  }

  return (
    <div className="relative">
      <div className="flex items-center gap-1.5">
        <button
          onClick={() => setSoundOn(!soundOn)}
          title={soundOn ? "Mute alert chime" : "Enable alert chime"}
          aria-label="Toggle alert sound"
          className={`p-2 rounded-xl border text-xs transition ${
            dark
              ? "bg-[#123D32] border-white/15 text-[#F4EBDD]"
              : "bg-white border-[#202923]/15 text-[#202923]"
          }`}
        >
          {soundOn ? <Volume2 className="w-4 h-4 text-[#C18A50]" /> : <VolumeX className="w-4 h-4 text-[#738078]" />}
        </button>

        <button
          onClick={() => setOpen(!open)}
          aria-label="Notifications"
          className={`relative p-2 rounded-xl border transition ${
            dark
              ? "bg-[#123D32] border-white/15 text-[#F4EBDD]"
              : "bg-white border-[#202923]/15 text-[#202923]"
          }`}
        >
          <Bell className="w-4 h-4" />
          <span
            title={wsConnected ? "Live WebSocket Connected" : "Reconnecting..."}
            className={`absolute -bottom-0.5 -left-0.5 w-2.5 h-2.5 rounded-full border border-white ${
              wsConnected ? "bg-[#23865B]" : "bg-[#C18A50]"
            }`}
          />
          {unreadCount > 0 && (
            <span className="absolute -top-1.5 -right-1.5 min-w-[18px] h-[18px] px-1 rounded-full bg-[#C74646] text-white text-[10px] font-bold flex items-center justify-center">
              {unreadCount > 9 ? "9+" : unreadCount}
            </span>
          )}
        </button>
      </div>

      {/* Dropdown Feed */}
      {open && (
        <div className="absolute right-0 mt-2 w-80 sm:w-96 bg-white text-[#202923] rounded-2xl shadow-xl border border-[#202923]/15 z-50 overflow-hidden">
          <div className="px-4 py-3 bg-[#123D32] text-[#F4EBDD] flex items-center justify-between">
            <div className="text-xs font-bold uppercase tracking-wide">
              Live Alerts ({wsConnected ? "Connected" : "Reconnecting"})
            </div>
            {unreadCount > 0 && (
              <button
                onClick={markAllRead}
                className="text-[11px] text-[#C18A50] hover:underline flex items-center gap-1 font-semibold"
              >
                <CheckCheck className="w-3.5 h-3.5" /> Mark all read
              </button>
            )}
          </div>
          <div className="max-h-80 overflow-y-auto divide-y divide-[#202923]/10">
            {items.length ? (
              items.map((n) => (
                <div key={n.id} className={`p-3.5 text-xs ${n.is_read ? "opacity-65" : "bg-[#F4EBDD]/40"}`}>
                  <div className="flex justify-between items-start gap-2">
                    <span className="font-bold text-[#123D32]">{n.title}</span>
                    <span className="text-[10px] text-[#738078] shrink-0">
                      {new Date(n.created_at).toLocaleTimeString()}
                    </span>
                  </div>
                  <div className="text-[#738078] mt-0.5">{n.body}</div>
                </div>
              ))
            ) : (
              <div className="p-6 text-center text-xs text-[#738078]">No alerts yet.</div>
            )}
          </div>
        </div>
      )}

      {/* Floating Real-Time Toast */}
      {liveToast && (
        <div className="fixed bottom-5 right-5 z-50 max-w-sm bg-[#123D32] text-[#F4EBDD] p-4 rounded-2xl shadow-2xl border border-[#C18A50] animate-bounce">
          <div className="text-xs font-bold text-[#C18A50] uppercase tracking-wide">Live Alert</div>
          <div className="font-bold text-sm mt-0.5">{liveToast.title}</div>
          <div className="text-xs text-[#F4EBDD]/80 mt-0.5">{liveToast.body}</div>
        </div>
      )}
    </div>
  );
}

