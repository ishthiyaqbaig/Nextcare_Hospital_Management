import type { OpdEncounterItem } from "@/features/opd/types";

export interface EmrPatientEncounterTimeline {
  patient_id: string;
  encounters: OpdEncounterItem[];
  totalCount: number;
}
