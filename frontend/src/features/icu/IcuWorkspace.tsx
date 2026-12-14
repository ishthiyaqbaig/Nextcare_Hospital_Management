import { useCallback, useEffect, useState, type FormEvent } from "react";

import { ErrorState, LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

import {
  createIcuFlowsheet,
  getIcuOccupancy,
  getIcuStay,
  getIcuWorklistSummary,
  listIcuFlowsheets,
  listIcuStays,
  type IcuFlowsheet,
  type IcuStay,
  type IcuStayDetail,
} from "./api";

type ObservationForm = {
  temperature_c: string;
  heart_rate_bpm: string;
  respiratory_rate: string;
  systolic_bp_mmhg: string;
  diastolic_bp_mmhg: string;
  spo2_percent: string;
  shift_label: string;
  nursing_observations: string;
  clinical_alert_raised: boolean;
};

const emptyObservation: ObservationForm = {
  temperature_c: "",
  heart_rate_bpm: "",
  respiratory_rate: "",
  systolic_bp_mmhg: "",
  diastolic_bp_mmhg: "",
  spo2_percent: "",
  shift_label: "",
  nursing_observations: "",
  clinical_alert_raised: false,
};

function detailMessage(error: unknown): string {
  if (error && typeof error === "object" && "error" in error) {
    const value = error as { error?: { code?: string; message?: string } };
    return [value.error?.code, value.error?.message].filter(Boolean).join(": ");
  }
  return error instanceof Error ? error.message : "The ICU service could not complete the request.";
}

function metricsOf(value: Record<string, unknown>): Array<[string, string | number]> {
  const summary = value.summary && typeof value.summary === "object"
    ? (value.summary as Record<string, unknown>)
    : value;
  return Object.entries(summary).filter(
    (entry): entry is [string, string | number] => typeof entry[1] === "number" || typeof entry[1] === "string",
  );
}

export function IcuWorkspace() {
  const [stays, setStays] = useState<IcuStay[]>([]);
  const [occupancy, setOccupancy] = useState<Record<string, unknown> | null>(null);
  const [summary, setSummary] = useState<Record<string, unknown> | null>(null);
  const [selected, setSelected] = useState<IcuStayDetail | null>(null);
  const [flowsheets, setFlowsheets] = useState<IcuFlowsheet[]>([]);
  const [form, setForm] = useState<ObservationForm>(emptyObservation);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const selectedId = selected?.id;

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [stayRows, bedSummary, worklist] = await Promise.all([
        listIcuStays(),
        getIcuOccupancy(),
        getIcuWorklistSummary(),
      ]);
      setStays(stayRows);
      setOccupancy(bedSummary);
      setSummary(worklist);
      if (selectedId) {
        const [detail, vitalRows] = await Promise.all([
          getIcuStay(selectedId),
          listIcuFlowsheets(selectedId),
        ]);
        setSelected(detail);
        setFlowsheets(vitalRows);
      }
    } catch (requestError) {
      setError(detailMessage(requestError));
    } finally {
      setLoading(false);
    }
  }, [selectedId]);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const openStay = async (stay: IcuStay) => {
    setError(null);
    setNotice(null);
    setSelected(null);
    try {
      const [detail, vitalRows] = await Promise.all([
        getIcuStay(stay.id),
        listIcuFlowsheets(stay.id),
      ]);
      setSelected(detail);
      setFlowsheets(vitalRows);
    } catch (requestError) {
      setError(detailMessage(requestError));
    }
  };

  const recordObservation = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!selected) return;
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await createIcuFlowsheet(selected.id, {
        shift_label: form.shift_label,
        temperature_c: Number(form.temperature_c),
        heart_rate_bpm: Number(form.heart_rate_bpm),
        respiratory_rate: Number(form.respiratory_rate),
        systolic_bp_mmhg: Number(form.systolic_bp_mmhg),
        diastolic_bp_mmhg: Number(form.diastolic_bp_mmhg),
        spo2_percent: Number(form.spo2_percent),
        nursing_observations: form.nursing_observations,
        clinical_alert_raised: form.clinical_alert_raised,
        sync_to_nursing: true,
      });
      const [detail, vitalRows] = await Promise.all([
        getIcuStay(selected.id),
        listIcuFlowsheets(selected.id),
      ]);
      setSelected(detail);
      setFlowsheets(vitalRows);
      setForm(emptyObservation);
      setNotice("Observation saved to the ICU record and nursing handoff.");
    } catch (requestError) {
      setError(detailMessage(requestError));
    } finally {
      setBusy(false);
    }
  };

  if (loading && !occupancy) return <LoadingState message="Loading live ICU census…" />;
  if (error && !occupancy) return <ErrorState message={error} onRetry={() => void refresh()} />;

  const fields = [
    ["temperature_c", "Temperature °C", "decimal"],
    ["heart_rate_bpm", "Heart rate / min", "number"],
    ["respiratory_rate", "Respiratory rate / min", "number"],
    ["systolic_bp_mmhg", "Systolic BP mmHg", "number"],
    ["diastolic_bp_mmhg", "Diastolic BP mmHg", "number"],
    ["spo2_percent", "SpO₂ %", "decimal"],
  ] as const;

  return (
    <div className="space-y-4">
      <Card className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold">Live ICU census</h2>
            <p className="text-sm text-muted">Current stays, bed occupancy, and server recorded worklist counts.</p>
          </div>
          <Button type="button" variant="secondary" disabled={loading} onClick={() => void refresh()}>Refresh</Button>
        </div>
        {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[ ["ICU beds", occupancy], ["Active worklist", summary] ].flatMap(([title, data]) =>
            data ? metricsOf(data as Record<string, unknown>).slice(0, 4).map(([key, value]) => (
              <div className="rounded-xl border border-line p-3" key={`${title}-${key}`}>
                <p className="text-xs text-muted">{key.replaceAll("_", " ")}</p>
                <p className="mt-1 text-lg font-semibold">{value}</p>
              </div>
            )) : [],
          )}
        </div>
      </Card>

      <Card className="space-y-3">
        <h3 className="font-semibold">ICU stays</h3>
        {stays.length === 0 ? (
          <p className="rounded-lg border border-dashed border-line p-4 text-sm text-muted">No ICU stays are available to this workspace.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[760px] text-left text-sm">
              <thead><tr className="border-b border-line text-xs text-muted"><th className="p-2">Patient / UHID</th><th className="p-2">Bed</th><th className="p-2">Acuity / status</th><th className="p-2">Alerts</th><th className="p-2">Latest vitals</th><th className="p-2">Record</th></tr></thead>
              <tbody>{stays.map((stay) => <tr key={stay.id} className="border-b border-line/70">
                <td className="p-2"><strong>{stay.patient_name}</strong><span className="block text-xs text-muted">{stay.patient_uhid} · {stay.stay_number}</span></td>
                <td className="p-2">{stay.current_bed_code ?? "Unassigned"}</td>
                <td className="p-2"><span className="block">{stay.acuity_level.replaceAll("_", " ")}</span><StatusBadge label={stay.status.replaceAll("_", " ")} tone={stay.status === "admitted" ? "warn" : "ok"} /></td>
                <td className="p-2">{stay.open_escalation_count}</td>
                <td className="p-2">{stay.latest_flowsheet ? `${stay.latest_flowsheet.heart_rate_bpm ?? "—"} bpm · ${stay.latest_flowsheet.spo2_percent ?? "—"}% SpO₂` : "No observations"}</td>
                <td className="p-2"><Button type="button" variant="secondary" onClick={() => void openStay(stay)}>Open</Button></td>
              </tr>)}</tbody>
            </table>
          </div>
        )}
      </Card>

      {selected && <Card className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-2"><div><h3 className="font-semibold">{selected.patient_name} · {selected.patient_uhid}</h3><p className="text-sm text-muted">{selected.primary_diagnosis} · {selected.current_bed_code ?? "Unassigned bed"} · attending {selected.intensivist_name}</p></div><Button type="button" variant="secondary" onClick={() => setSelected(null)}>Close record</Button></div>
        <div className="grid gap-3 md:grid-cols-3">
          <section className="rounded-lg border border-line p-3"><h4 className="font-medium">Open escalations</h4>{selected.escalations.length ? selected.escalations.map((item) => <p className="mt-2 text-sm" key={item.id}>{item.severity} · {item.status}: {item.reason}</p>) : <p className="mt-2 text-sm text-muted">No escalations.</p>}</section>
          <section className="rounded-lg border border-line p-3"><h4 className="font-medium">Clinical notes</h4>{selected.clinical_notes.length ? selected.clinical_notes.slice(0, 4).map((item) => <p className="mt-2 text-sm" key={item.id}>{item.note_type}: {item.clinical_summary}</p>) : <p className="mt-2 text-sm text-muted">No clinical notes recorded.</p>}</section>
          <section className="rounded-lg border border-line p-3"><h4 className="font-medium">Device readings</h4>{selected.device_readings.length ? selected.device_readings.slice(0, 4).map((item) => <p className="mt-2 text-sm" key={item.id}>{item.device_type} · {item.device_identifier} · {item.alarm_state || "no alarm"}</p>) : <p className="mt-2 text-sm text-muted">No device readings recorded.</p>}</section>
        </div>
        <section className="space-y-3"><h4 className="font-medium">Time-stamped flowsheets</h4>{flowsheets.length === 0 ? <p className="text-sm text-muted">No flowsheet entries recorded.</p> : flowsheets.map((entry) => <div className="rounded-lg border border-line p-3 text-sm" key={entry.id}><strong>{new Date(entry.recorded_at).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" })}</strong><span className="ml-2 text-muted">{entry.shift_label}</span><p className="mt-1">Temp {entry.temperature_c ?? "—"}°C · HR {entry.heart_rate_bpm ?? "—"} · RR {entry.respiratory_rate ?? "—"} · BP {entry.systolic_bp_mmhg ?? "—"}/{entry.diastolic_bp_mmhg ?? "—"} · SpO₂ {entry.spo2_percent ?? "—"}%</p><p>{entry.nursing_observations}</p></div>)}</section>
        <form className="space-y-3 border-t border-line pt-4" onSubmit={(event) => void recordObservation(event)}>
          <div><h4 className="font-medium">Record ICU observation</h4><p className="text-xs text-muted">Saved observations are sent through the authorized ICU service and synchronized to nursing.</p></div>
          <label className="block text-sm">Shift<input className="mt-1 w-full rounded-lg border border-line bg-canvas p-2" value={form.shift_label} onChange={(event) => setForm({ ...form, shift_label: event.target.value })} maxLength={40} /></label>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{fields.map(([name, label, type]) => <label className="text-sm" key={name}>{label}<input aria-label={label} type="number" step={type === "decimal" ? "0.1" : "1"} min={name === "temperature_c" ? "25" : name === "spo2_percent" ? "0" : "1"} max={name === "temperature_c" ? "45" : name === "spo2_percent" ? "100" : "300"} required className="mt-1 w-full rounded-lg border border-line bg-canvas p-2" value={form[name]} onChange={(event) => setForm({ ...form, [name]: event.target.value })} /></label>)}</div>
          <label className="block text-sm">Nursing observations<textarea required className="mt-1 w-full rounded-lg border border-line bg-canvas p-2" rows={3} value={form.nursing_observations} onChange={(event) => setForm({ ...form, nursing_observations: event.target.value })} /></label>
          <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={form.clinical_alert_raised} onChange={(event) => setForm({ ...form, clinical_alert_raised: event.target.checked })} />Raise clinical alert for review</label>
          {notice && <p role="status" className="text-sm text-emerald-700">{notice}</p>}
          {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
          <Button type="submit" disabled={busy}>{busy ? "Saving…" : "Save observation"}</Button>
        </form>
      </Card>}
    </div>
  );
}
