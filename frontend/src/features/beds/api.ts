import {
  apiRequest,
  type ApiErrorEnvelope,
  type ApiSuccessEnvelope,
} from "@/lib/api/client";

import type {
  AllocationSourceContext,
  Bed,
  BedAllocation,
  BedOccupancyBoard,
  BedTransferHistoryItem,
  BedTransitionAction,
  BedType,
  PendingAdmissionHandoff,
  Room,
  RoomType,
  Ward,
  WardGenderPolicy,
  WardType,
} from "./types";

export function makeBedIdempotencyKey(prefix: string): string {
  const rand =
    typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
      ? crypto.randomUUID()
      : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
  return `${prefix}-${rand}`;
}

export function extractBedApiError(err: unknown): string {
  if (err && typeof err === "object" && "error" in err) {
    const env = err as ApiErrorEnvelope;
    if (env.error?.message) {
      return env.error.message;
    }
  }
  if (err instanceof Error && err.message) {
    return err.message;
  }
  return "Unable to complete ward/bed request.";
}

export async function getBedOccupancyApi(params: {
  ward_id?: string;
  status?: string;
  isolation_only?: boolean;
  clean_only?: boolean;
  search?: string;
} = {}): Promise<ApiSuccessEnvelope<BedOccupancyBoard>> {
  const query = new URLSearchParams();
  if (params.ward_id) query.set("ward_id", params.ward_id);
  if (params.status) query.set("status", params.status);
  if (params.isolation_only) query.set("isolation_only", "true");
  if (params.clean_only) query.set("clean_only", "true");
  if (params.search?.trim()) query.set("search", params.search.trim());
  const qs = query.toString();
  return apiRequest<BedOccupancyBoard>(qs ? `/beds/occupancy/?${qs}` : "/beds/occupancy/");
}

export async function listAdmissionHandoffsApi(): Promise<
  ApiSuccessEnvelope<PendingAdmissionHandoff[]>
> {
  return apiRequest<PendingAdmissionHandoff[]>("/beds/admission-handoffs/");
}

export async function listBedHistoryApi(params: {
  bed_id?: string;
  patient_id?: string;
  page_size?: number;
} = {}): Promise<ApiSuccessEnvelope<BedTransferHistoryItem[]>> {
  const query = new URLSearchParams();
  if (params.bed_id) query.set("bed_id", params.bed_id);
  if (params.patient_id) query.set("patient_id", params.patient_id);
  if (params.page_size) query.set("page_size", String(params.page_size));
  const qs = query.toString();
  return apiRequest<BedTransferHistoryItem[]>(qs ? `/beds/history/?${qs}` : "/beds/history/");
}

export async function createWardApi(payload: {
  department_id: string;
  code: string;
  name: string;
  ward_type: WardType;
  floor_label?: string;
  gender_policy?: WardGenderPolicy;
  is_active?: boolean;
}): Promise<ApiSuccessEnvelope<Ward>> {
  return apiRequest<Ward>("/beds/wards/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function createRoomApi(payload: {
  ward_id: string;
  room_number: string;
  room_type: RoomType;
  floor_label?: string;
  bed_capacity: number;
  is_isolation_room?: boolean;
  is_active?: boolean;
}): Promise<ApiSuccessEnvelope<Room>> {
  return apiRequest<Room>("/beds/rooms/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function createBedApi(payload: {
  room_id: string;
  bed_code: string;
  bed_label: string;
  bed_type: BedType;
  is_isolation_bed?: boolean;
  is_active?: boolean;
}): Promise<ApiSuccessEnvelope<Bed>> {
  return apiRequest<Bed>("/beds/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function reserveBedApi(
  bedId: string,
  payload: {
    patient_id: string;
    encounter_id?: string | null;
    admission_recommendation_id?: string | null;
    source_context?: AllocationSourceContext;
    isolation_precaution?: boolean;
    notes?: string;
  },
  idempotencyKey = makeBedIdempotencyKey("bed-res"),
): Promise<ApiSuccessEnvelope<BedAllocation>> {
  return apiRequest<BedAllocation>(`/beds/${encodeURIComponent(bedId)}/reserve/`, {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify(payload),
  });
}

export async function allocateBedApi(
  bedId: string,
  payload: {
    patient_id: string;
    encounter_id?: string | null;
    admission_recommendation_id?: string | null;
    source_context?: AllocationSourceContext;
    isolation_precaution?: boolean;
    notes?: string;
  },
  idempotencyKey = makeBedIdempotencyKey("bed-alloc"),
): Promise<ApiSuccessEnvelope<BedAllocation>> {
  return apiRequest<BedAllocation>(`/beds/${encodeURIComponent(bedId)}/allocate/`, {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify(payload),
  });
}

export async function cancelBedReservationApi(
  bedId: string,
  reason: string,
  idempotencyKey = makeBedIdempotencyKey("bed-cancel"),
): Promise<ApiSuccessEnvelope<BedAllocation>> {
  return apiRequest<BedAllocation>(`/beds/${encodeURIComponent(bedId)}/cancel-reservation/`, {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify({ reason }),
  });
}

export async function transferBedApi(
  fromBedId: string,
  payload: {
    to_bed_id: string;
    reason: string;
    isolation_precaution?: boolean | null;
    notes?: string;
  },
  idempotencyKey = makeBedIdempotencyKey("bed-trf"),
): Promise<
  ApiSuccessEnvelope<{
    transfer_number: string;
    from_bed_status: string;
    to_bed_status: string;
    new_allocation: BedAllocation;
  }>
> {
  return apiRequest(`/beds/${encodeURIComponent(fromBedId)}/transfer/`, {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify(payload),
  });
}

export async function releaseBedApi(
  bedId: string,
  reason: string,
  idempotencyKey = makeBedIdempotencyKey("bed-rel"),
): Promise<
  ApiSuccessEnvelope<{
    allocation: BedAllocation;
    bed_status: string;
    is_clean: boolean;
  }>
> {
  return apiRequest(`/beds/${encodeURIComponent(bedId)}/release/`, {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify({ reason }),
  });
}

export async function transitionBedStatusApi(
  bedId: string,
  payload: {
    action: BedTransitionAction;
    reason?: string;
    expected_version?: number;
  },
  idempotencyKey = makeBedIdempotencyKey("bed-stat"),
): Promise<ApiSuccessEnvelope<Bed>> {
  return apiRequest<Bed>(`/beds/${encodeURIComponent(bedId)}/status/`, {
    method: "POST",
    headers: { "Idempotency-Key": idempotencyKey },
    body: JSON.stringify(payload),
  });
}
