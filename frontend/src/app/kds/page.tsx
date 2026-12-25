"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { apiFetch, getToken, WS_BASE } from "@/lib/api";
import { Button, StatusBadge } from "@/components/ui";
import { playAlertChime } from "@/components/layout/RealtimeAlerts";
import { ChefHat, Clock, Volume2, VolumeX } from "lucide-react";

export default function KDSPage() {
  const [tickets, setTickets] = useState<any[]>([]);
  const [stations, setStations] = useState<any[]>([]);
  const [stationId, setStationId] = useState<string>("all");
  const [branchId, setBranchId] = useState<string>("");
  const [soundOn, setSoundOn] = useState(true);

  useEffect(() => {
    loadKDS();
    const timer = setInterval(loadTicketsOnly, 8000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => {
    const token = getToken();
    if (!token || !branchId) return;
    const ws = new WebSocket(`${WS_BASE}?token=${token}&branch_id=${branchId}`);
    ws.onmessage = () => {
      if (soundOn) playAlertChime();
      loadTicketsOnly();
    };
    return () => ws.close();
  }, [branchId]);

  async function loadKDS() {
    try {
      const me = await apiFetch<any>("/auth/me");
      const bId = me.branches[0]?.id || "";
      setBranchId(bId);
      const [sts, tks] = await Promise.all([
        apiFetch<any[]>(`/kitchen/stations?branch_id=${bId}`),
        apiFetch<any[]>(`/kitchen/tickets?branch_id=${bId}`),
      ]);
      setStations(sts);
      setTickets(tks);
    } catch {
      // unauthenticated
    }
  }

  async function loadTicketsOnly() {
    if (!branchId) return;
    const tks = await apiFetch<any[]>(`/kitchen/tickets?branch_id=${branchId}`).catch(() => []);
    setTickets(tks);
  }

  async function acceptTicket(id: string) {
    await apiFetch(`/kitchen/tickets/${id}/accept`, { method: "POST" });
    loadTicketsOnly();
  }

  async function markItemStatus(ticketId: string, ticketItemId: string, status: string) {
    await apiFetch(`/kitchen/tickets/${ticketId}/items/${ticketItemId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
    loadTicketsOnly();
  }

  function elapsedMinutes(iso: string): number {
    return Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 60000));
  }

  const visible = stationId === "all" ? tickets : tickets.filter((t) => t.station_id === stationId);

  return (
    <div className="min-h-screen bg-[#0B2B24] text-[#F4EBDD] p-4 sm:p-6">
      <header className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-white/10 mb-6">
        <div className="flex items-center gap-3">
          <div className="w-11 h-11 rounded-xl bg-[#123D32] border border-[#C18A50] flex items-center justify-center">
            <ChefHat className="w-6 h-6 text-[#C18A50]" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-wide">PAAKGHAR Kitchen Command (KDS)</h1>
            <p className="text-xs text-[#F4EBDD]/60">High-contrast station display • Real-time sync</p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <select
            aria-label="Filter Kitchen Station"
            value={stationId}
            onChange={(e) => setStationId(e.target.value)}
            className="px-3.5 py-2.5 rounded-xl bg-[#123D32] text-[#F4EBDD] text-sm border border-white/15 min-h-[44px]"
          >
            <option value="all">All Stations</option>
            {stations.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
          <button
            onClick={() => setSoundOn(!soundOn)}
            className="px-3.5 py-2.5 rounded-xl bg-[#123D32] border border-white/15 text-xs font-semibold flex items-center gap-1.5 min-h-[44px]"
          >
            {soundOn ? <Volume2 className="w-4 h-4 text-[#C18A50]" /> : <VolumeX className="w-4 h-4 text-[#738078]" />}
            {soundOn ? "Sound On" : "Muted"}
          </button>
          <Link href="/dashboard" className="px-4 py-2.5 rounded-xl bg-white/10 text-sm font-semibold min-h-[44px] flex items-center">
            Dashboard
          </Link>
        </div>
      </header>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
        {visible.map((t) => {
          const mins = elapsedMinutes(t.created_at);
          const delayed = mins >= 15 && t.status !== "READY";
          return (
            <div
              key={t.id}
              className={`rounded-2xl p-5 flex flex-col justify-between border ${
                delayed
                  ? "bg-[#C74646]/15 border-[#C74646]"
                  : "bg-[#123D32] border-white/15"
              }`}
            >
              <div>
                <div className="flex justify-between items-start pb-3 border-b border-white/10">
                  <div>
                    <div className="font-bold text-xl">{t.ticket_number}</div>
                    <div className="text-xs text-[#C18A50] font-semibold">
                      {t.order_number} • {t.station_name}
                    </div>
                  </div>
                  <StatusBadge status={t.status} />
                </div>

                <div className="my-4 space-y-2.5">
                  {t.items.map((it: any) => (
                    <div
                      key={it.ticket_item_id}
                      className="flex items-center justify-between gap-2 bg-[#0B2B24]/70 p-3 rounded-xl"
                    >
                      <div className="min-w-0">
                        <div className="font-bold text-base">{it.quantity}× {it.name}</div>
                        {it.notes && <div className="text-xs text-[#C18A50] mt-0.5">Note: {it.notes}</div>}
                      </div>
                      {it.status !== "READY" ? (
                        <Button
                          size="sm"
                          variant="success"
                          onClick={() => markItemStatus(t.id, it.ticket_item_id, "READY")}
                          className="min-h-[44px] px-4 shrink-0"
                        >
                          Ready
                        </Button>
                      ) : (
                        <StatusBadge status="READY" />
                      )}
                    </div>
                  ))}
                </div>
              </div>

              <div className="pt-3 border-t border-white/10 flex items-center justify-between">
                <span className={`text-xs flex items-center gap-1 font-semibold ${delayed ? "text-[#C74646]" : "text-[#F4EBDD]/70"}`}>
                  <Clock className="w-4 h-4" /> {mins}m elapsed
                </span>
                {t.status === "NEW" && (
                  <Button variant="accent" onClick={() => acceptTicket(t.id)} className="min-h-[44px]">
                    Accept Ticket
                  </Button>
                )}
              </div>
            </div>
          );
        })}
        {!visible.length && (
          <div className="col-span-full text-center py-20 text-[#F4EBDD]/60 text-base">
            No active kitchen tickets right now.
          </div>
        )}
      </div>
    </div>
  );
}
