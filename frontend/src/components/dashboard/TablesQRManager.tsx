"use client";

import React, { useState } from "react";
import Link from "next/link";
import { apiFetch } from "@/lib/api";
import { Button, Card, EmptyState, Modal, StatusBadge } from "@/components/ui";
import { Copy, Download, Edit2, LayoutGrid, List, Plus, Printer, QrCode, RefreshCw, Users } from "lucide-react";

export function TablesQRManager({
  branchId,
  tables,
  onRefresh,
  onBillAndPay,
  onToast,
}: {
  branchId: string;
  tables: any[];
  onRefresh: () => void;
  onBillAndPay: (sessionId: string) => void;
  onToast: (msg: string, type: "success" | "error" | "info") => void;
}) {
  const [view, setView] = useState<"floor" | "list">("floor");
  const [sectionFilter, setSectionFilter] = useState("all");

  // Create/Edit Table Modal
  const [tableModalOpen, setTableModalOpen] = useState(false);
  const [editingTable, setEditingTable] = useState<any>(null);
  const [tNumber, setTNumber] = useState("");
  const [tCapacity, setTCapacity] = useState("4");
  const [tSection, setTSection] = useState("Main Hall");
  const [tStatus, setTStatus] = useState("available");

  // QR Modal
  const [qrTable, setQrTable] = useState<any>(null);

  const sections = Array.from(new Set(tables.map((t) => t.section_name || "Main Hall")));

  function openCreateTable() {
    setEditingTable(null);
    setTNumber("");
    setTCapacity("4");
    setTSection("Main Hall");
    setTStatus("available");
    setTableModalOpen(true);
  }

  function openEditTable(t: any) {
    setEditingTable(t);
    setTNumber(t.table_number);
    setTCapacity(String(t.capacity));
    setTSection(t.section_name || "Main Hall");
    setTStatus(t.status);
    setTableModalOpen(true);
  }

  async function handleSaveTable(e: React.FormEvent) {
    e.preventDefault();
    if (!branchId || !tNumber.trim()) return;
    try {
      if (editingTable) {
        await apiFetch(`/tables/${editingTable.id}`, {
          method: "PATCH",
          body: JSON.stringify({
            table_number: tNumber.trim(),
            capacity: parseInt(tCapacity, 10),
            section_name: tSection.trim() || null,
            status: tStatus,
          }),
        });
        onToast(`Table ${tNumber} updated.`, "success");
      } else {
        await apiFetch("/tables", {
          method: "POST",
          body: JSON.stringify({
            branch_id: branchId,
            table_number: tNumber.trim(),
            capacity: parseInt(tCapacity, 10),
            section_name: tSection.trim() || null,
          }),
        });
        onToast(`Table ${tNumber} & QR code created.`, "success");
      }
      setTableModalOpen(false);
      onRefresh();
    } catch (err: unknown) {
      onToast(err instanceof Error ? err.message : "Failed to save table", "error");
    }
  }

  async function handleRegenerateQR(table: any) {
    if (!confirm(`Regenerate QR for Table ${table.table_number}? Old printed QR codes will stop working.`)) return;
    const res = await apiFetch<{ qr_token: string; qr_image_data_url: string }>(
      `/tables/${table.id}/qr`,
      { method: "POST" }
    );
    setQrTable({ ...table, qr_token: res.qr_token, qr_image_data_url: res.qr_image_data_url });
    onToast(`QR regenerated for Table ${table.table_number}.`, "success");
    onRefresh();
  }

  function customerUrl(token: string) {
    if (typeof window === "undefined") return `/menu/${token}`;
    return `${window.location.origin}/menu/${token}`;
  }

  function copyLink(token: string) {
    navigator.clipboard.writeText(customerUrl(token));
    onToast("Customer QR menu link copied!", "success");
  }

  function downloadQR(table: any) {
    if (!table.qr_image_data_url) return;
    const a = document.createElement("a");
    a.href = table.qr_image_data_url;
    a.download = `paakghar-table-${table.table_number}-qr.svg`;
    a.click();
  }

  const visibleTables = tables.filter(
    (t) => sectionFilter === "all" || (t.section_name || "Main Hall") === sectionFilter
  );

  return (
    <div className="space-y-5">
      {/* Toolbar */}
      <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setSectionFilter("all")}
            className={`px-3 py-1.5 rounded-full text-xs font-semibold ${
              sectionFilter === "all" ? "bg-[#123D32] text-[#F4EBDD]" : "bg-[#F4EBDD]"
            }`}
          >
            All Sections ({tables.length})
          </button>
          {sections.map((s) => (
            <button
              key={s}
              onClick={() => setSectionFilter(s)}
              className={`px-3 py-1.5 rounded-full text-xs font-semibold ${
                sectionFilter === s ? "bg-[#123D32] text-[#F4EBDD]" : "bg-[#F4EBDD]"
              }`}
            >
              {s}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          <div className="flex rounded-xl border border-[#202923]/15 p-0.5 bg-[#F4EBDD]/40">
            <button
              onClick={() => setView("floor")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 ${
                view === "floor" ? "bg-[#123D32] text-[#F4EBDD]" : ""
              }`}
            >
              <LayoutGrid className="w-3.5 h-3.5" /> Floor Plan
            </button>
            <button
              onClick={() => setView("list")}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 ${
                view === "list" ? "bg-[#123D32] text-[#F4EBDD]" : ""
              }`}
            >
              <List className="w-3.5 h-3.5" /> Table List
            </button>
          </div>
          <Button size="sm" onClick={openCreateTable}>
            <Plus className="w-4 h-4" /> Add Table
          </Button>
        </div>
      </Card>

      {visibleTables.length === 0 ? (
        <EmptyState
          icon={QrCode}
          title="No tables configured"
          description="Add dining tables to generate secure QR codes and manage your floor plan."
        />
      ) : view === "floor" ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {visibleTables.map((t) => (
            <Card
              key={t.id}
              className={`p-5 flex flex-col justify-between transition ${
                t.status === "bill_requested"
                  ? "border-[#C74646] ring-2 ring-[#C74646]/20"
                  : t.status === "occupied"
                  ? "border-[#C18A50]"
                  : ""
              }`}
            >
              <div>
                <div className="flex justify-between items-start">
                  <div>
                    <div className="text-[11px] font-semibold uppercase tracking-wide text-[#738078]">
                      {t.section_name || "Main Hall"}
                    </div>
                    <div className="text-xl font-bold text-[#123D32] mt-0.5">Table {t.table_number}</div>
                  </div>
                  <StatusBadge status={t.status} />
                </div>

                <div className="mt-3 flex items-center justify-between text-xs text-[#738078]">
                  <span className="flex items-center gap-1">
                    <Users className="w-3.5 h-3.5" /> {t.capacity} seats
                  </span>
                  {t.active_order_total > 0 && (
                    <span className="font-bold text-sm text-[#123D32]">
                      ₹{t.active_order_total.toFixed(2)}
                    </span>
                  )}
                </div>
              </div>

              <div className="mt-4 pt-3 border-t border-[#202923]/10 flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-1.5">
                  <Button size="sm" variant="secondary" onClick={() => setQrTable(t)}>
                    <QrCode className="w-3.5 h-3.5" /> QR
                  </Button>
                  <Button size="sm" variant="ghost" onClick={() => openEditTable(t)} aria-label={`Edit Table ${t.table_number}`}>
                    <Edit2 className="w-3.5 h-3.5" />
                  </Button>
                </div>
                {t.active_session_id ? (
                  <Button size="sm" variant="success" onClick={() => onBillAndPay(t.active_session_id)}>
                    Bill & Pay
                  </Button>
                ) : (
                  t.qr_token && (
                    <Link href={`/menu/${t.qr_token}`} className="text-xs font-bold text-[#123D32] hover:underline">
                      Open Menu →
                    </Link>
                  )
                )}
              </div>
            </Card>
          ))}
        </div>
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-[#123D32] text-[#F4EBDD] text-left">
              <tr>
                <th className="p-3.5">Table</th>
                <th className="p-3.5">Section</th>
                <th className="p-3.5">Capacity</th>
                <th className="p-3.5">Status</th>
                <th className="p-3.5">Order Amount</th>
                <th className="p-3.5">Actions</th>
              </tr>
            </thead>
            <tbody>
              {visibleTables.map((t) => (
                <tr key={t.id} className="border-b border-[#202923]/10">
                  <td className="p-3.5 font-bold text-[#123D32]">Table {t.table_number}</td>
                  <td className="p-3.5 text-xs">{t.section_name || "Main Hall"}</td>
                  <td className="p-3.5">{t.capacity} seats</td>
                  <td className="p-3.5"><StatusBadge status={t.status} /></td>
                  <td className="p-3.5 font-semibold">
                    {t.active_order_total > 0 ? `₹${t.active_order_total.toFixed(2)}` : "—"}
                  </td>
                  <td className="p-3.5 flex flex-wrap gap-2">
                    <Button size="sm" variant="secondary" onClick={() => setQrTable(t)}>QR Code</Button>
                    <Button size="sm" variant="ghost" onClick={() => openEditTable(t)}>Edit</Button>
                    {t.active_session_id && (
                      <Button size="sm" variant="success" onClick={() => onBillAndPay(t.active_session_id)}>
                        Bill & Pay
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      {/* Create / Edit Table Modal */}
      <Modal
        open={tableModalOpen}
        onClose={() => setTableModalOpen(false)}
        title={editingTable ? `Edit Table ${editingTable.table_number}` : "Create Dining Table"}
      >
        <form onSubmit={handleSaveTable} className="space-y-3.5">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Table Number *</label>
              <input
                required
                value={tNumber}
                onChange={(e) => setTNumber(e.target.value)}
                placeholder="e.g. T-03"
                className="w-full px-3 py-2 rounded-xl border border-[#202923]/20 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Capacity (Seats)</label>
              <input
                type="number"
                min="1"
                max="30"
                required
                value={tCapacity}
                onChange={(e) => setTCapacity(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-[#202923]/20 text-sm"
              />
            </div>
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Floor Section</label>
            <input
              value={tSection}
              onChange={(e) => setTSection(e.target.value)}
              placeholder="e.g. Main Hall, Rooftop, AC Lounge"
              className="w-full px-3 py-2 rounded-xl border border-[#202923]/20 text-sm"
            />
          </div>
          {editingTable && (
            <div>
              <label className="block text-xs font-semibold mb-1">Table Status</label>
              <select
                value={tStatus}
                onChange={(e) => setTStatus(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-[#202923]/20 text-sm bg-white"
              >
                <option value="available">Available</option>
                <option value="occupied">Occupied</option>
                <option value="reserved">Reserved</option>
                <option value="bill_requested">Bill Requested</option>
                <option value="cleaning">Cleaning</option>
              </select>
            </div>
          )}
          <Button type="submit" className="w-full">
            {editingTable ? "Save Table" : "Create Table & Generate QR"}
          </Button>
        </form>
      </Modal>

      {/* QR Management Modal */}
      <Modal
        open={!!qrTable}
        onClose={() => setQrTable(null)}
        title={qrTable ? `Table ${qrTable.table_number} — QR Ordering` : "Table QR"}
        subtitle="Scan to open the restaurant-branded customer menu"
      >
        {qrTable && (
          <div className="space-y-4 text-center">
            <div className="bg-[#F4EBDD] p-6 rounded-2xl inline-block border border-[#C18A50]/40">
              {qrTable.qr_image_data_url ? (
                <img
                  src={qrTable.qr_image_data_url}
                  alt={`QR Code for Table ${qrTable.table_number}`}
                  className="w-48 h-48 mx-auto"
                />
              ) : (
                <div className="w-48 h-48 flex items-center justify-center text-xs text-[#738078]">
                  QR Preview Unavailable
                </div>
              )}
              <div className="mt-2 text-xs font-bold text-[#123D32]">
                PAAKGHAR • Table {qrTable.table_number}
              </div>
            </div>

            <div className="grid grid-cols-2 gap-2">
              <Button variant="secondary" size="sm" onClick={() => copyLink(qrTable.qr_token)}>
                <Copy className="w-3.5 h-3.5" /> Copy Link
              </Button>
              <Button variant="secondary" size="sm" onClick={() => downloadQR(qrTable)}>
                <Download className="w-3.5 h-3.5" /> Download SVG
              </Button>
              <Button variant="secondary" size="sm" onClick={() => window.print()}>
                <Printer className="w-3.5 h-3.5" /> Print QR
              </Button>
              <Button variant="danger" size="sm" onClick={() => handleRegenerateQR(qrTable)}>
                <RefreshCw className="w-3.5 h-3.5" /> Regenerate
              </Button>
            </div>

            <Link
              href={`/menu/${qrTable.qr_token}`}
              className="block text-xs font-bold text-[#123D32] hover:underline pt-1"
            >
              Open Customer QR Menu Preview →
            </Link>
          </div>
        )}
      </Modal>
    </div>
  );
}

