import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { AlertTriangle, ArrowDownToLine, RefreshCw, ShieldCheck } from "lucide-react";

import { EmptyState, ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { apiRequest, type ApiErrorEnvelope } from "@/lib/api/client";

import {
  downloadMortuaryReport,
  listMortuaryRecords,
  listPreservationInspections,
  listReleaseRequests,
  searchMortuaryPatients,
  listStorageUnits,
  type MortuaryDashboard,
  type MortuaryRecord,
  type MortuaryPatientMatch,
  type PreservationInspection,
  type ReleaseRequest,
  type StorageUnit,
  type MortuaryPermission,
} from "./api";

type Panel = "Dashboard" | "Registration" | "Records" | "Storage" | "Inspections" | "Releases" | "Transfers" | "Reports" | "Audit";

function localDateTimeValue() {
  const now = new Date();
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
  return now.toISOString().slice(0, 16);
}

function errorText(error: unknown) {
  const candidate = error as ApiErrorEnvelope;
  return candidate?.error?.message || (error instanceof Error ? error.message : "The request could not be completed.");
}

function Metric({ label, value, tone = "plain" }: { label: string; value: number; tone?: "plain" | "warn" }) {
  return <Card className="space-y-1"><p className="text-xs uppercase tracking-wide text-muted">{label}</p><p className={`text-2xl font-bold ${tone === "warn" && value ? "text-danger" : "text-ink"}`}>{value}</p></Card>;
}

export function MortuaryWorkspace({ permissions }: { permissions: MortuaryPermission[] }) {
  const [panel, setPanel] = useState<Panel>("Dashboard");
  const [dashboard, setDashboard] = useState<MortuaryDashboard | null>(null);
  const [records, setRecords] = useState<MortuaryRecord[]>([]);
  const [units, setUnits] = useState<StorageUnit[]>([]);
  const [releases, setReleases] = useState<ReleaseRequest[]>([]);
  const [inspections, setInspections] = useState<PreservationInspection[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [patientSearch, setPatientSearch] = useState("");
  const [patientResults, setPatientResults] = useState<MortuaryPatientMatch[]>([]);
  const [selectedPatient, setSelectedPatient] = useState<MortuaryPatientMatch | null>(null);
  const [patientSearchError, setPatientSearchError] = useState("");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [saving, setSaving] = useState(false);

  const hasPermission = (resource: string, action: string) =>
    permissions.some((permission) => permission.resource === resource && permission.action === action);
  const isApprover = hasPermission("release", "approve");
  const canRegister = hasPermission("records", "create");
  const canReviewExternalDeath = hasPermission("death_verification", "approve");
  const canUpdateIdentification = hasPermission("identification", "update");
  const canAllocate = hasPermission("storage_allocation", "allocate");
  const canViewStorage = hasPermission("storage_unit", "view");
  const canAccessStorage = canViewStorage || hasPermission("storage_unit", "configure") || canAllocate;
  const canConfigureStorage = hasPermission("storage_unit", "configure");
  const canViewRelease = hasPermission("release", "view");
  const canAccessRelease = canViewRelease || hasPermission("release", "create") || isApprover || hasPermission("release", "release");
  const canViewInspection = hasPermission("inspection", "view");
  const canAccessInspection = canViewInspection || hasPermission("inspection", "create");
  const canViewContacts = hasPermission("contact", "view");
  const contactsAllowed = hasPermission("contact", "view") || hasPermission("contact", "create");
  const canCreateContacts = hasPermission("contact", "create");
  const canApproveContacts = hasPermission("contact", "approve");
  const canHandoverRelease = hasPermission("release", "release");
  const canViewTransfers = hasPermission("transfer", "view");
  const canCreateTransfers = hasPermission("transfer", "create");
  const canCompleteTransfers = hasPermission("transfer", "transfer");
  const canAccessTransfers = canViewTransfers || canCreateTransfers || canCompleteTransfers;
  const canViewBelongings = hasPermission("belongings", "view");
  const canViewDocuments = hasPermission("document", "view");
  const canAccessDocuments = canViewDocuments || hasPermission("document", "create");
  const canReviewDocuments = hasPermission("document", "update");
  const canDispose = hasPermission("disposal", "release");
  const canCreateBelongings = hasPermission("belongings", "create");
  const canUpdateBelongings = hasPermission("belongings", "update");
  const canCreateDocuments = hasPermission("document", "create");
  const canCreateInspections = hasPermission("inspection", "create");
  const canRequestRelease = hasPermission("release", "create");
  const canViewReports = hasPermission("reports", "view");
  const canViewAudit = hasPermission("audit", "view");
  const visiblePanels: Panel[] = [
    ...(hasPermission("records", "view") ? ["Dashboard" as const, "Records" as const] : []),
    ...(canRegister ? ["Registration" as const] : []),
    ...(canAccessStorage ? ["Storage" as const] : []),
    ...(canAccessInspection ? ["Inspections" as const] : []),
    ...(canAccessRelease ? ["Releases" as const] : []),
    ...(canAccessTransfers || hasPermission("disposal", "release") ? ["Transfers" as const] : []),
    ...(canViewReports ? ["Reports" as const] : []),
    ...(canViewAudit ? ["Audit" as const] : []),
  ];

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    const [dashboardResult, recordResult, unitResult, inspectionResult, releaseResult] = await Promise.allSettled([
      apiRequest<MortuaryDashboard>("/mortuary/dashboard/"),
      listMortuaryRecords(search),
      canViewStorage ? listStorageUnits() : Promise.resolve({ data: [] } as { data: StorageUnit[] }),
      canViewInspection ? listPreservationInspections() : Promise.resolve({ data: [] } as { data: PreservationInspection[] }),
      canViewRelease ? listReleaseRequests() : Promise.resolve({ data: [] } as { data: ReleaseRequest[] }),
    ]);
    if (dashboardResult.status === "fulfilled") setDashboard(dashboardResult.value.data);
    if (recordResult.status === "fulfilled") setRecords(recordResult.value.data);
    if (unitResult.status === "fulfilled") setUnits(unitResult.value.data);
    if (inspectionResult.status === "fulfilled") setInspections(inspectionResult.value.data);
    if (releaseResult.status === "fulfilled") setReleases(releaseResult.value.data);
    const primaryFailure = [dashboardResult, recordResult].find((result) => result.status === "rejected");
    if (primaryFailure?.status === "rejected") setError(errorText(primaryFailure.reason));
    setLoading(false);
  }, [canViewInspection, canViewRelease, canViewStorage, search]);

  useEffect(() => { void refresh(); }, [refresh]);

  const selectedRecord = useMemo(() => records.find((record) => record.id === selectedId) ?? null, [records, selectedId]);

  async function submitJson(path: string, body: unknown, successMessage: string) {
    setSaving(true);
    setMessage("");
    setError("");
    try {
      await apiRequest(path, { method: "POST", body: JSON.stringify(body) });
      setMessage(successMessage);
      await refresh();
      return true;
    } catch (requestError) {
      setError(errorText(requestError));
      return false;
    } finally {
      setSaving(false);
    }
  }

  async function registerRecord(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formNode = event.currentTarget;
    const form = new FormData(formNode);
    const externalName = String(form.get("name") ?? "").trim();
    if (!selectedPatient && !externalName) {
      setError("Choose a canonical patient or enter an external identity name.");
      return;
    }
    const ok = await submitJson("/mortuary/records/", {
      patient: selectedPatient?.id ?? null,
      admission: String(form.get("admissionId") ?? "").trim() || null,
      external_identity_name: selectedPatient ? "" : externalName,
      external_identity_reference: String(form.get("identity") ?? "").trim(),
      source_facility: String(form.get("source") ?? "").trim(),
      received_at: new Date(String(form.get("receivedAt"))).toISOString(),
      transferred_by_reference: String(form.get("transferredBy") ?? "").trim(),
      identification_tag: String(form.get("tag") ?? "").trim(),
      remarks: String(form.get("remarks") ?? "").trim(),
    }, "Mortuary admission registered.");
    if (ok) { formNode.reset(); setSelectedPatient(null); setPatientResults([]); }
  }

  async function lookupPatients(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPatientSearchError("");
    try { const result = await searchMortuaryPatients(patientSearch); setPatientResults(result.data); }
    catch (lookupError) { setPatientSearchError(errorText(lookupError)); setPatientResults([]); }
  }

  async function addStorageUnit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formNode = event.currentTarget;
    const form = new FormData(formNode);
    setSaving(true);
    try {
      await apiRequest("/mortuary/storage-units/", { method: "POST", body: JSON.stringify({ code: form.get("code"), name: form.get("name"), room: form.get("room"), capacity: Number(form.get("capacity") || 1) }) });
      setMessage("Storage unit created.");
      formNode.reset();
      await refresh();
    } catch (requestError) { setError(errorText(requestError)); }
    finally { setSaving(false); }
  }

  async function addInspection(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formNode = event.currentTarget;
    const form = new FormData(formNode);
    const payload = {
      record: form.get("record"), storage_unit: form.get("unit"), inspected_at: new Date(String(form.get("inspectedAt"))).toISOString(),
      condition: form.get("condition"), equipment_status: form.get("equipment"), result: form.get("result"),
      observations: form.get("observations"), corrective_action: form.get("correctiveAction"), reading_source: "manual",
      temperature_c: form.get("temperature") ? Number(form.get("temperature")) : null,
      humidity_percent: form.get("humidity") ? Number(form.get("humidity")) : null,
    };
    const ok = await submitJson("/mortuary/inspections/", payload, "Manual preservation inspection saved.");
    if (ok) formNode.reset();
  }

  async function allocate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formNode = event.currentTarget;
    const form = new FormData(formNode);
    const recordId = String(form.get("record"));
    const ok = await submitJson(`/mortuary/records/${recordId}/storage/`, { storage_unit_id: form.get("unit") }, "Storage allocation recorded.");
    if (ok) formNode.reset();
  }

  async function addContact(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedRecord) return;
    const formNode = event.currentTarget;
    const form = new FormData(formNode);
    const ok = await submitJson(`/mortuary/records/${selectedRecord.id}/contacts/`, { full_name: form.get("name"), relationship: form.get("relationship"), phone: form.get("phone"), address: form.get("address"), identity_document_reference: form.get("identityRef") }, "Contact added as pending authorization.");
    if (ok) formNode.reset();
  }

  async function decideContact(contactId: string) {
    if (!window.confirm("Confirm that this representative's authority documents have been checked?")) return;
    await submitJson(`/mortuary/contacts/${contactId}/decision/`, { authorization_status: "authorized", remarks: "Authority documents checked by authorized approver." }, "Contact authorization recorded.");
  }

  async function requestRelease(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedRecord) return;
    const formNode = event.currentTarget;
    const form = new FormData(formNode);
    const ok = await submitJson(`/mortuary/records/${selectedRecord.id}/release-requests/`, { recipient_contact_id: form.get("recipient"), recipient_identity_reference: form.get("identityRef") }, "Release request submitted for controlled review.");
    if (ok) formNode.reset();
  }

  async function verifyExternalDeclaration(record: MortuaryRecord, event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!window.confirm(`Confirm the clinical death declaration review for ${record.mortuary_number}?`)) return;
    const formNode = event.currentTarget;
    const form = new FormData(formNode);
    const deathAt = String(form.get("deathAt") ?? "");
    if (!deathAt) return;
    const ok = await submitJson(`/mortuary/records/${record.id}/death-verification/`, {
      verification_status: form.get("verificationStatus"),
      death_at: new Date(deathAt).toISOString(),
      death_location: String(form.get("location") ?? "").trim(),
      death_declaration_reference: String(form.get("declaration") ?? "").trim(),
      declaring_professional_reference: String(form.get("professionalReference") ?? "").trim(),
      remarks: String(form.get("verificationRemarks") ?? "").trim(),
    }, "External death declaration review recorded.");
    if (ok) formNode.reset();
  }

  async function updateIdentification(record: MortuaryRecord) {
    if (!window.confirm(`Confirm the physical identity and tag for ${record.mortuary_number}?`)) return;
    await submitJson(`/mortuary/records/${record.id}/identification/`, { identification_status: "identified", remarks: "Identity and mortuary tag checked by authorized staff." }, "Identification verification recorded.");
  }

  async function decideRelease(release: ReleaseRequest, decision: "approve" | "hold" | "reject") {
    const prompt = decision === "approve"
      ? `Approve release for ${release.mortuary_number} to ${release.recipient_name}? The backend will recheck all clearance blockers.`
      : `Place the release request for ${release.mortuary_number} on hold?`;
    if (!window.confirm(prompt)) return;
    await submitJson(`/mortuary/release-requests/${release.id}/decision/`, { decision, reason: decision === "approve" ? "Reviewed by authorized approver." : "Held for further review." }, `Release request ${decision}d.`);
  }

  async function completeHandover(release: ReleaseRequest) {
    if (!window.confirm(`Record physical handover for ${release.mortuary_number} to ${release.recipient_name}?`)) return;
    await submitJson(`/mortuary/release-requests/${release.id}/handover/`, { acknowledgement: "Recipient identity checked and handover acknowledged." }, "Release handover recorded.");
  }

  async function exportReport() {
    setError("");
    try { await downloadMortuaryReport(); }
    catch (requestError) { setError(errorText(requestError)); }
  }

  if (loading && !dashboard && records.length === 0) return <LoadingState message="Loading mortuary operations…" />;
  if (error && !dashboard && records.length === 0) return <ErrorState title="Mortuary workspace unavailable" message={error} onRetry={() => void refresh()} />;

  return (
    <div className="space-y-5">
      <Card className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-primary">Facilities • FR-MOR</p>
            <h2 className="mt-1 text-2xl font-bold">Mortuary operations</h2>
            <p className="mt-1 max-w-3xl text-sm text-muted">A traceable register for deceased admissions, storage, preservation checks, authorized contacts and controlled handovers. Clinical death records remain in Medical Records.</p>
          </div>
          <Button type="button" variant="secondary" onClick={() => void refresh()} disabled={loading}><RefreshCw className="mr-2 h-4 w-4" />Refresh</Button>
        </div>
        <nav className="flex flex-wrap gap-2" aria-label="Mortuary sections">
          {visiblePanels.map((item) => <Button key={item} type="button" variant={panel === item ? "default" : "secondary"} onClick={() => setPanel(item)}>{item}</Button>)}
        </nav>
      </Card>

      {message && <div role="status" className="rounded-lg border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-900">{message}</div>}
      {error && <ErrorState title="Mortuary request failed" message={error} onRetry={() => void refresh()} />}

      {panel === "Dashboard" && dashboard && <div className="space-y-4">
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <Metric label="Total mortuary records" value={dashboard.total_records} />
          <Metric label="Current admissions" value={dashboard.current_admissions} />
          <Metric label="Storage units available" value={dashboard.available_storage_units} />
          <Metric label="Storage units occupied" value={dashboard.occupied_storage_units} />
          <Metric label="Pending identification" value={dashboard.pending_identification} tone="warn" />
          <Metric label="Pending documentation" value={dashboard.pending_documentation} tone="warn" />
          <Metric label="Awaiting release review" value={dashboard.awaiting_authorization} tone="warn" />
          <Metric label="Preservation alerts today" value={dashboard.preservation_alerts} tone="warn" />
        </div>
        <Card className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
          <p>Ready for release: <strong>{dashboard.ready_for_release}</strong></p><p>Completed releases: <strong>{dashboard.completed_releases}</strong></p>
          <p>Pending transfers: <strong>{dashboard.pending_transfers}</strong></p><p>Today’s admission / release: <strong>{dashboard.today_admissions} / {dashboard.today_releases}</strong></p>
        </Card>
      </div>}

      {panel === "Registration" && (canRegister ? <Card>
        <h3 className="mb-4 text-lg font-semibold">Register external deceased admission</h3>
        <p className="mb-4 text-sm text-muted">Search and link an existing patient whenever available. External registration is for people without a canonical patient record. A Medical Officer records and reviews external death facts after intake; patient-linked clinical facts remain with MRD.</p>
        <form className="mb-4 grid gap-2 sm:grid-cols-[1fr_auto]" onSubmit={lookupPatients}><label htmlFor="mortuary-patient-search" className="text-sm font-medium">Find canonical patient by name or UHID<input id="mortuary-patient-search" value={patientSearch} onChange={(event) => setPatientSearch(event.target.value)} className="mt-1 w-full rounded-md border border-line bg-canvas px-3 py-2" placeholder="Enter at least two characters" /></label><div className="self-end"><Button type="submit" variant="secondary">Search patient directory</Button></div></form>
        {patientSearchError && <ErrorState title="Patient lookup failed" message={patientSearchError} />}
        {patientResults.length > 0 && <Card className="mb-4 space-y-2">{patientResults.map((match) => <button type="button" key={match.id} onClick={() => { setSelectedPatient(match); setPatientResults([]); }} className="block w-full rounded-md border border-line p-3 text-left text-sm hover:bg-canvas"><strong>{match.full_name}</strong> · {match.uhid} · {match.identity_status} · {match.date_of_birth || `${match.approximate_age ?? "Age not recorded"} years`}</button>)}</Card>}
        {selectedPatient && <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-lg border border-primary/30 p-3 text-sm"><span>Linked patient: <strong>{selectedPatient.full_name}</strong> · {selectedPatient.uhid}</span><Button type="button" variant="secondary" onClick={() => setSelectedPatient(null)}>Remove patient</Button></div>}
        <form className="grid gap-4 md:grid-cols-2" onSubmit={registerRecord}>
          {!selectedPatient && <Field id="name" label="External identity name / description" required />}
          <Field id="identity" label="External identity reference" />
          {selectedPatient && <Field id="admissionId" label="IPD admission UUID (optional)" />}
          <Field id="source" label="Source facility / ward" />
          <Field id="receivedAt" label="Mortuary received at" type="datetime-local" required defaultValue={localDateTimeValue()} />
          <Field id="transferredBy" label="Transferred by" />
          <Field id="tag" label="Unique identification tag" required />
          <Field id="remarks" label="Receiving / condition remarks" />
          <div className="md:col-span-2"><Button disabled={saving}>{saving ? "Saving…" : "Register admission"}</Button></div>
        </form>
      </Card> : <EmptyState title="Registration permission required" description="Your Facilities grant does not include mortuary registration." />)}

      {panel === "Records" && <div className="space-y-4">
        <Card className="flex flex-col gap-3 sm:flex-row sm:items-end">
          <label className="flex-1 text-sm font-medium">Search mortuary number, name, or tag<input className="mt-1 w-full rounded-md border border-line bg-canvas px-3 py-2" value={search} onChange={(event) => setSearch(event.target.value)} /></label>
          <Button type="button" variant="secondary" onClick={() => void refresh()}>Search</Button>
        </Card>
        {records.length === 0 ? <EmptyState title="No mortuary records" description="New admissions will appear after they are registered." /> : <Card className="overflow-x-auto p-0"><table className="w-full min-w-[760px] text-left text-sm"><thead className="bg-canvas text-xs uppercase text-muted"><tr><th className="p-3">Mortuary ID</th><th className="p-3">Deceased</th><th className="p-3">Tag / identity</th><th className="p-3">Storage</th><th className="p-3">Status</th><th className="p-3">Action</th></tr></thead><tbody>{records.map((record) => <tr key={record.id} className="border-t border-line"><td className="p-3"><button className="font-semibold text-primary underline" onClick={() => setSelectedId(record.id)}>{record.mortuary_number}</button></td><td className="p-3">{record.patient_name_snapshot || record.external_identity_name || "Unidentified"}</td><td className="p-3">{record.identification_tag}<br /><span className="text-xs text-muted">{record.identification_status}</span></td><td className="p-3">{record.active_storage_code || "Unallocated"}</td><td className="p-3"><StatusBadge label={record.status.replaceAll("_", " ")} tone={record.status === "in_storage" ? "ok" : "warn"} /></td><td className="p-3">{record.identification_status !== "identified" && canUpdateIdentification && <Button type="button" variant="secondary" onClick={() => void updateIdentification(record)}>Verify identity</Button>}</td></tr>)}</tbody></table></Card>}
        {selectedRecord && <RecordDetails record={selectedRecord} canManageContacts={contactsAllowed} canViewContacts={canViewContacts} canCreateContacts={canCreateContacts} canApproveContacts={canApproveContacts} canReviewExternalDeath={canReviewExternalDeath} canViewBelongings={canViewBelongings} canCreateBelongings={canCreateBelongings} canUpdateBelongings={canUpdateBelongings} canViewTransfer={canViewTransfers} canCreateTransfer={canCreateTransfers} canCompleteTransfer={canCompleteTransfers} canViewDocuments={canViewDocuments} canAccessDocuments={canAccessDocuments} canCreateDocuments={canCreateDocuments} canReviewDocuments={canReviewDocuments} canDispose={canDispose} canRequestRelease={canRequestRelease} onAddContact={addContact} onDecideContact={decideContact} onRequestRelease={requestRelease} onVerifyExternal={verifyExternalDeclaration} onRefresh={refresh} />}
      </div>}

      {panel === "Storage" && <div className="space-y-4">
        {canAllocate && <Card className="space-y-3"><h3 className="font-semibold">Allocate or reassign storage</h3><form onSubmit={allocate} className="grid gap-3 sm:grid-cols-3"><SelectField id="record" label="Mortuary record" options={records.map((item) => [item.id, `${item.mortuary_number} · ${item.patient_name_snapshot || item.external_identity_name}`])} /><SelectField id="unit" label="Available storage" options={units.filter((unit) => ["available", "occupied"].includes(unit.status) && unit.occupied_count < unit.capacity).map((unit) => [unit.id, `${unit.code} · ${unit.room || unit.name} (${unit.occupied_count}/${unit.capacity})`])} /><div className="self-end"><Button disabled={saving}>Allocate storage</Button></div></form></Card>}
        {canConfigureStorage && <Card><h3 className="mb-3 font-semibold">Configure storage unit</h3><form onSubmit={addStorageUnit} className="grid gap-3 sm:grid-cols-5"><Field id="code" name="code" label="Unit code" required /><Field id="name" name="name" label="Unit name" required /><Field id="room" name="room" label="Room" /><Field id="capacity" name="capacity" label="Capacity" type="number" required defaultValue="1" /><div className="self-end"><Button disabled={saving}>Add unit</Button></div></form></Card>}
        {units.length === 0 ? <EmptyState title="No storage units configured" description="An authorized facilities manager can register rooms and compartments here." /> : <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">{units.map((unit) => <Card key={unit.id} className="flex items-start justify-between gap-3"><div><h3 className="font-semibold">{unit.code} · {unit.name}</h3><p className="text-sm text-muted">{unit.room || "Room not set"} · {unit.occupied_count}/{unit.capacity} occupied</p></div><StatusBadge label={unit.status.replaceAll("_", " ")} tone={unit.status === "available" ? "ok" : unit.status === "maintenance" ? "error" : "warn"} /></Card>)}</div>}
      </div>}

      {panel === "Inspections" && <div className="space-y-4">
        {canCreateInspections && <Card><div className="mb-4 flex gap-3"><AlertTriangle className="h-5 w-5 text-amber-600" /><div><h3 className="font-semibold">Preservation monitoring</h3><p className="text-sm text-muted">Readings are manual. No sensor integration is connected; the API rejects sensor-origin readings.</p></div></div><form onSubmit={addInspection} className="grid gap-3 md:grid-cols-3"><SelectField id="record" label="Record" options={records.map((item) => [item.id, item.mortuary_number])} /><SelectField id="unit" label="Storage unit" options={units.map((unit) => [unit.id, unit.code])} /><Field id="inspectedAt" label="Inspection time" type="datetime-local" required defaultValue={localDateTimeValue()} /><Field id="condition" label="Storage condition" required /><Field id="equipment" label="Equipment status" required /><SelectField id="result" label="Result" options={[["normal", "Normal"], ["alert", "Alert"], ["failed", "Failed"]]} /><Field id="temperature" label="Temperature °C (manual)" type="number" /><Field id="humidity" label="Humidity % (manual)" type="number" /><Field id="observations" label="Observations" /><Field id="correctiveAction" label="Corrective action (required for alert)" /><div className="md:col-span-3"><Button disabled={saving}>Save inspection</Button></div></form></Card>}
        {inspections.length === 0 ? <EmptyState title="No inspections recorded" description="Manual preservation checks will be listed here." /> : <div className="space-y-2">{inspections.slice(0, 20).map((inspection) => <Card key={inspection.id} className="flex flex-wrap items-center justify-between gap-2"><div><strong>{inspection.result.toUpperCase()}</strong> · {inspection.condition}<p className="text-xs text-muted">{new Date(inspection.inspected_at).toLocaleString()} · {inspection.equipment_status}</p></div><StatusBadge label={inspection.result} tone={inspection.result === "normal" ? "ok" : "error"} /></Card>)}</div>}
      </div>}

      {panel === "Releases" && <div className="space-y-3">
        {canViewRelease ? releases.length === 0 ? <EmptyState title="No release requests" description="Release requests and completed handovers will appear here." /> : releases.map((release) => <Card key={release.id} className="flex flex-wrap items-center justify-between gap-3"><div><h3 className="font-semibold">{release.mortuary_number} · {release.recipient_name}</h3><p className="text-sm text-muted">Requested {new Date(release.requested_at).toLocaleString()}</p><StatusBadge label={release.status} tone={release.status === "completed" ? "ok" : "warn"} /></div>{isApprover && <div className="flex flex-wrap gap-2">{release.status === "pending" && <><Button variant="secondary" onClick={() => void decideRelease(release, "hold")}>Hold</Button><Button onClick={() => void decideRelease(release, "approve")}>Approve</Button></>}{release.status === "approved" && canHandoverRelease && <Button onClick={() => void completeHandover(release)}><ShieldCheck className="mr-2 h-4 w-4" />Confirm handover</Button>}</div>}</Card>) : <EmptyState title="Release access restricted" description="Your role does not include release workflow access." />}
      </div>}

      {panel === "Transfers" && <div className="space-y-4"><Card><h3 className="font-semibold">Transfers and disposal</h3><p className="mt-2 text-sm text-muted">Initiate and complete authorized transfers from a selected record. Transfer completion requires a verified transfer authorization, current identification and MRD clearance. Disposal is restricted to approvers and requires a verified disposal authorization.</p><Button variant="secondary" onClick={() => setPanel("Records")}>Open a mortuary record</Button></Card>{selectedRecord && <RecordDetails record={selectedRecord} canManageContacts={false} canViewContacts={false} canCreateContacts={false} canApproveContacts={false} canReviewExternalDeath={canReviewExternalDeath} canViewBelongings={canViewBelongings} canCreateBelongings={canCreateBelongings} canUpdateBelongings={canUpdateBelongings} canViewTransfer={canViewTransfers} canCreateTransfer={canCreateTransfers} canCompleteTransfer={canCompleteTransfers} canViewDocuments={canViewDocuments} canAccessDocuments={canAccessDocuments} canCreateDocuments={canCreateDocuments} canReviewDocuments={canReviewDocuments} canDispose={canDispose} canRequestRelease={canRequestRelease} onAddContact={addContact} onDecideContact={decideContact} onRequestRelease={requestRelease} onVerifyExternal={verifyExternalDeclaration} onRefresh={refresh} />}</div>}
      {panel === "Reports" && <Card className="space-y-3"><h3 className="text-lg font-semibold">Mortuary register export</h3><p className="text-sm text-muted">Download current register rows from the live backend database. Date and status filters are also available on the API report endpoint.</p><Button onClick={() => void exportReport()}><ArrowDownToLine className="mr-2 h-4 w-4" />Download CSV register</Button></Card>}
      {panel === "Audit" && <AuditPanel />}
    </div>
  );
}

function Field({ id, label, name, type = "text", required, defaultValue }: { id: string; label: string; name?: string; type?: string; required?: boolean; defaultValue?: string }) {
  return <label htmlFor={id} className="block space-y-1 text-sm font-medium">{label}{required && <span className="text-danger"> *</span>}<input id={id} name={name ?? id} type={type} required={required} defaultValue={defaultValue} className="w-full rounded-md border border-line bg-canvas px-3 py-2" /></label>;
}

function SelectField({ id, label, options }: { id: string; label: string; options: string[][] }) {
  return <label htmlFor={id} className="block space-y-1 text-sm font-medium">{label}<select id={id} name={id} required className="w-full rounded-md border border-line bg-canvas px-3 py-2"><option value="">Select…</option>{options.map(([value, title]) => <option value={value} key={value}>{title}</option>)}</select></label>;
}

function RecordDetails({
  record,
  canManageContacts,
  canViewContacts,
  canCreateContacts,
  canApproveContacts,
  canReviewExternalDeath,
  canViewBelongings,
  canCreateBelongings,
  canUpdateBelongings,
  canViewTransfer,
  canCreateTransfer,
  canCompleteTransfer,
  canViewDocuments,
  canAccessDocuments,
  canCreateDocuments,
  canReviewDocuments,
  canDispose,
  canRequestRelease,
  onAddContact,
  onDecideContact,
  onRequestRelease,
  onVerifyExternal,
  onRefresh,
}: {
  record: MortuaryRecord;
  canManageContacts: boolean;
  canViewContacts: boolean;
  canCreateContacts: boolean;
  canApproveContacts: boolean;
  canReviewExternalDeath: boolean;
  canViewBelongings: boolean;
  canCreateBelongings: boolean;
  canUpdateBelongings: boolean;
  canViewTransfer: boolean;
  canCreateTransfer: boolean;
  canCompleteTransfer: boolean;
  canViewDocuments: boolean;
  canAccessDocuments: boolean;
  canCreateDocuments: boolean;
  canReviewDocuments: boolean;
  canDispose: boolean;
  canRequestRelease: boolean;
  onAddContact: (event: FormEvent<HTMLFormElement>) => void;
  onDecideContact: (contactId: string) => void;
  onRequestRelease: (event: FormEvent<HTMLFormElement>) => void;
  onVerifyExternal: (record: MortuaryRecord, event: FormEvent<HTMLFormElement>) => void;
  onRefresh: () => Promise<void>;
}) {
  type Contact = { id: string; full_name: string; relationship: string; identity_document_reference: string; authorization_status: string };
  type DocumentRef = { id: string; document_type: string; reference_number: string; verification_status: string };
  type Transfer = { id: string; transfer_reference: string; destination: string; status: string };
  type Belonging = { id: string; description: string; quantity: number; handed_to_name: string; handed_over_at: string | null };
  const [contacts, setContacts] = useState<Contact[]>([]);
  const [documents, setDocuments] = useState<DocumentRef[]>([]);
  const [transfers, setTransfers] = useState<Transfer[]>([]);
  const [belongings, setBelongings] = useState<Belonging[]>([]);
  const [detailError, setDetailError] = useState("");
  const loadDetail = useCallback(async () => {
    const [contactResult, documentResult, transferResult, belongingsResult] = await Promise.allSettled([
      canViewContacts ? apiRequest<Contact[]>(`/mortuary/records/${record.id}/contacts/`) : Promise.resolve({ data: [] } as { data: Contact[] }),
      canViewDocuments ? apiRequest<DocumentRef[]>(`/mortuary/records/${record.id}/documents/`) : Promise.resolve({ data: [] } as { data: DocumentRef[] }),
      canViewTransfer ? apiRequest<Transfer[]>(`/mortuary/records/${record.id}/transfers/`) : Promise.resolve({ data: [] } as { data: Transfer[] }),
      canViewBelongings ? apiRequest<Belonging[]>(`/mortuary/records/${record.id}/belongings/`) : Promise.resolve({ data: [] } as { data: Belonging[] }),
    ]);
    if (contactResult.status === "fulfilled") setContacts(contactResult.value.data);
    if (documentResult.status === "fulfilled") setDocuments(documentResult.value.data);
    if (transferResult.status === "fulfilled") setTransfers(transferResult.value.data);
    if (belongingsResult.status === "fulfilled") setBelongings(belongingsResult.value.data);
  }, [canViewContacts, canViewBelongings, canViewDocuments, canViewTransfer, record.id]);

  useEffect(() => { void loadDetail(); }, [loadDetail]);

  async function postAction(path: string, body: unknown, confirmMessage?: string) {
    if (confirmMessage && !window.confirm(confirmMessage)) return false;
    setDetailError("");
    try {
      await apiRequest(path, { method: "POST", body: JSON.stringify(body) });
      await onRefresh();
      await loadDetail();
      return true;
    } catch (actionError) { setDetailError(errorText(actionError)); return false; }
  }

  async function addDocument(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formNode = event.currentTarget;
    const form = new FormData(formNode);
    const ok = await postAction(`/mortuary/records/${record.id}/documents/`, { document_type: form.get("documentType"), reference_number: form.get("referenceNumber"), external_document_file_id: form.get("fileId"), issuing_authority: form.get("authority") });
    if (ok) formNode.reset();
  }

  async function addBelonging(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formNode = event.currentTarget;
    const form = new FormData(formNode);
    const ok = await postAction(`/mortuary/records/${record.id}/belongings/`, { description: form.get("description"), quantity: Number(form.get("quantity") || 1), condition: form.get("condition"), secure_storage_reference: form.get("storageRef"), received_at: new Date().toISOString() });
    if (ok) formNode.reset();
  }

  async function handoverBelonging(item: Belonging) {
    const recipient = window.prompt("Recipient name for belongings handover:");
    if (!recipient?.trim()) return;
    const acknowledgement = window.prompt("Acknowledgement reference:");
    if (!acknowledgement?.trim()) return;
    setDetailError("");
    try {
      await apiRequest(`/mortuary/records/${record.id}/belongings/`, { method: "PATCH", body: JSON.stringify({ belonging_id: item.id, handed_to_name: recipient.trim(), handover_reference: acknowledgement.trim(), handed_over_at: new Date().toISOString(), acknowledgement: acknowledgement.trim() }) });
      await loadDetail();
    } catch (actionError) { setDetailError(errorText(actionError)); }
  }

  async function createTransfer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formNode = event.currentTarget;
    const form = new FormData(formNode);
    const ok = await postAction(`/mortuary/records/${record.id}/transfers/`, { destination: form.get("destination"), reason: form.get("reason"), authorization_reference: form.get("transferAuth"), receiving_authority: form.get("receivingAuthority") });
    if (ok) formNode.reset();
  }

  async function disposeRecord() {
    const authorization = window.prompt("Verified disposal authorization reference:");
    if (!authorization?.trim()) return;
    const authority = window.prompt("Responsible authority:");
    if (!authority?.trim()) return;
    await postAction(`/mortuary/records/${record.id}/disposal/`, { authorization_reference: authorization.trim(), responsible_authority: authority.trim(), handover_acknowledgement: "Disposal completed under recorded authority." }, `Confirm authorized disposal of ${record.mortuary_number}?`);
  }

  return <Card className="space-y-4 border-primary/30">
    <div className="flex flex-wrap items-start justify-between gap-3"><div><h3 className="text-lg font-semibold">{record.mortuary_number}</h3><p className="text-sm text-muted">{record.patient_name_snapshot || record.external_identity_name || "Unidentified person"} · {record.identification_tag}</p></div><StatusBadge label={record.mrd_clearance?.is_cleared ? "MRD cleared" : "MRD clearance pending"} tone={record.mrd_clearance?.is_cleared ? "ok" : "warn"} /></div>
    <div className="grid gap-2 text-sm sm:grid-cols-3"><p>Admission: {record.status.replaceAll("_", " ")}</p><p>Identification: {record.identification_status}</p><p>Storage: {record.active_storage_code || "Not allocated"}</p><p>Case classification: {record.case_status.replaceAll("_", " ")}</p><p>Received: {new Date(record.received_at).toLocaleString()}</p></div>
    {record.patient === null && canReviewExternalDeath && <form className="grid gap-3 rounded-lg border border-primary/30 p-3 sm:grid-cols-2" onSubmit={(event) => onVerifyExternal(record, event)}>
      <h4 className="font-semibold sm:col-span-2">Medical Officer review of external death declaration</h4>
      <SelectField id="verificationStatus" label="Review decision" options={[["verified", "Verified"], ["rejected", "Rejected"], ["additional_documentation", "Additional documentation required"]]} />
      <Field id="deathAt" label="Date and time of death" type="datetime-local" required defaultValue={localDateTimeValue()} />
      <Field id="declaration" label="Death declaration reference" required />
      <Field id="professionalReference" label="Declaring professional reference" required />
      <Field id="location" label="Location of death" />
      <label htmlFor="verificationRemarks" className="space-y-1 text-sm font-medium sm:col-span-2">Clinical review remarks<textarea id="verificationRemarks" name="verificationRemarks" rows={2} className="w-full rounded-md border border-line bg-canvas px-3 py-2" /></label>
      <div className="sm:col-span-2"><Button>Record clinical review</Button></div>
    </form>}
    {detailError && <ErrorState title="Record action failed" message={detailError} />}
    {canManageContacts && <div className="space-y-3"><h4 className="font-semibold">Family and authorized contacts</h4><div className="space-y-2">{contacts.length ? contacts.map((contact) => <div key={contact.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line p-3 text-sm"><p>{contact.full_name} · {contact.relationship || "Relationship not set"} · {contact.authorization_status}</p>{canApproveContacts && contact.authorization_status === "pending" && <Button type="button" variant="secondary" onClick={() => onDecideContact(contact.id)}>Verify authorization</Button>}</div>) : <p className="text-sm text-muted">No contacts registered.</p>}</div>{canCreateContacts && <form className="grid gap-2 sm:grid-cols-2" onSubmit={onAddContact}><p className="font-semibold sm:col-span-2">Register a contact (pending authorization)</p><Field id="contactName" name="name" label="Full name" required /><Field id="contactRelationship" name="relationship" label="Relationship" /><Field id="contactPhone" name="phone" label="Phone" /><Field id="contactIdentityRef" name="identityRef" label="ID document reference" /><Field id="contactAddress" name="address" label="Address" /><div className="self-end"><Button>Add contact</Button></div></form>}{canRequestRelease && contacts.some((item) => item.authorization_status === "authorized") && <form className="grid gap-2 sm:grid-cols-3" onSubmit={onRequestRelease}><p className="font-semibold sm:col-span-3">Submit body release request</p><SelectField id="recipient" label="Authorized recipient" options={contacts.filter((item) => item.authorization_status === "authorized").map((item) => [item.id, item.full_name])} /><Field id="recipientIdentityRef" name="identityRef" label="Presented identity reference" required /><div className="self-end"><Button>Request release</Button></div></form>}</div>}
    {canAccessDocuments && <section className="space-y-3"><h4 className="font-semibold">Document references and clearance</h4><p className="text-xs text-muted">Binary uploads and signed downloads remain unavailable until the secure DocumentFile service is integrated. Add an existing secure file UUID; do not paste public file URLs.</p>{documents.map((document) => <div className="flex flex-wrap justify-between gap-2 border-b border-line py-2 text-sm" key={document.id}><span>{document.document_type} · {document.reference_number || "No reference"}</span><span>{document.verification_status}{canReviewDocuments && document.verification_status === "pending" && <Button className="ml-2" type="button" variant="secondary" onClick={() => void postAction(`/mortuary/documents/${document.id}/decision/`, { verification_status: "verified", remarks: "Reference checked against the secure source." }, "Confirm this supporting document was verified?")}>Verify</Button>}</span></div>)}{canCreateDocuments && <form onSubmit={addDocument} className="grid gap-2 sm:grid-cols-2"><SelectField id="documentType" label="Document type" options={[["death_declaration", "Death declaration"], ["identity_verification", "Identity verification"], ["release_authorization", "Release authorization"], ["transfer_authorization", "Transfer authorization"], ["disposal_authorization", "Disposal authorization"], ["authority_clearance", "Authority clearance"], ["other", "Other"]]} /><Field id="referenceNumber" label="Reference number" required /><Field id="fileId" label="Secure file UUID" required /><Field id="authority" label="Issuing authority" /><div className="sm:col-span-2"><Button>Add document reference</Button></div></form>}</section>}
    {(canViewBelongings || canCreateBelongings || canUpdateBelongings) && <section className="space-y-3"><h4 className="font-semibold">Personal belongings custody</h4>{belongings.map((item) => <div className="flex flex-wrap justify-between gap-2 border-b border-line py-2 text-sm" key={item.id}><span>{item.description} × {item.quantity} {item.handed_over_at ? `· handed to ${item.handed_to_name}` : "· in secure custody"}</span>{canUpdateBelongings && !item.handed_over_at && <Button type="button" variant="secondary" onClick={() => void handoverBelonging(item)}>Record handover</Button>}</div>)}{canCreateBelongings && <form onSubmit={addBelonging} className="grid gap-2 sm:grid-cols-2"><Field id="belongingDescription" name="description" label="Item description" required /><Field id="belongingQuantity" name="quantity" label="Quantity" type="number" required defaultValue="1" /><Field id="belongingCondition" name="condition" label="Condition" /><Field id="belongingStorage" name="storageRef" label="Secure storage reference" /><div className="sm:col-span-2"><Button>Register belongings</Button></div></form>}</section>}
    {(canViewTransfer || canCreateTransfer || canCompleteTransfer) && <section className="space-y-3"><h4 className="font-semibold">Authorized transfers</h4>{transfers.map((transfer) => <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line py-2 text-sm" key={transfer.id}><span>{transfer.transfer_reference} · {transfer.destination} · {transfer.status}</span>{canCompleteTransfer && transfer.status === "pending" && <Button type="button" onClick={() => void postAction(`/mortuary/transfers/${transfer.id}/complete/`, { handover_acknowledgement: `Handover acknowledged at ${new Date().toLocaleString()}.` }, `Confirm transfer ${transfer.transfer_reference} to ${transfer.destination}?`)}>Complete handover</Button>}</div>)}{canCreateTransfer && <form onSubmit={createTransfer} className="grid gap-2 sm:grid-cols-2"><Field id="transferDestination" name="destination" label="Destination" required /><Field id="transferAuth" name="transferAuth" label="Authorization reference" required /><Field id="transferAuthority" name="receivingAuthority" label="Receiving authority" /><Field id="transferReason" name="reason" label="Reason" required /><div className="sm:col-span-2"><Button>Create transfer request</Button></div></form>}</section>}
    {canDispose && <section className="border-t border-line pt-3"><h4 className="font-semibold">Restricted closeout</h4><p className="my-2 text-xs text-muted">Release, transfer, or disposal is blocked until required identity, documentation, and clinical/legal clearances are verified.</p><Button type="button" variant="danger" onClick={() => void disposeRecord()}>Record authorized disposal</Button></section>}
  </Card>;
}

function AuditPanel() {
  const [events, setEvents] = useState<Array<{ id: string; event_time_ist: string; actor_username: string; action: string; resource_type: string; outcome: string }>>([]);
  const [error, setError] = useState("");
  useEffect(() => { apiRequest<typeof events>("/mortuary/audit/?page_size=50").then((result) => setEvents(result.data)).catch((failure) => setError(errorText(failure))); }, []);
  if (error) return <ErrorState title="Audit history unavailable" message={error} />;
  if (!events.length) return <EmptyState title="No mortuary audit events" description="Operational events are written to the hospital audit ledger." />;
  return <Card className="overflow-x-auto p-0"><table className="w-full min-w-[650px] text-left text-sm"><thead className="bg-canvas text-xs uppercase text-muted"><tr><th className="p-3">Time</th><th className="p-3">Actor</th><th className="p-3">Action</th><th className="p-3">Resource</th><th className="p-3">Outcome</th></tr></thead><tbody>{events.map((event) => <tr className="border-t border-line" key={event.id}><td className="p-3">{event.event_time_ist}</td><td className="p-3">{event.actor_username}</td><td className="p-3">{event.action}</td><td className="p-3">{event.resource_type}</td><td className="p-3">{event.outcome}</td></tr>)}</tbody></table></Card>;
}
