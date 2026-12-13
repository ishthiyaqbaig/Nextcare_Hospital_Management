import { useCallback, useEffect, useState, type FormEvent } from "react";
import { AlertTriangle, CheckCircle2, Download, PackagePlus, Search, ShieldCheck } from "lucide-react";

import {
  ConfirmDialog,
  EmptyState,
  ErrorState,
  LoadingState,
} from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { fetchAdminDepartments } from "@/features/hr/api";
import type { HrDepartment } from "@/features/hr/types";
import type { V4PortalMeta } from "@/features/iam/portals";

import {
  advanceCssdBatch,
  advanceDecontamination,
  createCssdBatch,
  createCssdCategory,
  createCssdDistribution,
  createCssdEquipment,
  createCssdInstrument,
  createCssdPackage,
  createCssdRecall,
  createCssdReceipt,
  createCssdSet,
  downloadCssdCsv,
  extractCssdError,
  fetchCssdBatches,
  fetchCssdCategories,
  fetchCssdDistributions,
  fetchCssdEquipment,
  fetchCssdInstruments,
  fetchCssdOverview,
  fetchCssdPackages,
  fetchCssdRecalls,
  fetchCssdReceipts,
  fetchCssdSets,
  fetchCssdTraceability,
  fetchDecontaminationOrders,
  releaseCssdBatch,
} from "./api";
import {
  CSSD_INPUT_CLASS,
  type CssdBatch,
  type CssdCategory,
  type CssdDecontaminationOrder,
  type CssdDistribution,
  type CssdEquipment,
  type CssdInstrument,
  type CssdInstrumentSet,
  type CssdOverviewMetrics,
  type CssdPackage,
  type CssdRecall,
  type CssdReceipt,
  type CssdTraceabilityRow,
} from "./types";

type CssdTab =
  | "overview"
  | "receiving"
  | "packaging"
  | "sterilization"
  | "storage"
  | "masters"
  | "traceability";

