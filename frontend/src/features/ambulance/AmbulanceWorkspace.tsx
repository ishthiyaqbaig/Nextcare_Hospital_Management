import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Download, Plus, Search, Truck } from "lucide-react";

import {
  EmptyState,
  ErrorState,
  LoadingState,
} from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { V4PortalMeta } from "@/features/iam/portals";

import {
  cancelEmergencyRequest,
  createEmergencyRequest,
  createFuelExpense,
  dispatchAmbulance,
  extractAmbulanceError,
  fetchAmbulanceCategories,
  fetchAmbulanceDrivers,
  fetchAmbulanceFleet,
  fetchAmbulanceOverview,
  fetchAmbulanceTrips,
  fetchComplianceDocuments,
  fetchEmergencyRequests,
  fetchFuelExpenses,
  fetchMaintenanceLogs,
  fetchPatientTransports,
  getTripsCsvUrl,
  registerAmbulance,
  returnAmbulanceToService,
  transitionTrip,
} from "./api";
import type {
  AmbulanceCategory,
  AmbulanceComplianceDocument,
  AmbulanceDashboardSummary,
  AmbulanceDriver,
  AmbulanceMaintenanceLog,
  AmbulanceTrip,
  AmbulanceVehicle,
  EmergencyTransportRequest,
  FuelExpenseRecord,
  PatientTransportRecord,
} from "./types";

type AmbSubTab =
  | "overview"
  | "fleet"
  | "drivers"
  | "requests_dispatch"
  | "trips_transport"
  | "maintenance_compliance";

const INPUT_CLASS =
  "w-full rounded-xl border border-line bg-surface px-3 py-2 text-sm text-ink outline-none focus:border-teal";

function statusTone(status: string): "ok" | "warn" | "error" | "neutral" {
  if (["available", "completed", "valid", "renewed"].includes(status)) return "ok";
  if (
    [
      "dispatched",
      "on_trip",
      "in_progress",
      "en_route_pickup",
      "in_transit",
      "under_maintenance",
      "expiring_soon",
      "pending",
      "new",
      "assigned",
    ].includes(status)
  ) {
    return "warn";
  }
  if (["cancelled", "expired", "unavailable", "interrupted", "suspended"].includes(status)) {
    return "error";
  }
  return "neutral";
}

