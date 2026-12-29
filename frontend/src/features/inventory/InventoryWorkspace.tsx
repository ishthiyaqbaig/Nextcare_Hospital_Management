import "./inventoryDashboard.css";
import { useEffect, useMemo, useState, type FormEvent, type ReactNode } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { Card } from "@/components/ui/card";
import { apiRequestLive, apiUrl, type ApiErrorEnvelope } from "@/lib/api/client";
import {
  approveIssueRequest,
  cancelIssueRequest,
  rejectIssueRequest,
  createVerification,
  activateVerification,
  submitVerification,
  requestVerificationRecount,
  reviewVerification,
  type DepartmentIssueRequestRecord,
} from "./api";

type Overview = {
  as_of: string;
  currency: string;
  kpis: {
    stock_valuation_inr: string;
    active_items: number;
    low_stock_items: number;
    out_of_stock_items?: number;
    expiring_batches: number;
    expired_batches?: number;
    incomplete_cost_batches?: number;
  };
  stock_movement_trend: { date: string; movement_count: number }[];
  category_valuation: { category: string; value_inr: string }[];
  stock_health: Record<string, number>;
  expiry_distribution: Record<string, number>;
  action_queue: Record<string, number>;
};
type ValuationResponse = { total_stock_value_inr?: string; by_category?: Overview["category_valuation"] };
type AlertsResponse = { low_stock_items?: unknown[]; near_expiry_batches?: unknown[]; expired_batches?: unknown[]; quarantined_batches?: unknown[] };
type InventoryItemsResponse = { id: string }[];
type StoreOption = { id: string; store_code: string; name: string };
type CategoryOption = { id: string; code: string; name: string };
type MovementPreview = { id: string; movement_number: string; movement_type: string; quantity_delta: string; occurred_at: string };
type Tab = "Overview" | "Stock Requests" | "Transfers & Returns" | "Stock Verification" | "Stock Alerts" | "Reports";

const NAV_TABS: Tab[] = ["Overview", "Stock Requests", "Transfers & Returns", "Stock Verification", "Stock Alerts", "Reports"];
const COLORS = ["#0f766e", "#1d4ed8", "#7c3aed", "#d97706", "#dc2626"];
const readable = (value: string) => value.replaceAll("_", " ");

function endpointFor(tab: Tab) {
  return ({
    "Stock Requests": "/inventory/requests/?page_size=50",
    "Transfers & Returns": "/inventory/transfers/?page_size=50",
    "Stock Verification": "/inventory/verifications/?page_size=50",
    "Stock Alerts": "/inventory/alerts/",
    "Reports": "/inventory/movements/?page_size=50",
  } as Partial<Record<Tab, string>>)[tab];
}

function Section({ title, note, children }: { title: string; note?: string; children: ReactNode }) {
  return (
    <Card className="inv-chart min-w-0 space-y-3 p-5">
      <h3>{title}</h3>
      {note && <p className="text-xs text-muted-foreground">{note}</p>}
      {children}
    </Card>
  );
}

function EmptyChart({ message = "No activity recorded for this reporting scope." }: { message?: string }) {
  return <div className="inv-empty">{message}</div>;
}

