import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Download, Plus, Search, ShieldAlert, Wrench } from "lucide-react";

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
  approveDisposal,
  closeWorkOrder,
  createAssetCategory,
  extractAssetError,
  fetchAssetCategories,
  fetchAssetOverview,
  fetchAssets,
  fetchAssetTransfers,
  fetchBreakdowns,
  fetchCalibrations,
  fetchContracts,
  fetchDisposals,
  fetchMaintenancePlans,
  fetchVerifications,
  fetchWorkOrders,
  generateDueWorkOrders,
  getAssetRegisterCsvUrl,
  registerAsset,
  reportBreakdown,
  transferAction,
} from "./api";
import type {
  AssetCategory,
  AssetDashboardSummary,
  AssetDisposalRecord,
  AssetTransfer,
  AssetVerification,
  BreakdownRecord,
  CalibrationRecord,
  HospitalAsset,
  MaintenancePlan,
  MaintenanceWorkOrder,
  WarrantyAmcContract,
} from "./types";

type AssetSubTab = "overview" | "register" | "maintenance" | "compliance" | "audit_disposal";

const INPUT_CLASS =
  "w-full rounded-xl border border-line bg-surface px-3 py-2 text-sm text-ink outline-none focus:border-teal";

function statusTone(status: string): "ok" | "warn" | "error" | "neutral" {
  if (["operational", "allocated", "passed", "active", "verified", "closed", "received"].includes(status)) {
    return "ok";
  }
  if (["under_maintenance", "in_progress", "requested", "open", "expiring_soon"].includes(status)) {
    return "warn";
  }
  if (["quarantined", "under_repair", "failed", "expired", "disposed"].includes(status)) {
    return "error";
  }
  return "neutral";
}

