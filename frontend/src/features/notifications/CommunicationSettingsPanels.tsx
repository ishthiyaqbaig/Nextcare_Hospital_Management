import { useEffect, useState, type FormEvent } from "react";
import { apiRequestLive } from "@/lib/api/client";
import { Card } from "@/components/ui/card";

type Settings = {
  appointment_minutes: number[];
  followup_days: number;
  maintenance_days: number;
};
type Props = { onError: (message: string) => void };
const failure = "Communication settings could not be loaded or saved.";

export function CommunicationReminderSettings({ onError }: Props) {
  const [values, setValues] = useState<Settings | null>(null);
  const [minutes, setMinutes] = useState("");
  const [notice, setNotice] = useState("");
  useEffect(() => {
    let active = true;
    apiRequestLive<Settings>("/notifications/reminders/")
      .then((r) => {
        if (active) {
          setValues(r.data);
          setMinutes(r.data.appointment_minutes.join(", "));
        }
      })
      .catch(() => {
        if (active) onError(failure);
      });
    return () => {
      active = false;
    };
  }, [onError]);
  async function save(e: FormEvent) {
    e.preventDefault();
    if (!values) return;
    const offsets = minutes.trim()
      ? minutes.split(",").map((v) => Number(v.trim()))
      : [];
    if (offsets.some((v) => !Number.isInteger(v) || v < 1 || v > 525600)) {
      onError("Enter positive whole-minute offsets separated by commas.");
      return;
    }
    try {
      const r = await apiRequestLive<Settings>("/notifications/reminders/", {
        method: "PUT",
        body: JSON.stringify({ ...values, appointment_minutes: offsets }),
      });
      setValues(r.data);
      setMinutes(r.data.appointment_minutes.join(", "));
      setNotice("Reminder settings saved.");
    } catch {
      onError(failure);
    }
  }
  if (!values) return <p role="status">Loading reminder settings…</p>;
  return (
    <Card className="space-y-4 p-5">
      <h3 className="font-semibold">Hospital reminder timing</h3>
      <p className="text-sm text-muted-foreground">
        Use approved operational timing. A value of -1 disables day-based
        reminders.
      </p>
      <form className="grid gap-3" onSubmit={save}>
        <label>
          Appointment offsets in minutes
          <input
            className="block w-full rounded-lg border border-line bg-canvas p-2"
            value={minutes}
            onChange={(e) => setMinutes(e.target.value)}
          />
        </label>
        {(["followup_days", "maintenance_days"] as const).map((key) => (
          <label key={key}>
            {key === "followup_days"
              ? "Follow-up lead days"
              : "Maintenance lead days"}
            <input
              type="number"
              min={-1}
              max={365}
              required
              className="block w-full rounded-lg border border-line bg-canvas p-2"
              value={values[key]}
              onChange={(e) =>
                setValues({ ...values, [key]: Number(e.target.value) })
              }
            />
          </label>
        ))}
        <button className="w-fit rounded-lg bg-teal px-4 py-2 text-white">
          Save reminder settings
        </button>
        {notice && <p role="status">{notice}</p>}
      </form>
    </Card>
  );
}

export function CommunicationConfigurationHistory({ onError }: Props) {
  const [rows, setRows] = useState<Record<string, unknown>[] | null>(null);
  const [diagnostics, setDiagnostics] = useState<Record<
    string,
    unknown
  > | null>(null);
  useEffect(() => {
    let active = true;
    apiRequestLive<Record<string, unknown>>(
      "/notifications/configuration/diagnostics/",
    )
      .then((r) => {
        if (active) setDiagnostics(r.data);
      })
      .catch(() => {
        if (active) onError(failure);
      });
    apiRequestLive<Record<string, unknown>[]>(
      "/notifications/configuration/history/",
    )
      .then((r) => {
        if (active) setRows(r.data);
      })
      .catch(() => {
        if (active) onError(failure);
      });
    return () => {
      active = false;
    };
  }, [onError]);
  return (
    <Card className="space-y-3 p-5">
      <h3 className="font-semibold">Delivery diagnostics</h3>
      {diagnostics ? (
        <>
          <p>
            Last recorded delivery attempt ·{" "}
            {String(diagnostics.last_attempt_at || "No attempts recorded")}
          </p>
          <p>Worker runtime health · {String(diagnostics.worker_health)}</p>
          <p>
            Registered schedules ·{" "}
            {Array.isArray(diagnostics.registered_schedules)
              ? diagnostics.registered_schedules.join(", ")
              : "Unavailable"}
          </p>
          {Array.isArray(diagnostics.delivery_statuses) &&
            diagnostics.delivery_statuses.map(
              (r: { status: string; count: number }) => (
                <p key={r.status} className="text-sm">
                  {r.status} · {r.count}
                </p>
              ),
            )}
        </>
      ) : (
        <p role="status">Loading diagnostics…</p>
      )}
      <h3 className="font-semibold">Configuration audit history</h3>
      <p className="text-sm text-muted-foreground">
        Provider configuration and reminder changes are recorded in the audit
        ledger.
      </p>
      {rows === null ? (
        <p role="status">Loading history…</p>
      ) : rows.length ? (
        rows.map((r, i) => (
          <p key={i} className="rounded-lg border border-line p-3 text-sm">
            {String(r.action)} · {String(r.event_time)}
          </p>
        ))
      ) : (
        <p>No configuration changes recorded.</p>
      )}
      <p className="text-sm text-muted-foreground">
        Background processing uses Celery Beat and workers. Runtime worker
        health requires the System Administration monitoring integration.
      </p>
    </Card>
  );
}
