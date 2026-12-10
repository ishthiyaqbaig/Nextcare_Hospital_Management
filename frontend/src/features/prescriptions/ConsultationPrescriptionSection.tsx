import { useState } from "react";
import type { OpdEncounterItem } from "@/features/opd/types";
import type { PreferredLanguage } from "@/features/patients/types";
import { PrescriptionPanel } from "./PrescriptionPanel";

export function ConsultationPrescriptionSection({ encounter, language }: {
  encounter: OpdEncounterItem;
  language: PreferredLanguage;
}) {
  const [opened, setOpened] = useState(false);
  const te = language === "te";
  return (
    <details className="rounded-lg border border-line p-3" onToggle={(event) => {
      if (event.currentTarget.open) setOpened(true);
    }}>
      <summary className="cursor-pointer font-semibold">{te ? "ఈ సందర్శన ప్రిస్క్రిప్షన్లు" : "Prescriptions for this consultation"}</summary>
      {opened && (
        <div className="mt-3 space-y-2">
          <p className="text-sm text-muted">
            {te ? "క్లినికల్ రికార్డులో అలర్జీలను పరిశీలించండి. ఔషధ పరస్పర చర్యలకు స్వయంచాలక తనిఖీ అందుబాటులో లేదు." :
              "Review allergies in the clinical record. Automated interaction and contraindication screening is unavailable."}
          </p>
          <PrescriptionPanel roleCode="R-03" language={language} encounterId={encounter.id} encounterSummary={{
            encounter_id: encounter.id,
            encounter_number: encounter.encounter_number,
            encounter_status: encounter.status,
            visit_type: encounter.visit_type,
            reason: encounter.reason,
            department_id: encounter.department_id,
            department_code: encounter.department_code,
            department_name: encounter.department_name,
            patient_id: encounter.patient_id,
            patient_uhid: encounter.uhid,
            patient_name: encounter.patient_name,
            patient_date_of_birth: null,
            patient_approximate_age: null,
            patient_sex: null,
            doctor_id: encounter.doctor_id,
            doctor_name: encounter.doctor_name,
            created_at: encounter.created_at,
          }} />
        </div>
      )}
    </details>
  );
}
