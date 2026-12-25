"use client";

import React, { useState } from "react";
import { apiFetch, resolveMediaUrl, uploadMenuImage } from "@/lib/api";
import { Button, Card, DietaryMark, EmptyState, Modal, StatusBadge } from "@/components/ui";
import { Camera, Edit2, Grid, List, Plus, Search, Trash2, Upload, Utensils } from "lucide-react";

export function MenuManager({
  categories,
  items,
  onRefresh,
  onToast,
}: {
  categories: any[];
  items: any[];
  onRefresh: () => void;
  onToast: (msg: string, type: "success" | "error" | "info") => void;
}) {
  const [view, setView] = useState<"grid" | "list">("grid");
  const [search, setSearch] = useState("");
  const [catFilter, setCatFilter] = useState("all");
  const [dietFilter, setDietFilter] = useState("all");
  const [availFilter, setAvailFilter] = useState("all");
  const [sortBy, setSortBy] = useState<"name" | "price_asc" | "price_desc">("name");

  // Category modal
  const [catModalOpen, setCatModalOpen] = useState(false);
  const [catName, setCatName] = useState("");
  const [catAssamese, setCatAssamese] = useState("");

  // Add/Edit Item modal
  const [itemModalOpen, setItemModalOpen] = useState(false);
  const [editingItem, setEditingItem] = useState<any>(null);
  const [formName, setFormName] = useState("");
  const [formAssamese, setFormAssamese] = useState("");
  const [formDesc, setFormDesc] = useState("");
  const [formCat, setFormCat] = useState("");
  const [formPrice, setFormPrice] = useState("");
  const [formDiet, setFormDiet] = useState<"veg" | "non_veg" | "egg">("veg");
  const [formAvail, setFormAvail] = useState(true);
  const [formFile, setFormFile] = useState<File | null>(null);
  const [saving, setSaving] = useState(false);
  const [uploadErr, setUploadErr] = useState<string | null>(null);

  // Variant inline add inside edit modal
  const [varName, setVarName] = useState("");
  const [varDelta, setVarDelta] = useState("0");

  const catMap = Object.fromEntries(categories.map((c) => [c.id, c.name]));

  function openAddModal() {
    setEditingItem(null);
    setFormName("");
    setFormAssamese("");
    setFormDesc("");
    setFormCat(categories[0]?.id || "");
    setFormPrice("");
    setFormDiet("veg");
    setFormAvail(true);
    setFormFile(null);
    setUploadErr(null);
    setItemModalOpen(true);
  }

  function openEditModal(item: any) {
    setEditingItem(item);
    setFormName(item.name);
    setFormAssamese(item.name_assamese || "");
    setFormDesc(item.description || "");
    setFormCat(item.category_id);
    setFormPrice(String(item.base_price));
    setFormDiet(item.dietary_type || "veg");
    setFormAvail(item.is_available);
    setFormFile(null);
    setUploadErr(null);
    setItemModalOpen(true);
  }

  function validateFile(file: File): string | null {
    const validTypes = ["image/jpeg", "image/png", "image/webp"];
    if (!validTypes.includes(file.type)) return "Only JPEG, PNG, or WebP images are allowed.";
    if (file.size > 2 * 1024 * 1024) return "Image must be 2 MB or smaller.";
    return null;
  }

  async function handleSaveItem(e: React.FormEvent) {
    e.preventDefault();
    if (!formName.trim() || !formCat || !formPrice) return;
    if (formFile) {
      const err = validateFile(formFile);
      if (err) {
        setUploadErr(err);
        return;
      }
    }
    setSaving(true);
    setUploadErr(null);
    try {
      let itemId = editingItem?.id;
      if (editingItem) {
        await apiFetch(`/menu/items/${editingItem.id}`, {
          method: "PATCH",
          body: JSON.stringify({
            category_id: formCat,
            name: formName.trim(),
            name_assamese: formAssamese.trim() || null,
            description: formDesc.trim() || null,
            dietary_type: formDiet,
            base_price: parseFloat(formPrice),
            is_available: formAvail,
          }),
        });
      } else {
        const created = await apiFetch<{ id: string }>("/menu/items", {
          method: "POST",
          body: JSON.stringify({
            category_id: formCat,
            name: formName.trim(),
            name_assamese: formAssamese.trim() || null,
            description: formDesc.trim() || null,
            dietary_type: formDiet,
            base_price: parseFloat(formPrice),
          }),
        });
        itemId = created.id;
      }

      if (formFile && itemId) {
        await uploadMenuImage(itemId, formFile);
      }

      onToast(editingItem ? "Menu item updated." : "Menu item added.", "success");
      setItemModalOpen(false);
      onRefresh();
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : "Failed to save item";
      setUploadErr(msg);
      onToast(msg, "error");
    } finally {
      setSaving(false);
    }
  }

  async function handleQuickUpload(itemId: string, file: File) {
    const err = validateFile(file);
    if (err) {
      onToast(err, "error");
      return;
    }
    try {
      await uploadMenuImage(itemId, file);
      onToast("Dish photograph uploaded.", "success");
      onRefresh();
    } catch (e: unknown) {
      onToast(e instanceof Error ? e.message : "Upload failed", "error");
    }
  }

  async function handleDeleteItem(item: any) {
    if (!confirm(`Remove "${item.name}" from the menu?`)) return;
    try {
      const res = await apiFetch<{ status: string }>(`/menu/items/${item.id}`, { method: "DELETE" });
      onToast(
        res.status === "archived"
          ? `"${item.name}" has existing orders and was marked unavailable.`
          : `"${item.name}" deleted.`,
        "info"
      );
      onRefresh();
    } catch (e: unknown) {
      onToast(e instanceof Error ? e.message : "Delete failed", "error");
    }
  }

  async function handleAddVariant() {
    if (!editingItem || !varName.trim()) return;
    await apiFetch(`/menu/items/${editingItem.id}/variants`, {
      method: "POST",
      body: JSON.stringify({ name: varName.trim(), price_delta: parseFloat(varDelta || "0") }),
    });
    setVarName("");
    setVarDelta("0");
    onToast("Variant added.", "success");
    onRefresh();
  }

  async function handleSaveCategory(e: React.FormEvent) {
    e.preventDefault();
    if (!catName.trim()) return;
    await apiFetch("/menu/categories", {
      method: "POST",
      body: JSON.stringify({ name: catName.trim(), name_assamese: catAssamese.trim() || null }),
    });
    setCatName("");
    setCatAssamese("");
    setCatModalOpen(false);
    onToast("Category created.", "success");
    onRefresh();
  }

  const filtered = items
    .filter((m) => {
      if (search && !m.name.toLowerCase().includes(search.toLowerCase())) return false;
      if (catFilter !== "all" && m.category_id !== catFilter) return false;
      if (dietFilter !== "all" && m.dietary_type !== dietFilter) return false;
      if (availFilter === "available" && !m.is_available) return false;
      if (availFilter === "unavailable" && m.is_available) return false;
      return true;
    })
    .sort((a, b) => {
      if (sortBy === "price_asc") return a.base_price - b.base_price;
      if (sortBy === "price_desc") return b.base_price - a.base_price;
      return a.name.localeCompare(b.name);
    });

  const missingPhotos = items.filter((i) => !i.image_url).length;

  return (
    <div className="space-y-5">
      {/* Toolbar */}
      <Card className="p-4 flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2.5 flex-1">
          <div className="relative flex-1 min-w-[180px] max-w-xs">
            <Search className="w-4 h-4 absolute left-3 top-3 text-[#738078]" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search dishes..."
              className="w-full pl-9 pr-3 py-2 rounded-xl border border-[#202923]/15 text-sm"
            />
          </div>
          <select
            aria-label="Filter by category"
            value={catFilter}
            onChange={(e) => setCatFilter(e.target.value)}
            className="px-3 py-2 rounded-xl border border-[#202923]/15 text-xs sm:text-sm bg-white"
          >
            <option value="all">All Categories</option>
            {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
          <select
            aria-label="Filter by dietary type"
            value={dietFilter}
            onChange={(e) => setDietFilter(e.target.value)}
            className="px-3 py-2 rounded-xl border border-[#202923]/15 text-xs sm:text-sm bg-white"
          >
            <option value="all">All Dietary</option>
            <option value="veg">Veg</option>
            <option value="non_veg">Non-Veg</option>
            <option value="egg">Egg</option>
          </select>
          <select
            aria-label="Filter by availability"
            value={availFilter}
            onChange={(e) => setAvailFilter(e.target.value)}
            className="px-3 py-2 rounded-xl border border-[#202923]/15 text-xs sm:text-sm bg-white"
          >
            <option value="all">All Status</option>
            <option value="available">Available</option>
            <option value="unavailable">Unavailable</option>
          </select>
          <select
            aria-label="Sort dishes"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as any)}
            className="px-3 py-2 rounded-xl border border-[#202923]/15 text-xs sm:text-sm bg-white"
          >
            <option value="name">Sort: Name</option>
            <option value="price_asc">Price: Low → High</option>
            <option value="price_desc">Price: High → Low</option>
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex rounded-xl border border-[#202923]/15 p-0.5 bg-[#F4EBDD]/40">
            <button
              onClick={() => setView("grid")}
              aria-label="Grid view"
              className={`p-2 rounded-lg ${view === "grid" ? "bg-[#123D32] text-[#F4EBDD]" : ""}`}
            >
              <Grid className="w-4 h-4" />
            </button>
            <button
              onClick={() => setView("list")}
              aria-label="List view"
              className={`p-2 rounded-lg ${view === "list" ? "bg-[#123D32] text-[#F4EBDD]" : ""}`}
            >
              <List className="w-4 h-4" />
            </button>
          </div>
          <Button variant="secondary" size="sm" onClick={() => setCatModalOpen(true)}>
            + Category
          </Button>
          <Button variant="primary" size="sm" onClick={openAddModal}>
            <Plus className="w-4 h-4" /> Add Dish
          </Button>
        </div>
      </Card>

      {missingPhotos > 0 && (
        <div className="px-4 py-2.5 rounded-xl bg-[#C18A50]/15 border border-[#C18A50]/30 text-xs font-medium text-[#202923] flex items-center justify-between">
          <span>
            <strong>{missingPhotos}</strong> dish{missingPhotos > 1 ? "es" : ""} do not have a photograph yet. Upload 1:1 photos for a richer Customer QR Menu.
          </span>
        </div>
      )}

      {filtered.length === 0 ? (
        <EmptyState
          icon={Utensils}
          title="No menu items match your filters"
          description="Add dishes or clear your search/category filters to view your restaurant menu."
        />
      ) : view === "grid" ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {filtered.map((m) => {
            const imgSrc = resolveMediaUrl(m.image_url);
            return (
              <Card key={m.id} className="overflow-hidden flex flex-col justify-between">
                <div>
                  {/* 1:1 Food Image */}
                  <div className="aspect-square w-full bg-[#F4EBDD]/70 relative overflow-hidden border-b border-[#202923]/10">
                    {imgSrc ? (
                      <img src={imgSrc} alt={m.name} className="w-full h-full object-cover" />
                    ) : (
                      <div className="w-full h-full flex flex-col items-center justify-center p-4 text-center">
                        <div className="w-12 h-12 rounded-2xl bg-[#123D32]/10 text-[#123D32] flex items-center justify-center mb-2">
                          <Camera className="w-6 h-6" />
                        </div>
                        <span className="text-xs font-semibold text-[#123D32]">No Photo</span>
                        <label className="mt-2 cursor-pointer inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-[#123D32] text-[#F4EBDD] text-[11px] font-semibold">
                          <Upload className="w-3 h-3" /> Upload Image
                          <input
                            type="file"
                            accept="image/jpeg,image/png,image/webp"
                            className="hidden"
                            onChange={(e) => {
                              const f = e.target.files?.[0];
                              if (f) handleQuickUpload(m.id, f);
                            }}
                          />
                        </label>
                      </div>
                    )}
                    <div className="absolute top-2.5 left-2.5">
                      <StatusBadge status={m.is_available ? "active" : "suspended"} />
                    </div>
                    <div className="absolute top-2.5 right-2.5 bg-white/95 p-1.5 rounded-lg shadow-sm">
                      <DietaryMark type={m.dietary_type} />
                    </div>
                  </div>

                  <div className="p-4 space-y-1.5">
                    <div className="text-[11px] font-semibold uppercase tracking-wide text-[#C18A50]">
                      {catMap[m.category_id] || "Menu"}
                    </div>
                    <div className="flex justify-between items-start gap-2">
                      <h3 className="font-bold text-base text-[#123D32] leading-snug">{m.name}</h3>
                      <span className="font-bold text-base text-[#123D32] shrink-0">₹{m.base_price.toFixed(0)}</span>
                    </div>
                    {m.name_assamese && (
                      <div className="text-xs text-[#738078] font-medium">{m.name_assamese}</div>
                    )}
                    {m.description && (
                      <p className="text-xs text-[#738078] line-clamp-2">{m.description}</p>
                    )}
                  </div>
                </div>

                <div className="px-4 pb-4 pt-2 border-t border-[#202923]/10 flex items-center justify-between gap-2">
                  <Button size="sm" variant="secondary" onClick={() => openEditModal(m)} className="flex-1">
                    <Edit2 className="w-3.5 h-3.5" /> Edit
                  </Button>
                  <Button size="sm" variant="ghost" onClick={() => handleDeleteItem(m)} aria-label={`Delete ${m.name}`}>
                    <Trash2 className="w-4 h-4 text-[#C74646]" />
                  </Button>
                </div>
              </Card>
            );
          })}
        </div>
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="bg-[#123D32] text-[#F4EBDD] text-left">
              <tr>
                <th className="p-3.5">Dish</th>
                <th className="p-3.5">Category</th>
                <th className="p-3.5">Dietary</th>
                <th className="p-3.5">Price</th>
                <th className="p-3.5">Status</th>
                <th className="p-3.5">Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((m) => {
                const imgSrc = resolveMediaUrl(m.image_url);
                return (
                  <tr key={m.id} className="border-b border-[#202923]/10">
                    <td className="p-3.5 flex items-center gap-3">
                      <div className="w-12 h-12 rounded-xl bg-[#F4EBDD] overflow-hidden shrink-0 flex items-center justify-center">
                        {imgSrc ? (
                          <img src={imgSrc} alt={m.name} className="w-full h-full object-cover" />
                        ) : (
                          <Camera className="w-4 h-4 text-[#738078]" />
                        )}
                      </div>
                      <div>
                        <div className="font-bold text-[#123D32]">{m.name}</div>
                        {m.name_assamese && <div className="text-xs text-[#C18A50]">{m.name_assamese}</div>}
                      </div>
                    </td>
                    <td className="p-3.5 text-xs font-medium">{catMap[m.category_id] || "—"}</td>
                    <td className="p-3.5"><DietaryMark type={m.dietary_type} /></td>
                    <td className="p-3.5 font-bold">₹{m.base_price.toFixed(2)}</td>
                    <td className="p-3.5"><StatusBadge status={m.is_available ? "active" : "suspended"} /></td>
                    <td className="p-3.5 flex items-center gap-2">
                      <Button size="sm" variant="secondary" onClick={() => openEditModal(m)}>Edit</Button>
                      <Button size="sm" variant="ghost" onClick={() => handleDeleteItem(m)}>
                        <Trash2 className="w-4 h-4 text-[#C74646]" />
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Card>
      )}

      {/* Add/Edit Dish Modal */}
      <Modal
        open={itemModalOpen}
        onClose={() => setItemModalOpen(false)}
        title={editingItem ? `Edit ${editingItem.name}` : "Add Menu Dish"}
        subtitle="Configure dish details, photography, dietary badge, and variants"
      >
        <form onSubmit={handleSaveItem} className="space-y-3.5">
          {uploadErr && (
            <div className="p-2.5 rounded-xl bg-[#C74646]/10 text-[#C74646] text-xs font-semibold">
              {uploadErr}
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Dish Name *</label>
              <input
                required
                value={formName}
                onChange={(e) => setFormName(e.target.value)}
                placeholder="e.g. Khorika Pork Roast"
                className="w-full px-3 py-2 rounded-xl border border-[#202923]/20 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Assamese / Local Name</label>
              <input
                value={formAssamese}
                onChange={(e) => setFormAssamese(e.target.value)}
                placeholder="খৰিকা গাহৰি"
                className="w-full px-3 py-2 rounded-xl border border-[#202923]/20 text-sm"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold mb-1">Category *</label>
              <select
                required
                value={formCat}
                onChange={(e) => setFormCat(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-[#202923]/20 text-sm bg-white"
              >
                {categories.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Price (₹) *</label>
              <input
                type="number"
                step="0.01"
                min="0"
                required
                value={formPrice}
                onChange={(e) => setFormPrice(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-[#202923]/20 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold mb-1">Dietary Type</label>
              <select
                value={formDiet}
                onChange={(e) => setFormDiet(e.target.value as any)}
                className="w-full px-3 py-2 rounded-xl border border-[#202923]/20 text-sm bg-white"
              >
                <option value="veg">Veg</option>
                <option value="non_veg">Non-Veg</option>
                <option value="egg">Egg</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold mb-1">Description</label>
            <textarea
              rows={2}
              value={formDesc}
              onChange={(e) => setFormDesc(e.target.value)}
              placeholder="Traditional Assamese smoked preparation..."
              className="w-full px-3 py-2 rounded-xl border border-[#202923]/20 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold mb-1">Food Photograph (JPEG/PNG/WebP, max 2MB)</label>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => {
                const f = e.target.files?.[0] || null;
                setFormFile(f);
                setUploadErr(f ? validateFile(f) : null);
              }}
              className="w-full text-xs file:mr-3 file:py-2 file:px-3 file:rounded-xl file:border-0 file:bg-[#123D32] file:text-[#F4EBDD] file:font-semibold"
            />
          </div>

          {editingItem && (
            <div className="flex items-center justify-between p-3 rounded-xl bg-[#F4EBDD]/60">
              <span className="text-xs font-semibold">Available for ordering</span>
              <input
                type="checkbox"
                checked={formAvail}
                onChange={(e) => setFormAvail(e.target.checked)}
                className="w-4 h-4 accent-[#123D32]"
              />
            </div>
          )}

          {editingItem && (
            <div className="pt-2 border-t border-[#202923]/10 space-y-2">
              <div className="text-xs font-bold text-[#123D32]">Variants ({editingItem.variants?.length || 0})</div>
              <div className="flex gap-2">
                <input
                  value={varName}
                  onChange={(e) => setVarName(e.target.value)}
                  placeholder="Variant (e.g. Full Plate)"
                  className="flex-1 px-2.5 py-1.5 rounded-xl border border-[#202923]/20 text-xs"
                />
                <input
                  type="number"
                  value={varDelta}
                  onChange={(e) => setVarDelta(e.target.value)}
                  placeholder="+₹"
                  className="w-20 px-2.5 py-1.5 rounded-xl border border-[#202923]/20 text-xs"
                />
                <Button type="button" size="sm" variant="accent" onClick={handleAddVariant}>Add</Button>
              </div>
            </div>
          )}

          <Button type="submit" disabled={saving} className="w-full">
            {saving ? "Saving..." : editingItem ? "Save Changes" : "Create Dish"}
          </Button>
        </form>
      </Modal>

      {/* Add Category Modal */}
      <Modal
        open={catModalOpen}
        onClose={() => setCatModalOpen(false)}
        title="Add Menu Category"
      >
        <form onSubmit={handleSaveCategory} className="space-y-3">
          <div>
            <label className="block text-xs font-semibold mb-1">Category Name *</label>
            <input
              required
              value={catName}
              onChange={(e) => setCatName(e.target.value)}
              placeholder="e.g. Assamese Thali"
              className="w-full px-3 py-2 rounded-xl border border-[#202923]/20 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold mb-1">Assamese Name</label>
            <input
              value={catAssamese}
              onChange={(e) => setCatAssamese(e.target.value)}
              placeholder="অসমীয়া থালি"
              className="w-full px-3 py-2 rounded-xl border border-[#202923]/20 text-sm"
            />
          </div>
          <Button type="submit" className="w-full">Create Category</Button>
        </form>
      </Modal>
    </div>
  );
}

