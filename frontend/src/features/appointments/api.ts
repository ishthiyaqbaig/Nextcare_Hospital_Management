import { apiRequest, type ApiSuccessEnvelope } from "@/lib/api/client";

import type {
  AppointmentBookingPayload,
  AppointmentCancelPayload,
  AppointmentItem,
  AppointmentReschedulePayload,
  DoctorAvailabilityResponse,
  DoctorProfileItem,
} from "./types";
import type { AppointmentCheckInResponse } from "@/features/queue/types";

function extractTotalCount(
  envelope: ApiSuccessEnvelope<unknown[]>,
): number {
  const pag = envelope.meta?.pagination;
  if (pag && typeof pag.count === "number") {
    return pag.count;
  }
  return envelope.data.length;
}

export async function listAppointmentDoctorsApi(params: {
  search?: string;
  department_id?: string;
  available_only?: boolean;
  page?: number;
  page_size?: number;
} = {}): Promise<{ items: DoctorProfileItem[]; totalCount: number }> {
  const query = new URLSearchParams();
  if (params.search?.trim()) query.set("search", params.search.trim());
  if (params.department_id) query.set("department_id", params.department_id);
  if (params.available_only !== undefined) {
    query.set("available_only", String(params.available_only));
  }
  if (params.page) query.set("page", String(params.page));
  if (params.page_size) query.set("page_size", String(params.page_size));
  const qs = query.toString();
  const res = await apiRequest<DoctorProfileItem[]>(
    qs ? `/appointments/doctors/?${qs}` : "/appointments/doctors/",
  );
  return { items: res.data, totalCount: extractTotalCount(res) };
}

export async function getDoctorAvailabilityApi(params: {
  doctor_id: string;
  date: string;
  department_id?: string;
}): Promise<ApiSuccessEnvelope<DoctorAvailabilityResponse>> {
  const query = new URLSearchParams({
    doctor_id: params.doctor_id,
    date: params.date,
  });
  if (params.department_id) query.set("department_id", params.department_id);
  return apiRequest<DoctorAvailabilityResponse>(
    `/appointments/availability/?${query.toString()}`,
  );
}

export async function listAppointmentsApi(params: {
  date?: string;
  doctor_id?: string;
  department_id?: string;
  patient_id?: string;
  status?: string;
  search?: string;
  ordering?: string;
  page?: number;
  page_size?: number;
} = {}): Promise<{ items: AppointmentItem[]; totalCount: number }> {
  const query = new URLSearchParams();
  if (params.date) query.set("date", params.date);
  if (params.doctor_id) query.set("doctor_id", params.doctor_id);
  if (params.department_id) query.set("department_id", params.department_id);
  if (params.patient_id) query.set("patient_id", params.patient_id);
  if (params.status) query.set("status", params.status);
  if (params.search?.trim()) query.set("search", params.search.trim());
  if (params.ordering) query.set("ordering", params.ordering);
  if (params.page) query.set("page", String(params.page));
  if (params.page_size) query.set("page_size", String(params.page_size));
  const qs = query.toString();
  const res = await apiRequest<AppointmentItem[]>(
    qs ? `/appointments/?${qs}` : "/appointments/",
  );
  return { items: res.data, totalCount: extractTotalCount(res) };
}

export async function getAppointmentDetailApi(
  appointmentId: string,
): Promise<ApiSuccessEnvelope<AppointmentItem>> {
  return apiRequest<AppointmentItem>(
    `/appointments/${encodeURIComponent(appointmentId)}/`,
  );
}

export async function bookAppointmentApi(
  payload: AppointmentBookingPayload,
  idempotencyKey: string,
): Promise<ApiSuccessEnvelope<AppointmentItem>> {
  return apiRequest<AppointmentItem>("/appointments/", {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify(payload),
  });
}

export async function rescheduleAppointmentApi(
  appointmentId: string,
  payload: AppointmentReschedulePayload,
  idempotencyKey: string,
): Promise<ApiSuccessEnvelope<AppointmentItem>> {
  return apiRequest<AppointmentItem>(
    `/appointments/${encodeURIComponent(appointmentId)}/reschedule/`,
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(payload),
    },
  );
}

export async function cancelAppointmentApi(
  appointmentId: string,
  payload: AppointmentCancelPayload,
  idempotencyKey: string,
): Promise<ApiSuccessEnvelope<AppointmentItem>> {
  return apiRequest<AppointmentItem>(
    `/appointments/${encodeURIComponent(appointmentId)}/cancel/`,
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(payload),
    },
  );
}

export async function checkInAppointmentApi(
  appointmentId: string,
  payload: { counter_label?: string } = {},
  idempotencyKey: string,
): Promise<ApiSuccessEnvelope<AppointmentCheckInResponse>> {
  return apiRequest<AppointmentCheckInResponse>(
    `/appointments/${encodeURIComponent(appointmentId)}/check-in/`,
    {
      method: "POST",
      headers: { "Idempotency-Key": idempotencyKey },
      body: JSON.stringify(payload),
    },
  );
}

export function createAppointmentIdempotencyKey(action: string): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `${action}-${crypto.randomUUID()}`;
  }
  return `nc-apt-${action}-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}
