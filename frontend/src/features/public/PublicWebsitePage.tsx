import type { CSSProperties } from "react";
import { Link } from "react-router-dom";

import { Card } from "@/components/ui/card";

import { PortalArt } from "../iam/PortalArt";
import { V4_PORTALS } from "../iam/portals";

export function PublicWebsitePage() {
  const publicPortal = V4_PORTALS[23];
  return (
    <main className="mx-auto w-full max-w-[1300px] flex-1 px-6 pb-10 space-y-6">
      <section
        className="v4-hero my-6 flex items-center justify-between gap-6 overflow-hidden rounded-3xl p-8 md:p-11 text-white"
        style={{ "--nc-accent": publicPortal.accent } as CSSProperties}
      >
        <div>
          <small className="text-xs font-semibold uppercase tracking-wider text-[#b7f2ee]">
            PUBLIC INFORMATION • NO WORKSPACE GRANT REQUIRED
          </small>
          <h1 className="mt-2 text-3xl md:text-4xl font-bold tracking-tight">
            Lakshmi Kishore Super Speciality Hospital
          </h1>
          <p className="mt-2 text-sm md:text-base text-[#e1f6f6]">
            Explore hospital services or sign in to the dedicated Patient Portal.
          </p>
          <div className="mt-5 flex flex-wrap gap-3">
            <Link
              to="/login/patient"
              className="inline-flex items-center rounded-lg bg-white px-4 py-2.5 text-sm font-semibold text-secondary hover:bg-teal-50"
            >
              Patient portal
            </Link>
            <Link
              to="/"
              className="inline-flex items-center rounded-lg border border-white/40 px-4 py-2.5 text-sm font-medium text-white hover:bg-white/10"
            >
              Staff workspace gateway
            </Link>
          </div>
        </div>
        <PortalArt portal={publicPortal} />
      </section>

      <Card className="space-y-2">
        <h2 className="text-lg font-semibold">Hospital services (FR-WEB)</h2>
        <p className="text-sm text-muted">
          Outpatient care · Emergency · Diagnostics · Inpatient care · Pharmacy
        </p>
        <p className="text-xs text-muted">
          Public website access is anonymous and isolated from internal staff
          and clinical APIs. Contact details pending hospital approval.
        </p>
      </Card>
    </main>
  );
}
