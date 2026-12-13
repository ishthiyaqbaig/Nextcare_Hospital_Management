import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ChefHat, ClipboardCheck, Download, Plus, Truck, Utensils } from "lucide-react";

import {
  ConfirmDialog,
  EmptyState,
  ErrorState,
  LoadingState,
} from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { V4PortalMeta } from "@/features/iam/portals";

import {
  confirmMealDelivery,
  createDietCategory,
  discontinueDietOrder,
  dispatchMealAllocation,
  extractDietaryError,
  fetchDietaryOverview,
  fetchDietaryProfiles,
  fetchDietCategories,
  fetchDietOrders,
  fetchFoodWastage,
  fetchKitchenBatches,
  fetchMealAllocations,
  fetchMealSchedules,
  fetchMenuItems,
  fetchQualityInspections,
  getDietaryCsvUrl,
  recordQualityInspection,
  transitionKitchenBatch,
} from "./api";
import type {
  DietaryDashboardSummary,
  DietCategory,
  DietOrder,
  FoodQualityInspection,
  FoodWastageRecord,
  KitchenBatch,
  MealAllocation,
  MealSchedule,
  MenuItem,
  PatientDietaryProfile,
} from "./types";

type DietarySubTab = "overview" | "orders" | "kitchen" | "delivery" | "wastage";

const INPUT_CLASS =
  "w-full rounded-xl border border-line bg-surface px-3 py-2 text-sm text-ink outline-none focus:border-teal";

function statusTone(status: string): "ok" | "warn" | "error" | "neutral" {
  if (["active", "ready", "pass", "delivered", "completed"].includes(status)) return "ok";
  if (["preparing", "quality_check", "planned", "allocated", "dispatched", "hold"].includes(status)) {
    return "warn";
  }
  if (["rejected", "fail", "cancelled", "discontinued", "refused", "undelivered"].includes(status)) {
    return "error";
  }
  return "neutral";
}

