import { useCallback, useEffect, useState, type FormEvent } from "react";
import { CheckCircle2, Download, Plus, RefreshCw, Sparkles, Truck } from "lucide-react";

import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { fetchAdminDepartments, fetchEmployees } from "@/features/hr/api";
import type { HrDepartment, HrEmployeeSummary } from "@/features/hr/types";
import type { V4PortalMeta } from "@/features/iam/portals";

import {
  advanceLaundryBatch,
  assignHskTask,
  createHskCategory,
  createHskIncident,
  createHskTask,
  createLinenItem,
  distributeLinen,
  downloadHousekeepingCsv,
  extractHskError,
  fetchHskCategories,
  fetchHskIncidents,
  fetchHskOverview,
  fetchHskSchedules,
  fetchHskTasks,
  fetchLaundryBatches,
  fetchLinenDistributions,
  fetchLinenItems,
  recordLinenCollection,
  resolveHskIncident,
  runDueHskSchedules,
  transitionHskTask,
} from "./api";
import {
  HSK_INPUT_CLASS,
  type HskCategory,
  type HskCleaningTask,
  type HskIncident,
  type HskLaundryBatch,
  type HskLinenDistribution,
  type HskLinenItem,
  type HskOverviewMetrics,
  type HskSchedule,
} from "./types";

type HskTab = "overview" | "tasks" | "schedules" | "incidents" | "laundry";

