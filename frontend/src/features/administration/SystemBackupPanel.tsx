import { useCallback, useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { apiRequest } from "@/lib/api/client";

type Backup = { id: string; status: string; requested_at?: string; verification_status?: string };
type Restore = { id: string; backup: string; target_key: string; status: string; requested_at?: string };

export function SystemBackupPanel() {
  const [backups, setBackups] = useState<Backup[]>([]);
  const [restores, setRestores] = useState<Restore[]>([]);
  const [error, setError] = useState("");
  const refresh = useCallback(async () => {
    setError("");
    try {
      const [b, r] = await Promise.all([apiRequest<Backup[]>("/audit/backups/?page_size=100"), apiRequest<Restore[]>("/audit/restores/?page_size=100")]);
      setBackups(b.data); setRestores(r.data);
    } catch { setError("Backup and restore records could not be loaded for this role."); }
  }, []);
  useEffect(() => { void refresh(); }, [refresh]);
  return <Card className="space-y-4"><div className="flex flex-wrap items-center justify-between gap-3"><div><h2 className="font-semibold">System backup & restore status</h2><p className="text-sm text-muted">Read-only history. Backup creation and restore operations remain unavailable in this workspace.</p></div><Button variant="secondary" onClick={() => void refresh()}>Refresh</Button></div>
    {error && <p className="text-sm text-muted" role="status">{error}</p>}
    <div className="grid gap-4 lg:grid-cols-2"><section className="overflow-x-auto"><h3 className="mb-2 font-medium">Backup history</h3>{backups.length ? <table className="w-full min-w-[420px] text-left text-sm"><thead><tr className="border-b border-line">{["ID", "Status", "Verification", "Requested"].map((h) => <th className="p-2" key={h}>{h}</th>)}</tr></thead><tbody>{backups.map((b) => <tr className="border-b border-line" key={b.id}><td className="p-2 font-mono text-xs">{b.id.slice(0, 8)}</td><td className="p-2">{b.status}</td><td className="p-2">{b.verification_status || "—"}</td><td className="p-2">{b.requested_at || "—"}</td></tr>)}</tbody></table> : <p className="text-sm text-muted">No backup runs are recorded or this role cannot view them.</p>}</section>
    <section className="overflow-x-auto"><h3 className="mb-2 font-medium">Restore requests</h3>{restores.length ? <table className="w-full min-w-[420px] text-left text-sm"><thead><tr className="border-b border-line">{["Backup", "Isolated target", "Status", "Requested"].map((h) => <th className="p-2" key={h}>{h}</th>)}</tr></thead><tbody>{restores.map((r) => <tr className="border-b border-line" key={r.id}><td className="p-2 font-mono text-xs">{r.backup.slice(0, 8)}</td><td className="p-2">{r.target_key}</td><td className="p-2">{r.status}</td><td className="p-2">{r.requested_at || "—"}</td></tr>)}</tbody></table> : <p className="text-sm text-muted">No restore requests are recorded or this role cannot view them.</p>}</section></div>
  </Card>;
}
