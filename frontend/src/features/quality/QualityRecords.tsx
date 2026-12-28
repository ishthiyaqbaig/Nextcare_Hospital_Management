import { useEffect, useState } from "react";
import { Card } from "@/components/ui/card";
import { apiRequestLive } from "@/lib/api/client";
import { readable, type QualityResource } from "./qualityFilters";

type Row = Record<string, unknown>;
const summaryFields = ["surveillance_number", "action_plan", "incident_number", "grievance_number", "capa_number", "record_number", "title", "subject", "description", "action_description", "severity", "status", "category_code", "infection_type", "occurred_at", "detected_at", "created_at", "due_date", "resolved_at", "closed_at", "resolution_summary", "root_cause_summary", "containment_notes", "closure_notes"];
export function QualityRecords({ resource, query, label, recordId, back, openRecord, page, setPage }: { resource: QualityResource; query: string; label: string; recordId: string | null; back: () => void; openRecord: (id: string) => void; page: number; setPage: (page: number) => void }) {
  const [rows, setRows] = useState<Row[]>([]);
  const [total, setTotal] = useState(0);
  const [pages, setPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true); setError(""); setRows([]);
    const params = recordId ? new URLSearchParams({ record_id: recordId }) : new URLSearchParams(query);
    params.set("page", String(recordId ? 1 : page)); params.set("page_size", "20");
    apiRequestLive<Row[]>(`/quality/${resource}/?${params}`, { signal: controller.signal }).then(result => {
      if (controller.signal.aborted) return;
      setRows(result.data); setTotal(Number(result.meta.pagination?.count ?? 0)); setPages(Number(result.meta.pagination?.total_pages ?? 1));
    }).catch((e: { error?: { message?: string } }) => { if (!controller.signal.aborted) setError(e.error?.message ?? "Quality records could not be loaded."); }).finally(() => { if (!controller.signal.aborted) setLoading(false); });
    return () => controller.abort();
  }, [resource, query, recordId, page, revision]);
  return <Card className="space-y-4 p-5"><button className="underline" onClick={back}>← {recordId && query ? "Back to filtered records" : "Back to Quality overview"}</button><h2 className="text-xl font-semibold">{recordId ? "Quality record details" : label}</h2>
    {!recordId && !loading && !error && <p className="text-sm text-muted-foreground">{total} matching records · Server-filtered results</p>}
    {loading ? <p role="status">Loading authorized records…</p> : error ? <div role="alert">{error}<button className="ml-3 underline" onClick={() => setRevision(v => v + 1)}>Retry</button></div> : rows.length === 0 ? <p>No records found in this authorized scope.</p> : recordId ? <dl className="grid gap-4 sm:grid-cols-2">{summaryFields.filter(key => rows[0][key] !== undefined && rows[0][key] !== null && rows[0][key] !== "").map(key => <div key={key} className="min-w-0"><dt className="text-sm capitalize text-muted-foreground">{readable(key)}</dt><dd className="whitespace-pre-wrap break-words">{String(rows[0][key])}</dd></div>)}</dl> : <><div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr><th className="p-3">Record</th><th className="p-3">Description</th><th className="p-3">Status</th><th className="p-3">Details</th></tr></thead><tbody>{rows.map(row => <tr key={String(row.id)} className="border-t"><td className="p-3">{String(row.incident_number ?? row.grievance_number ?? row.capa_number ?? row.surveillance_number ?? row.record_number ?? readable(resource))}</td><td className="max-w-md p-3">{String(row.title ?? row.subject ?? row.action_description ?? row.action_plan ?? row.infection_type ?? "Quality record")}</td><td className="p-3">{readable(String(row.status ?? ""))}</td><td className="p-3"><button className="underline" onClick={() => openRecord(String(row.id))}>View record</button></td></tr>)}</tbody></table></div><div className="flex items-center gap-4"><button className="rounded border p-2 disabled:opacity-50" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button><span>Page {page} of {pages}</span><button className="rounded border p-2 disabled:opacity-50" disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button></div></>}
  </Card>;
}
