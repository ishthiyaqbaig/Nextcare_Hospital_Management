import { useState, type CSSProperties } from "react";
import { Navigate, useNavigate, useParams } from "react-router-dom";

import { AppShell } from "@/components/shared/AppShell";
import { DataTable } from "@/components/shared/DataTable";
import { CurrencyDisplay } from "@/components/shared/FormControls";
import { LoadingState } from "@/components/shared/StateViews";
import { StatusBadge } from "@/components/shared/StatusBadge";
import { Card } from "@/components/ui/card";

import { AdministrationWorkspace } from "@/features/administration/AdministrationWorkspace";
import { PatientRegistrationForm } from "@/features/patients/PatientRegistrationForm";
import type { PreferredLanguage } from "@/features/patients/types";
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
      activeTab={safeActiveTab}
      onSelectTab={setActiveTab}
      grants={grants}
      activeGrantId={authorizedGrant.grant_id}
      onSwitchGrant={handleSwitchGrant}
    >
      {portal.slug === "administration" ? (
        <AdministrationWorkspace portal={portal} activeTab={safeActiveTab} />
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
            {portal.slug === "billing" && (
              <div className="pt-2">
                <p className="text-xs text-muted mb-2">
                  Synthetic development foundation sample (not live billing data):
                </p>
                <DataTable
                  columns={[
                    { key: "code", header: "Service", render: (r) => r.code },
                    { key: "name", header: "Description", render: (r) => r.name },
                    {
                      key: "tariff",
                      header: "Sample Tariff (INR)",
                      render: (r) => <CurrencyDisplay amount={r.tariff} />,
                    },
                  ]}
                  rows={[
                    {
                      code: "CONS-OPD-GEN",
                      name: "General Medicine OPD Consultation (Synthetic)",
                      tariff: "500.00",
                    },
                  ]}
                  rowKey={(r) => r.code}
                />
              </div>
            )}
          </Card>
        </div>
      ) : portal.slug === "reception" && safeActiveTab === "Patients" ? (
        <div className="space-y-6">
          <PatientRegistrationForm language={language} />
          <Card className="space-y-2">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold">
                {language === "te"
                  ? "రోగి శోధన, వివరాలు & నకిలీ పరిశీలన"
                  : "Patient Search, Detail & Duplicate Candidates"}
              </h2>
              <StatusBadge label="Planned (P01-B-CP02)" tone="warn" />
            </div>
            <p className="text-sm text-muted">
              {language === "te"
                ? "UHID/ఫోన్ ద్వారా రోగి శోధన, ప్రొఫైల్ సవరణ మరియు నకిలీ అభ్యర్థుల పరిశీలన P01-B-CP02 చెక్‌పాయింట్‌లో అందుబాటులోకి వస్తాయి."
                : "Directory search (GET /api/v1/patients/), detail updates, and duplicate candidate review remain scoped to P01-B-CP02."}
            </p>
          </Card>
        </div>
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
