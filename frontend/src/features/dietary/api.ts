import { apiRequest, type ApiErrorEnvelope } from "@/lib/api/client";

import type {
  DietaryDashboardSummary,
  DietCategory,
  DietOrder,
  FoodQualityInspection,
  FoodWastageRecord,
  KitchenBatch,
  MealAllocation,
  MealSchedule,
  MenuItem,
  PatientDietaryProfile,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export function extractDietaryError(err: unknown): string {
  if (err && typeof err === "object" && "error" in err) {
    const apiErr = err as ApiErrorEnvelope;
    if (apiErr.error.field_errors) {
      const firstField = Object.entries(apiErr.error.field_errors)[0];
      if (firstField && firstField[1]?.length) {
        return `${firstField[0]}: ${firstField[1][0]}`;
      }
    }
    return apiErr.error.message || "Dietary request failed.";
  }
  if (err instanceof Error) return err.message;
  return "Dietary request failed.";
}

export async function fetchDietaryOverview(): Promise<DietaryDashboardSummary> {
  const res = await apiRequest<DietaryDashboardSummary>("/dietary/overview/");
  return res.data;
}

export async function fetchDietCategories(): Promise<DietCategory[]> {
  const res = await apiRequest<DietCategory[]>("/dietary/categories/?page_size=100");
  return res.data;
}

export async function createDietCategory(payload: {
  code: string;
  name: string;
  is_npo?: boolean;
  is_therapeutic?: boolean;
}): Promise<DietCategory> {
  const res = await apiRequest<DietCategory>("/dietary/categories/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function fetchDietaryProfiles(): Promise<PatientDietaryProfile[]> {
  const res = await apiRequest<PatientDietaryProfile[]>("/dietary/profiles/?page_size=100");
  return res.data;
}

export async function fetchDietOrders(): Promise<DietOrder[]> {
  const res = await apiRequest<DietOrder[]>("/dietary/orders/?page_size=100");
  return res.data;
}

export async function discontinueDietOrder(orderId: string, reason: string): Promise<DietOrder> {
  const res = await apiRequest<DietOrder>(`/dietary/orders/${orderId}/discontinue/`, {
    method: "POST",
    body: JSON.stringify({ new_status: "discontinued", reason }),
  });
  return res.data;
}

export async function fetchMealSchedules(): Promise<MealSchedule[]> {
  const res = await apiRequest<MealSchedule[]>("/dietary/schedules/?page_size=50");
  return res.data;
}

export async function fetchMenuItems(): Promise<MenuItem[]> {
  const res = await apiRequest<MenuItem[]>("/dietary/menu-items/?page_size=100");
  return res.data;
}

export async function fetchKitchenBatches(): Promise<KitchenBatch[]> {
  const res = await apiRequest<KitchenBatch[]>("/dietary/batches/?page_size=100");
  return res.data;
}

export async function transitionKitchenBatch(
  batchId: string,
  newStatus: string,
): Promise<KitchenBatch> {
  const res = await apiRequest<KitchenBatch>(`/dietary/batches/${batchId}/transition/`, {
    method: "POST",
    body: JSON.stringify({ new_status: newStatus }),
  });
  return res.data;
}

export async function fetchQualityInspections(): Promise<FoodQualityInspection[]> {
  const res = await apiRequest<FoodQualityInspection[]>("/dietary/inspections/?page_size=50");
  return res.data;
}

export async function recordQualityInspection(payload: {
  batch: string;
  result: "pass" | "fail" | "hold";
  temperature_celsius?: string;
  hygiene_ok: boolean;
  rejection_reason?: string;
}): Promise<FoodQualityInspection> {
  const res = await apiRequest<FoodQualityInspection>("/dietary/inspections/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function fetchMealAllocations(): Promise<MealAllocation[]> {
  const res = await apiRequest<MealAllocation[]>("/dietary/allocations/?page_size=100");
  return res.data;
}

export async function dispatchMealAllocation(allocationId: string): Promise<MealAllocation> {
  const res = await apiRequest<MealAllocation>(`/dietary/allocations/${allocationId}/dispatch/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
  return res.data;
}

export async function confirmMealDelivery(
  allocationId: string,
  confirmedByName: string,
): Promise<MealAllocation> {
  const res = await apiRequest<MealAllocation>(`/dietary/allocations/${allocationId}/deliver/`, {
    method: "POST",
    body: JSON.stringify({ outcome_status: "delivered", confirmed_by_name: confirmedByName }),
  });
  return res.data;
}

export async function fetchFoodWastage(): Promise<FoodWastageRecord[]> {
  const res = await apiRequest<FoodWastageRecord[]>("/dietary/wastage/?page_size=50");
  return res.data;
}

export function getDietaryCsvUrl(): string {
  return `${API_BASE}/dietary/reports/export.csv`;
}