export function InventoryWorkspace({ activeTab = "Overview" }: { activeTab?: string }) {
  const mappedTab: Tab = activeTab === "Stock" ? "Stock Requests" : activeTab === "Purchase orders" ? "Reports" : "Overview";
  const [tab, setTab] = useState<Tab>(mappedTab);
  const [draftPeriod, setDraftPeriod] = useState("30d");
  const [draftStore, setDraftStore] = useState("all");
  const [draftCategory, setDraftCategory] = useState("all");
  const [period, setPeriod] = useState("30d");
  const [store, setStore] = useState("all");
  const [category, setCategory] = useState("all");
  const [recordFilter, setRecordFilter] = useState("");
  const [overview, setOverview] = useState<Overview | null>(null);
  const [recentMovements, setRecentMovements] = useState<MovementPreview[]>([]);
  const [stores, setStores] = useState<StoreOption[]>([]);
  const [categories, setCategories] = useState<CategoryOption[]>([]);
  const [records, setRecords] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);

  const query = useMemo(
    () => `store=${encodeURIComponent(store)}&period=${period}&category=${encodeURIComponent(category)}`,
    [store, period, category],
  );

  useEffect(() => setTab(mappedTab), [activeTab]);

  useEffect(() => {
    const c = new AbortController();
    Promise.all([
      apiRequestLive<StoreOption[]>("/inventory/stores/?page_size=100", { signal: c.signal }).catch(() => ({ data: [] })),
      apiRequestLive<CategoryOption[]>("/inventory/categories/?page_size=100", { signal: c.signal }).catch(() => ({ data: [] })),
    ]).then(([s, cat]) => {
      if (c.signal.aborted) return;
      if (Array.isArray(s.data)) setStores(s.data);
      if (Array.isArray(cat.data)) setCategories(cat.data);
    });
    return () => c.abort();
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    setError("");
    setLoading(true);
    const run = async () => {
      try {
        if (tab === "Overview") {
          try {
            const [overviewResult, movResult] = await Promise.all([
              apiRequestLive<Overview>(`/inventory/overview/?${query}`, { signal: controller.signal }),
              apiRequestLive<MovementPreview[]>("/inventory/movements/?page_size=8", { signal: controller.signal }).catch(() => ({ data: [] })),
            ]);
            const overviewData = overviewResult.data;
            if (!overviewData?.kpis) throw new Error("Overview payload missing KPIs");
            if (Array.isArray(movResult.data)) setRecentMovements(movResult.data);
            if (!overviewData.stock_movement_trend?.length || !overviewData.category_valuation?.length) {
              try {
                const [movementResponse, valuationResponse] = await Promise.all([
                  apiRequestLive<{ occurred_at?: string; date?: string }[] | { results: { occurred_at?: string; date?: string }[] }>("/inventory/movements/?page_size=100", { signal: controller.signal }),
                  apiRequestLive<ValuationResponse>("/inventory/valuation/", { signal: controller.signal }),
                ]);
                const movementRows = Array.isArray(movementResponse.data) ? movementResponse.data : (movementResponse.data?.results || []);
                const grouped = movementRows.reduce<Record<string, number>>((acc, row) => {
                  const date = String(row.date || row.occurred_at || "").slice(0, 10);
                  if (date) acc[date] = (acc[date] || 0) + 1;
                  return acc;
                }, {});
                overviewData.stock_movement_trend = overviewData.stock_movement_trend?.length
                  ? overviewData.stock_movement_trend
                  : Object.entries(grouped).sort(([a], [b]) => a.localeCompare(b)).map(([date, movement_count]) => ({ date, movement_count }));
                overviewData.category_valuation = overviewData.category_valuation?.length
                  ? overviewData.category_valuation
                  : (valuationResponse.data?.by_category || []);
              } catch { /* retain authorized overview */ }
            }
            setOverview(overviewData);
          } catch {
            const [valuation, alerts, items] = await Promise.all([
              apiRequestLive<ValuationResponse>("/inventory/valuation/", { signal: controller.signal }),
              apiRequestLive<AlertsResponse>("/inventory/alerts/", { signal: controller.signal }),
              apiRequestLive<InventoryItemsResponse>("/inventory/items/?page_size=100", { signal: controller.signal }),
            ]);
            const alertData = alerts.data || {};
            setOverview({
              as_of: new Date().toISOString(),
              currency: "INR",
              kpis: {
                stock_valuation_inr: valuation.data?.total_stock_value_inr || "0.00",
                active_items: Array.isArray(items.data) ? items.data.length : 0,
                low_stock_items: alertData.low_stock_items?.length || 0,
                out_of_stock_items: 0,
                expiring_batches: alertData.near_expiry_batches?.length || 0,
                expired_batches: alertData.expired_batches?.length || 0,
              },
              stock_movement_trend: [],
              category_valuation: valuation.data?.by_category || [],
              stock_health: {},
              expiry_distribution: { expired: alertData.expired_batches?.length || 0, "0_30_days": alertData.near_expiry_batches?.length || 0 },
              action_queue: {
                pending_stock_requests: 0,
                transfers_awaiting_receipt: 0,
                adjustments_awaiting_approval: 0,
                quarantined_batches: alertData.quarantined_batches?.length || 0,
              },
            });
          }
        } else {
          const endpoint = endpointFor(tab);
          if (endpoint) {
            const response = (await apiRequestLive<unknown>(`${endpoint}${endpoint.includes("?") ? "&" : "?"}${recordFilter}`, { signal: controller.signal })).data;
            const list = (value: unknown) => (Array.isArray(value) ? value : (value && typeof value === "object" && Array.isArray((value as { results?: unknown[] }).results) ? (value as { results: unknown[] }).results : value));
            if (tab === "Stock Requests" && Array.isArray(list(response)) && list(response).length === 0) {
              const items = (await apiRequestLive<unknown>("/inventory/items/?page_size=50", { signal: controller.signal })).data;
              setRecords(list(items) || response);
            } else {
              setRecords(response);
            }
          }
        }
      } catch (e) {
        if (!controller.signal.aborted) {
          setError(((e as ApiErrorEnvelope)?.error?.message) || "Inventory data could not be loaded.");
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    };
    void run();
    return () => controller.abort();
  }, [tab, query, refresh, recordFilter]);

  const drill = (next: Tab, filter = "") => {
    setRecordFilter(filter);
    setTab(next);
  };

  const applyOverviewFilters = (e: FormEvent) => {
    e.preventDefault();
    setStore(draftStore);
    setCategory(draftCategory);
    setPeriod(draftPeriod);
  };

  const clearOverviewFilters = () => {
    setDraftStore("all");
    setDraftCategory("all");
    setDraftPeriod("30d");
    setStore("all");
    setCategory("all");
    setPeriod("30d");
  };

  const stockHealthRows = useMemo(
    () => Object.entries(overview?.stock_health || {}).map(([name, value]) => ({ name: readable(name), value })),
    [overview],
  );
  const expiryRows = useMemo(
    () => Object.entries(overview?.expiry_distribution || {}).map(([name, value]) => ({ name: readable(name), value })),
    [overview],
  );
  const valuationRows = useMemo(
    () => (overview?.category_valuation || []).map((row) => ({ name: row.category, value: Number(row.value_inr) || 0 })),
    [overview],
  );

  const priorityRows: { label: string; count: number | undefined; target: Tab; filter?: string }[] = [
    { label: "Out-of-stock items", count: overview?.kpis?.out_of_stock_items ?? overview?.stock_health?.out_of_stock, target: "Stock Alerts" },
    { label: "Low-stock items", count: overview?.kpis?.low_stock_items, target: "Stock Alerts", filter: "status=low_stock" },
    { label: "Expired batches", count: overview?.kpis?.expired_batches ?? overview?.expiry_distribution?.expired, target: "Stock Alerts" },
    { label: "Expiring batches (0–30 days)", count: overview?.kpis?.expiring_batches, target: "Stock Alerts", filter: "expiry_window_days=30" },
    { label: "Quarantined batches", count: overview?.action_queue?.quarantined_batches, target: "Stock Alerts" },
    { label: "Pending departmental requests", count: overview?.action_queue?.pending_stock_requests, target: "Stock Requests" },
    { label: "Transfers awaiting receipt", count: overview?.action_queue?.transfers_awaiting_receipt, target: "Transfers & Returns" },
    { label: "Pending stock verification", count: overview?.action_queue?.pending_verifications, target: "Stock Verification" },
    { label: "Adjustments awaiting approval", count: overview?.action_queue?.adjustments_awaiting_approval, target: "Stock Verification" },
  ];

  return (
    <section className="inv-workspace" aria-label="Inventory management">
      <nav aria-label="Inventory sections" className="flex flex-wrap gap-2">
        {NAV_TABS.map((item) => {
          const active = tab === item;
          return (
            <button
              key={item}
              type="button"
              aria-current={active ? "page" : undefined}
              onClick={() => { setRecordFilter(""); setTab(item); }}
              className={`rounded-lg border px-4 py-2 text-sm font-medium focus-visible:ring-2 ${active ? "bg-teal-700 text-white" : "bg-background text-foreground hover:bg-accent"}`}
            >
              {item}
            </button>
          );
        })}
      </nav>

      {tab === "Overview" && (
        <>
          <Card className="inv-scope space-y-4 p-5">
            <div className="inv-heading">
              <div>
                <div className="inv-eyebrow">INVENTORY OVERVIEW</div>
                <h2>Inventory at a glance</h2>
                <p>Monitor stock valuation, FEFO batch expiry, replenishment alerts and store workflows across your authorized scope.</p>
              </div>
              <button type="button" className="inv-primary" onClick={() => drill("Stock Requests")}>
                Open operational workflows
              </button>
            </div>
            <form onSubmit={applyOverviewFilters} className="flex flex-wrap items-end gap-3 pt-1">
              <label className="grid gap-1">
                Store
                <select aria-label="Store" value={draftStore} onChange={(e) => setDraftStore(e.target.value)}>
                  <option value="all">All authorized stores</option>
                  {stores.map((s) => (
                    <option key={s.id} value={s.id}>{s.store_code} — {s.name}</option>
                  ))}
                </select>
              </label>
              <label className="grid gap-1">
                Category
                <select aria-label="Category" value={draftCategory} onChange={(e) => setDraftCategory(e.target.value)}>
                  <option value="all">All categories</option>
                  {categories.map((c) => (
                    <option key={c.id} value={c.name}>{c.code} — {c.name}</option>
                  ))}
                </select>
              </label>
              <label className="grid gap-1">
                Reporting period
                <select aria-label="Period" value={draftPeriod} onChange={(e) => setDraftPeriod(e.target.value)}>
                  <option value="7d">Last 7 days</option>
                  <option value="30d">Last 30 days</option>
                  <option value="90d">Last 90 days</option>
                  <option value="365d">Current year (365d)</option>
                </select>
              </label>
              <button type="submit" className="inv-primary">Apply</button>
              <button type="button" className="inv-secondary" onClick={clearOverviewFilters}>Clear</button>
              <button type="button" className="inv-secondary" disabled={loading} onClick={() => setRefresh((x) => x + 1)}>Refresh</button>
            </form>
            <p className="text-xs text-muted-foreground">
              Applied scope: {store === "all" ? "All authorized stores" : stores.find((s) => s.id === store)?.name || store} · {category === "all" ? "All categories" : category} · Period {period} · Asia/Kolkata
            </p>
          </Card>

          {loading ? (
            <Card className="p-6" role="status">Loading live inventory analytics…</Card>
          ) : error ? (
            <Card className="inv-error" role="alert">
              {error.includes("no active inventory store assignments")
                ? "Inventory analytics are restricted until this account is assigned to an authorized store."
                : error}
              <button type="button" className="ml-3 underline" onClick={() => setRefresh((x) => x + 1)}>Retry</button>
            </Card>
          ) : overview && (
            <>
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <Card className="inv-metric p-5">
                  <button type="button" className="w-full text-left" onClick={() => drill("Reports")}>
                    <span className="text-sm text-muted-foreground">Stock valuation</span>
                    <strong className="mt-2 block text-3xl">₹{overview.kpis.stock_valuation_inr}</strong>
                    <span className="mt-2 inline-block text-xs underline">View valuation report</span>
                  </button>
                  {Boolean(overview.kpis.incomplete_cost_batches) && (
                    <p className="mt-2 text-xs text-muted-foreground">{overview.kpis.incomplete_cost_batches} batches missing unit cost</p>
                  )}
                </Card>
                <Card className="inv-metric p-5">
                  <button type="button" className="w-full text-left" onClick={() => drill("Stock Requests")}>
                    <span className="text-sm text-muted-foreground">Active items</span>
                    <strong className="mt-2 block text-3xl">{overview.kpis.active_items}</strong>
                    <span className="mt-2 inline-block text-xs underline">Manage items & requests</span>
                  </button>
                </Card>
                <Card className="inv-metric p-5">
                  <button type="button" className="w-full text-left" onClick={() => drill("Stock Alerts", "status=low_stock")}>
                    <span className="text-sm text-muted-foreground">Low-stock items</span>
                    <strong className="mt-2 block text-3xl">{overview.kpis.low_stock_items}</strong>
                    <span className="mt-2 inline-block text-xs underline">View reorder alerts</span>
                  </button>
                  <button type="button" className="mt-2 block text-xs underline" onClick={() => drill("Stock Alerts")}>
                    Out-of-stock: {overview.kpis.out_of_stock_items ?? overview.stock_health?.out_of_stock ?? 0}
                  </button>
                </Card>
                <Card className="inv-metric p-5">
                  <button type="button" className="w-full text-left" onClick={() => drill("Stock Alerts", "expiry_window_days=30")}>
                    <span className="text-sm text-muted-foreground">Expiring batches</span>
                    <strong className="mt-2 block text-3xl">{overview.kpis.expiring_batches}</strong>
                    <span className="mt-2 inline-block text-xs underline">Inspect FEFO batches</span>
                  </button>
                  <button type="button" className="mt-2 block text-xs underline" onClick={() => drill("Stock Alerts")}>
                    Expired: {overview.kpis.expired_batches ?? overview.expiry_distribution?.expired ?? 0}
                  </button>
                </Card>
              </div>

              <div className="grid gap-4 xl:grid-cols-2">
                <Section title="Stock movement trend" note="Daily ledger movements across receipts, issues, transfers and returns.">
                  {overview.stock_movement_trend?.length ? (
                    <>
                      <ResponsiveContainer width="100%" height={240}>
                        <LineChart data={overview.stock_movement_trend}>
                          <CartesianGrid strokeDasharray="3 3" />
                          <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Legend />
                          <Line type="monotone" dataKey="movement_count" name="Movements" stroke="#0f766e" strokeWidth={2.5} dot={false} />
                        </LineChart>
                      </ResponsiveContainer>
                      <details>
                        <summary>View daily movement counts</summary>
                        <div className="mt-2 max-h-52 overflow-auto">
                          {overview.stock_movement_trend.map((r) => (
                            <button key={r.date} type="button" onClick={() => drill("Reports")} className="flex w-full justify-between border-t py-1.5 text-xs hover:bg-accent">
                              <span>{r.date}</span><strong>{r.movement_count}</strong>
                            </button>
                          ))}
                        </div>
                      </details>
                    </>
                  ) : <EmptyChart />}
                </Section>

                <Section title="Stock valuation by category (INR)" note="Canonical backend batch valuation (quantity on hand × unit cost).">
                  {valuationRows.length ? (
                    <>
                      <ResponsiveContainer width="100%" height={240}>
                        <BarChart data={valuationRows} layout="vertical">
                          <CartesianGrid strokeDasharray="3 3" />
                          <XAxis type="number" tick={{ fontSize: 11 }} />
                          <YAxis type="category" dataKey="name" width={120} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="value" name="Valuation (INR)" fill="#0f766e" onClick={() => drill("Reports")} />
                        </BarChart>
                      </ResponsiveContainer>
                      <details>
                        <summary>View category valuation breakdown</summary>
                        <ul className="mt-2 space-y-1">
                          {valuationRows.map((r) => (
                            <li key={r.name}>
                              <button type="button" onClick={() => drill("Reports")} className="flex w-full justify-between rounded p-1.5 text-xs hover:bg-accent">
                                <span>{r.name}</span><strong>₹{r.value.toFixed(2)}</strong>
                              </button>
                            </li>
                          ))}
                        </ul>
                      </details>
                    </>
                  ) : <EmptyChart />}
                </Section>

                <Section title="Stock availability distribution" note="Store-item availability compared against configured reorder levels.">
                  {stockHealthRows.length ? (
                    <>
                      <ResponsiveContainer width="100%" height={240}>
                        <PieChart>
                          <Pie data={stockHealthRows} dataKey="value" nameKey="name" innerRadius={52} outerRadius={82} paddingAngle={3} onClick={() => drill("Stock Alerts")}>
                            {stockHealthRows.map((row, idx) => <Cell key={row.name} fill={COLORS[idx % COLORS.length]} />)}
                          </Pie>
                          <Tooltip />
                          <Legend />
                        </PieChart>
                      </ResponsiveContainer>
                      <details>
                        <summary>View availability counts</summary>
                        <ul className="mt-2 space-y-1">
                          {stockHealthRows.map((r) => (
                            <li key={r.name}>
                              <button type="button" onClick={() => drill("Stock Alerts")} className="flex w-full justify-between rounded p-1.5 text-xs hover:bg-accent">
                                <span>{r.name}</span><strong>{r.value}</strong>
                              </button>
                            </li>
                          ))}
                        </ul>
                      </details>
                    </>
                  ) : <EmptyChart />}
                </Section>

                <Section title="Batch expiry distribution" note="Active stock batches grouped by days remaining to expiry (IST).">
                  {expiryRows.length ? (
                    <>
                      <ResponsiveContainer width="100%" height={240}>
                        <BarChart data={expiryRows}>
                          <CartesianGrid strokeDasharray="3 3" />
                          <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                          <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                          <Tooltip />
                          <Bar dataKey="value" name="Batches" fill="#1d4ed8" onClick={() => drill("Stock Alerts")} />
                        </BarChart>
                      </ResponsiveContainer>
                      <details>
                        <summary>View expiry bucket counts</summary>
                        <ul className="mt-2 space-y-1">
                          {expiryRows.map((r) => (
                            <li key={r.name}>
                              <button type="button" onClick={() => drill("Stock Alerts")} className="flex w-full justify-between rounded p-1.5 text-xs hover:bg-accent">
                                <span>{r.name}</span><strong>{r.value}</strong>
                              </button>
                            </li>
                          ))}
                        </ul>
                      </details>
                    </>
                  ) : <EmptyChart />}
                </Section>
              </div>

              <div className="grid gap-4 xl:grid-cols-2">
                <Card className="inv-panel p-5">
                  <h3 className="text-base font-semibold">Priority attention</h3>
                  <p className="mt-1 text-xs text-muted-foreground">Current outstanding inventory work and safety alerts across authorized stores.</p>
                  <div className="mt-3 space-y-2">
                    {priorityRows.map((item) => (
                      <button
                        key={item.label}
                        type="button"
                        onClick={() => drill(item.target, item.filter || "")}
                        className="flex w-full items-center justify-between gap-3 rounded-lg border border-line p-3 text-left transition hover:bg-accent"
                      >
                        <span className="text-sm font-medium">{item.label}</span>
                        <strong className="text-sm">{item.count !== undefined ? item.count : "Unavailable"}</strong>
                      </button>
                    ))}
                  </div>
                </Card>

                <Card className="inv-panel p-5">
                  <h3 className="text-base font-semibold">Recent stock activity</h3>
                  <p className="mt-1 text-xs text-muted-foreground">Latest immutable ledger postings in your authorized store scope.</p>
                  {recentMovements.length ? (
                    <ul className="mt-3 max-h-96 space-y-2 overflow-auto">
                      {recentMovements.map((mov) => (
                        <li key={mov.id}>
                          <button
                            type="button"
                            onClick={() => drill("Reports")}
                            className="w-full rounded-lg border border-line p-3 text-left transition hover:bg-accent"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-semibold">{mov.movement_number}</span>
                              <span className="inv-status inv-status-info">{readable(mov.movement_type)}</span>
                            </div>
                            <div className="mt-1 flex items-center justify-between text-xs text-muted-foreground">
                              <span>Qty delta: {mov.quantity_delta}</span>
                              <time dateTime={mov.occurred_at}>
                                {new Date(mov.occurred_at).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" })} IST
                              </time>
                            </div>
                          </button>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <div className="inv-empty mt-4">No recent stock movements in this authorized scope.</div>
                  )}
                </Card>
              </div>
            </>
          )}
        </>
      )}

      {activeTab === "Purchase orders" ? (
        <PurchaseOrdersPanel />
      ) : tab !== "Overview" && (
        <div className="grid gap-5 xl:grid-cols-[1.45fr_1fr]">
          <Card className="inv-panel min-h-[28rem] space-y-4 p-6">
            <div className="inv-heading">
              <div>
                <div className="inv-eyebrow">INVENTORY OPERATIONS</div>
                <h2>{tab}</h2>
                <p>Review authorized records and process controlled workflows. All balances reconcile with the immutable ledger.</p>
              </div>
              <button type="button" className="inv-secondary" onClick={() => setRefresh((x) => x + 1)}>Refresh</button>
            </div>
            {tab === "Reports" ? (
              <ReportsPanel />
            ) : loading ? (
              <div role="status" className="inv-empty">Loading authorized records…</div>
            ) : error ? (
              <p role="alert" className="inv-error">
                {error.includes("no active inventory store assignments")
                  ? "Inventory records are unavailable until an administrator assigns this account to an authorized store."
                  : error}
              </p>
            ) : (
              <Data value={records} />
            )}
          </Card>
          <OperationPanel tab={tab} onSuccess={() => setRefresh((x) => x + 1)} />
        </div>
      )}
    </section>
  );
}

function Data({ value }: { value: unknown }) {
  if (value == null) return <div className="inv-empty">Loading authorized records…</div>;
  if (Array.isArray(value) && value.length === 0) {
    return <div className="inv-empty">No authorized records are available for the current scope.</div>;
  }
  if (Array.isArray(value)) {
    return (
      <div className="inv-table-panel">
        <div className="inv-table-scroll">
          <table>
            <thead>
              <tr>
                <th>Record</th>
                <th>Details</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              {value.map((record, index) => {
                const item = record as Record<string, unknown>;
                const title = String(item.item_name || item.request_number || item.transfer_number || item.verification_number || item.adjustment_number || item.movement_number || item.store_code || item.name || `Record ${index + 1}`);
                const subtitle = String(item.item_code || item.batch_number || item.movement_type || item.verification_type || "");
                const status = String(item.status || item.movement_type || "active");
                const tone = ["completed", "approved", "verified", "issued", "available"].includes(status)
                  ? "inv-status-ok"
                  : ["submitted", "pending_approval", "dispatched", "partially_received", "recount_required"].includes(status)
                    ? "inv-status-warn"
                    : "";
                return (
                  <tr key={String(item.id || index)}>
                    <td>
                      <span className="block font-semibold">{title}</span>
                      {subtitle && <span className="text-xs text-muted-foreground">{subtitle}</span>}
                    </td>
                    <td>
                      <details>
                        <summary className="cursor-pointer text-xs text-teal-700 underline">Inspect fields</summary>
                        <dl className="mt-2 grid gap-2 text-xs sm:grid-cols-2">
                          {Object.entries(item).filter(([k]) => k !== "id").map(([k, entry]) => (
                            <div key={k}>
                              <dt className="font-semibold uppercase text-muted-foreground">{k.replaceAll("_", " ")}</dt>
                              <dd className="break-words">{entry == null ? "—" : typeof entry === "object" ? JSON.stringify(entry) : String(entry)}</dd>
                            </div>
                          ))}
                        </dl>
                      </details>
                    </td>
                    <td><span className={`inv-status ${tone}`}>{readable(status)}</span></td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    );
  }
  if (typeof value === "object" && value) {
    return (
      <div className="grid gap-3 sm:grid-cols-2">
        {Object.entries(value as Record<string, unknown>).map(([key, entry]) => (
          <div key={key} className="rounded-xl border border-line bg-background p-4">
            <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{key.replaceAll("_", " ")}</p>
            {Array.isArray(entry) ? (
              <p className="mt-2 text-2xl font-semibold">{entry.length}<span className="ml-2 text-sm font-normal text-muted-foreground">records</span></p>
            ) : (
              <p className="mt-2 break-words text-sm">{entry == null ? "—" : typeof entry === "object" ? JSON.stringify(entry) : String(entry)}</p>
            )}
          </div>
        ))}
      </div>
    );
  }
  return <p className="rounded-xl border border-line bg-background p-4 text-sm">{String(value)}</p>;
}

type Operation = { label: string; endpoint: string; method?: "POST" | "PATCH"; fields: { name: string; label: string; required?: boolean }[] };
const operations: Record<Exclude<Tab, "Overview">, Operation[]> = {
  "Stock Requests": [
    { label: "Save category", endpoint: "/inventory/categories/", fields: [{ name: "code", label: "Category code", required: true }, { name: "name", label: "Category name", required: true }, { name: "description", label: "Description" }] },
    { label: "Save store", endpoint: "/inventory/stores/", fields: [{ name: "store_code", label: "Store code", required: true }, { name: "name", label: "Store name", required: true }, { name: "store_type", label: "Store type", required: true }, { name: "location_description", label: "Location" }] },
    { label: "Save inventory item", endpoint: "/inventory/items/", fields: [{ name: "item_code", label: "Item code", required: true }, { name: "item_name", label: "Item name", required: true }, { name: "category", label: "Category", required: true }, { name: "unit_of_measure", label: "Unit of measure", required: true }, { name: "reorder_level", label: "Reorder level", required: true }] },
    { label: "Record opening stock", endpoint: "/inventory/opening-stock/", fields: [{ name: "store_id", label: "Store", required: true }, { name: "inventory_item_id", label: "Item", required: true }, { name: "batch_number", label: "Batch number" }, { name: "expiry_date", label: "Expiry date (YYYY-MM-DD)" }, { name: "unit_cost", label: "Unit cost (INR)", required: true }, { name: "quantity", label: "Opening quantity", required: true }, { name: "reason", label: "Reason" }] },
    { label: "Record stock receipt", endpoint: "/inventory/receipts/", fields: [{ name: "store_id", label: "Store", required: true }, { name: "inventory_item_id", label: "Item", required: true }, { name: "batch_number", label: "Batch number" }, { name: "expiry_date", label: "Expiry date (YYYY-MM-DD)" }, { name: "unit_cost", label: "Unit cost (INR)", required: true }, { name: "quantity", label: "Received quantity", required: true }, { name: "vendor_reference", label: "Vendor reference" }, { name: "grn_reference", label: "GRN reference" }, { name: "reason", label: "Reason" }] },
    { label: "Assign / modify store staff", endpoint: "/inventory/stores/{store_id}/assignments/", fields: [{ name: "store_id", label: "Store", required: true }, { name: "user_id", label: "Staff member", required: true }, { name: "can_view", label: "Can view (true/false)" }, { name: "can_transact", label: "Can transact (true/false)" }, { name: "can_approve_adjustment", label: "Can approve adjustments (true/false)" }, { name: "notes", label: "Assignment notes" }] },
    { label: "Revoke store staff", endpoint: "/inventory/store-assignments/{assignment_id}/revoke/", fields: [{ name: "assignment_id", label: "Active store assignment", required: true }] },
    { label: "Create departmental request", endpoint: "/inventory/requests/", fields: [{ name: "store_id", label: "Store", required: true }, { name: "requesting_department_id", label: "Department", required: true }, { name: "inventory_item_id", label: "Item", required: true }, { name: "requested_quantity", label: "Quantity", required: true }, { name: "justification", label: "Justification" }] },
    { label: "Approve request", endpoint: "typed:request-approve", fields: [{ name: "issue_request_id", label: "Request", required: true }, { name: "note", label: "Decision note" }] },
    { label: "Reject request", endpoint: "typed:request-reject", fields: [{ name: "issue_request_id", label: "Request", required: true }, { name: "reason", label: "Rejection reason", required: true }] },
    { label: "Cancel request", endpoint: "typed:request-cancel", fields: [{ name: "issue_request_id", label: "Request", required: true }, { name: "reason", label: "Cancellation reason" }] },
    { label: "Issue request", endpoint: "/inventory/issues/", fields: [{ name: "issue_request_id", label: "Request", required: true }, { name: "store_id", label: "Store", required: true }, { name: "inventory_item_id", label: "Item", required: true }, { name: "quantity", label: "Quantity", required: true }, { name: "stock_batch_id", label: "Batch (optional)" }] },
    { label: "Release reservation", endpoint: "/inventory/reservations/{reservation_id}/release/", fields: [{ name: "reservation_id", label: "Reservation UUID", required: true }, { name: "reason", label: "Release reason" }] },
    { label: "Create reservation", endpoint: "/inventory/reservations/", fields: [{ name: "store_id", label: "Store", required: true }, { name: "inventory_item_id", label: "Item", required: true }, { name: "quantity", label: "Quantity", required: true }, { name: "stock_batch_id", label: "Batch (optional)" }, { name: "issue_request_id", label: "Request (optional)" }] },
  ],
  "Transfers & Returns": [
    { label: "Dispatch transfer", endpoint: "/inventory/transfers/", fields: [{ name: "source_store_id", label: "Source store", required: true }, { name: "destination_store_id", label: "Destination store", required: true }, { name: "inventory_item_id", label: "Item", required: true }, { name: "quantity", label: "Quantity", required: true }, { name: "stock_batch_id", label: "Batch (optional)" }] },
    { label: "Receive transfer", endpoint: "/inventory/transfers/{transfer_id}/receive/", fields: [{ name: "transfer_id", label: "Transfer UUID", required: true }, { name: "accepted_quantity", label: "Accepted", required: true }, { name: "damaged_quantity", label: "Damaged" }, { name: "missing_quantity", label: "Missing" }, { name: "notes", label: "Notes" }] },
    { label: "Resolve discrepancy", endpoint: "/inventory/transfer-discrepancies/{discrepancy_id}/resolve/", fields: [{ name: "discrepancy_id", label: "Discrepancy UUID", required: true }, { name: "resolution", label: "Resolution", required: true }, { name: "investigation_reference", label: "Investigation reference", required: true }] },
    { label: "Record return", endpoint: "/inventory/returns/", fields: [{ name: "store_id", label: "Store", required: true }, { name: "stock_batch_id", label: "Batch", required: true }, { name: "quantity", label: "Quantity", required: true }, { name: "disposition", label: "Disposition: restock/quarantine/dispose", required: true }, { name: "reason", label: "Inspection notes" }] },
  ],
  "Stock Verification": [
    { label: "Create verification", endpoint: "/inventory/verifications/", fields: [{ name: "store_id", label: "Store", required: true }, { name: "verification_type", label: "Type: scheduled/ad_hoc", required: true }, { name: "scheduled_for", label: "Schedule ISO date/time" }, { name: "counted_by_id", label: "Authorized counter (optional)" }, { name: "lines", label: "Batch count lines", required: true }] },
    { label: "Activate scheduled verification", endpoint: "/inventory/verifications/{verification_id}/activate/", fields: [{ name: "verification_id", label: "Scheduled verification", required: true }] },
    { label: "Request recount", endpoint: "/inventory/verifications/{verification_id}/request-recount/", fields: [{ name: "verification_id", label: "Verification", required: true }, { name: "reason", label: "Recount reason", required: true }] },
    { label: "Submit count", endpoint: "/inventory/verifications/{verification_id}/submit/", fields: [{ name: "verification_id", label: "Verification", required: true }, { name: "lines", label: "Batch count lines", required: true }] },
    { label: "Submit recount", endpoint: "/inventory/verifications/{verification_id}/recount/", fields: [{ name: "verification_id", label: "Verification", required: true }, { name: "lines", label: "Batch recount lines", required: true }] },
    { label: "Review verification", endpoint: "/inventory/verifications/{verification_id}/review/", fields: [{ name: "verification_id", label: "Verification", required: true }, { name: "approve", label: "Approve (true/false)", required: true }, { name: "notes", label: "Review notes" }] },
    { label: "Request stock adjustment", endpoint: "/inventory/adjustments/", fields: [{ name: "store_id", label: "Store", required: true }, { name: "stock_batch_id", label: "Batch", required: true }, { name: "adjustment_type", label: "Type: gain/loss/damage/expiry_write_off/recount_variance", required: true }, { name: "quantity_delta", label: "Quantity delta", required: true }, { name: "reason", label: "Reason", required: true }] },
    { label: "Approve adjustment", endpoint: "/inventory/adjustments/{adjustment_id}/approve/", fields: [{ name: "adjustment_id", label: "Pending adjustment", required: true }, { name: "decision_notes", label: "Decision notes" }] },
    { label: "Reject adjustment", endpoint: "/inventory/adjustments/{adjustment_id}/reject/", fields: [{ name: "adjustment_id", label: "Pending adjustment", required: true }, { name: "decision_notes", label: "Decision notes", required: true }] },
  ],
  "Stock Alerts": [
    { label: "Quarantine batch", endpoint: "/inventory/batches/{batch_id}/quarantine/", fields: [{ name: "batch_id", label: "Batch", required: true }, { name: "reason", label: "Reason" }] },
    { label: "Dispose batch", endpoint: "/inventory/batches/{batch_id}/dispose/", fields: [{ name: "batch_id", label: "Batch", required: true }, { name: "reason", label: "Reason", required: true }] },
    { label: "Release quarantine", endpoint: "/inventory/batches/{batch_id}/release-quarantine/", fields: [{ name: "batch_id", label: "Batch", required: true }, { name: "reason", label: "Release reason" }] },
  ],
  "Reports": [],
};

function OperationPanel({ tab, onSuccess }: { tab: Exclude<Tab, "Overview">; onSuccess: () => void }) {
  const [selected, setSelected] = useState(0);
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [idempotencyKey, setIdempotencyKey] = useState(() => crypto.randomUUID());
  const [choices, setChoices] = useState<Record<string, { id: string; label: string }[]>>({});

  useEffect(() => { setSelected(0); setMessage(""); }, [tab]);
  const operation = operations[tab][selected];

  useEffect(() => {
    let live = true;
    void Promise.all([
      apiRequestLive<{ id: string; store_code: string; name: string }[]>("/inventory/stores/?page_size=100"),
      apiRequestLive<{ id: string; item_code: string; item_name: string }[]>("/inventory/items/?page_size=100"),
      apiRequestLive<{ id: string; batch_number: string; inventory_item_id: string }[]>("/inventory/batches/?page_size=100"),
      apiRequestLive<{ id: string; username: string; full_name?: string }[]>("/iam/users/?page_size=100"),
      apiRequestLive<{ id: string; name: string; code?: string }[]>("/admin/departments/?page_size=100"),
      apiRequestLive<{ id: string; code: string; name: string }[]>("/inventory/categories/?page_size=100"),
    ]).then(([stores, items, batches, users, departments, categories]) => {
      if (!live) return;
      const batchChoices = batches.data.map((x) => ({ id: x.id, label: x.batch_number || x.id }));
      setChoices({
        store_id: stores.data.map((x) => ({ id: x.id, label: `${x.store_code} — ${x.name}` })),
        source_store_id: stores.data.map((x) => ({ id: x.id, label: `${x.store_code} — ${x.name}` })),
        destination_store_id: stores.data.map((x) => ({ id: x.id, label: `${x.store_code} — ${x.name}` })),
        inventory_item_id: items.data.map((x) => ({ id: x.id, label: `${x.item_code} — ${x.item_name}` })),
        item_id: items.data.map((x) => ({ id: x.id, label: `${x.item_code} — ${x.item_name}` })),
        stock_batch_id: batchChoices,
        batch_id: batchChoices,
        user_id: users.data.map((x) => ({ id: x.id, label: x.full_name ? `${x.full_name} — ${x.username}` : x.username })),
        counted_by_id: users.data.map((x) => ({ id: x.id, label: x.full_name ? `${x.full_name} — ${x.username}` : x.username })),
        requesting_department_id: departments.data.map((x) => ({ id: x.id, label: x.code ? `${x.code} — ${x.name}` : x.name })),
        category_id: categories.data.map((x) => ({ id: x.id, label: `${x.code} — ${x.name}` })),
      });
      void Promise.all(stores.data.map((s) => apiRequestLive<{ id: string; username: string; store_code: string; is_active: boolean }[]>(`/inventory/stores/${s.id}/assignments/?page_size=100`)))
        .then((rows) => {
          if (live) {
            setChoices((prev) => ({
              ...prev,
              assignment_id: rows.flatMap((r) => r.data).filter((a) => a.is_active).map((a) => ({ id: a.id, label: `${a.store_code} — ${a.username}` })),
            }));
          }
        })
        .catch(() => undefined);
    }).catch(() => undefined);
    return () => { live = false; };
  }, []);

  useEffect(() => {
    let live = true;
    void apiRequestLive<DepartmentIssueRequestRecord[]>("/inventory/requests/?page_size=100")
      .then((response) => {
        if (!live) return;
        setChoices((previous) => {
          const label = (key: string, id: string) => previous[key]?.find((choice) => choice.id === id)?.label || "Authorized record";
          return {
            ...previous,
            issue_request_id: response.data
              .filter((r) => ["submitted", "approved", "partially_issued"].includes(r.status))
              .map((r) => ({
                id: r.id,
                label: `${r.request_number} · ${r.status} · ${label("requesting_department_id", r.requesting_department_id)} · ${label("store_id", r.store_id)} · ${label("inventory_item_id", r.inventory_item_id)}`,
              })),
          };
        });
      })
      .catch(() => undefined);
    return () => { live = false; };
  }, []);

  useEffect(() => {
    let live = true;
    void apiRequestLive<{ id: string; verification_number: string; status: string; store_id: string; verification_type: string }[]>("/inventory/verifications/?page_size=100")
      .then((response) => {
        if (live) {
          setChoices((previous) => ({
            ...previous,
            verification_id: response.data
              .filter((row) => ["scheduled", "in_progress", "submitted", "recount_required", "under_review", "adjustments_pending"].includes(row.status))
              .map((row) => ({ id: row.id, label: `${row.verification_number} · ${row.verification_type} · ${row.status}` })),
          }));
        }
      })
      .catch(() => undefined);
    return () => { live = false; };
  }, []);

  useEffect(() => {
    let live = true;
    void apiRequestLive<{ id: string; adjustment_number: string; status: string; store_id: string; quantity_delta: string }[]>("/inventory/adjustments/?page_size=100")
      .then((response) => {
        if (live) {
          setChoices((previous) => ({
            ...previous,
            adjustment_id: response.data
              .filter((row) => row.status === "pending_approval")
              .map((row) => ({ id: row.id, label: `${row.adjustment_number} · ${row.quantity_delta}` })),
          }));
        }
      })
      .catch(() => undefined);
    return () => { live = false; };
  }, []);

  if (!operation) {
    return (
      <Card className="inv-panel p-5">
        <div className="inv-eyebrow">EXPORTS & RECONCILIATION</div>
        <h3 className="text-base font-semibold">Reports & valuation</h3>
        <p className="mt-1 text-xs text-muted-foreground">Use the filters and export controls on the left to inspect movements, INR valuation, and 1:1 ledger reconciliation.</p>
      </Card>
    );
  }

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    const missing = operation.fields.find((field) => field.required && !values[field.name]?.trim());
    if (missing) return setMessage(`${missing.label} is required.`);
    setBusy(true);
    setMessage("");
    try {
      const lines = values.lines ? JSON.parse(values.lines) : [];
      if (operation.endpoint === "typed:request-approve") await approveIssueRequest(values.issue_request_id, { note: values.note }, idempotencyKey);
      else if (operation.endpoint === "typed:request-reject") await rejectIssueRequest(values.issue_request_id, values.reason, idempotencyKey);
      else if (operation.endpoint === "typed:request-cancel") await cancelIssueRequest(values.issue_request_id, values.reason || "", idempotencyKey);
      else if (operation.label === "Create verification") await createVerification({ store_id: values.store_id, verification_type: values.verification_type as "scheduled" | "ad_hoc", scheduled_for: values.scheduled_for || undefined, counted_by_id: values.counted_by_id || undefined, lines, notes: values.notes }, idempotencyKey);
      else if (operation.label === "Activate scheduled verification") await activateVerification(values.verification_id, idempotencyKey);
      else if (operation.label === "Submit count") await submitVerification(values.verification_id, lines, idempotencyKey);
      else if (operation.label === "Submit recount") await submitVerification(values.verification_id, lines, idempotencyKey, true);
      else if (operation.label === "Request recount") await requestVerificationRecount(values.verification_id, values.reason, idempotencyKey);
      else if (operation.label === "Review verification") await reviewVerification(values.verification_id, { approve: values.approve === "true", notes: values.notes }, idempotencyKey);
      else {
        let endpoint = operation.endpoint;
        const body: Record<string, unknown> = {};
        for (const field of operation.fields) {
          const value = values[field.name];
          if (field.name.endsWith("_id") && endpoint.includes(`{${field.name}}`)) endpoint = endpoint.replace(`{${field.name}}`, value);
          else if (value) body[field.name] = field.name === "lines" ? lines : value;
        }
        await apiRequestLive(endpoint, { method: operation.method || "POST", headers: { "Idempotency-Key": idempotencyKey }, body: JSON.stringify(body) });
      }
      setValues({});
      setIdempotencyKey(crypto.randomUUID());
      setMessage("Submitted. Live records refreshed.");
      onSuccess();
    } catch (e) {
      setMessage(((e as ApiErrorEnvelope)?.error?.message) || (e instanceof SyntaxError ? "Count lines must be valid JSON." : "The server rejected this operation. Retry safely with the same idempotency key."));
    } finally {
      setBusy(false);
    }
  };

  const groups = tab === "Stock Requests"
    ? [
      { label: "Master data", items: operations[tab].slice(0, 7) },
      { label: "Stock setup & receipts", items: operations[tab].slice(7, 11) },
      { label: "Requests & issues", items: operations[tab].slice(11, 12) },
      { label: "Reservations", items: operations[tab].slice(12) },
    ].filter((g) => g.items.length)
    : [{ label: "Workflows", items: operations[tab] }];

  return (
    <Card className="inv-panel p-5">
      <div className="flex items-start justify-between gap-4">
        <div>
          <div className="inv-eyebrow">AUTHORIZED ACTION</div>
          <p className="text-xs text-muted-foreground">Choose a workflow to manage inventory safely.</p>
        </div>
        <span className="inv-status">{operations[tab].length} actions</span>
      </div>
      <label className="mt-4 block text-xs font-semibold text-muted-foreground">
        Choose an action
        <select
          aria-label="Choose inventory action"
          value={selected}
          onChange={(e) => { setSelected(Number(e.target.value)); setMessage(""); }}
          className="mt-1.5 w-full rounded-lg border border-line bg-background px-3 py-2.5 text-sm text-foreground"
        >
          {groups.map((group) => (
            <optgroup key={group.label} label={group.label}>
              {group.items.map((item) => {
                const index = operations[tab].indexOf(item);
                return <option key={item.label} value={index}>{item.label}</option>;
              })}
            </optgroup>
          ))}
        </select>
      </label>
      <div className="mt-4 border-t border-line pt-4">
        <h3 className="text-base font-semibold">{operation.label}</h3>
      </div>
      <form className="mt-3 space-y-3" onSubmit={submit}>
        {operation.fields.map((field) => (
          <label key={field.name} className="block text-xs font-semibold text-muted-foreground">
            {field.label}
            {choices[field.name] ? (
              <select
                required={field.required}
                value={values[field.name] || ""}
                onChange={(e) => setValues((v) => ({ ...v, [field.name]: e.target.value }))}
                className="mt-1 w-full rounded-lg border border-line bg-background px-3 py-2 text-sm text-foreground"
              >
                <option value="">Select authorized record</option>
                {choices[field.name].map((choice) => <option key={choice.id} value={choice.id}>{choice.label}</option>)}
              </select>
            ) : field.name === "lines" ? (
              <CountLinesEditor batches={choices.stock_batch_id || []} value={values.lines || ""} onChange={(value) => setValues((v) => ({ ...v, lines: value }))} />
            ) : (
              <input
                required={field.required}
                value={values[field.name] || ""}
                onChange={(e) => setValues((v) => ({ ...v, [field.name]: e.target.value }))}
                className="mt-1 w-full rounded-lg border border-line bg-background px-3 py-2 text-sm text-foreground"
              />
            )}
          </label>
        ))}
        <button disabled={busy} className="inv-primary w-full">{busy ? "Submitting…" : operation.label}</button>
      </form>
      {message && <p role="status" className="inv-notice mt-3">{message}</p>}
    </Card>
  );
}

function CountLinesEditor({ batches, value, onChange }: { batches: { id: string; label: string }[]; value: string; onChange: (value: string) => void }) {
  const rows = useMemo(() => {
    try { const parsed = JSON.parse(value); return Array.isArray(parsed) ? parsed : []; } catch { return []; }
  }, [value]);
  const update = (next: Record<string, string>[]) => onChange(JSON.stringify(next));
  return (
    <div className="mt-1 space-y-2 rounded-lg border border-line p-2">
      <p className="text-xs text-muted-foreground">Expected quantities and variance are returned by the verification API after submission.</p>
      {rows.map((row, index) => (
        <div key={`${row.stock_batch_id}-${index}`} className="grid grid-cols-[1fr_7rem_1fr_auto] gap-2">
          <select value={row.stock_batch_id || ""} onChange={(e) => update(rows.map((r, i) => (i === index ? { ...r, stock_batch_id: e.target.value } : r)))} className="rounded border border-line bg-transparent p-2 text-xs">
            <option value="">Select batch</option>
            {batches.map((batch) => <option key={batch.id} value={batch.id}>{batch.label}</option>)}
          </select>
          <input type="number" min="0" step="0.001" value={row.counted_quantity || ""} onChange={(e) => update(rows.map((r, i) => (i === index ? { ...r, counted_quantity: e.target.value } : r)))} className="rounded border border-line bg-transparent p-2 text-xs" placeholder="Count" />
          <input value={row.remarks || ""} onChange={(e) => update(rows.map((r, i) => (i === index ? { ...r, remarks: e.target.value } : r)))} className="rounded border border-line bg-transparent p-2 text-xs" placeholder="Remarks" />
          <button type="button" onClick={() => update(rows.filter((_, i) => i !== index))} className="text-xs text-red-700">Remove</button>
        </div>
      ))}
      <button type="button" onClick={() => update([...rows, { stock_batch_id: "", counted_quantity: "", remarks: "" }])} className="text-xs font-medium text-teal-700">Add batch count</button>
    </div>
  );
}

function ReportsPanel() {
  const reports = [
    { label: "Stock movements", endpoint: "/inventory/movements/?page_size=50", exportKey: "movements" },
    { label: "Stock valuation", endpoint: "/inventory/valuation/", exportKey: "valuation" },
    { label: "Stock balance reconciliation", endpoint: "/inventory/reconciliation/", exportKey: "reconciliation" },
    { label: "In-transit & transfer reconciliation", endpoint: "/inventory/transfers/reconciliation/", exportKey: "" },
    { label: "Batch & expiry", endpoint: "/inventory/batches/?page_size=100", exportKey: "batches" },
    { label: "Verification history", endpoint: "/inventory/verifications/?page_size=50", exportKey: "" },
    { label: "Adjustment history", endpoint: "/inventory/adjustments/?page_size=50", exportKey: "" },
  ];
  const [active, setActive] = useState(0);
  const [data, setData] = useState<unknown>(null);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setData(null);
    setError("");
    let url = reports[active].endpoint;
    if (active === 0) {
      const p = new URLSearchParams();
      if (search.trim()) p.set("search", search.trim());
      if (dateFrom) p.set("date_from", dateFrom);
      if (dateTo) p.set("date_to", dateTo);
      const q = p.toString();
      if (q) url += `&${q}`;
    }
    void apiRequestLive<unknown>(url, { signal: controller.signal })
      .then((response) => setData(response.data))
      .catch((e: ApiErrorEnvelope) => { if (!controller.signal.aborted) setError(e.error?.message || "Report unavailable."); });
    return () => controller.abort();
  }, [active, search, dateFrom, dateTo]);

  async function download(fileType: "pdf" | "xlsx") {
    const exportKey = reports[active].exportKey;
    if (!exportKey) return;
    setExporting(true);
    setError("");
    try {
      const response = await fetch(apiUrl(`/inventory/reports/${exportKey}/export/?file_type=${fileType}`), { credentials: "include", headers: { Accept: "application/json" } });
      if (!response.ok) throw new Error("Export was rejected.");
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = `inventory-${exportKey}.${fileType}`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setExporting(false);
    }
  }

  return (
    <>
      <div className="flex flex-wrap gap-2">
        {reports.map((report, index) => (
          <button
            key={report.label}
            type="button"
            onClick={() => setActive(index)}
            className={`rounded-lg border px-3 py-1.5 text-xs font-semibold ${active === index ? "bg-teal-700 text-white" : "bg-background text-foreground hover:bg-accent"}`}
          >
            {report.label}
          </button>
        ))}
      </div>
      {active === 0 && (
        <div className="flex flex-wrap gap-3 text-xs">
          <label className="grid gap-1 font-semibold text-muted-foreground">
            Search
            <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Movement or ref #" className="rounded border border-line bg-background px-2.5 py-1.5 text-foreground" />
          </label>
          <label className="grid gap-1 font-semibold text-muted-foreground">
            From
            <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} className="rounded border border-line bg-background px-2.5 py-1.5 text-foreground" />
          </label>
          <label className="grid gap-1 font-semibold text-muted-foreground">
            To
            <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} className="rounded border border-line bg-background px-2.5 py-1.5 text-foreground" />
          </label>
        </div>
      )}
      {reports[active].exportKey && (
        <div className="flex gap-3 text-xs">
          <button type="button" disabled={exporting} onClick={() => void download("pdf")} className="inv-secondary">Export PDF</button>
          <button type="button" disabled={exporting} onClick={() => void download("xlsx")} className="inv-secondary">Export Excel</button>
        </div>
      )}
      {error ? <p role="alert" className="inv-error">{error}</p> : <Data value={data} />}
    </>
  );
}

function PurchaseOrdersPanel() {
  const [data, setData] = useState<unknown>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    void apiRequestLive<unknown>("/procurement/orders/?page_size=50", { signal: controller.signal })
      .then((response) => setData(response.data))
      .catch((e: ApiErrorEnvelope) => { if (!controller.signal.aborted) setError(e.error?.message || "Purchase orders could not be loaded."); });
    return () => controller.abort();
  }, []);
  return (
    <Card className="inv-panel space-y-3 p-5">
      <div className="inv-eyebrow">PROCUREMENT HANDOFF</div>
      <h2 className="text-lg font-semibold">Purchase orders</h2>
      <p className="text-xs text-muted-foreground">Live Procurement orders; receiving posts stock only through the canonical Goods Receipt contract.</p>
      {error ? <p role="alert" className="inv-error">{error}</p> : <Data value={data} />}
    </Card>
  );
}
