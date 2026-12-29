import { useEffect, useState } from "react";
import { listIamPermissions, type IamPermissionCatalogItem } from "./api";
import { extractApiErrorMessage } from "@/features/iam/authContextHelpers";
export function PermissionCatalogPanel() {
  const [rows, setRows] = useState<IamPermissionCatalogItem[]>([]);
  const [error, setError] = useState("");
  useEffect(() => { void listIamPermissions().then(setRows).catch(e => setError(extractApiErrorMessage(e))); }, []);
  return <section className="space-y-2"><h3 className="font-semibold">Permission catalogue</h3>
    {error && <p role="alert">{error}</p>}
    {rows.length ? <ul className="max-h-64 overflow-auto">{rows.map(r => <li className="border-b border-line p-2" key={r.id}>
      {r.module_code} · {r.resource_code} · {r.action}</li>)}</ul> : <p className="text-muted">No permissions available.</p>}
  </section>;
}
