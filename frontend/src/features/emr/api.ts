import { listOpdEncountersApi } from "@/features/opd/api";

import type { EmrPatientEncounterTimeline } from "./types";

export async function listPatientEncounterHistoryApi(
  patientId: string,
): Promise<EmrPatientEncounterTimeline> {
  const res = await listOpdEncountersApi({
    patient_id: patientId,
    ordering: "-created_at",
    page_size: 20,
  });
  return {
    patient_id: patientId,
    encounters: res.items,
    totalCount: res.totalCount,
  };
}