export function AmbulanceWorkspace({ portal }: { portal: V4PortalMeta }) {
  const [subTab, setSubTab] = useState<AmbSubTab>("overview");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");

  const [overview, setOverview] = useState<AmbulanceDashboardSummary | null>(null);
  const [categories, setCategories] = useState<AmbulanceCategory[]>([]);
  const [fleet, setFleet] = useState<AmbulanceVehicle[]>([]);
  const [drivers, setDrivers] = useState<AmbulanceDriver[]>([]);
  const [requests, setRequests] = useState<EmergencyTransportRequest[]>([]);
  const [trips, setTrips] = useState<AmbulanceTrip[]>([]);
  const [transports, setTransports] = useState<PatientTransportRecord[]>([]);
  const [expenses, setExpenses] = useState<FuelExpenseRecord[]>([]);
  const [maintenance, setMaintenance] = useState<AmbulanceMaintenanceLog[]>([]);
  const [compliance, setCompliance] = useState<AmbulanceComplianceDocument[]>([]);

  // Registration form
  const [regNo, setRegNo] = useState("");
  const [catId, setCatId] = useState("");
  const [make, setMake] = useState("");
  const [modelName, setModelName] = useState("");

  // Emergency request form
  const [contactPerson, setContactPerson] = useState("");
  const [contactNumber, setContactNumber] = useState("");
  const [pickupLoc, setPickupLoc] = useState("");
  const [destLoc, setDestLoc] = useState("");
  const [reqPriority, setReqPriority] = useState("high");

  // Dispatch form
  const [dispReqId, setDispReqId] = useState("");
  const [dispAmbId, setDispAmbId] = useState("");
  const [dispDrvId, setDispDrvId] = useState("");

  // Expense form
  const [expAmbId, setExpAmbId] = useState("");
  const [expAmount, setExpAmount] = useState("");
  const [expLiters, setExpLiters] = useState("");

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, cats, flt, drv, reqs, trps, trns, exps, mnt, cmp] = await Promise.all([
        fetchAmbulanceOverview(),
        fetchAmbulanceCategories(),
        fetchAmbulanceFleet({
          status: statusFilter || undefined,
          search: search || undefined,
        }),
        fetchAmbulanceDrivers(),
        fetchEmergencyRequests(),
        fetchAmbulanceTrips(),
        fetchPatientTransports(),
        fetchFuelExpenses(),
        fetchMaintenanceLogs(),
        fetchComplianceDocuments(),
      ]);
      setOverview(ov);
      setCategories(cats);
      setFleet(flt);
      setDrivers(drv);
      setRequests(reqs);
      setTrips(trps);
      setTransports(trns);
      setExpenses(exps);
      setMaintenance(mnt);
      setCompliance(cmp);
      if (!catId && cats[0]) setCatId(cats[0].id);
      if (!expAmbId && flt[0]) setExpAmbId(flt[0].id);
    } catch (e) {
      setError(extractAmbulanceError(e));
    } finally {
      setLoading(false);
    }
  }, [statusFilter, search, catId, expAmbId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  async function handleRegisterAmbulance(e: FormEvent) {
    e.preventDefault();
    setActionMsg(null);
    try {
      await registerAmbulance({
        registration_number: regNo,
        category: catId,
        make,
        model_name: modelName,
      });
      setRegNo("");
      setMake("");
      setModelName("");
      setActionMsg("Ambulance registered.");
      await loadAll();
    } catch (err) {
      setError(extractAmbulanceError(err));
    }
  }

  async function handleCreateRequest(e: FormEvent) {
    e.preventDefault();
    setActionMsg(null);
    try {
      await createEmergencyRequest({
        source: "emergency_dept",
        contact_person: contactPerson,
        contact_number: contactNumber,
        pickup_location: pickupLoc,
        destination: destLoc,
        priority: reqPriority,
      });
      setContactPerson("");
      setContactNumber("");
      setPickupLoc("");
      setDestLoc("");
      setActionMsg("Emergency transport request created.");
      await loadAll();
    } catch (err) {
      setError(extractAmbulanceError(err));
    }
  }

  async function handleDispatch(e: FormEvent) {
    e.preventDefault();
    setActionMsg(null);
    try {
      await dispatchAmbulance({
        emergency_request_id: dispReqId,
        ambulance_id: dispAmbId,
        driver_id: dispDrvId,
      });
      setDispReqId("");
      setDispAmbId("");
      setDispDrvId("");
      setActionMsg("Ambulance dispatched.");
      await loadAll();
    } catch (err) {
      setError(extractAmbulanceError(err));
    }
  }

  async function handleCompleteTrip(trip: AmbulanceTrip) {
    try {
      await transitionTrip(trip.id, {
        status: "completed",
        end_odometer: (trip.start_odometer ?? 0) + 10,
      });
      setActionMsg(`Trip ${trip.trip_number} completed.`);
      await loadAll();
    } catch (err) {
      setError(extractAmbulanceError(err));
    }
  }

  async function handleCancelRequest(req: EmergencyTransportRequest) {
    const reason = window.prompt("Enter cancellation reason:")?.trim();
    if (!reason) return;
    try {
      await cancelEmergencyRequest(req.id, reason);
      setActionMsg(`Request ${req.request_number} cancelled.`);
      await loadAll();
    } catch (err) {
      setError(extractAmbulanceError(err));
    }
  }

  async function handleLogExpense(e: FormEvent) {
    e.preventDefault();
    try {
      await createFuelExpense({
        ambulance: expAmbId,
        expense_type: "fuel",
        amount: expAmount,
        fuel_liters: expLiters || undefined,
      });
      setExpAmount("");
      setExpLiters("");
      setActionMsg("Fuel/expense recorded.");
      await loadAll();
    } catch (err) {
      setError(extractAmbulanceError(err));
    }
  }

  async function handleReturnToService(logId: string) {
    try {
      await returnAmbulanceToService(logId);
      setActionMsg("Ambulance approved for return to service.");
      await loadAll();
    } catch (err) {
      setError(extractAmbulanceError(err));
    }
  }

  if (loading && !overview) {
    return <LoadingState message="Loading Ambulance Management workspace..." />;
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-ink flex items-center gap-2">
            <Truck className="h-5 w-5 text-teal" />
            Ambulance & Emergency Transport (FR-AMB)
          </h2>
          <p className="text-sm text-mut">
            {portal.name} • Fleet dispatch, driver eligibility, trip tracking, patient transport & compliance.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <a
            href={getTripsCsvUrl()}
            className="inline-flex items-center gap-2 rounded-full border border-line px-4 py-2 text-xs font-semibold text-ink hover:bg-surface"
          >
            <Download className="h-3.5 w-3.5" />
            Export Trips CSV
          </a>
        </div>
      </div>

      {error && <ErrorState message={error} onRetry={() => void loadAll()} />}
      {actionMsg && (
        <Card className="border border-teal/40 bg-teal/5 p-3 text-sm text-ink">{actionMsg}</Card>
      )}

      <div className="flex flex-wrap gap-2">
        {(
          [
            ["overview", "Dashboard"],
            ["fleet", "Fleet & Registration"],
            ["drivers", "Drivers & Staff"],
            ["requests_dispatch", "Requests & Dispatch"],
            ["trips_transport", "Trips & Patient Transport"],
            ["maintenance_compliance", "Maintenance, Fuel & Compliance"],
          ] as [AmbSubTab, string][]
        ).map(([id, label]) => (
          <Button
            key={id}
            type="button"
            variant={subTab === id ? "default" : "secondary"}
            onClick={() => setSubTab(id)}
          >
            {label}
          </Button>
        ))}
      </div>

      {subTab === "overview" && overview && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <Card className="p-4">
            <div className="text-xs text-mut">Total / Available Fleet</div>
            <div className="mt-1 text-2xl font-bold text-ink">
              {overview.available_ambulances} / {overview.total_ambulances}
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-mut">Dispatched / On Trip</div>
            <div className="mt-1 text-2xl font-bold text-ink">
              {overview.dispatched_ambulances + overview.on_trip_ambulances}
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-mut">Pending / Active Requests</div>
            <div className="mt-1 text-2xl font-bold text-ink">
              {overview.pending_requests} / {overview.active_requests}
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-mut">Completed Trips / Distance</div>
            <div className="mt-1 text-2xl font-bold text-ink">
              {overview.completed_trips} ({overview.total_distance_km} km)
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-mut">Available Drivers</div>
            <div className="mt-1 text-xl font-bold text-ink">{overview.available_drivers}</div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-mut">Under Maintenance</div>
            <div className="mt-1 text-xl font-bold text-ink">
              {overview.under_maintenance_ambulances}
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-mut">Operational Expenses</div>
            <div className="mt-1 text-xl font-bold text-ink">
              ₹{overview.total_operational_expense}
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-mut">Expiring Docs / Licences</div>
            <div className="mt-1 text-xl font-bold text-ink">
              {overview.expiring_documents_count} / {overview.expiring_licences_count}
            </div>
          </Card>
        </div>
      )}

      {subTab === "fleet" && (
        <div className="space-y-4">
          <Card className="p-4">
            <h3 className="mb-3 text-sm font-semibold">Register Ambulance</h3>
            <form onSubmit={handleRegisterAmbulance} className="grid gap-3 sm:grid-cols-5">
              <input
                className={INPUT_CLASS}
                placeholder="Registration No (e.g. TS09EM1001)"
                value={regNo}
                onChange={(e) => setRegNo(e.target.value)}
                required
              />
              <select
                className={INPUT_CLASS}
                value={catId}
                onChange={(e) => setCatId(e.target.value)}
                required
              >
                <option value="">Select Category</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
              <input
                className={INPUT_CLASS}
                placeholder="Make"
                value={make}
                onChange={(e) => setMake(e.target.value)}
              />
              <input
                className={INPUT_CLASS}
                placeholder="Model"
                value={modelName}
                onChange={(e) => setModelName(e.target.value)}
              />
              <Button type="submit">
                <Plus className="mr-1 h-4 w-4" /> Register
              </Button>
            </form>
          </Card>

          <Card className="p-4 space-y-3">
            <div className="flex flex-wrap gap-2 items-center justify-between">
              <div className="relative w-64">
                <Search className="absolute left-3 top-2.5 h-4 w-4 text-mut" />
                <input
                  className={`${INPUT_CLASS} pl-9`}
                  placeholder="Search fleet..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>
              <select
                className={`${INPUT_CLASS} w-48`}
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
              >
                <option value="">All Statuses</option>
                <option value="available">Available</option>
                <option value="dispatched">Dispatched</option>
                <option value="on_trip">On Trip</option>
                <option value="under_maintenance">Under Maintenance</option>
              </select>
            </div>

            {fleet.length === 0 ? (
              <EmptyState title="No ambulances registered" description="Register a vehicle above to begin." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-line text-xs text-mut">
                      <th className="py-2">Code</th>
                      <th className="py-2">Registration</th>
                      <th className="py-2">Category</th>
                      <th className="py-2">Vehicle</th>
                      <th className="py-2">Odometer</th>
                      <th className="py-2">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {fleet.map((v) => (
                      <tr key={v.id} className="border-b border-line/50">
                        <td className="py-2 font-mono">{v.ambulance_code}</td>
                        <td className="py-2 font-semibold">{v.registration_number}</td>
                        <td className="py-2">{v.category_name}</td>
                        <td className="py-2">{`${v.make} ${v.model_name}`.trim() || "—"}</td>
                        <td className="py-2">{v.current_odometer} km</td>
                        <td className="py-2">
                          <StatusBadge label={v.status} tone={statusTone(v.status)} />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}

      {subTab === "drivers" && (
        <Card className="p-4">
          <h3 className="mb-3 text-sm font-semibold">Drivers & Shift Eligibility</h3>
          {drivers.length === 0 ? (
            <EmptyState title="No drivers configured" description="Link HR employees as ambulance drivers via API." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-line text-xs text-mut">
                    <th className="py-2">Employee</th>
                    <th className="py-2">Name</th>
                    <th className="py-2">Licence</th>
                    <th className="py-2">Expiry</th>
                    <th className="py-2">Duty Status</th>
                  </tr>
                </thead>
                <tbody>
                  {drivers.map((d) => (
                    <tr key={d.id} className="border-b border-line/50">
                      <td className="py-2 font-mono">{d.employee_code}</td>
                      <td className="py-2">{d.driver_name}</td>
                      <td className="py-2">{d.licence_number}</td>
                      <td className="py-2">{d.licence_expiry_date}</td>
                      <td className="py-2">
                        <StatusBadge label={d.duty_status} tone={statusTone(d.duty_status)} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {subTab === "requests_dispatch" && (
        <div className="space-y-4">
          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="p-4">
              <h3 className="mb-3 text-sm font-semibold">New Emergency Request</h3>
              <form onSubmit={handleCreateRequest} className="grid gap-3">
                <input
                  className={INPUT_CLASS}
                  placeholder="Contact Person"
                  value={contactPerson}
                  onChange={(e) => setContactPerson(e.target.value)}
                  required
                />
                <input
                  className={INPUT_CLASS}
                  placeholder="Contact Number"
                  value={contactNumber}
                  onChange={(e) => setContactNumber(e.target.value)}
                  required
                />
                <input
                  className={INPUT_CLASS}
                  placeholder="Pickup Location"
                  value={pickupLoc}
                  onChange={(e) => setPickupLoc(e.target.value)}
                  required
                />
                <input
                  className={INPUT_CLASS}
                  placeholder="Destination"
                  value={destLoc}
                  onChange={(e) => setDestLoc(e.target.value)}
                  required
                />
                <select
                  className={INPUT_CLASS}
                  value={reqPriority}
                  onChange={(e) => setReqPriority(e.target.value)}
                >
                  <option value="critical">Critical</option>
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </select>
                <Button type="submit">Create Emergency Request</Button>
              </form>
            </Card>

            <Card className="p-4">
              <h3 className="mb-3 text-sm font-semibold">Dispatch Ambulance</h3>
              <form onSubmit={handleDispatch} className="grid gap-3">
                <select
                  className={INPUT_CLASS}
                  value={dispReqId}
                  onChange={(e) => setDispReqId(e.target.value)}
                  required
                >
                  <option value="">Select Request</option>
                  {requests
                    .filter((r) => ["new", "pending", "accepted"].includes(r.status))
                    .map((r) => (
                      <option key={r.id} value={r.id}>
                        {r.request_number} — {r.pickup_location} ({r.priority})
                      </option>
                    ))}
                </select>
                <select
                  className={INPUT_CLASS}
                  value={dispAmbId}
                  onChange={(e) => setDispAmbId(e.target.value)}
                  required
                >
                  <option value="">Select Available Ambulance</option>
                  {fleet
                    .filter((a) => a.status === "available")
                    .map((a) => (
                      <option key={a.id} value={a.id}>
                        {a.ambulance_code} ({a.registration_number})
                      </option>
                    ))}
                </select>
                <select
                  className={INPUT_CLASS}
                  value={dispDrvId}
                  onChange={(e) => setDispDrvId(e.target.value)}
                  required
                >
                  <option value="">Select Available Driver</option>
                  {drivers
                    .filter((d) => d.duty_status === "available")
                    .map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.employee_code} — {d.driver_name}
                      </option>
                    ))}
                </select>
                <Button type="submit">Dispatch Now</Button>
              </form>
            </Card>
          </div>

          <Card className="p-4">
            <h3 className="mb-3 text-sm font-semibold">Emergency Requests</h3>
            {requests.length === 0 ? (
              <EmptyState title="No emergency requests" description="Requests will appear here." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-line text-xs text-mut">
                      <th className="py-2">Request #</th>
                      <th className="py-2">Pickup → Destination</th>
                      <th className="py-2">Priority</th>
                      <th className="py-2">Status</th>
                      <th className="py-2">Actions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {requests.map((r) => (
                      <tr key={r.id} className="border-b border-line/50">
                        <td className="py-2 font-mono">{r.request_number}</td>
                        <td className="py-2">
                          {r.pickup_location} → {r.destination}
                        </td>
                        <td className="py-2">
                          <StatusBadge label={r.priority} tone={statusTone(r.priority)} />
                        </td>
                        <td className="py-2">
                          <StatusBadge label={r.status} tone={statusTone(r.status)} />
                        </td>
                        <td className="py-2">
                          {!["completed", "cancelled"].includes(r.status) && (
                            <Button
                              type="button"
                              variant="secondary"
                              onClick={() => void handleCancelRequest(r)}
                            >
                              Cancel
                            </Button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}

      {subTab === "trips_transport" && (
        <div className="space-y-4">
          <Card className="p-4">
            <h3 className="mb-3 text-sm font-semibold">Trips</h3>
            {trips.length === 0 ? (
              <EmptyState title="No trips recorded" description="Dispatch an ambulance to create a trip." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-line text-xs text-mut">
                      <th className="py-2">Trip #</th>
                      <th className="py-2">Ambulance / Driver</th>
                      <th className="py-2">Route</th>
                      <th className="py-2">Distance</th>
                      <th className="py-2">Status</th>
                      <th className="py-2">Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {trips.map((t) => (
                      <tr key={t.id} className="border-b border-line/50">
                        <td className="py-2 font-mono">{t.trip_number}</td>
                        <td className="py-2">
                          {t.ambulance_code} / {t.driver_employee_code}
                        </td>
                        <td className="py-2">
                          {t.pickup_location} → {t.destination}
                        </td>
                        <td className="py-2">
                          {t.distance_km !== null ? `${t.distance_km} km` : "—"}
                        </td>
                        <td className="py-2">
                          <StatusBadge label={t.status} tone={statusTone(t.status)} />
                        </td>
                        <td className="py-2">
                          {!["completed", "cancelled"].includes(t.status) && (
                            <Button
                              type="button"
                              variant="secondary"
                              onClick={() => void handleCompleteTrip(t)}
                            >
                              Complete Trip
                            </Button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card className="p-4">
            <h3 className="mb-3 text-sm font-semibold">Patient Transportation Records</h3>
            {transports.length === 0 ? (
              <EmptyState title="No patient transport records" description="Patient handovers appear here." />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-line text-xs text-mut">
                      <th className="py-2">Transport #</th>
                      <th className="py-2">Reason</th>
                      <th className="py-2">Route</th>
                      <th className="py-2">Handover</th>
                    </tr>
                  </thead>
                  <tbody>
                    {transports.map((tr) => (
                      <tr key={tr.id} className="border-b border-line/50">
                        <td className="py-2 font-mono">{tr.transport_number}</td>
                        <td className="py-2">{tr.transport_reason}</td>
                        <td className="py-2">
                          {tr.pickup_location} → {tr.destination}
                        </td>
                        <td className="py-2">
                          <StatusBadge
                            label={tr.handover_confirmed ? "Confirmed" : "Pending"}
                            tone={tr.handover_confirmed ? "ok" : "warn"}
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
        </div>
      )}

      {subTab === "maintenance_compliance" && (
        <div className="space-y-4">
          <Card className="p-4">
            <h3 className="mb-3 text-sm font-semibold">Record Fuel Expense</h3>
            <form onSubmit={handleLogExpense} className="grid gap-3 sm:grid-cols-4">
              <select
                className={INPUT_CLASS}
                value={expAmbId}
                onChange={(e) => setExpAmbId(e.target.value)}
                required
              >
                <option value="">Select Ambulance</option>
                {fleet.map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.ambulance_code}
                  </option>
                ))}
              </select>
              <input
                className={INPUT_CLASS}
                type="number"
                step="0.01"
                placeholder="Fuel Liters"
                value={expLiters}
                onChange={(e) => setExpLiters(e.target.value)}
              />
              <input
                className={INPUT_CLASS}
                type="number"
                step="0.01"
                placeholder="Amount (INR)"
                value={expAmount}
                onChange={(e) => setExpAmount(e.target.value)}
                required
              />
              <Button type="submit">Log Expense</Button>
            </form>
          </Card>

          <div className="grid gap-4 lg:grid-cols-2">
            <Card className="p-4">
              <h3 className="mb-3 text-sm font-semibold">Maintenance Logs ({maintenance.length})</h3>
              {maintenance.length === 0 ? (
                <EmptyState title="No maintenance logs" description="Vehicle service records appear here." />
              ) : (
                <ul className="space-y-2 text-sm">
                  {maintenance.map((m) => (
                    <li
                      key={m.id}
                      className="flex items-center justify-between border-b border-line/50 pb-2"
                    >
                      <div>
                        <div className="font-semibold">
                          {m.ambulance_code} — {m.maintenance_type}
                        </div>
                        <div className="text-xs text-mut">{m.description || m.service_date}</div>
                      </div>
                      <div className="flex items-center gap-2">
                        <StatusBadge label={m.status} tone={statusTone(m.status)} />
                        {!m.return_to_service_approved && (
                          <Button
                            type="button"
                            variant="secondary"
                            onClick={() => void handleReturnToService(m.id)}
                          >
                            Approve RTS
                          </Button>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card className="p-4">
              <h3 className="mb-3 text-sm font-semibold">
                Compliance Documents ({compliance.length}) & Expenses ({expenses.length})
              </h3>
              {compliance.length === 0 ? (
                <EmptyState title="No compliance documents" description="Insurance/fitness records appear here." />
              ) : (
                <ul className="space-y-2 text-sm">
                  {compliance.map((c) => (
                    <li
                      key={c.id}
                      className="flex items-center justify-between border-b border-line/50 pb-2"
                    >
                      <div>
                        <div className="font-semibold">
                          {c.ambulance_code} — {c.document_type}
                        </div>
                        <div className="text-xs text-mut">
                          {c.document_number} • Exp: {c.expiry_date}
                        </div>
                      </div>
                      <StatusBadge label={c.status} tone={statusTone(c.status)} />
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