export function AssetWorkspace({ portal }: { portal: V4PortalMeta }) {
  const [subTab, setSubTab] = useState<AssetSubTab>("overview");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const [overview, setOverview] = useState<AssetDashboardSummary | null>(null);
  const [categories, setCategories] = useState<AssetCategory[]>([]);
  const [assets, setAssets] = useState<HospitalAsset[]>([]);
  const [transfers, setTransfers] = useState<AssetTransfer[]>([]);
  const [plans, setPlans] = useState<MaintenancePlan[]>([]);
  const [workOrders, setWorkOrders] = useState<MaintenanceWorkOrder[]>([]);
  const [breakdowns, setBreakdowns] = useState<BreakdownRecord[]>([]);
  const [calibrations, setCalibrations] = useState<CalibrationRecord[]>([]);
  const [contracts, setContracts] = useState<WarrantyAmcContract[]>([]);
  const [verifications, setVerifications] = useState<AssetVerification[]>([]);
  const [disposals, setDisposals] = useState<AssetDisposalRecord[]>([]);

  const [search, setSearch] = useState("");
  const [catCode, setCatCode] = useState("");
  const [catName, setCatName] = useState("");
  const [assetName, setAssetName] = useState("");
  const [assetCategoryId, setAssetCategoryId] = useState("");
  const [assetCost, setAssetCost] = useState("0.00");
  const [assetLocation, setAssetLocation] = useState("");
  const [bdAssetId, setBdAssetId] = useState("");
  const [bdDesc, setBdDesc] = useState("");
  const [pendingDisposeId, setPendingDisposeId] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, cats, astList, xfers, planList, woList, bdList, calList, conList, verList, dispList] =
        await Promise.all([
          fetchAssetOverview(),
          fetchAssetCategories(),
          fetchAssets(search),
          fetchAssetTransfers(),
          fetchMaintenancePlans(),
          fetchWorkOrders(),
          fetchBreakdowns(),
          fetchCalibrations(),
          fetchContracts(),
          fetchVerifications(),
          fetchDisposals(),
        ]);
      setOverview(ov);
      setCategories(cats);
      setAssets(astList);
      setTransfers(xfers);
      setPlans(planList);
      setWorkOrders(woList);
      setBreakdowns(bdList);
      setCalibrations(calList);
      setContracts(conList);
      setVerifications(verList);
      setDisposals(dispList);
      if (cats.length > 0 && !assetCategoryId) setAssetCategoryId(cats[0].id);
      if (astList.length > 0 && !bdAssetId) setBdAssetId(astList[0].id);
    } catch (err) {
      setError(extractAssetError(err));
    } finally {
      setLoading(false);
    }
  }, [assetCategoryId, bdAssetId, search]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleCreateCategory = async (e: FormEvent) => {
    e.preventDefault();
    try {
      await createAssetCategory({ code: catCode, name: catName, requires_calibration: true });
      setCatCode("");
      setCatName("");
      setFeedback("Asset category created.");
      await loadAll();
    } catch (err) {
      setError(extractAssetError(err));
    }
  };

  const handleRegisterAsset = async (e: FormEvent) => {
    e.preventDefault();
    if (!assetCategoryId) return;
    try {
      const created = await registerAsset({
        name: assetName,
        category: assetCategoryId,
        acquisition_cost: assetCost,
        location_label: assetLocation,
      });
      setAssetName("");
      setAssetLocation("");
      setFeedback(`Registered asset ${created.asset_code} (${created.asset_tag_number}).`);
      await loadAll();
    } catch (err) {
      setError(extractAssetError(err));
    }
  };

  const handleReportBreakdown = async (e: FormEvent) => {
    e.preventDefault();
    if (!bdAssetId) return;
    try {
      const bd = await reportBreakdown({
        asset_id: bdAssetId,
        problem_description: bdDesc,
        severity: "high",
      });
      setBdDesc("");
      setFeedback(`Reported breakdown ${bd.breakdown_number}.`);
      await loadAll();
    } catch (err) {
      setError(extractAssetError(err));
    }
  };

  if (loading && !overview) {
    return <LoadingState message="Loading Asset & Equipment Management (FR-AST)..." />;
  }

  return (
    <div className="space-y-4">
      <Card className="v4-hero text-white" style={{ background: portal.accent }}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="text-xs uppercase tracking-wider opacity-85">
              FR-AST • Asset & Equipment Management
            </div>
            <h2 className="mt-1 text-xl font-semibold">
              Biomedical, IT & Facility Asset Lifecycle
            </h2>
          </div>
          <div className="flex flex-wrap gap-2">
            {(
              [
                ["overview", "Dashboard"],
                ["register", "Asset Register & Transfers"],
                ["maintenance", "PM, Breakdowns & WOs"],
                ["compliance", "Calibration & AMC"],
                ["audit_disposal", "Verification & Disposal"],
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
            <div className="text-xs text-muted">Total Registered Assets</div>
            <div className="mt-1 text-2xl font-bold text-ink">{overview.total_assets}</div>
          </Card>
          <Card>
            <div className="text-xs text-muted">Open Work Orders / Breakdowns</div>
            <div className="mt-1 text-2xl font-bold text-ink">
              {overview.open_work_orders} / {overview.open_breakdowns}
            </div>
          </Card>
          <Card>
            <div className="text-xs text-muted">Overdue Calibration / Expiring AMC</div>
            <div className="mt-1 text-2xl font-bold text-ink">
              {overview.overdue_calibrations} / {overview.expiring_contracts_30d}
            </div>
          </Card>
          <Card>
            <div className="text-xs text-muted">Total Net Book Value</div>
            <div className="mt-1 text-2xl font-bold text-ink">₹{overview.total_net_book_value}</div>
          </Card>
        </div>
      ) : null}

      {subTab === "register" ? (
        <div className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold">
                <Plus className="h-4 w-4 text-teal" /> Add Asset Category
              </h3>
              <form onSubmit={handleCreateCategory} className="grid gap-2 sm:grid-cols-2">
                <input className={INPUT_CLASS} placeholder="Code (e.g. CAT-ICU)" value={catCode} onChange={(e) => setCatCode(e.target.value)} required />
                <input className={INPUT_CLASS} placeholder="Category Name" value={catName} onChange={(e) => setCatName(e.target.value)} required />
                <div className="sm:col-span-2">
                  <Button type="submit">Add Category</Button>
                </div>
              </form>
            </Card>

            <Card>
              <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold">
                <Plus className="h-4 w-4 text-teal" /> Register Hospital Asset
              </h3>
              <form onSubmit={handleRegisterAsset} className="grid gap-2 sm:grid-cols-2">
                <input className={INPUT_CLASS} placeholder="Asset Name" value={assetName} onChange={(e) => setAssetName(e.target.value)} required />
                <select className={INPUT_CLASS} value={assetCategoryId} onChange={(e) => setAssetCategoryId(e.target.value)}>
                  {categories.map((c) => (
                    <option key={c.id} value={c.id}>{c.name}</option>
                  ))}
                </select>
                <input className={INPUT_CLASS} placeholder="Acquisition Cost (INR)" value={assetCost} onChange={(e) => setAssetCost(e.target.value)} />
                <input className={INPUT_CLASS} placeholder="Location (e.g. ICU Bay 1)" value={assetLocation} onChange={(e) => setAssetLocation(e.target.value)} />
                <div className="sm:col-span-2">
                  <Button type="submit" disabled={!assetCategoryId}>Register Asset</Button>
                </div>
              </form>
            </Card>
          </div>

          <Card>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Search className="h-4 w-4 text-muted" />
                <input
                  className="w-64 rounded-xl border border-line bg-surface px-3 py-1.5 text-sm"
                  placeholder="Search code, tag, serial..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>
              <a
                href={getAssetRegisterCsvUrl()}
                className="inline-flex items-center gap-1 rounded-lg border border-line px-3 py-1.5 text-xs text-ink"
              >
                <Download className="h-3.5 w-3.5" /> Export CSV
              </a>
            </div>
            {assets.length === 0 ? (
              <EmptyState title="No assets found" description="Register hospital equipment or adjust your search filter." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-line text-xs text-muted">
                      <th className="py-2 pr-3">Code / Tag</th>
                      <th className="py-2 pr-3">Asset</th>
                      <th className="py-2 pr-3">Category</th>
                      <th className="py-2 pr-3">Department / Location</th>
                      <th className="py-2 pr-3">Book Value</th>
                      <th className="py-2">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {assets.map((a) => (
                      <tr key={a.id} className="border-b border-line/60">
                        <td className="py-2 pr-3 font-mono text-xs">
                          <div>{a.asset_code}</div>
                          <div className="text-muted">{a.asset_tag_number}</div>
                        </td>
                        <td className="py-2 pr-3 font-medium">{a.name}</td>
                        <td className="py-2 pr-3">{a.category_name}</td>
                        <td className="py-2 pr-3">{a.department_name || "Unassigned"} • {a.location_label || "—"}</td>
                        <td className="py-2 pr-3">₹{a.net_book_value}</td>
                        <td className="py-2">
                          <StatusBadge label={a.operational_status} tone={statusTone(a.operational_status)} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card>
            <h3 className="mb-2 text-sm font-semibold">Asset Transfers ({transfers.length})</h3>
            {transfers.length === 0 ? (
              <EmptyState title="No transfers" description="No inter-department asset transfers recorded." />
            ) : (
              <ul className="space-y-2 text-sm">
                {transfers.map((t) => (
                  <li key={t.id} className="flex flex-wrap items-center justify-between gap-2 border-b border-line/60 pb-2">
                    <div>
                      <span className="font-medium">{t.transfer_number}</span> — {t.asset_name} ({t.source_department_name || "Pool"} → {t.destination_department_name})
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge label={t.status} tone={statusTone(t.status)} />
                      {t.status === "requested" ? (
                        <Button type="button" className="px-2 py-1 text-xs" onClick={() => void transferAction(t.id, "approve").then(loadAll)}>
                          Approve
                        </Button>
                      ) : null}
                      {t.status === "approved" ? (
                        <Button type="button" className="px-2 py-1 text-xs" onClick={() => void transferAction(t.id, "receive").then(loadAll)}>
                          Receive
                        </Button>
                      ) : null}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      ) : null}

      {subTab === "maintenance" ? (
        <div className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <div className="mb-3 flex items-center justify-between">
                <h3 className="flex items-center gap-2 text-sm font-semibold">
                  <Wrench className="h-4 w-4 text-teal" /> Preventive Maintenance Plans ({plans.length})
                </h3>
                <Button
                  type="button"
                  onClick={() => void generateDueWorkOrders().then(() => loadAll())}
                >
                  Generate Due WOs
                </Button>
              </div>
              <ul className="space-y-1 text-xs">
                {plans.map((p) => (
                  <li key={p.id} className="flex justify-between border-b border-line/40 py-1">
                    <span>{p.plan_code} — {p.asset_name} ({p.frequency})</span>
                    <span>Due {p.next_due_date}</span>
                  </li>
                ))}
              </ul>
            </Card>

            <Card>
              <h3 className="mb-3 flex items-center gap-2 text-sm font-semibold">
                <ShieldAlert className="h-4 w-4 text-rose-600" /> Report Breakdown
              </h3>
              <form onSubmit={handleReportBreakdown} className="grid gap-2">
                <select className={INPUT_CLASS} value={bdAssetId} onChange={(e) => setBdAssetId(e.target.value)}>
                  {assets.map((a) => (
                    <option key={a.id} value={a.id}>{a.asset_code} — {a.name}</option>
                  ))}
                </select>
                <input className={INPUT_CLASS} placeholder="Problem description..." value={bdDesc} onChange={(e) => setBdDesc(e.target.value)} required />
                <Button type="submit" disabled={!bdAssetId}>Report Breakdown</Button>
              </form>
            </Card>
          </div>

          <Card>
            <h3 className="mb-2 text-sm font-semibold">Maintenance Work Orders ({workOrders.length}) & Breakdowns ({breakdowns.length})</h3>
            {workOrders.length === 0 ? (
              <EmptyState title="No work orders" description="Generate preventive maintenance or report a breakdown." />
            ) : (
              <ul className="space-y-2 text-sm">
                {workOrders.map((wo) => (
                  <li key={wo.id} className="flex flex-wrap items-center justify-between gap-2 border-b border-line/60 pb-2">
                    <div>
                      <span className="font-mono text-xs">{wo.work_order_number}</span> — {wo.asset_name} ({wo.maintenance_type})
                      <div className="text-xs text-muted">{wo.description} • Cost ₹{wo.total_cost}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge label={wo.status} tone={statusTone(wo.status)} />
                      {wo.status !== "closed" ? (
                        <Button
                          type="button"
                          className="px-2 py-1 text-xs"
                          onClick={() =>
                            void closeWorkOrder(wo.id, { work_performed: "Completed inspection & repair" }).then(loadAll)
                          }
                        >
                          Close WO
                        </Button>
                      ) : null}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      ) : null}

      {subTab === "compliance" ? (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <h3 className="mb-2 text-sm font-semibold">Calibrations ({calibrations.length})</h3>
            {calibrations.length === 0 ? (
              <EmptyState title="No calibration records" description="Record biomedical equipment calibrations." />
            ) : (
              <ul className="space-y-2 text-sm">
                {calibrations.map((c) => (
                  <li key={c.id} className="flex justify-between border-b border-line/60 pb-2">
                    <div>
                      <div className="font-medium">{c.calibration_number} — {c.asset_name}</div>
                      <div className="text-xs text-muted">{c.calibration_type} • Due {c.due_date}</div>
                    </div>
                    <StatusBadge label={c.result} tone={statusTone(c.result)} />
                  </li>
                ))}
              </ul>
            )}
          </Card>
          <Card>
            <h3 className="mb-2 text-sm font-semibold">Warranty & AMC Contracts ({contracts.length})</h3>
            {contracts.length === 0 ? (
              <EmptyState title="No contracts" description="Add manufacturer warranty or AMC coverage." />
            ) : (
              <ul className="space-y-2 text-sm">
                {contracts.map((ct) => (
                  <li key={ct.id} className="flex justify-between border-b border-line/60 pb-2">
                    <div>
                      <div className="font-medium">{ct.contract_number} — {ct.asset_name}</div>
                      <div className="text-xs text-muted">{ct.provider_name} • Ends {ct.end_date}</div>
                    </div>
                    <StatusBadge label={ct.status} tone={statusTone(ct.status)} />
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      ) : null}

      {subTab === "audit_disposal" ? (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <h3 className="mb-2 text-sm font-semibold">Physical Asset Verifications ({verifications.length})</h3>
            {verifications.length === 0 ? (
              <EmptyState title="No verifications" description="Create a physical audit verification period." />
            ) : (
              <ul className="space-y-2 text-sm">
                {verifications.map((v) => (
                  <li key={v.id} className="border-b border-line/60 pb-2">
                    <div className="font-medium">{v.verification_code} — {v.audit_period}</div>
                    <div className="text-xs text-muted">Date {v.verification_date} • {v.results.length} checked</div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
          <Card>
            <h3 className="mb-2 text-sm font-semibold">Asset Disposals ({disposals.length})</h3>
            {disposals.length === 0 ? (
              <EmptyState title="No disposals" description="No asset disposal requests recorded." />
            ) : (
              <ul className="space-y-2 text-sm">
                {disposals.map((d) => (
                  <li key={d.id} className="flex items-center justify-between border-b border-line/60 pb-2">
                    <div>
                      <div className="font-medium">{d.disposal_number} — {d.asset_name}</div>
                      <div className="text-xs text-muted">{d.disposal_method} • Book ₹{d.book_value_at_disposal}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge label={d.status} tone={statusTone(d.status)} />
                      {d.status === "requested" ? (
                        <Button type="button" className="px-2 py-1 text-xs" onClick={() => setPendingDisposeId(d.id)}>
                          Approve
                        </Button>
                      ) : null}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      ) : null}

      {pendingDisposeId ? (
        <ConfirmDialog
          open={Boolean(pendingDisposeId)}
          title="Approve Asset Disposal"
          message="Approving this disposal retires the asset permanently from active service and creates a Finance posting reference."
          confirmLabel="Approve Disposal"
          onCancel={() => setPendingDisposeId(null)}
          onConfirm={() => {
            const id = pendingDisposeId;
            setPendingDisposeId(null);
            if (id) void approveDisposal(id).then(loadAll);
          }}
        />
      ) : null}
    </div>
  );
}
