export type InsuranceClaimStatus = "draft" | "submitted" | "correction_requested" | "resubmitted" | "approved" | "rejected" | "closed";
export type InsuranceClaimAction = "submit" | "request_correction" | "resubmit" | "record_response" | "close" | "billing_approve" | "billing_request_correction";
export type InsurancePayerOutcome = "approved" | "correction_requested" | "rejected";
export type InsuranceBillingReviewStatus = "pending" | "approved" | "correction_requested";

export type InsuranceClaim = {
  id: string;
  claim_reference: string;
  patient_label: string;
  insurer_name: string;
  authorization_reference: string;
  billing_review_status: InsuranceBillingReviewStatus;
  billing_review_note: string | null;
  billing_reviewed_at: string | null;
  total_amount: string;
  currency: "INR";
  submitted_at: string | null;
  status: InsuranceClaimStatus;
  document_references: string[];
  services: Array<{
    service: string;
    service_date: string;
    amount: string;
    treatment_summary: string;
    charge_breakdown: Array<{ item: string; amount: string }>;
  }>;
  payer_response: string | null;
  resubmission_reason: string | null;
  history: Array<{ action: string; actor: string; occurred_at: string; detail: string }>;
};

export type InsuranceAuthorization = {
  reference: string;
  patient_label: string;
  insurer_name: string;
  service_summary: string;
  requested_amount: string;
  requested_at: string;
  status: "pending" | "approved" | "correction_requested" | "rejected";
};
