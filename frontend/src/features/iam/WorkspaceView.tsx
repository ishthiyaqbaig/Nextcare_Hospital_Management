import { useState, type CSSProperties } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Card } from "@/components/ui/card";

import { AdministrationWorkspace } from "@/features/administration/AdministrationWorkspace";
import { AppointmentsWorkspace } from "@/features/appointments/AppointmentsWorkspace";
import { BillingWorkspace } from "@/features/billing/BillingWorkspace";
import { DoctorWorkspace } from "@/features/opd/DoctorWorkspace";
import { NursingWorkspace } from "@/features/nursing/NursingWorkspace";
import { PatientDirectoryPanel } from "@/features/patients/PatientDirectoryPanel";
import { PatientRegistrationForm } from "@/features/patients/PatientRegistrationForm";
import type { PreferredLanguage } from "@/features/patients/types";
import { FinanceWorkspace } from "@/features/payments/FinanceWorkspace";
import { InventoryWorkspace } from "@/features/inventory/InventoryWorkspace";
import { PrescriptionPanel } from "@/features/prescriptions/PrescriptionPanel";
import { QueueWorkspace } from "@/features/queue/QueueWorkspace";
import { useAuth } from "./authContextHelpers";
import { PortalArt } from "./PortalArt";
import { findPortalBySlug } from "./portals";

export function WorkspaceView({
  language = "en",
}: {
  language?: PreferredLanguage;
} = {}) {
  const { slug } = useParams();
  const navigate = useNavigate();
  const { loading, user, activeWorkspace, grants, switchWorkspace } = useAuth();
  const portal = findPortalBySlug(slug);
  const [activeTab, setActiveTab] = useState("Overview");
  const [directoryRefreshKey, setDirectoryRefreshKey] = useState(0);
  const [selectedPatientId, setSelectedPatientId] = useState<string | null>(null);

  if (!portal) {
    return <Navigate to="/" replace />;
  }

  if (!portal.requiresGrant) {
    return <Navigate to="/public" replace />;
  }

  if (loading) {
    return (
      <main className="mx-auto w-full max-w-4xl p-6">
        <LoadingState message="Verifying authenticated session..." />
      </main>
    );
  }

  if (!user || !activeWorkspace) {
    return <Navigate to={`/login/${portal.slug}`} replace />;
  }

  const authorizedGrant = grants.find((g) => g.workspace_slug === portal.slug);
  if (!authorizedGrant) {
    return <Navigate to={`/login/${portal.slug}`} replace />;
  }

  const safeActiveTab = portal.tabs.includes(activeTab) ? activeTab : "Overview";

  const handleSwitchGrant = async (grantId: string) => {
    await switchWorkspace(grantId);
    const target = grants.find((g) => g.grant_id === grantId);
    if (target) {
      setActiveTab("Overview");
      navigate(`/portal/${target.workspace_slug}`);
    }
  };

  return (
    <AppShell
      portal={portal}
      userName={user.full_name}
      roleCode={authorizedGrant.role_code}
      departmentId={authorizedGrant.department_id}
      language={language}
      onNavigatePath={(targetPath) => navigate(targetPath)}
      activeTab={safeActiveTab}
      onSelectTab={setActiveTab}
      grants={grants}
      activeGrantId={authorizedGrant.grant_id}
      onSwitchGrant={handleSwitchGrant}
    >
      {portal.slug === "administration" ? (
        <AdministrationWorkspace portal={portal} activeTab={safeActiveTab} />
      ) : portal.slug === "billing" ? (
        <BillingWorkspace portal={portal} activeTab={safeActiveTab} />
      ) : portal.slug === "finance" ? (
        <FinanceWorkspace portal={portal} activeTab={safeActiveTab} />
      ) : portal.slug === "supply-chain" && safeActiveTab !== "Purchase orders" ? (
        <InventoryWorkspace activeTab={safeActiveTab} />
      ) : portal.slug === "doctor" &&
        (safeActiveTab === "Overview" ||
          safeActiveTab === "Consultations" ||
          safeActiveTab === "Patients") ? (
        <DoctorWorkspace
          language={language}
          defaultMode={safeActiveTab === "Overview" ? "worklist" : "all"}
        />
      ) : portal.slug === "nursing" ? (
        <NursingWorkspace
          portal={portal}
          activeTab={safeActiveTab}
          language={language}
          roleCode={authorizedGrant.role_code}
        />
      ) : safeActiveTab === "Overview" ? (
        <div className="space-y-5">
          <section
            className="v4-hero flex items-center justify-between gap-6 overflow-hidden rounded-3xl p-7 text-white"
            style={{ "--nc-accent": portal.accent } as CSSProperties}
          >
            <div>
              <small className="text-xs font-semibold uppercase tracking-wider text-[#b7f2ee]">
                CONNECTED CARE • ONE HOSPITAL
              </small>
              <h2 className="mt-2 text-2xl md:text-3xl font-bold">
                {portal.name} workspace
              </h2>
              <p className="mt-2 text-sm text-[#e1f6f6]">{portal.tagline}</p>
            </div>
            <PortalArt portal={portal} />
          </section>

          <Card className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-base font-semibold">
                {portal.demoPriority === "P2"
                  ? "Visual preview only — future implementation backlog"
                  : "Authorized workspace foundation ready"}
              </h3>
              <StatusBadge
                label={
                  portal.demoPriority === "P2"
                    ? "Preview only (P2)"
                    : `Demo priority: ${portal.demoPriority}`
                }
                tone={portal.demoPriority === "P2" ? "warn" : "ok"}
              />
            </div>
            <p className="text-sm text-muted">
              {portal.demoPriority === "P2"
                ? "This V4 workspace is preserved in the 44-module register as a P2 visual preview and is not implemented for transaction processing."
                : "Centralized Django IAM, RBAC, and session tracking are active. Domain module workflows start in Phase 1+ of the Option B roadmap."}
            </p>
          </Card>
        </div>
      ) : portal.slug === "reception" && safeActiveTab === "Patients" ? (
        <div className="space-y-6">
          <PatientRegistrationForm
            language={language}
            onRegistered={() => setDirectoryRefreshKey((k) => k + 1)}
            onOpenPatient={(patientId) => setSelectedPatientId(patientId)}
          />
          <PatientDirectoryPanel
            language={language}
            refreshTrigger={directoryRefreshKey}
            externalPatientId={selectedPatientId}
            onClearExternalPatient={() => setSelectedPatientId(null)}
          />
        </div>
      ) : portal.slug === "reception" && safeActiveTab === "Appointments" ? (
        <AppointmentsWorkspace language={language} />
      ) : portal.slug === "reception" && safeActiveTab === "Queue" ? (
        <QueueWorkspace language={language} />
      ) : portal.slug === "doctor" && safeActiveTab === "Orders" ? (
        <PrescriptionPanel
          language={language}
          roleCode={authorizedGrant.role_code}
        />
      ) : portal.slug === "pharmacy" && safeActiveTab === "Prescriptions" ? (
        <PrescriptionPanel
          language={language}
          roleCode={authorizedGrant.role_code}
          readOnly
        />
      ) : (
        <Card className="space-y-2">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold">{safeActiveTab}</h2>
            <StatusBadge
              label={
                portal.demoPriority === "P2"
                  ? "Preview only"
                  : "Planned (Phase 1+)"
              }
              tone="warn"
            />
          </div>
          <p className="text-sm text-muted">
            Module layout preview for <strong>{portal.name}</strong> —
            transaction forms and clinical/financial records remain planned for
            Phase 1+ Option B implementation.
          </p>
        </Card>
      )}
    </AppShell>
  );
}
