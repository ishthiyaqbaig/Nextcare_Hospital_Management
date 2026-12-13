import { apiRequest, type ApiErrorEnvelope } from "@/lib/api/client";

import type {
  HskCategory,
  HskChecklist,
  HskCleaningTask,
  HskIncident,
  HskLaundryBatch,
  HskLinenDistribution,
  HskLinenItem,
  HskOverviewMetrics,
  HskSchedule,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export function extractHskError(err: unknown): string {
  if (err && typeof err === "object" && "error" in err) {
    const apiErr = err as ApiErrorEnvelope;
    if (apiErr.error.field_errors) {
      const first = Object.entries(apiErr.error.field_errors)[0];
      if (first?.[1]?.length) return `${first[0]}: ${first[1][0]}`;
    }
    return apiErr.error.message;
  }
  return err instanceof Error ? err.message : "An unexpected Housekeeping error occurred.";
}

export async function fetchHskOverview(): Promise<HskOverviewMetrics> {
  const res = await apiRequest<HskOverviewMetrics>("/housekeeping/overview/");
  return res.data;
}

export async function fetchHskCategories(): Promise<HskCategory[]> {
  const res = await apiRequest<HskCategory[]>("/housekeeping/categories/?page_size=100");
  return res.data;
}

export async function createHskCategory(payload: Record<string, unknown>): Promise<HskCategory> {
  const res = await apiRequest<HskCategory>("/housekeeping/categories/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function fetchHskChecklists(): Promise<HskChecklist[]> {
  const res = await apiRequest<HskChecklist[]>("/housekeeping/checklists/?page_size=100");
  return res.data;
}

export async function fetchHskSchedules(): Promise<HskSchedule[]> {
  const res = await apiRequest<HskSchedule[]>("/housekeeping/schedules/?page_size=100");
  return res.data;
}

export async function createHskSchedule(payload: Record<string, unknown>): Promise<HskSchedule> {
  const res = await apiRequest<HskSchedule>("/housekeeping/schedules/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function runDueHskSchedules(): Promise<{ created_count: number }> {
  const res = await apiRequest<{ created_count: number }>("/housekeeping/schedules/run-due/", {
    method: "POST",
    body: JSON.stringify({}),
  });
  return res.data;
}

export async function fetchHskTasks(params: {
  q?: string;
  status?: string;
} = {}): Promise<HskCleaningTask[]> {
  const qs = new URLSearchParams({ page_size: "50" });
  if (params.q) qs.set("q", params.q);
  if (params.status) qs.set("status", params.status);
  const res = await apiRequest<HskCleaningTask[]>(`/housekeeping/tasks/?${qs.toString()}`);
  return res.data;
}

export async function createHskTask(payload: Record<string, unknown>): Promise<HskCleaningTask> {
  const res = await apiRequest<HskCleaningTask>("/housekeeping/tasks/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function assignHskTask(
  taskId: string,
  payload: Record<string, unknown>,
): Promise<HskCleaningTask> {
  const res = await apiRequest<HskCleaningTask>(`/housekeeping/tasks/${taskId}/assign/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function transitionHskTask(
  taskId: string,
  payload: Record<string, unknown>,
): Promise<HskCleaningTask> {
  const res = await apiRequest<HskCleaningTask>(`/housekeeping/tasks/${taskId}/transition/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function fetchHskIncidents(): Promise<HskIncident[]> {
  const res = await apiRequest<HskIncident[]>("/housekeeping/incidents/?page_size=50");
  return res.data;
}

export async function createHskIncident(payload: Record<string, unknown>): Promise<HskIncident> {
  const res = await apiRequest<HskIncident>("/housekeeping/incidents/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function resolveHskIncident(
  id: string,
  resolution_notes: string,
): Promise<HskIncident> {
  const res = await apiRequest<HskIncident>(`/housekeeping/incidents/${id}/`, {
    method: "PATCH",
    body: JSON.stringify({ status: "resolved", resolution_notes }),
  });
  return res.data;
}

export async function fetchLinenItems(): Promise<HskLinenItem[]> {
  const res = await apiRequest<HskLinenItem[]>("/housekeeping/linen/items/?page_size=100");
  return res.data;
}

export async function createLinenItem(payload: Record<string, unknown>): Promise<HskLinenItem> {
  const res = await apiRequest<HskLinenItem>("/housekeeping/linen/items/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function recordLinenCollection(payload: Record<string, unknown>): Promise<void> {
  await apiRequest("/housekeeping/linen/collections/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchLaundryBatches(): Promise<HskLaundryBatch[]> {
  const res = await apiRequest<HskLaundryBatch[]>("/housekeeping/laundry/batches/?page_size=50");
  return res.data;
}

export async function advanceLaundryBatch(
  batchId: string,
  payload: Record<string, unknown>,
): Promise<HskLaundryBatch> {
  const res = await apiRequest<HskLaundryBatch>(
    `/housekeeping/laundry/batches/${batchId}/advance/`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
  );
  return res.data;
}

export async function fetchLinenDistributions(): Promise<HskLinenDistribution[]> {
  const res = await apiRequest<HskLinenDistribution[]>(
    "/housekeeping/linen/distributions/?page_size=50",
  );
  return res.data;
}

export async function distributeLinen(payload: Record<string, unknown>): Promise<void> {
  await apiRequest("/housekeeping/linen/distributions/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function downloadHousekeepingCsv(): Promise<void> {
  const response = await fetch(`${API_BASE}/housekeeping/reports/export/`, {
    method: "GET",
    credentials: "include",
  });
  if (!response.ok) throw new Error("Unable to export housekeeping report.");
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "housekeeping_tasks_report.csv";
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