export function CssdWorkspace({ portal }: { portal: V4PortalMeta }) {
  const [tab, setTab] = useState<CssdTab>("overview");
  const [overview, setOverview] = useState<CssdOverviewMetrics | null>(null);
  const [departments, setDepartments] = useState<HrDepartment[]>([]);
  const [categories, setCategories] = useState<CssdCategory[]>([]);
  const [instruments, setInstruments] = useState<CssdInstrument[]>([]);
  const [sets, setSets] = useState<CssdInstrumentSet[]>([]);
  const [equipment, setEquipment] = useState<CssdEquipment[]>([]);
  const [receipts, setReceipts] = useState<CssdReceipt[]>([]);
  const [deconOrders, setDeconOrders] = useState<CssdDecontaminationOrder[]>([]);
  const [packages, setPackages] = useState<CssdPackage[]>([]);
  const [batches, setBatches] = useState<CssdBatch[]>([]);
  const [distributions, setDistributions] = useState<CssdDistribution[]>([]);
  const [recalls, setRecalls] = useState<CssdRecall[]>([]);
  const [traceRows, setTraceRows] = useState<CssdTraceabilityRow[]>([]);
  const [traceQuery, setTraceQuery] = useState("");

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  // Forms
  const [recDeptId, setRecDeptId] = useState("");
  const [recSetId, setRecSetId] = useState("");
  const [recLocation, setRecLocation] = useState("");
  const [pkgSetId, setPkgSetId] = useState("");
  const [pkgDeconId, setPkgDeconId] = useState("");
  const [pkgType, setPkgType] = useState("rigid_container");
  const [batchEqId, setBatchEqId] = useState("");
  const [batchPkgId, setBatchPkgId] = useState("");
  const [distPkgId, setDistPkgId] = useState("");
  const [distBatchId, setDistBatchId] = useState("");
  const [distDeptId, setDistDeptId] = useState("");

  // Masters forms
  const [catCode, setCatCode] = useState("");
  const [catName, setCatName] = useState("");
  const [instCode, setInstCode] = useState("");
  const [instName, setInstName] = useState("");
  const [setCode, setSetCode] = useState("");
  const [setName, setSetName] = useState("");
  const [eqCode, setEqCode] = useState("");
  const [eqName, setEqName] = useState("");

  // Confirmation dialogs
  const [releaseTarget, setReleaseTarget] = useState<CssdBatch | null>(null);
  const [recallTarget, setRecallTarget] = useState<CssdBatch | null>(null);
  const [recallReason, setRecallReason] = useState("");

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, depts, cats, insts, sList, eqList, recs, decs, pkgs, bts, dists, rcls] =
        await Promise.all([
          fetchCssdOverview(),
          fetchAdminDepartments(),
          fetchCssdCategories(),
          fetchCssdInstruments(),
          fetchCssdSets(),
          fetchCssdEquipment(),
          fetchCssdReceipts(),
          fetchDecontaminationOrders(),
          fetchCssdPackages(),
          fetchCssdBatches(),
          fetchCssdDistributions(),
          fetchCssdRecalls(),
        ]);
      setOverview(ov);
      setDepartments(depts);
      setCategories(cats);
      setInstruments(insts);
      setSets(sList);
      setEquipment(eqList);
      setReceipts(recs);
      setDeconOrders(decs);
      setPackages(pkgs);
      setBatches(bts);
      setDistributions(dists);
      setRecalls(rcls);

      setRecDeptId((p) => p || depts[0]?.id || "");
      setRecSetId((p) => p || sList[0]?.id || "");
      setPkgSetId((p) => p || sList[0]?.id || "");
      setBatchEqId((p) => p || eqList[0]?.id || "");
      setDistDeptId((p) => p || depts[0]?.id || "");
    } catch (err) {
      setError(extractCssdError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleReceiveDirty = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const r = await createCssdReceipt({
        source_department: recDeptId,
        source_location: recLocation.trim(),
        instrument_set: recSetId,
        received_at: new Date().toISOString(),
        expected_quantity: 1,
        received_quantity: 1,
      });
      setRecLocation("");
      setFeedback(`Dirty receipt ${r.receipt_code} logged and queued for decontamination.`);
      await loadAll();
    } catch (err) {
      setError(extractCssdError(err));
    }
  };

  const handlePackageSet = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const p = await createCssdPackage({
        instrument_set: pkgSetId,
        decontamination_order: pkgDeconId || null,
        packaging_type: pkgType,
        packaged_at: new Date().toISOString(),
      });
      setFeedback(`Packaged set ${p.package_code}.`);
      await loadAll();
    } catch (err) {
      setError(extractCssdError(err));
    }
  };

  const handleCreateBatch = async (e: FormEvent) => {
    e.preventDefault();
    if (!batchPkgId) {
      setError("Select a packaged set to load into the sterilization batch.");
      return;
    }
    setError(null);
    try {
      const b = await createCssdBatch({
        equipment: batchEqId,
        sterilization_method: "steam",
        package_ids: [batchPkgId],
      });
      setBatchPkgId("");
      setFeedback(`Created sterilization batch ${b.batch_code}.`);
      await loadAll();
    } catch (err) {
      setError(extractCssdError(err));
    }
  };

  const handleConfirmRelease = async () => {
    if (!releaseTarget) return;
    setError(null);
    try {
      await releaseCssdBatch(releaseTarget.id, {
        decision: "released",
        remarks: "Verified and released via CSSD workspace",
      });
      setFeedback(`Batch ${releaseTarget.batch_code} released to sterile storage.`);
      setReleaseTarget(null);
      await loadAll();
    } catch (err) {
      setError(extractCssdError(err));
      setReleaseTarget(null);
    }
  };

  const handleConfirmRecall = async () => {
    if (!recallTarget) return;
    setError(null);
    try {
      const r = await createCssdRecall({
        batch: recallTarget.id,
        reason: recallReason.trim() || "Quality recall initiated",
      });
      setFeedback(`Recall ${r.recall_code} initiated for batch ${recallTarget.batch_code}.`);
      setRecallTarget(null);
      setRecallReason("");
      await loadAll();
    } catch (err) {
      setError(extractCssdError(err));
      setRecallTarget(null);
    }
  };

  const handleDistribute = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const d = await createCssdDistribution({
        package: distPkgId,
        batch: distBatchId,
        destination_department: distDeptId,
        issued_at: new Date().toISOString(),
      });
      setFeedback(`Issued sterile package (${d.distribution_code}).`);
      await loadAll();
    } catch (err) {
      setError(extractCssdError(err));
    }
  };

  const handleSearchTraceability = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const rows = await fetchCssdTraceability(traceQuery.trim());
      setTraceRows(rows);
    } catch (err) {
      setError(extractCssdError(err));
    }
  };

  if (loading && !overview) return <LoadingState message="Loading CSSD operations..." />;

  return (
    <div className="space-y-4">
      <Card className="v4-hero text-white" style={{ background: portal.accent }}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold">
              Central Sterile Services Department (FR-CSSD)
            </h1>
            <p className="text-sm opacity-90">
              End-to-end instrument traceability: receipt, decontamination, packaging, sterilization release &amp; recall.
            </p>
          </div>
          <Button type="button" variant="secondary" onClick={() => void downloadCssdCsv()}>
            <Download className="mr-1.5 h-4 w-4" aria-hidden="true" />
            Export Batches CSV
          </Button>
        </div>
      </Card>

      <div className="flex flex-wrap gap-2">
        {(
          [
            ["overview", "Dashboard"],
            ["receiving", `Receipt & Decon (${receipts.length})`],
            ["packaging", `Assembly & Packaging (${packages.length})`],
            ["sterilization", `Sterilization (${batches.length})`],
            ["storage", "Storage & Distribution"],
            ["masters", "Masters & Equipment"],
            ["traceability", "Traceability"],
          ] as Array<[CssdTab, string]>
        ).map(([id, label]) => (
          <Button
            key={id}
            type="button"
            variant={tab === id ? "default" : "secondary"}
            onClick={() => setTab(id)}
          >
            {label}
          </Button>
        ))}
      </div>

      {error && <ErrorState message={error} onRetry={loadAll} />}
      {feedback && (
        <Card className="border-emerald-300 bg-emerald-50 text-sm text-emerald-900">
          {feedback}
        </Card>
      )}

      {tab === "overview" && overview && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
          <Card>
            <div className="text-xs text-muted">Dirty Receipts</div>
            <div className="text-2xl font-bold">{overview.dirty_receipts}</div>
          </Card>
          <Card>
            <div className="text-xs text-muted">Pending Decon</div>
            <div className="text-2xl font-bold text-amber-700">
              {overview.pending_decontamination}
            </div>
          </Card>
          <Card>
            <div className="text-xs text-muted">Awaiting Release</div>
            <div className="text-2xl font-bold">{overview.batches_awaiting_release}</div>
          </Card>
          <Card>
            <div className="text-xs text-muted">Available Sterile</div>
            <div className="text-2xl font-bold text-emerald-700">
              {overview.available_sterile_packages}
            </div>
          </Card>
          <Card>
            <div className="text-xs text-muted">Recalled / Quarantined</div>
            <div className="text-2xl font-bold text-red-700">
              {overview.recalled_or_quarantined}
            </div>
          </Card>
        </div>
      )}

      {tab === "receiving" && (
        <div className="space-y-4">
          <Card className="space-y-3">
            <h2 className="text-sm font-semibold text-ink">Receive Dirty Instrument Set</h2>
            <form onSubmit={handleReceiveDirty} className="grid grid-cols-1 gap-2 md:grid-cols-4">
              <select
                className={CSSD_INPUT_CLASS}
                aria-label="Source Department"
                value={recDeptId}
                onChange={(e) => setRecDeptId(e.target.value)}
                required
              >
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
              <select
                className={CSSD_INPUT_CLASS}
                aria-label="Instrument Set"
                value={recSetId}
                onChange={(e) => setRecSetId(e.target.value)}
                required
              >
                {sets.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.set_code} - {s.name}
                  </option>
                ))}
              </select>
              <input
                className={CSSD_INPUT_CLASS}
                aria-label="Source Location"
                placeholder="e.g. OT-1"
                value={recLocation}
                onChange={(e) => setRecLocation(e.target.value)}
              />
              <Button type="submit">
                <PackagePlus className="mr-1.5 h-4 w-4" aria-hidden="true" />
                Log Dirty Receipt
              </Button>
            </form>
          </Card>

          <Card className="space-y-2">
            <h2 className="text-sm font-semibold text-ink">Decontamination Queue</h2>
            {deconOrders.length === 0 ? (
              <EmptyState title="No decontamination orders" description="Receive dirty instruments above." />
            ) : (
              <ul className="divide-y divide-line text-sm">
                {deconOrders.map((d) => (
                  <li key={d.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                    <div>
                      <div className="font-medium">
                        {d.order_code} (Receipt: {d.receipt_code})
                      </div>
                      <div className="text-xs text-muted">
                        {d.workstation} • {d.cleaning_method}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge
                        label={d.status}
                        tone={d.status === "inspection_passed" ? "ok" : "warn"}
                      />
                      {d.status === "pending" && (
                        <Button
                          type="button"
                          variant="secondary"
                          onClick={() =>
                            void advanceDecontamination(d.id, { status: "in_progress" }).then(loadAll)
                          }
                        >
                          Start Decon
                        </Button>
                      )}
                      {d.status === "in_progress" && (
                        <Button
                          type="button"
                          variant="secondary"
                          onClick={() =>
                            void advanceDecontamination(d.id, { status: "completed" }).then(loadAll)
                          }
                        >
                          Complete Decon
                        </Button>
                      )}
                      {d.status === "completed" && (
                        <Button
                          type="button"
                          onClick={() =>
                            void advanceDecontamination(d.id, {
                              status: "inspection_passed",
                            }).then(loadAll)
                          }
                        >
                          Pass Inspection
                        </Button>
                      )}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      )}

      {tab === "packaging" && (
        <div className="space-y-4">
          <Card className="space-y-3">
            <h2 className="text-sm font-semibold text-ink">Assemble &amp; Package Instrument Set</h2>
            <form onSubmit={handlePackageSet} className="grid grid-cols-1 gap-2 md:grid-cols-4">
              <select
                className={CSSD_INPUT_CLASS}
                aria-label="Set to Package"
                value={pkgSetId}
                onChange={(e) => setPkgSetId(e.target.value)}
                required
              >
                {sets.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                  </option>
                ))}
              </select>
              <select
                className={CSSD_INPUT_CLASS}
                aria-label="Decontamination Order"
                value={pkgDeconId}
                onChange={(e) => setPkgDeconId(e.target.value)}
              >
                <option value="">Direct / Verified Set</option>
                {deconOrders
                  .filter((d) => d.status === "inspection_passed")
                  .map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.order_code} ({d.receipt_code})
                    </option>
                  ))}
              </select>
              <select
                className={CSSD_INPUT_CLASS}
                aria-label="Packaging Type"
                value={pkgType}
                onChange={(e) => setPkgType(e.target.value)}
              >
                <option value="rigid_container">Rigid Container</option>
                <option value="wrap">CSR Wrap</option>
                <option value="pouch">Sterilization Pouch</option>
                <option value="tray">Wrapped Tray</option>
              </select>
              <Button type="submit">Create Package</Button>
            </form>
          </Card>
          <Card>
            <ul className="divide-y divide-line text-sm">
              {packages.map((p) => (
                <li key={p.id} className="flex items-center justify-between py-2">
                  <div>
                    <div className="font-medium">
                      {p.package_code} — {p.instrument_set_name}
                    </div>
                    <div className="text-xs text-muted">Type: {p.packaging_type}</div>
                  </div>
                  <StatusBadge
                    label={p.assembly_status}
                    tone={p.assembly_status === "sterile_stored" ? "ok" : "neutral"}
                  />
                </li>
              ))}
            </ul>
          </Card>
        </div>
      )}

      {tab === "sterilization" && (
        <div className="space-y-4">
          <Card className="space-y-3">
            <h2 className="text-sm font-semibold text-ink">Load Sterilization Batch</h2>
            <form onSubmit={handleCreateBatch} className="grid grid-cols-1 gap-2 md:grid-cols-3">
              <select
                className={CSSD_INPUT_CLASS}
                aria-label="Equipment"
                value={batchEqId}
                onChange={(e) => setBatchEqId(e.target.value)}
                required
              >
                {equipment.map((eq) => (
                  <option key={eq.id} value={eq.id}>
                    {eq.name} ({eq.operational_status})
                  </option>
                ))}
              </select>
              <select
                className={CSSD_INPUT_CLASS}
                aria-label="Packaged Set"
                value={batchPkgId}
                onChange={(e) => setBatchPkgId(e.target.value)}
                required
              >
                <option value="">Select packaged set...</option>
                {packages
                  .filter((p) => p.assembly_status === "packaged")
                  .map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.package_code} — {p.instrument_set_name}
                    </option>
                  ))}
              </select>
              <Button type="submit">Load Batch</Button>
            </form>
          </Card>

          <Card>
            <ul className="divide-y divide-line text-sm">
              {batches.map((b) => (
                <li key={b.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                  <div>
                    <div className="font-medium">
                      {b.batch_code} — {b.equipment_name} ({b.sterilization_method})
                    </div>
                    <div className="text-xs text-muted">
                      Packages: {b.package_codes.join(", ")} • Chem: {b.chemical_indicator_result} •
                      Bio: {b.biological_indicator_result}
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge
                      label={b.cycle_status}
                      tone={
                        b.cycle_status === "released"
                          ? "ok"
                          : b.cycle_status === "recalled" || b.cycle_status === "rejected"
                            ? "error"
                            : "warn"
                      }
                    />
                    {b.cycle_status === "loaded" && (
                      <Button
                        type="button"
                        variant="secondary"
                        onClick={() =>
                          void advanceCssdBatch(b.id, { cycle_status: "running" }).then(loadAll)
                        }
                      >
                        Start Cycle
                      </Button>
                    )}
                    {b.cycle_status === "running" && (
                      <Button
                        type="button"
                        variant="secondary"
                        onClick={() =>
                          void advanceCssdBatch(b.id, {
                            cycle_status: "passed",
                            physical_params_ok: true,
                            chemical_indicator_result: "pass",
                            biological_indicator_result: "pass",
                          }).then(loadAll)
                        }
                      >
                        Record Passing Monitoring
                      </Button>
                    )}
                    {b.cycle_status === "passed" && (
                      <Button type="button" onClick={() => setReleaseTarget(b)}>
                        <ShieldCheck className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                        Release Batch
                      </Button>
                    )}
                    {b.cycle_status === "released" && (
                      <Button
                        type="button"
                        variant="danger"
                        onClick={() => setRecallTarget(b)}
                      >
                        <AlertTriangle className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                        Recall
                      </Button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          </Card>

          <ConfirmDialog
            open={Boolean(releaseTarget)}
            title="Confirm Batch Release"
            message={
              releaseTarget
                ? `Release sterilization batch ${releaseTarget.batch_code} to sterile storage? All indicators must have passed.`
                : ""
            }
            confirmLabel="Release Batch"
            onConfirm={handleConfirmRelease}
            onCancel={() => setReleaseTarget(null)}
          />
          <ConfirmDialog
            open={Boolean(recallTarget)}
            title="Confirm Batch Recall"
            message={
              recallTarget
                ? `Initiate recall for batch ${recallTarget.batch_code}? All associated packages will be marked RECALLED.`
                : ""
            }
            confirmLabel="Initiate Recall"
            onConfirm={handleConfirmRecall}
            onCancel={() => setRecallTarget(null)}
          />
        </div>
      )}

      {tab === "storage" && (
        <div className="space-y-4">
          <Card className="space-y-3">
            <h2 className="text-sm font-semibold text-ink">Issue Sterile Package to Department</h2>
            <form onSubmit={handleDistribute} className="grid grid-cols-1 gap-2 md:grid-cols-4">
              <select
                className={CSSD_INPUT_CLASS}
                value={distPkgId}
                onChange={(e) => setDistPkgId(e.target.value)}
                required
              >
                <option value="">Select sterile package...</option>
                {packages
                  .filter((p) => p.assembly_status === "sterile_stored")
                  .map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.package_code} — {p.instrument_set_name}
                    </option>
                  ))}
              </select>
              <select
                className={CSSD_INPUT_CLASS}
                value={distBatchId}
                onChange={(e) => setDistBatchId(e.target.value)}
                required
              >
                <option value="">Select released batch...</option>
                {batches
                  .filter((b) => b.cycle_status === "released")
                  .map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.batch_code}
                    </option>
                  ))}
              </select>
              <select
                className={CSSD_INPUT_CLASS}
                value={distDeptId}
                onChange={(e) => setDistDeptId(e.target.value)}
                required
              >
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
              <Button type="submit">
                <CheckCircle2 className="mr-1.5 h-4 w-4" aria-hidden="true" />
                Issue Sterile Set
              </Button>
            </form>
          </Card>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <Card className="space-y-2">
              <h2 className="text-sm font-semibold text-ink">Recent Distributions</h2>
              <ul className="divide-y divide-line text-sm">
                {distributions.map((d) => (
                  <li key={d.id} className="py-1.5">
                    {d.distribution_code}: {d.package_code} ({d.batch_code}) →{" "}
                    {d.destination_department_name}
                  </li>
                ))}
              </ul>
            </Card>
            <Card className="space-y-2">
              <h2 className="text-sm font-semibold text-ink">Recalls</h2>
              <ul className="divide-y divide-line text-sm">
                {recalls.map((r) => (
                  <li key={r.id} className="py-1.5">
                    <strong>{r.recall_code}</strong> ({r.batch_code}) — {r.reason}
                  </li>
                ))}
              </ul>
            </Card>
          </div>
        </div>
      )}

      {tab === "masters" && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <Card className="space-y-3">
            <h2 className="text-sm font-semibold text-ink">Instrument Categories &amp; Sets</h2>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                await createCssdCategory({ code: catCode.toUpperCase(), name: catName });
                setCatCode("");
                setCatName("");
                await loadAll();
              }}
              className="flex gap-2"
            >
              <input
                className={CSSD_INPUT_CLASS}
                placeholder="Cat Code"
                value={catCode}
                onChange={(e) => setCatCode(e.target.value)}
                required
              />
              <input
                className={CSSD_INPUT_CLASS}
                placeholder="Category Name"
                value={catName}
                onChange={(e) => setCatName(e.target.value)}
                required
              />
              <Button type="submit">Add</Button>
            </form>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!categories[0]) return;
                await createCssdSet({
                  set_code: setCode.toUpperCase(),
                  name: setName,
                  category: categories[0].id,
                });
                setSetCode("");
                setSetName("");
                await loadAll();
              }}
              className="flex gap-2"
            >
              <input
                className={CSSD_INPUT_CLASS}
                placeholder="Set Code"
                value={setCode}
                onChange={(e) => setSetCode(e.target.value)}
                required
              />
              <input
                className={CSSD_INPUT_CLASS}
                placeholder="Set Name"
                value={setName}
                onChange={(e) => setSetName(e.target.value)}
                required
              />
              <Button type="submit">Add Set</Button>
            </form>
          </Card>

          <Card className="space-y-3">
            <h2 className="text-sm font-semibold text-ink">Instruments &amp; Equipment</h2>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                if (!categories[0]) return;
                await createCssdInstrument({
                  instrument_code: instCode.toUpperCase(),
                  name: instName,
                  category: categories[0].id,
                });
                setInstCode("");
                setInstName("");
                await loadAll();
              }}
              className="flex gap-2"
            >
              <input
                className={CSSD_INPUT_CLASS}
                placeholder="Inst Code"
                value={instCode}
                onChange={(e) => setInstCode(e.target.value)}
                required
              />
              <input
                className={CSSD_INPUT_CLASS}
                placeholder="Instrument Name"
                value={instName}
                onChange={(e) => setInstName(e.target.value)}
                required
              />
              <Button type="submit">Add</Button>
            </form>
            <form
              onSubmit={async (e) => {
                e.preventDefault();
                await createCssdEquipment({
                  equipment_code: eqCode.toUpperCase(),
                  name: eqName,
                });
                setEqCode("");
                setEqName("");
                await loadAll();
              }}
              className="flex gap-2"
            >
              <input
                className={CSSD_INPUT_CLASS}
                placeholder="Autoclave Code"
                value={eqCode}
                onChange={(e) => setEqCode(e.target.value)}
                required
              />
              <input
                className={CSSD_INPUT_CLASS}
                placeholder="Equipment Name"
                value={eqName}
                onChange={(e) => setEqName(e.target.value)}
                required
              />
              <Button type="submit">Add Eq</Button>
            </form>
            <div className="text-xs text-muted">
              {instruments.length} instruments • {equipment.length} sterilizers
            </div>
          </Card>
        </div>
      )}

      {tab === "traceability" && (
        <Card className="space-y-3">
          <form onSubmit={handleSearchTraceability} className="flex gap-2">
            <input
              className={CSSD_INPUT_CLASS}
              aria-label="Traceability search"
              placeholder="Search by Package code, Batch code, or Set code..."
              value={traceQuery}
              onChange={(e) => setTraceQuery(e.target.value)}
            />
            <Button type="submit">
              <Search className="mr-1.5 h-4 w-4" aria-hidden="true" />
              Trace
            </Button>
          </form>
          {traceRows.length === 0 ? (
            <EmptyState
              title="No traceability matches"
              description="Enter a package, batch, or set code to inspect full sterilization lineage."
            />
          ) : (
            <ul className="divide-y divide-line text-sm">
              {traceRows.map((row) => (
                <li key={row.package_code} className="py-2">
                  <div className="font-medium">
                    {row.package_code} — {row.instrument_set} ({row.assembly_status})
                  </div>
                  <div className="text-xs text-muted">
                    Receipt: {row.receipt_code ?? "N/A"} • Batches:{" "}
                    {row.batches.map((b) => `${b.batch_code} (${b.cycle_status})`).join(", ") || "None"}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      )}
    </div>
  );
}
