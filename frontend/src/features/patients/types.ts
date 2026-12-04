export type PatientSex = "male" | "female" | "other" | "unspecified";
export type PreferredLanguage = "en" | "te";

export interface GuardianInput {
  full_name: string;
  relationship: string | null;
  phone: string | null;
  is_primary?: boolean;
  is_legal_guardian?: boolean;
}

export interface EmergencyContactInput {
  contact_name: string;
  relationship: string | null;
  phone: string | null;
  priority_order?: number;
}

export interface ConsentInput {
  consent_type: string;
  consent_status: "granted" | "denied" | "withdrawn";
  witness_name: string | null;
}

export interface PatientRegistrationPayload {
  first_name: string;
  middle_name: string | null;
  last_name: string | null;
  date_of_birth: string | null;
  approximate_age: number | null;
  sex: PatientSex | null;
  blood_group: string | null;
  phone: string | null;
  mobile_secondary: string | null;
  email: string | null;
  preferred_language: PreferredLanguage;
  address_line: string | null;
  address_line_2: string | null;
  village: string | null;
  mandal: string | null;
  district: string | null;
  state: string | null;
  pin_code: string | null;
  registration_source: "counter";
  guardian: GuardianInput | null;
  emergency_contact: EmergencyContactInput | null;
  consents: ConsentInput[];
}

export interface AdvisoryDuplicateCandidate {
  patient_id: string;
  uhid: string;
  full_name: string;
  date_of_birth: string | null;
  approximate_age: number | null;
  sex: string | null;
  phone_masked: string | null;
  village: string | null;
  district: string | null;
  match_score: number;
  matched_on: string[];
  advisory_only: boolean;
}

export interface PatientRegistrationResult {
  id: string;
  uhid: string;
  patient_type: string;
  first_name: string;
  middle_name: string | null;
  last_name: string | null;
  full_name: string;
  date_of_birth: string | null;
  approximate_age: number | null;
  sex: string | null;
  phone: string | null;
  email: string | null;
  preferred_language: PreferredLanguage;
  village: string | null;
  district: string | null;
  identity_status: string;
  registered_at: string;
  guardians: Array<{
    id: string;
    full_name: string;
    relationship: string | null;
    is_legal_guardian: boolean;
  }>;
  emergency_contacts: Array<{
    id: string;
    contact_name: string;
    relationship: string | null;
    phone: string | null;
  }>;
  consents: Array<{
    id: string;
    consent_type: string;
    consent_status: string;
  }>;
  duplicate_candidates: AdvisoryDuplicateCandidate[];
}
