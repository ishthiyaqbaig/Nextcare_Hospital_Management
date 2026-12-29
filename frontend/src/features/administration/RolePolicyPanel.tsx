import { useEffect, useState, type FormEvent } from "react";
import { apiRequest } from "@/lib/api/client";
import { useAuth, extractApiErrorMessage } from "@/features/iam/authContextHelpers";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import type { IamRoleCatalogItem } from "./api";

type Binding = { permission: string; module: string; resource: string; action: string; scope: string; enabled: boolean; delegable: boolean };
export function RolePolicyPanel({ roles }: {roles: IamRoleCatalogItem[]}) {
  const { user } = useAuth();
  const allowed = !!user?.effective_permissions?.some(p => p.module_code === "FR-IAM" && p.resource_code === "roles" && p.action === "configure");
  const [role, setRole] = useState("");
  const [bindings, setBindings] = useState<Binding[]>([]);
  const [reason, setReason] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function load(id: string) {
    setBindings([]);
    if (!id) return;
    try { const r = await apiRequest<{bindings: Binding[]}>("/auth/role-policy/?role=" + encodeURIComponent(id)); setBindings(r.data.bindings); }
    catch (e) { setError(extractApiErrorMessage(e)); }
  }
  useEffect(() => { if (allowed) void load(role); }, [role, allowed]);
  async function change(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); const form = new FormData(e.currentTarget);
    const selected = bindings.find(b => b.permission + ":" + b.scope === form.get("binding"));
    if (!selected) return;
    setBusy(true); setError("");
    try {
      await apiRequest("/auth/role-policy/", {method: "PUT", body: JSON.stringify({role, permission: selected.permission,
        scope: selected.scope, enabled: !selected.enabled, reason})});
      setReason(""); await load(role);
    } catch (e) { setError(extractApiErrorMessage(e)); } finally { setBusy(false); }
  }
  if (!allowed) return null;
  return <Card className="space-y-4 p-5"><h2 className="text-lg font-semibold">Hospital role permissions</h2>
    <p className="text-sm text-muted">Changes apply to this hospital. Recent MFA is required. Your active role cannot be edited.</p>
    {error && <p role="alert">{error}</p>}
    <label>Role<select className="block w-full rounded-lg border border-line bg-canvas p-2" value={role} onChange={e => {setRole(e.target.value); setError("");}}>
      <option value="">Select a role</option>{roles.filter(r => r.is_active).map(r => <option key={r.id} value={r.id}>{r.code} · {r.name}</option>)}</select></label>
    {role && bindings.length > 0 && <form onSubmit={change} className="space-y-3">
      <label>Permission<select name="binding" required className="block w-full rounded-lg border border-line bg-canvas p-2">
        <option value="">Select a permission</option>{bindings.filter(b => b.delegable).map(b => <option key={b.permission + b.scope}
          value={b.permission + ":" + b.scope}>{b.module}:{b.resource}:{b.action} · {b.scope} · {b.enabled ? "Enabled" : "Disabled"}</option>)}</select></label>
      <label>Reason<input className="block w-full rounded-lg border border-line bg-canvas p-2" required value={reason} onChange={e => setReason(e.target.value)} /></label>
      <Button disabled={busy}>Toggle selected permission</Button>
    </form>}
    {role && !bindings.length && !error && <p className="text-muted">Loading permissions or no bindings available.</p>}
  </Card>;
}
