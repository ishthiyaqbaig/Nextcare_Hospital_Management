export type BloodDemoAction = "doctor_review" | "lab_process" | "lab_verify" | "doctor_authorize" | "reserve" | "issue" | "return" | "reset";
export type BloodDemoActor = "doctor" | "lab_technician" | "lab_approver" | "blood_bank";
export type BloodDemoWorkflow = {
  request_reference: string;
  unit_reference: string;
  patient_label: string;
  component: string;
  quantity: number;
  unit_blood_group: string;
  unit_status: "available" | "reserved" | "issued" | "returned";
  steps: Array<{ action: Exclude<BloodDemoAction, "reset">; actor: BloodDemoActor; complete: boolean }>;
  next_action: BloodDemoAction | null;
  timeline: Array<{ actor: BloodDemoActor; action: Exclude<BloodDemoAction, "reset">; at: string }>;
};
