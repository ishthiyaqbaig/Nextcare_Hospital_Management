import { useCallback, useEffect, useState, type FormEvent } from "react";
import { CheckCircle2, UserPlus } from "lucide-react";

import {
  ConfirmDialog,
  EmptyState,
  ErrorState,
  LoadingState,
} from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

import {
  createRecruitmentRecord,
  extractHrError,
  fetchOnboardingRecords,
  fetchRecruitmentRecords,
  hireCandidate,
  updateOnboardingRecord,
  updateRecruitmentRecord,
} from "./api";
import {
  HR_INPUT_CLASS,
  type HrDepartment,
  type HrDesignation,
  type HrEmploymentType,
  type HrOnboardingRecord,
  type HrRecruitmentRecord,
} from "./types";

export function RecruitmentOnboardingPanel({
  departments,
  designations,
  employmentTypes,
  onEmployeeCreated,
}: {
  departments: HrDepartment[];
  designations: HrDesignation[];
  employmentTypes: HrEmploymentType[];
  onEmployeeCreated: () => void;
}) {
  const [recruitments, setRecruitments] = useState<HrRecruitmentRecord[]>([]);
  const [onboardings, setOnboardings] = useState<HrOnboardingRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const [candidateName, setCandidateName] = useState("");
  const [candidatePhone, setCandidatePhone] = useState("");
  const [candidateEmail, setCandidateEmail] = useState("");
  const [deptId, setDeptId] = useState(departments[0]?.id ?? "");
  const [desigId, setDesigId] = useState(designations[0]?.id ?? "");
  const [empTypeId, setEmpTypeId] = useState(employmentTypes[0]?.id ?? "");
  const [appliedDate, setAppliedDate] = useState(new Date().toISOString().slice(0, 10));

  const [hireTarget, setHireTarget] = useState<HrRecruitmentRecord | null>(null);
  const [hireJoiningDate] = useState(new Date().toISOString().slice(0, 10));

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [recs, obs] = await Promise.all([
        fetchRecruitmentRecords(),
        fetchOnboardingRecords(),
      ]);
      setRecruitments(recs);
      setOnboardings(obs);
    } catch (err) {
      setError(extractHrError(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  useEffect(() => {
    if (!deptId && departments[0]) setDeptId(departments[0].id);
    if (!desigId && designations[0]) setDesigId(designations[0].id);
    if (!empTypeId && employmentTypes[0]) setEmpTypeId(employmentTypes[0].id);
  }, [departments, designations, employmentTypes, deptId, desigId, empTypeId]);

  const handleCreateCandidate = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setFeedback(null);
    try {
      await createRecruitmentRecord({
        candidate_name: candidateName.trim(),
        candidate_phone: candidatePhone.trim(),
        candidate_email: candidateEmail.trim(),
        department: deptId,
        designation: desigId,
        employment_type: empTypeId,
        applied_date: appliedDate,
      });
      setCandidateName("");
      setCandidatePhone("");
      setCandidateEmail("");
      setFeedback("Candidate added to recruitment pipeline.");
      await loadData();
    } catch (err) {
      setError(extractHrError(err));
    }
  };

  const handleStatusChange = async (id: string, status: string) => {
    setError(null);
    try {
      await updateRecruitmentRecord(id, { status });
      await loadData();
    } catch (err) {
      setError(extractHrError(err));
    }
  };

  const handleConfirmHire = async () => {
    if (!hireTarget) return;
    setError(null);
    try {
      await hireCandidate(hireTarget.id, {
        joining_date: hireJoiningDate,
        iam_access_requested: true,
      });
      setHireTarget(null);
      setFeedback(
        "Candidate hired and onboarding record created (IAM approval remains governed by FR-IAM).",
      );
      await loadData();
      onEmployeeCreated();
    } catch (err) {
      setError(extractHrError(err));
      setHireTarget(null);
    }
  };

  const handleCompleteOnboarding = async (ob: HrOnboardingRecord) => {
    setError(null);
    try {
      await updateOnboardingRecord(ob.id, { status: "completed" });
      setFeedback(`Onboarding completed for ${ob.employee_name}.`);
      await loadData();
    } catch (err) {
      setError(extractHrError(err));
    }
  };

  if (loading) return <LoadingState message="Loading recruitment and onboarding..." />;

  return (
    <div className="space-y-4">
      {error && <ErrorState message={error} onRetry={loadData} />}
      {feedback && (
        <Card className="border-emerald-300 bg-emerald-50 text-sm text-emerald-900">
          {feedback}
        </Card>
      )}

      <Card className="space-y-3">
        <h3 className="text-sm font-semibold text-ink">Register Recruitment Candidate</h3>
        <form onSubmit={handleCreateCandidate} className="grid grid-cols-1 gap-2 md:grid-cols-4">
          <input
            className={HR_INPUT_CLASS}
            aria-label="Candidate Name"
            placeholder="Candidate Full Name"
            value={candidateName}
            onChange={(e) => setCandidateName(e.target.value)}
            required
          />
          <input
            className={HR_INPUT_CLASS}
            aria-label="Candidate Phone"
            placeholder="Phone"
            value={candidatePhone}
            onChange={(e) => setCandidatePhone(e.target.value)}
            required
          />
          <input
            className={HR_INPUT_CLASS}
            aria-label="Candidate Email"
            type="email"
            placeholder="Email"
            value={candidateEmail}
            onChange={(e) => setCandidateEmail(e.target.value)}
          />
          <input
            className={HR_INPUT_CLASS}
            aria-label="Applied Date"
            type="date"
            value={appliedDate}
            onChange={(e) => setAppliedDate(e.target.value)}
            required
          />
          <select
            className={HR_INPUT_CLASS}
            aria-label="Department"
            value={deptId}
            onChange={(e) => setDeptId(e.target.value)}
          >
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
          <select
            className={HR_INPUT_CLASS}
            aria-label="Designation"
            value={desigId}
            onChange={(e) => setDesigId(e.target.value)}
          >
            {designations.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
          <select
            className={HR_INPUT_CLASS}
            aria-label="Employment Type"
            value={empTypeId}
            onChange={(e) => setEmpTypeId(e.target.value)}
          >
            {employmentTypes.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
          <Button type="submit">
            <UserPlus className="mr-1.5 h-4 w-4" aria-hidden="true" />
            Add Candidate
          </Button>
        </form>
      </Card>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card className="space-y-3">
          <h3 className="text-sm font-semibold text-ink">Recruitment Pipeline</h3>
          {recruitments.length === 0 ? (
            <EmptyState title="No candidates" description="No recruitment records yet." />
          ) : (
            <ul className="divide-y divide-line text-sm">
              {recruitments.map((rec) => (
                <li key={rec.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                  <div>
                    <div className="font-medium">
                      {rec.candidate_name} ({rec.requisition_code})
                    </div>
                    <div className="text-xs text-muted">
                      {rec.designation_name} • {rec.department_name} • {rec.candidate_phone}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <select
                      className={`${HR_INPUT_CLASS} w-32`}
                      aria-label={`Status for ${rec.candidate_name}`}
                      value={rec.status}
                      disabled={Boolean(rec.hired_employee)}
                      onChange={(e) => handleStatusChange(rec.id, e.target.value)}
                    >
                      <option value="applied">Applied</option>
                      <option value="screening">Screening</option>
                      <option value="interview">Interview</option>
                      <option value="offered">Offered</option>
                      <option value="accepted">Accepted</option>
                      <option value="rejected">Rejected</option>
                      <option value="hired">Hired</option>
                    </select>
                    {!rec.hired_employee &&
                      rec.status !== "rejected" &&
                      rec.status !== "withdrawn" && (
                        <Button
                          type="button"
                          variant="secondary"
                          onClick={() => setHireTarget(rec)}
                        >
                          Hire
                        </Button>
                      )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card className="space-y-3">
          <h3 className="text-sm font-semibold text-ink">Employee Onboarding</h3>
          {onboardings.length === 0 ? (
            <EmptyState
              title="No onboarding records"
              description="Hire a candidate to start onboarding."
            />
          ) : (
            <ul className="divide-y divide-line text-sm">
              {onboardings.map((ob) => (
                <li key={ob.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                  <div>
                    <div className="font-medium">
                      {ob.employee_name} ({ob.employee_code})
                    </div>
                    <div className="text-xs text-muted">
                      Joining: {ob.joining_date} • IAM Requested:{" "}
                      {ob.iam_access_requested ? "Yes" : "No"}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge
                      label={ob.status}
                      tone={ob.status === "completed" ? "ok" : "warn"}
                    />
                    {ob.status !== "completed" && (
                      <Button
                        type="button"
                        variant="secondary"
                        onClick={() => handleCompleteOnboarding(ob)}
                      >
                        <CheckCircle2 className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                        Complete
                      </Button>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <ConfirmDialog
        open={Boolean(hireTarget)}
        title="Confirm Hire & Onboarding"
        message={
          hireTarget
            ? `Hire ${hireTarget.candidate_name} into ${hireTarget.department_name} (${hireTarget.designation_name})? Joining date: ${hireJoiningDate}.`
            : ""
        }
        confirmLabel="Hire Candidate"
        onConfirm={handleConfirmHire}
        onCancel={() => setHireTarget(null)}
      />
    </div>
  );
}
