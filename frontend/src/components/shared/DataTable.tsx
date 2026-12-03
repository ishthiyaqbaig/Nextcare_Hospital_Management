import type { ReactNode } from "react";

export interface DataColumn<T> {
  key: string;
  header: string;
  render: (row: T) => ReactNode;
}

export function DataTable<T>({
  columns,
  rows,
  rowKey,
}: {
  columns: DataColumn<T>[];
  rows: T[];
  rowKey: (row: T) => string;
}) {
  return (
    <div className="overflow-x-auto rounded-xl border border-line bg-surface">
      <table className="w-full min-w-[520px] border-collapse text-left text-sm">
        <thead>
          <tr className="border-b border-line bg-canvas/60">
            {columns.map((col) => (
              <th
                key={col.key}
                scope="col"
                className="px-4 py-3 text-xs font-semibold uppercase tracking-wide text-muted"
              >
                {col.header}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={rowKey(row)} className="border-b border-line last:border-0">
              {columns.map((col) => (
                <td key={col.key} className="px-4 py-3 text-ink">
                  {col.render(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function PatientIdentityBanner({
  uhid,
  name,
  ageLabel,
  allergyNotice,
}: {
  uhid: string;
  name: string;
  ageLabel: string;
  allergyNotice?: string;
}) {
  return (
    <div className="rounded-lg border-l-4 border-danger bg-surface px-4 py-3 shadow-sm">
      <div className="text-sm font-semibold text-ink">
        {uhid} · {name} · {ageLabel}
      </div>
      <p className="text-xs text-muted mt-0.5">
        {allergyNotice ||
          "Verify patient identity and allergy status before clinical action."}
      </p>
    </div>
  );
}
