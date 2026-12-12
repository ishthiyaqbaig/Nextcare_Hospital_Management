import { apiRequest, type ApiSuccessEnvelope } from "@/lib/api/client";

export type MortuaryPermission = {
  resource: string;
  action: string;
};

export const fetchMortuaryAccess = async (): Promise<MortuaryPermission[]> =>
  (await apiRequest<{ permissions: MortuaryPermission[] }>("/mortuary/access/")).data.permissions;

export type MortuaryDashboard = {
  total_records: number;
  current_admissions: number;
  available_storage_units: number;
  occupied_storage_units: number;
  reserved_storage_units: number;
  pending_identification: number;
  pending_documentation: number;
  awaiting_authorization: number;
  ready_for_release: number;
  completed_releases: number;
  pending_transfers: number;
  preservation_alerts: number;
  today_admissions: number;
  today_releases: number;
  filtered_count: number;
};

export type MortuaryPatientMatch = {
  id: string;
  uhid: string;
  full_name: string;
  date_of_birth: string | null;
  approximate_age: number | null;
  sex: string | null;
  identity_status: string;
};

export type MortuaryRecord = {
  id: string;
  mortuary_number: string;
  patient: string | null;
  patient_name_snapshot: string;
  external_identity_name: string;
  identification_tag: string;
  identification_status: string;
  status: string;
  case_status: string;
  received_at: string;
  active_storage_code: string | null;
  mrd_clearance?: { status: string; is_cleared: boolean };
};

export type StorageUnit = {
  id: string;
  code: string;
  name: string;
  room: string;
  unit_type: string;
  capacity: number;
  status: string;
  occupied_count: number;
};

export type ReleaseRequest = {
  id: string;
  record: string;
  mortuary_number: string;
  recipient_name: string;
  status: string;
  requested_at: string;
};

export type PreservationInspection = {
  id: string;
  record: string;
  storage_unit: string;
  inspected_at: string;
  result: string;
  condition: string;
  equipment_status: string;
  temperature_c: string | null;
  humidity_percent: string | null;
};

export type MortuaryListEnvelope<T> = ApiSuccessEnvelope<T[]>;

export const listMortuaryRecords = (search = "") =>
  apiRequest<MortuaryRecord[]>(`/mortuary/records/?page_size=100&search=${encodeURIComponent(search)}`);

export const listStorageUnits = () =>
  apiRequest<StorageUnit[]>("/mortuary/storage-units/?page_size=100");

export const searchMortuaryPatients = (search: string) =>
  apiRequest<MortuaryPatientMatch[]>(`/mortuary/patient-lookup/?page_size=20&search=${encodeURIComponent(search)}`);

export const listReleaseRequests = (statusFilter = "") =>
  apiRequest<ReleaseRequest[]>(`/mortuary/release-requests/?page_size=100${statusFilter ? `&status=${encodeURIComponent(statusFilter)}` : ""}`);

export const listPreservationInspections = () =>
  apiRequest<PreservationInspection[]>("/mortuary/inspections/?page_size=100");

export async function downloadMortuaryReport() {
  const apiBase = import.meta.env.VITE_API_BASE_URL || "/api/v1";
  const response = await fetch(`${apiBase}/mortuary/reports/?format=csv`, {
    credentials: "include",
    headers: { Accept: "text/csv" },
  });
  if (!response.ok) throw new Error("The mortuary register could not be exported.");
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "mortuary-register.csv";
  anchor.click();
  URL.revokeObjectURL(url);
}
