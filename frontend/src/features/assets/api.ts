import { apiRequest, type ApiErrorEnvelope } from "@/lib/api/client";

import type {
  AssetCategory,
  AssetDashboardSummary,
  AssetDisposalRecord,
  AssetTransfer,
  AssetVerification,
  BreakdownRecord,
  CalibrationRecord,
  HospitalAsset,
  MaintenancePlan,
  MaintenanceWorkOrder,
  WarrantyAmcContract,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export function extractAssetError(err: unknown): string {
  if (err && typeof err === "object" && "error" in err) {
    const apiErr = err as ApiErrorEnvelope;
    if (apiErr.error.field_errors) {
      const firstField = Object.entries(apiErr.error.field_errors)[0];
      if (firstField && firstField[1]?.length) {
        return `${firstField[0]}: ${firstField[1][0]}`;
      }
    }
    return apiErr.error.message || "Asset operation failed.";
  }
  if (err instanceof Error) return err.message;
  return "Asset operation failed.";
}

export async function fetchAssetOverview(): Promise<AssetDashboardSummary> {
  const res = await apiRequest<AssetDashboardSummary>("/assets/overview/");
  return res.data;
}

export async function fetchAssetCategories(): Promise<AssetCategory[]> {
  const res = await apiRequest<AssetCategory[]>("/assets/categories/?page_size=100");
  return res.data;
}

export async function createAssetCategory(payload: {
  code: string;
  name: string;
  requires_calibration?: boolean;
}): Promise<AssetCategory> {
  const res = await apiRequest<AssetCategory>("/assets/categories/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function fetchAssets(search = ""): Promise<HospitalAsset[]> {
  const q = search.trim() ? `&search=${encodeURIComponent(search.trim())}` : "";
  const res = await apiRequest<HospitalAsset[]>(`/assets/assets/?page_size=100${q}`);
  return res.data;
}

export async function registerAsset(payload: {
  name: string;
  category: string;
  asset_tag_number?: string;
  serial_number?: string;
  acquisition_cost?: string;
  location_label?: string;
}): Promise<HospitalAsset> {
  const res = await apiRequest<HospitalAsset>("/assets/assets/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function fetchAssetTransfers(): Promise<AssetTransfer[]> {
  const res = await apiRequest<AssetTransfer[]>("/assets/transfers/?page_size=50");
  return res.data;
}

export async function transferAction(
  transferId: string,
  action: "approve" | "receive",
): Promise<AssetTransfer> {
  const res = await apiRequest<AssetTransfer>(`/assets/transfers/${transferId}/${action}/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
  return res.data;
}

export async function fetchMaintenancePlans(): Promise<MaintenancePlan[]> {
  const res = await apiRequest<MaintenancePlan[]>("/assets/maintenance-plans/?page_size=50");
  return res.data;
}

export async function generateDueWorkOrders(): Promise<MaintenanceWorkOrder[]> {
  const res = await apiRequest<MaintenanceWorkOrder[]>("/assets/maintenance-plans/generate-due/", {
    method: "POST",
    body: JSON.stringify({}),
  });
  return res.data;
}

export async function fetchWorkOrders(): Promise<MaintenanceWorkOrder[]> {
  const res = await apiRequest<MaintenanceWorkOrder[]>("/assets/work-orders/?page_size=50");
  return res.data;
}

export async function closeWorkOrder(
  workOrderId: string,
  payload: { work_performed: string; labor_cost?: string; parts_cost?: string },
): Promise<MaintenanceWorkOrder> {
  const res = await apiRequest<MaintenanceWorkOrder>(`/assets/work-orders/${workOrderId}/close/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function fetchBreakdowns(): Promise<BreakdownRecord[]> {
  const res = await apiRequest<BreakdownRecord[]>("/assets/breakdowns/?page_size=50");
  return res.data;
}

export async function reportBreakdown(payload: {
  asset_id: string;
  problem_description: string;
  severity: string;
}): Promise<BreakdownRecord> {
  const res = await apiRequest<BreakdownRecord>("/assets/breakdowns/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function fetchCalibrations(): Promise<CalibrationRecord[]> {
  const res = await apiRequest<CalibrationRecord[]>("/assets/calibrations/?page_size=50");
  return res.data;
}

export async function fetchContracts(): Promise<WarrantyAmcContract[]> {
  const res = await apiRequest<WarrantyAmcContract[]>("/assets/contracts/?page_size=50");
  return res.data;
}

export async function fetchVerifications(): Promise<AssetVerification[]> {
  const res = await apiRequest<AssetVerification[]>("/assets/verifications/?page_size=50");
  return res.data;
}

export async function fetchDisposals(): Promise<AssetDisposalRecord[]> {
  const res = await apiRequest<AssetDisposalRecord[]>("/assets/disposals/?page_size=50");
  return res.data;
}

export async function approveDisposal(disposalId: string): Promise<AssetDisposalRecord> {
  const res = await apiRequest<AssetDisposalRecord>(`/assets/disposals/${disposalId}/approve/`, {
    method: "POST",
    body: JSON.stringify({}),
  });
  return res.data;
}

export function getAssetRegisterCsvUrl(): string {
  return `${API_BASE}/assets/assets/register.csv`;
}
