import { useEffect, useMemo, useState, type FormEvent } from "react";

import { Card } from "@/components/ui/card";
import type { FunctionalModule } from "./moduleRegistry";
import {
  getDemoProfile,
  loadDemoRecords,
  saveDemoRecords,
  type DemoProfile,
  type DemoRecord,
} from "./demoData";

export function DemoWorkspace({
  module,
  roleCode,
  scopeId = "standalone",
  screens,
}: {
  module: FunctionalModule;
  roleCode: string;
  scopeId?: string;
  screens?: readonly string[];
}) {
  const profile = getDemoProfile(module.code);
  const visibleScreens = screens ?? module.screens;
  const [records, setRecords] = useState<DemoRecord[]>(() =>
    loadDemoRecords(module, scopeId),
  );
  const [screen, setScreen] = useState(visibleScreens[0]);
  const [notice, setNotice] = useState("");
  const [query, setQuery] = useState("");
  const [canEdit, setCanEdit] = useState(false);
  const patientRequestModules = ["TEL", "RUR", "MRD"];
  const canCreate =
    roleCode !== "R-15" &&
    (roleCode !== "R-14" || patientRequestModules.includes(module.code));
  const canAdvance = roleCode !== "R-15" && roleCode !== "R-14";
  const filtered = useMemo(
    () =>
      records.filter((record) =>
        `${Object.values(record.values).join(" ")} ${record.status}`
          .toLowerCase()
          .includes(query.toLowerCase()),
      ),
    [records, query],
  );

  useEffect(() => {
    setRecords(loadDemoRecords(module, scopeId));
    setScreen(visibleScreens[0]);
  }, [module, scopeId, visibleScreens]);
  useEffect(() => {
    saveDemoRecords(module.code, records, scopeId);
  }, [module.code, records, scopeId]);
  useEffect(() => {
    if (!canCreate) setCanEdit(false);
  }, [canCreate]);

  if (!profile)
    return (
      <Card>
        <p>No isolated demo profile is registered for {module.code}.</p>
      </Card>
    );

  const activeProfile = profile as DemoProfile;

  function advance(record: DemoRecord) {
    if (!canAdvance) return;
    const current = activeProfile.statuses.indexOf(record.status);
    if (module.code === "BED" && record.values.Bed) {
      const occupied = records.some(
        (row) =>
          row.id !== record.id &&
          row.values.Bed === record.values.Bed &&
          row.status === "Occupied",
      );
      if (occupied) {
        setNotice("This demo bed already has an occupied record.");
        return;
      }
    }
    const nextIndex = current < 0 ? 0 : current + 1;
    const next =
      activeProfile.statuses[
        activeProfile.reusable
          ? nextIndex % activeProfile.statuses.length
          : Math.min(nextIndex, activeProfile.statuses.length - 1)
      ];
    setRecords((rows) =>
      rows.map((row) =>
        row.id === record.id
          ? { ...row, status: next, updatedAt: new Date().toLocaleString() }
          : row,
      ),
    );
    setNotice(
      `${record.id} advanced to ${next}. This change exists only in this browser.`,
    );
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canCreate) return;
    const form = new FormData(event.currentTarget);
    const values = Object.fromEntries(
      activeProfile.columns.map((column) => [
        column,
        String(form.get(column) ?? "").trim(),
      ]),
    );
    if (Object.values(values).some((value) => !value)) {
      setNotice("Complete each field before saving this demo record.");
      return;
    }
    const uniqueValue = values.Bed;
    if (
      module.code === "BED" &&
      uniqueValue &&
      records.some(
        (row) => row.values.Bed?.toLowerCase() === uniqueValue.toLowerCase(),
      )
    ) {
      setNotice("That demo bed identifier is already registered.");
      return;
    }
    const id = `${module.code}-demo-${Date.now()}`;
    const row: DemoRecord = {
      id,
      values,
      status: activeProfile.statuses[0],
      updatedAt: new Date().toLocaleString(),
    };
    setRecords((rows) => [row, ...rows]);
    event.currentTarget.reset();
    setNotice(`${id} saved to this browser's demo workspace.`);
    setCanEdit(false);
  }

  return (
    <div className="space-y-5">
      <div
        className="rounded-2xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950"
        role="note"
      >
        <strong>DEMO WORKSPACE · SYNTHETIC DATA</strong>
        <p className="mt-1">
          No hospital API is connected for {module.code}. Use synthetic values
          only. Changes are stored in this browser and never affect a patient,
          hospital record, or another module.
        </p>
        <p className="mt-1 text-xs">
          Access is limited by the signed-in {roleCode} workspace grant. Auditor
          previews are read-only; patient roles can add requests only in TEL,
          RUR, and MRD. This demo does not supply the server-side module
          permission contract.
        </p>
      </div>
      <div
        className="flex flex-wrap gap-2"
        aria-label={`${module.name} screens`}
      >
        {visibleScreens.map((item) => (
          <button
            key={item}
            type="button"
            className={`rounded-full border px-3 py-1.5 text-sm ${screen === item ? "border-teal bg-teal text-white" : "border-line bg-surface text-ink"}`}
            onClick={() => setScreen(item)}
          >
            {item}
          </button>
        ))}
      </div>
      <Card className="space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold">{screen}</h2>
            <p className="text-sm text-muted">
              Workflow preview for {module.name}; no business rules are inferred
              from this demo.
            </p>
          </div>
          <button
            className="rounded-xl border border-line px-3 py-2 text-sm disabled:opacity-50"
            type="button"
            disabled={!canCreate}
            onClick={() => setCanEdit((value) => !value)}
          >
            {canEdit ? "Close demo form" : "Add demo record"}
          </button>
        </div>
        {canEdit && (
          <form
            className="grid gap-3 rounded-xl border border-line p-4 md:grid-cols-2"
            onSubmit={submit}
          >
            <p className="text-xs text-muted md:col-span-2">
              Use synthetic labels only. Do not enter patient or staff
              identifiers.
            </p>
            {activeProfile.columns.map((column) => (
              <label key={column} className="grid gap-1 text-sm">
                {column}
                <input
                  className="rounded-lg border border-line bg-surface px-3 py-2"
                  name={column}
                  required
                />
              </label>
            ))}
            <button
              className="rounded-xl bg-teal px-4 py-2 text-sm font-semibold text-white md:col-span-2"
              type="submit"
            >
              Save locally
            </button>
          </form>
        )}
        <label className="block max-w-sm text-sm">
          Filter demo rows
          <input
            className="mt-1 w-full rounded-lg border border-line bg-surface px-3 py-2"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </label>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[760px] text-left text-sm">
            <thead>
              <tr className="border-b border-line text-xs uppercase text-muted">
                {activeProfile.columns.map((column) => (
                  <th key={column} className="p-2">
                    {column}
                  </th>
                ))}
                <th className="p-2">Workflow state</th>
                <th className="p-2">Action</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((record) => {
                const statusIndex = Math.max(
                  0,
                  activeProfile.statuses.indexOf(record.status),
                );
                const complete =
                  !activeProfile.reusable &&
                  statusIndex === activeProfile.statuses.length - 1;
                const viewOnly = !canAdvance;
                return (
                  <tr className="border-b border-line/70" key={record.id}>
                    {activeProfile.columns.map((column) => (
                      <td className="p-2" key={column}>
                        {record.values[column] || "—"}
                      </td>
                    ))}
                    <td className="p-2">{record.status}</td>
                    <td className="p-2">
                      <button
                        className="rounded-lg border border-line px-2 py-1 text-xs disabled:opacity-50"
                        type="button"
                        disabled={complete || viewOnly}
                        onClick={() => advance(record)}
                      >
                        {viewOnly
                          ? "View only"
                          : complete
                            ? "Preview complete"
                            : (activeProfile.actions[statusIndex] ??
                              "Advance demo workflow")}
                      </button>
                    </td>
                  </tr>
                );
              })}
              {filtered.length === 0 && (
                <tr>
                  <td
                    className="p-4 text-muted"
                    colSpan={activeProfile.columns.length + 2}
                  >
                    No demo records match this filter.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        {notice && (
          <p className="text-sm text-teal-800" role="status">
            {notice}
          </p>
        )}
        <p className="text-xs text-muted">
          Demo fields: {activeProfile.columns.join(" · ")}. Accessed records are
          synthetic and local to this module.
        </p>
      </Card>
    </div>
  );
}
