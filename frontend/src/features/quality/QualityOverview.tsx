import { useEffect, useState } from "react";
import { Card } from "@/components/ui/card";
import { apiRequestLive } from "@/lib/api/client";
type IndicatorReport = Record<string, any>;
export function QualityOverview() {
  const [report, setReport] = useState<IndicatorReport | null>(null); const [error, setError] = useState(""); const [loading, setLoading] = useState(true);
  useEffect(() => { let active = true; apiRequestLive<IndicatorReport>("/quality/indicators/").then((r) => active && setReport(r.data)).catch(() => active && setError("Quality indicators could not be loaded.")).finally(() => active && setLoading(false)); return () => { active = false; }; }, []);
  if (loading) return <Card className="p-6">Loading live quality indicators…</Card>; if (error) return <Card className="border-red-200 p-6 text-red-700">{error}</Card>;
  return <div className="space-y-4"><Card className="p-6"><h2 className="text-xl font-semibold">Quality overview</h2><p className="mt-1 text-sm text-muted-foreground">Live authorized indicators from the Quality API.</p></Card><div className="grid gap-4 md:grid-cols-4">{["incidents", "grievances", "infections", "capa"].map((group) => { const value = report?.[group] as Record<string, unknown> | undefined; return <Card key={group} className="p-5"><p className="text-sm capitalize text-muted-foreground">{group}</p><p className="mt-2 text-3xl font-semibold">{String(value?.total ?? 0)}</p><p className="mt-1 text-xs text-muted-foreground">Open {String(value?.open_count ?? 0)} · Closed {String(value?.closed_count ?? 0)}</p></Card>; })}</div></div>;
}