export function DietaryWorkspace({ portal }: { portal: V4PortalMeta }) {
  const [subTab, setSubTab] = useState<DietarySubTab>("overview");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const [overview, setOverview] = useState<DietaryDashboardSummary | null>(null);
  const [categories, setCategories] = useState<DietCategory[]>([]);
  const [profiles, setProfiles] = useState<PatientDietaryProfile[]>([]);
  const [orders, setOrders] = useState<DietOrder[]>([]);
  const [schedules, setSchedules] = useState<MealSchedule[]>([]);
  const [menuItems, setMenuItems] = useState<MenuItem[]>([]);
  const [batches, setBatches] = useState<KitchenBatch[]>([]);
  const [inspections, setInspections] = useState<FoodQualityInspection[]>([]);
  const [allocations, setAllocations] = useState<MealAllocation[]>([]);
  const [wastage, setWastage] = useState<FoodWastageRecord[]>([]);

  const [catCode, setCatCode] = useState("");
  const [catName, setCatName] = useState("");
  const [search, setSearch] = useState("");
  const [pendingStopOrderId, setPendingStopOrderId] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, cats, profs, ords, scheds, items, batchList, inspList, allocList, wstList] =
        await Promise.all([
          fetchDietaryOverview(),
          fetchDietCategories(),
          fetchDietaryProfiles(),
          fetchDietOrders(),
          fetchMealSchedules(),
          fetchMenuItems(),
          fetchKitchenBatches(),
          fetchQualityInspections(),
          fetchMealAllocations(),
          fetchFoodWastage(),
        ]);
      setOverview(ov);
      setCategories(cats);
      setProfiles(profs);
      setOrders(ords);
      setSchedules(scheds);
      setMenuItems(items);
      setBatches(batchList);
      setInspections(inspList);
      setAllocations(allocList);
      setWastage(wstList);
    } catch (err) {
      setError(extractDietaryError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleCreateCategory = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await createDietCategory({ code: catCode, name: catName });
      setCatCode("");
      setCatName("");
      setFeedback("Diet category added.");
      await loadAll();
    } catch (err) {
      setError(extractDietaryError(err));
    }
  };

  const filteredOrders = orders.filter((o) => {
    const q = search.trim().toLowerCase();
    if (!q) return true;
    return (
      o.order_number.toLowerCase().includes(q) ||
      o.patient_uhid.toLowerCase().includes(q) ||
      o.patient_name.toLowerCase().includes(q) ||
      o.ward_label.toLowerCase().includes(q)
    );
  });

  if (loading && !overview) {
    return <LoadingState message="Loading Dietary & Kitchen Management (FR-DIE)..." />;
  }

  return (
    <div className="space-y-4">
      <Card className="v4-hero text-white" style={{ background: portal.accent }}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-xs uppercase tracking-wider opacity-85">
              FR-DIE • Dietary & Kitchen Management
            </div>
            <h2 className="mt-1 text-xl font-semibold">
              Clinical Nutrition, Kitchen Production & Meal Delivery
            </h2>
          </div>
          <div className="flex flex-wrap gap-2">
            {(
              [
                ["overview", "Dashboard"],
                ["orders", "Diet Orders & Profiles"],
                ["kitchen", "Kitchen & Quality"],
                ["delivery", "Meal Dispatch & Delivery"],
                ["wastage", "Wastage & Reports"],
              ] as const
            ).map(([key, label]) => (
              <Button
                key={key}
                type="button"
                variant={subTab === key ? "default" : "secondary"}
                className="px-3 py-1.5 text-xs"
                onClick={() => setSubTab(key)}
              >
                {label}
              </Button>
            ))}
          </div>
        </div>
      </Card>

      {error ? <ErrorState message={error} onRetry={() => void loadAll()} /> : null}
      {feedback ? (
        <Card className="border-emerald-200 bg-emerald-50 text-sm text-emerald-900">
          {feedback}
        </Card>
      ) : null}

      {subTab === "overview" && overview ? (
        <div className="grid gap-4 md:grid-cols-4">
          <Card>
            <div className="text-xs text-muted">Active Diet Orders (NPO)</div>
            <div className="mt-1 text-2xl font-bold text-ink">
              {overview.active_diet_orders} ({overview.npo_orders} NPO)
            </div>
          </Card>
          <Card>
            <div className="text-xs text-muted">Meals Allocated / Dispatched</div>
            <div className="mt-1 text-2xl font-bold text-ink">
              {overview.meals_allocated} / {overview.meals_dispatched}
            </div>
          </Card>
          <Card>
            <div className="text-xs text-muted">Meals Delivered (Exceptions)</div>
            <div className="mt-1 text-2xl font-bold text-ink">
              {overview.meals_delivered} ({overview.meals_exceptions})
            </div>
          </Card>
          <Card>
            <div className="text-xs text-muted">Batches Preparing / Ready</div>
            <div className="mt-1 text-2xl font-bold text-ink">
              {overview.batches_preparing} / {overview.batches_ready}
            </div>
          </Card>
        </div>
      ) : null}

      {subTab === "orders" ? (
        <div className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold">
                <Plus className="h-4 w-4 text-teal" /> Add Diet Category ({categories.length})
              </h3>
              <form onSubmit={handleCreateCategory} className="grid gap-2 sm:grid-cols-2">
                <input className={INPUT_CLASS} placeholder="Code (e.g. RENAL)" value={catCode} onChange={(e) => setCatCode(e.target.value)} required />
                <input className={INPUT_CLASS} placeholder="Category Name" value={catName} onChange={(e) => setCatName(e.target.value)} required />
                <div className="sm:col-span-2">
                  <Button type="submit">Add Diet Category</Button>
                </div>
              </form>
            </Card>
            <Card>
              <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold">
                <Utensils className="h-4 w-4 text-teal" /> Patient Dietary Profiles ({profiles.length})
              </h3>
              <ul className="space-y-1 text-xs">
                {profiles.slice(0, 6).map((p) => (
                  <li key={p.id} className="flex justify-between border-b border-line/40 py-1">
                    <span>{p.patient_name} ({p.patient_uhid}) — {p.ward_label}</span>
                    <span className="text-rose-600">
                      {p.food_allergies.length ? `Allergies: ${p.food_allergies.join(", ")}` : "No allergies"}
                    </span>
                  </li>
                ))}
              </ul>
            </Card>
          </div>

          <Card>
            <div className="mb-3 flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold">Clinical Diet Orders</h3>
              <input
                className="w-64 rounded-xl border border-line bg-surface px-3 py-1.5 text-sm"
                placeholder="Search order, UHID, ward..."
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
            {filteredOrders.length === 0 ? (
              <EmptyState title="No diet orders" description="No clinical diet orders match the current filter." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-line text-xs text-muted">
                      <th className="py-2 pr-3">Order #</th>
                      <th className="py-2 pr-3">Patient</th>
                      <th className="py-2 pr-3">Ward / Bed</th>
                      <th className="py-2 pr-3">Diet Category</th>
                      <th className="py-2 pr-3">Status</th>
                      <th className="py-2">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredOrders.map((o) => (
                      <tr key={o.id} className="border-b border-line/60">
                        <td className="py-2 pr-3 font-mono text-xs">{o.order_number}</td>
                        <td className="py-2 pr-3">{o.patient_name} ({o.patient_uhid})</td>
                        <td className="py-2 pr-3">{o.ward_label} / {o.bed_label}</td>
                        <td className="py-2 pr-3">
                          {o.diet_category_name} {o.is_npo ? <StatusBadge label="NPO" tone="error" /> : null}
                        </td>
                        <td className="py-2 pr-3">
                          <StatusBadge label={o.status} tone={statusTone(o.status)} />
                        </td>
                        <td className="py-2">
                          {o.status === "active" ? (
                            <Button type="button" variant="danger" className="px-2 py-1 text-xs" onClick={() => setPendingStopOrderId(o.id)}>
                              Discontinue
                            </Button>
                          ) : null}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      ) : null}

      {subTab === "kitchen" ? (
        <div className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold">
                <ChefHat className="h-4 w-4 text-teal" /> Kitchen Preparation Batches ({batches.length})
              </h3>
              {batches.length === 0 ? (
                <EmptyState title="No batches" description="No kitchen preparation batches scheduled." />
              ) : (
                <ul className="space-y-2 text-sm">
                  {batches.map((b) => (
                    <li key={b.id} className="flex flex-wrap items-center justify-between gap-2 border-b border-line/60 pb-2">
                      <div>
                        <div className="font-medium">{b.batch_number} — {b.menu_item_name}</div>
                        <div className="text-xs text-muted">{b.diet_category_name} • {b.meal_slot} • Qty {b.quantity_required}</div>
                      </div>
                      <div className="flex items-center gap-2">
                        <StatusBadge label={b.status} tone={statusTone(b.status)} />
                        {b.status === "pending" ? (
                          <Button type="button" className="px-2 py-1 text-xs" onClick={() => void transitionKitchenBatch(b.id, "preparing").then(loadAll)}>
                            Start
                          </Button>
                        ) : null}
                        {b.status === "preparing" ? (
                          <Button type="button" className="px-2 py-1 text-xs" onClick={() => void transitionKitchenBatch(b.id, "quality_check").then(loadAll)}>
                            To QC
                          </Button>
                        ) : null}
                        {b.status === "quality_check" ? (
                          <Button
                            type="button"
                            className="px-2 py-1 text-xs"
                            onClick={() =>
                              void recordQualityInspection({ batch: b.id, result: "pass", hygiene_ok: true }).then(loadAll)
                            }
                          >
                            Pass QC
                          </Button>
                        ) : null}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            <Card>
              <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold">
                <ClipboardCheck className="h-4 w-4 text-teal" /> Quality Inspections ({inspections.length}) • Menu ({menuItems.length}) • Schedules ({schedules.length})
              </h3>
              <ul className="space-y-1 text-xs">
                {inspections.map((ins) => (
                  <li key={ins.id} className="flex justify-between border-b border-line/40 py-1">
                    <span>{ins.inspection_number} ({ins.batch_number}) • {ins.temperature_celsius ?? "—"}°C</span>
                    <StatusBadge label={ins.result} tone={statusTone(ins.result)} />
                  </li>
                ))}
              </ul>
            </Card>
          </div>
        </div>
      ) : null}

      {subTab === "delivery" ? (
        <Card>
          <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold">
            <Truck className="h-4 w-4 text-teal" /> Meal Tray Allocations & Ward Delivery ({allocations.length})
          </h3>
          {allocations.length === 0 ? (
            <EmptyState title="No meal allocations" description="No patient meal trays allocated yet." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-line text-xs text-muted">
                    <th className="py-2 pr-3">Tray #</th>
                    <th className="py-2 pr-3">Patient</th>
                    <th className="py-2 pr-3">Ward / Bed</th>
                    <th className="py-2 pr-3">Menu Item</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {allocations.map((a) => (
                    <tr key={a.id} className="border-b border-line/60">
                      <td className="py-2 pr-3 font-mono text-xs">{a.tray_number}</td>
                      <td className="py-2 pr-3">{a.patient_name} ({a.patient_uhid})</td>
                      <td className="py-2 pr-3">{a.ward_label} / {a.bed_label}</td>
                      <td className="py-2 pr-3">{a.menu_item_name} ({a.meal_slot})</td>
                      <td className="py-2 pr-3">
                        <StatusBadge label={a.status} tone={statusTone(a.status)} />
                      </td>
                      <td className="flex gap-1 py-2">
                        {a.status === "allocated" ? (
                          <Button type="button" className="px-2 py-1 text-xs" onClick={() => void dispatchMealAllocation(a.id).then(loadAll)}>
                            Dispatch
                          </Button>
                        ) : null}
                        {a.status === "dispatched" ? (
                          <Button type="button" className="px-2 py-1 text-xs" onClick={() => void confirmMealDelivery(a.id, "Ward Nurse").then(loadAll)}>
                            Confirm Delivery
                          </Button>
                        ) : null}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      ) : null}

      {subTab === "wastage" ? (
        <Card>
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold">Food Wastage Records ({wastage.length})</h3>
            <a
              href={getDietaryCsvUrl()}
              className="inline-flex items-center gap-1 rounded-lg border border-line px-3 py-1.5 text-xs text-ink"
            >
              <Download className="h-3.5 w-3.5" /> Export Meals CSV
            </a>
          </div>
          {wastage.length === 0 ? (
            <EmptyState title="No wastage records" description="No food wastage logged." />
          ) : (
            <ul className="space-y-2 text-sm">
              {wastage.map((w) => (
                <li key={w.id} className="flex justify-between border-b border-line/60 pb-2">
                  <span>{w.wastage_number} — {w.menu_item_name} ({w.ward_label || "Kitchen"})</span>
                  <span>{w.quantity_wasted} {w.unit} • {w.reason}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      ) : null}

      {pendingStopOrderId ? (
        <ConfirmDialog
          open={Boolean(pendingStopOrderId)}
          title="Discontinue Diet Order"
          message="Discontinuing this clinical diet order cancels future un-dispatched meal trays for this order."
          confirmLabel="Discontinue Order"
          onCancel={() => setPendingStopOrderId(null)}
          onConfirm={() => {
            const id = pendingStopOrderId;
            setPendingStopOrderId(null);
            if (id) void discontinueDietOrder(id, "Discontinued by clinical staff").then(loadAll);
          }}
        />
      ) : null}
    </div>
  );
}