export function HousekeepingWorkspace({ portal }: { portal: V4PortalMeta }) {
  const [tab, setTab] = useState<HskTab>("overview");
  const [overview, setOverview] = useState<HskOverviewMetrics | null>(null);
  const [departments, setDepartments] = useState<HrDepartment[]>([]);
  const [employees, setEmployees] = useState<HrEmployeeSummary[]>([]);
  const [categories, setCategories] = useState<HskCategory[]>([]);
  const [schedules, setSchedules] = useState<HskSchedule[]>([]);
  const [tasks, setTasks] = useState<HskCleaningTask[]>([]);
  const [incidents, setIncidents] = useState<HskIncident[]>([]);
  const [linenItems, setLinenItems] = useState<HskLinenItem[]>([]);
  const [batches, setBatches] = useState<HskLaundryBatch[]>([]);
  const [distributions, setDistributions] = useState<HskLinenDistribution[]>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  // Task filters & creation
  const [taskSearch, setTaskSearch] = useState("");
  const [taskStatusFilter, setTaskStatusFilter] = useState("");
  const [newTaskCat, setNewTaskCat] = useState("");
  const [newTaskDept, setNewTaskDept] = useState("");
  const [newTaskLocation, setNewTaskLocation] = useState("");
  const [newTaskPriority, setNewTaskPriority] = useState("normal");

  // Category creation
  const [catCode, setCatCode] = useState("");
  const [catName, setCatName] = useState("");

  // Incident creation
  const [incDept, setIncDept] = useState("");
  const [incLocation, setIncLocation] = useState("");
  const [incDesc, setIncDesc] = useState("");

  // Laundry forms
  const [linenCode, setLinenCode] = useState("");
  const [linenName, setLinenName] = useState("");
  const [colLinenId, setColLinenId] = useState("");
  const [colDeptId, setColDeptId] = useState("");
  const [colQty, setColQty] = useState("10");
  const [distLinenId, setDistLinenId] = useState("");
  const [distDeptId, setDistDeptId] = useState("");
  const [distQty, setDistQty] = useState("5");

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, depts, empRes, cats, scheds, tks, incs, lItems, lBatches, lDist] =
        await Promise.all([
          fetchHskOverview(),
          fetchAdminDepartments(),
          fetchEmployees({ page_size: 100 }),
          fetchHskCategories(),
          fetchHskSchedules(),
          fetchHskTasks({ q: taskSearch.trim() || undefined, status: taskStatusFilter || undefined }),
          fetchHskIncidents(),
          fetchLinenItems(),
          fetchLaundryBatches(),
          fetchLinenDistributions(),
        ]);
      setOverview(ov);
      setDepartments(depts);
      setEmployees(empRes.data);
      setCategories(cats);
      setSchedules(scheds);
      setTasks(tks);
      setIncidents(incs);
      setLinenItems(lItems);
      setBatches(lBatches);
      setDistributions(lDist);
      setNewTaskCat((p) => p || cats[0]?.id || "");
      setNewTaskDept((p) => p || depts[0]?.id || "");
      setIncDept((p) => p || depts[0]?.id || "");
      setColLinenId((p) => p || lItems[0]?.id || "");
      setColDeptId((p) => p || depts[0]?.id || "");
      setDistLinenId((p) => p || lItems[0]?.id || "");
      setDistDeptId((p) => p || depts[0]?.id || "");
    } catch (err) {
      setError(extractHskError(err));
    } finally {
      setLoading(false);
    }
  }, [taskSearch, taskStatusFilter]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleCreateTask = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setFeedback(null);
    try {
      const created = await createHskTask({
        category: newTaskCat,
        department: newTaskDept,
        location_label: newTaskLocation.trim(),
        priority: newTaskPriority,
        scheduled_at: new Date().toISOString(),
      });
      setNewTaskLocation("");
      setFeedback(`Created cleaning task ${created.task_code}.`);
      await loadAll();
    } catch (err) {
      setError(extractHskError(err));
    }
  };

  const handleAssignTask = async (taskId: string, employeeId: string) => {
    if (!employeeId) return;
    setError(null);
    try {
      await assignHskTask(taskId, { assigned_employee: employeeId });
      setFeedback("Task assigned.");
      await loadAll();
    } catch (err) {
      setError(extractHskError(err));
    }
  };

  const handleTaskTransition = async (task: HskCleaningTask, toStatus: string) => {
    setError(null);
    try {
      const updates = task.checklist_snapshot.map((i) => ({
        item_id: i.item_id,
        completed: true,
      }));
      await transitionHskTask(task.id, {
        status: toStatus,
        checklist_updates: updates,
        remarks: `Transitioned to ${toStatus}`,
      });
      setFeedback(`Task ${task.task_code} marked ${toStatus}.`);
      await loadAll();
    } catch (err) {
      setError(extractHskError(err));
    }
  };

  const handleCreateCategory = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await createHskCategory({
        code: catCode.trim().toUpperCase(),
        name: catName.trim(),
        requires_verification: true,
      });
      setCatCode("");
      setCatName("");
      setFeedback("Cleaning category created.");
      await loadAll();
    } catch (err) {
      setError(extractHskError(err));
    }
  };

  const handleRunDueSchedules = async () => {
    setError(null);
    try {
      const res = await runDueHskSchedules();
      setFeedback(`Generated ${res.created_count} scheduled task(s).`);
      await loadAll();
    } catch (err) {
      setError(extractHskError(err));
    }
  };

  const handleCreateIncident = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await createHskIncident({
        department: incDept,
        location_label: incLocation.trim(),
        description: incDesc.trim(),
      });
      setIncLocation("");
      setIncDesc("");
      setFeedback("Housekeeping incident logged.");
      await loadAll();
    } catch (err) {
      setError(extractHskError(err));
    }
  };

  const handleCreateLinenItem = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await createLinenItem({
        code: linenCode.trim().toUpperCase(),
        name: linenName.trim(),
        total_stock: 50,
        clean_stock: 20,
      });
      setLinenCode("");
      setLinenName("");
      setFeedback("Linen item created.");
      await loadAll();
    } catch (err) {
      setError(extractHskError(err));
    }
  };

  const handleCollectLinen = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await recordLinenCollection({
        department: colDeptId,
        linen_item: colLinenId,
        quantity: Number(colQty),
        classification: "soiled",
        collected_at: new Date().toISOString(),
      });
      setFeedback("Dirty linen collection & laundry batch recorded.");
      await loadAll();
    } catch (err) {
      setError(extractHskError(err));
    }
  };

  const handleMarkBatchReady = async (batch: HskLaundryBatch) => {
    setError(null);
    try {
      await advanceLaundryBatch(batch.id, {
        status: "ready_for_distribution",
        clean_quantity: batch.received_quantity,
        rejected_quantity: 0,
        damaged_quantity: 0,
      });
      setFeedback(`Batch ${batch.batch_code} inspected & ready for distribution.`);
      await loadAll();
    } catch (err) {
      setError(extractHskError(err));
    }
  };

  const handleDistributeLinen = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await distributeLinen({
        department: distDeptId,
        linen_item: distLinenId,
        quantity: Number(distQty),
        issued_at: new Date().toISOString(),
      });
      setFeedback("Clean linen issued to department.");
      await loadAll();
    } catch (err) {
      setError(extractHskError(err));
    }
  };

  if (loading && !overview) return <LoadingState message="Loading Housekeeping & Laundry..." />;

  return (
    <div className="space-y-4">
      <Card className="v4-hero text-white" style={{ background: portal.accent }}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-bold">Housekeeping &amp; Laundry Management (FR-HSK)</h1>
            <p className="text-sm opacity-90">
              Hospital sanitation tasks, bed cleaning coordination, checklists, incidents &amp; linen lifecycle.
            </p>
          </div>
          <Button type="button" variant="secondary" onClick={() => void downloadHousekeepingCsv()}>
            <Download className="mr-1.5 h-4 w-4" aria-hidden="true" />
            Export Tasks CSV
          </Button>
        </div>
      </Card>

      <div className="flex flex-wrap gap-2">
        {(
          [
            ["overview", "Overview"],
            ["tasks", `Cleaning Tasks (${tasks.length})`],
            ["schedules", "Schedules & Masters"],
            ["incidents", `Incidents (${incidents.length})`],
            ["laundry", "Laundry & Linen"],
          ] as Array<[HskTab, string]>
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
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4 lg:grid-cols-6">
            <Card>
              <div className="text-xs text-muted">Total Tasks</div>
              <div className="text-2xl font-bold">{overview.housekeeping.total_tasks}</div>
            </Card>
            <Card>
              <div className="text-xs text-muted">Pending / Assigned</div>
              <div className="text-2xl font-bold text-amber-700">
                {overview.housekeeping.pending_tasks}
              </div>
            </Card>
            <Card>
              <div className="text-xs text-muted">Verification Pending</div>
              <div className="text-2xl font-bold">{overview.housekeeping.verification_pending}</div>
            </Card>
            <Card>
              <div className="text-xs text-muted">Batches In Process</div>
              <div className="text-2xl font-bold">{overview.laundry.batches_in_process}</div>
            </Card>
            <Card>
              <div className="text-xs text-muted">Clean Linen Stock</div>
              <div className="text-2xl font-bold text-emerald-700">
                {overview.laundry.clean_linen_available}
              </div>
            </Card>
            <Card>
              <div className="text-xs text-muted">Linen Dispatched</div>
              <div className="text-2xl font-bold">{overview.laundry.total_dispatched}</div>
            </Card>
          </div>
        </div>
      )}

      {tab === "tasks" && (
        <div className="space-y-4">
          <Card className="space-y-3">
            <h2 className="text-sm font-semibold text-ink">Create Cleaning Task</h2>
            <form onSubmit={handleCreateTask} className="grid grid-cols-1 gap-2 md:grid-cols-5">
              <select
                className={HSK_INPUT_CLASS}
                aria-label="Category"
                value={newTaskCat}
                onChange={(e) => setNewTaskCat(e.target.value)}
                required
              >
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
              <select
                className={HSK_INPUT_CLASS}
                aria-label="Department"
                value={newTaskDept}
                onChange={(e) => setNewTaskDept(e.target.value)}
                required
              >
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
              <input
                className={HSK_INPUT_CLASS}
                aria-label="Location"
                placeholder="Ward / Room / Bed label"
                value={newTaskLocation}
                onChange={(e) => setNewTaskLocation(e.target.value)}
                required
              />
              <select
                className={HSK_INPUT_CLASS}
                aria-label="Priority"
                value={newTaskPriority}
                onChange={(e) => setNewTaskPriority(e.target.value)}
              >
                <option value="low">Low</option>
                <option value="normal">Normal</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </select>
              <Button type="submit">
                <Plus className="mr-1.5 h-4 w-4" aria-hidden="true" />
                Create Task
              </Button>
            </form>
          </Card>

          <Card className="space-y-3">
            <div className="flex flex-wrap gap-2">
              <input
                className={`${HSK_INPUT_CLASS} max-w-xs`}
                aria-label="Search tasks"
                placeholder="Search code or location..."
                value={taskSearch}
                onChange={(e) => setTaskSearch(e.target.value)}
              />
              <select
                className={`${HSK_INPUT_CLASS} max-w-xs`}
                aria-label="Filter task status"
                value={taskStatusFilter}
                onChange={(e) => setTaskStatusFilter(e.target.value)}
              >
                <option value="">All Statuses</option>
                <option value="pending">Pending</option>
                <option value="assigned">Assigned</option>
                <option value="in_progress">In Progress</option>
                <option value="verification_pending">Verification Pending</option>
                <option value="verified">Verified</option>
              </select>
            </div>

            {tasks.length === 0 ? (
              <EmptyState title="No cleaning tasks" description="Create a cleaning task above." />
            ) : (
              <ul className="divide-y divide-line text-sm">
                {tasks.map((t) => (
                  <li key={t.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
                    <div>
                      <div className="font-medium">
                        {t.task_code} — {t.location_label} ({t.category_name})
                      </div>
                      <div className="text-xs text-muted">
                        {t.department_name} • Priority: {t.priority} • Assigned:{" "}
                        {t.assigned_employee_name ?? "Unassigned"} • Bed:{" "}
                        {t.bed_readiness_status}
                      </div>
                    </div>
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge
                        label={t.status}
                        tone={t.status === "verified" ? "ok" : "warn"}
                      />
                      {t.status === "pending" && (
                        <select
                          aria-label={`Assign ${t.task_code}`}
                          className={`${HSK_INPUT_CLASS} w-40`}
                          defaultValue=""
                          onChange={(e) => void handleAssignTask(t.id, e.target.value)}
                        >
                          <option value="">Assign employee...</option>
                          {employees.map((emp) => (
                            <option key={emp.id} value={emp.id}>
                              {emp.full_name}
                            </option>
                          ))}
                        </select>
                      )}
                      {t.status === "assigned" && (
                        <Button
                          type="button"
                          variant="secondary"
                          onClick={() => void handleTaskTransition(t, "in_progress")}
                        >
                          <Sparkles className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                          Start
                        </Button>
                      )}
                      {t.status === "in_progress" && (
                        <Button
                          type="button"
                          variant="secondary"
                          onClick={() => void handleTaskTransition(t, "verification_pending")}
                        >
                          Submit for Verify
                        </Button>
                      )}
                      {(t.status === "completed" || t.status === "verification_pending") && (
                        <Button
                          type="button"
                          onClick={() => void handleTaskTransition(t, "verified")}
                        >
                          <CheckCircle2 className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                          Verify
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

      {tab === "schedules" && (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <Card className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-ink">Cleaning Schedules</h2>
              <Button type="button" variant="secondary" onClick={() => void handleRunDueSchedules()}>
                <RefreshCw className="mr-1.5 h-4 w-4" aria-hidden="true" />
                Run Due Schedules
              </Button>
            </div>
            {schedules.length === 0 ? (
              <EmptyState title="No schedules" description="No cleaning schedules configured." />
            ) : (
              <ul className="divide-y divide-line text-sm">
                {schedules.map((s) => (
                  <li key={s.id} className="py-2">
                    <div className="font-medium">{s.title}</div>
                    <div className="text-xs text-muted">
                      {s.department_name} • {s.frequency} • Next: {s.next_run_date}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card className="space-y-3">
            <h2 className="text-sm font-semibold text-ink">Cleaning Categories</h2>
            <form onSubmit={handleCreateCategory} className="flex gap-2">
              <input
                className={HSK_INPUT_CLASS}
                placeholder="Code (e.g. TERM)"
                value={catCode}
                onChange={(e) => setCatCode(e.target.value)}
                required
              />
              <input
                className={HSK_INPUT_CLASS}
                placeholder="Category Name"
                value={catName}
                onChange={(e) => setCatName(e.target.value)}
                required
              />
              <Button type="submit">Add</Button>
            </form>
            <ul className="divide-y divide-line text-sm">
              {categories.map((c) => (
                <li key={c.id} className="py-1.5">
                  <strong>{c.code}</strong> — {c.name}
                </li>
              ))}
            </ul>
          </Card>
        </div>
      )}

      {tab === "incidents" && (
        <div className="space-y-4">
          <Card className="space-y-3">
            <h2 className="text-sm font-semibold text-ink">Report Housekeeping Incident</h2>
            <form onSubmit={handleCreateIncident} className="grid grid-cols-1 gap-2 md:grid-cols-4">
              <select
                className={HSK_INPUT_CLASS}
                value={incDept}
                onChange={(e) => setIncDept(e.target.value)}
                required
              >
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </select>
              <input
                className={HSK_INPUT_CLASS}
                placeholder="Location"
                value={incLocation}
                onChange={(e) => setIncLocation(e.target.value)}
                required
              />
              <input
                className={HSK_INPUT_CLASS}
                placeholder="Incident description"
                value={incDesc}
                onChange={(e) => setIncDesc(e.target.value)}
                required
              />
              <Button type="submit">Log Incident</Button>
            </form>
          </Card>
          <Card>
            {incidents.length === 0 ? (
              <EmptyState title="No incidents" description="No housekeeping incidents reported." />
            ) : (
              <ul className="divide-y divide-line text-sm">
                {incidents.map((inc) => (
                  <li key={inc.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                    <div>
                      <div className="font-medium">
                        {inc.incident_code} — {inc.location_label}
                      </div>
                      <div className="text-xs text-muted">{inc.description}</div>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge label={inc.status} tone={inc.status === "resolved" ? "ok" : "warn"} />
                      {inc.status !== "resolved" && inc.status !== "closed" && (
                        <Button
                          type="button"
                          variant="secondary"
                          onClick={() => void resolveHskIncident(inc.id, "Resolved by supervisor")}
                        >
                          Resolve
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

      {tab === "laundry" && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <Card className="space-y-3">
              <h2 className="text-sm font-semibold text-ink">Dirty Linen Collection</h2>
              <form onSubmit={handleCollectLinen} className="grid grid-cols-1 gap-2">
                <select
                  className={HSK_INPUT_CLASS}
                  value={colDeptId}
                  onChange={(e) => setColDeptId(e.target.value)}
                  required
                >
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.name}
                    </option>
                  ))}
                </select>
                <div className="flex gap-2">
                  <select
                    className={HSK_INPUT_CLASS}
                    value={colLinenId}
                    onChange={(e) => setColLinenId(e.target.value)}
                    required
                  >
                    {linenItems.map((l) => (
                      <option key={l.id} value={l.id}>
                        {l.name} (Clean: {l.clean_stock})
                      </option>
                    ))}
                  </select>
                  <input
                    className={`${HSK_INPUT_CLASS} w-28`}
                    type="number"
                    min="1"
                    value={colQty}
                    onChange={(e) => setColQty(e.target.value)}
                    required
                  />
                </div>
                <Button type="submit">Record Collection &amp; Batch</Button>
              </form>
            </Card>

            <Card className="space-y-3">
              <h2 className="text-sm font-semibold text-ink">Issue Clean Linen</h2>
              <form onSubmit={handleDistributeLinen} className="grid grid-cols-1 gap-2">
                <select
                  className={HSK_INPUT_CLASS}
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
                <div className="flex gap-2">
                  <select
                    className={HSK_INPUT_CLASS}
                    value={distLinenId}
                    onChange={(e) => setDistLinenId(e.target.value)}
                    required
                  >
                    {linenItems.map((l) => (
                      <option key={l.id} value={l.id}>
                        {l.name} (Clean: {l.clean_stock})
                      </option>
                    ))}
                  </select>
                  <input
                    className={`${HSK_INPUT_CLASS} w-28`}
                    type="number"
                    min="1"
                    value={distQty}
                    onChange={(e) => setDistQty(e.target.value)}
                    required
                  />
                </div>
                <Button type="submit">
                  <Truck className="mr-1.5 h-4 w-4" aria-hidden="true" />
                  Issue Clean Linen
                </Button>
              </form>
            </Card>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <Card className="space-y-3">
              <h2 className="text-sm font-semibold text-ink">Laundry Batches</h2>
              {batches.length === 0 ? (
                <EmptyState title="No batches" description="Collect dirty linen to create a batch." />
              ) : (
                <ul className="divide-y divide-line text-sm">
                  {batches.map((b) => (
                    <li key={b.id} className="flex items-center justify-between py-2">
                      <div>
                        <div className="font-medium">
                          {b.batch_code} — {b.linen_item_name}
                        </div>
                        <div className="text-xs text-muted">
                          Received: {b.received_quantity} • Clean: {b.clean_quantity} • Dispatched:{" "}
                          {b.dispatched_quantity}
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <StatusBadge label={b.status} />
                        {b.status === "received" && (
                          <Button
                            type="button"
                            variant="secondary"
                            onClick={() => void advanceLaundryBatch(b.id, { status: "sorting" }).then(loadAll)}
                          >
                            Sort
                          </Button>
                        )}
                        {b.status === "inspection" && (
                          <Button
                            type="button"
                            onClick={() => void handleMarkBatchReady(b)}
                          >
                            Approve Clean
                          </Button>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card className="space-y-3">
              <h2 className="text-sm font-semibold text-ink">Linen Masters &amp; Distributions</h2>
              <form onSubmit={handleCreateLinenItem} className="flex gap-2">
                <input
                  className={HSK_INPUT_CLASS}
                  placeholder="Code (e.g. LIN-BS)"
                  value={linenCode}
                  onChange={(e) => setLinenCode(e.target.value)}
                  required
                />
                <input
                  className={HSK_INPUT_CLASS}
                  placeholder="Linen Name"
                  value={linenName}
                  onChange={(e) => setLinenName(e.target.value)}
                  required
                />
                <Button type="submit">Add</Button>
              </form>
              <ul className="divide-y divide-line text-xs">
                {distributions.slice(0, 5).map((d) => (
                  <li key={d.id} className="py-1.5">
                    {d.distribution_code}: {d.quantity} × {d.linen_item_name} → {d.department_name}
                  </li>
                ))}
              </ul>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
