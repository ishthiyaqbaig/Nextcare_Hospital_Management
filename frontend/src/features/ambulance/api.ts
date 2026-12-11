import { apiRequest, type ApiErrorEnvelope } from "@/lib/api/client";

import type {
  AmbulanceCategory,
  AmbulanceComplianceDocument,
  AmbulanceDashboardSummary,
  AmbulanceDriver,
  AmbulanceMaintenanceLog,
  AmbulanceTrip,
  AmbulanceVehicle,
  EmergencyTransportRequest,
  FuelExpenseRecord,
  PatientTransportRecord,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api/v1";

export function extractAmbulanceError(err: unknown): string {
  if (err && typeof err === "object" && "error" in err) {
    const apiErr = err as ApiErrorEnvelope;
    if (apiErr.error.field_errors) {
      const firstField = Object.entries(apiErr.error.field_errors)[0];
      if (firstField && firstField[1]?.length) {
        return `${firstField[0]}: ${firstField[1][0]}`;
      }
    }
    return apiErr.error.message || "Ambulance operation failed.";
  }
  if (err instanceof Error) return err.message;
  return "Ambulance operation failed.";
}

export async function fetchAmbulanceOverview(): Promise<AmbulanceDashboardSummary> {
  const res = await apiRequest<AmbulanceDashboardSummary>("/ambulance/overview/");
  return res.data;
}

export async function fetchAmbulanceCategories(): Promise<AmbulanceCategory[]> {
  const res = await apiRequest<AmbulanceCategory[]>("/ambulance/categories/?page_size=100");
  return res.data;
}

export async function fetchAmbulanceFleet(params?: {
  status?: string;
  search?: string;
}): Promise<AmbulanceVehicle[]> {
  const sp = new URLSearchParams({ page_size: "100" });
  if (params?.status) sp.set("status", params.status);
  if (params?.search) sp.set("search", params.search);
  const res = await apiRequest<AmbulanceVehicle[]>(`/ambulance/fleet/?${sp.toString()}`);
  return res.data;
}

export async function registerAmbulance(payload: {
  registration_number: string;
  category: string;
  make?: string;
  model_name?: string;
  capacity?: number;
  current_odometer?: number;
}): Promise<AmbulanceVehicle> {
  const res = await apiRequest<AmbulanceVehicle>("/ambulance/fleet/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function fetchAmbulanceDrivers(): Promise<AmbulanceDriver[]> {
  const res = await apiRequest<AmbulanceDriver[]>("/ambulance/drivers/?page_size=100");
  return res.data;
}

export async function fetchEmergencyRequests(params?: {
  status?: string;
  priority?: string;
}): Promise<EmergencyTransportRequest[]> {
  const sp = new URLSearchParams({ page_size: "100" });
  if (params?.status) sp.set("status", params.status);
  if (params?.priority) sp.set("priority", params.priority);
  const res = await apiRequest<EmergencyTransportRequest[]>(`/ambulance/requests/?${sp.toString()}`);
  return res.data;
}

export async function createEmergencyRequest(payload: {
  source: string;
  contact_person: string;
  contact_number: string;
  pickup_location: string;
  destination: string;
  priority: string;
  emergency_description?: string;
}): Promise<EmergencyTransportRequest> {
  const res = await apiRequest<EmergencyTransportRequest>("/ambulance/requests/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function cancelEmergencyRequest(
  requestId: string,
  cancellationReason: string,
): Promise<EmergencyTransportRequest> {
  const res = await apiRequest<EmergencyTransportRequest>(
    `/ambulance/requests/${requestId}/cancel/`,
    {
      method: "POST",
      body: JSON.stringify({ cancellation_reason: cancellationReason }),
    },
  );
  return res.data;
}

export async function dispatchAmbulance(payload: {
  emergency_request_id: string;
  ambulance_id: string;
  driver_id: string;
  notes?: string;
}): Promise<unknown> {
  const res = await apiRequest("/ambulance/dispatches/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function fetchAmbulanceTrips(): Promise<AmbulanceTrip[]> {
  const res = await apiRequest<AmbulanceTrip[]>("/ambulance/trips/?page_size=100");
  return res.data;
}

export async function transitionTrip(
  tripId: string,
  payload: { status: string; end_odometer?: number; reason?: string },
): Promise<AmbulanceTrip> {
  const res = await apiRequest<AmbulanceTrip>(`/ambulance/trips/${tripId}/transition/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function recordAmbulanceLocation(payload: {
  ambulance: string;
  trip?: string;
  location_label: string;
}): Promise<unknown> {
  const res = await apiRequest("/ambulance/locations/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function fetchPatientTransports(): Promise<PatientTransportRecord[]> {
  const res = await apiRequest<PatientTransportRecord[]>("/ambulance/transports/?page_size=100");
  return res.data;
}

export async function fetchFuelExpenses(): Promise<FuelExpenseRecord[]> {
  const res = await apiRequest<FuelExpenseRecord[]>("/ambulance/expenses/?page_size=100");
  return res.data;
}

export async function createFuelExpense(payload: {
  ambulance: string;
  expense_type: string;
  amount: string;
  fuel_liters?: string;
  odometer_reading?: number;
  remarks?: string;
}): Promise<FuelExpenseRecord> {
  const res = await apiRequest<FuelExpenseRecord>("/ambulance/expenses/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  return res.data;
}

export async function fetchMaintenanceLogs(): Promise<AmbulanceMaintenanceLog[]> {
  const res = await apiRequest<AmbulanceMaintenanceLog[]>("/ambulance/maintenance/?page_size=100");
  return res.data;
}

export async function returnAmbulanceToService(logId: string): Promise<AmbulanceMaintenanceLog> {
  const res = await apiRequest<AmbulanceMaintenanceLog>(
    `/ambulance/maintenance/${logId}/return-to-service/`,
    { method: "POST", body: JSON.stringify({}) },
  );
  return res.data;
}

export async function fetchComplianceDocuments(): Promise<AmbulanceComplianceDocument[]> {
  const res = await apiRequest<AmbulanceComplianceDocument[]>("/ambulance/compliance/?page_size=100");
  return res.data;
}

export function getTripsCsvUrl(): string {
  return `${API_BASE}/ambulance/trips/export.csv`;
}
