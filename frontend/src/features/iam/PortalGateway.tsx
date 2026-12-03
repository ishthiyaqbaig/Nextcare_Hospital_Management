import type { CSSProperties } from "react";
import { useNavigate } from "react-router-dom";

import { PortalCard } from "@/components/shared/PortalCard";

import { PortalArt } from "./PortalArt";
import { V4_PORTALS, type V4PortalMeta } from "./portals";

export function PortalGateway({ language }: { language: "en" | "te" }) {
  const navigate = useNavigate();

  const handleSelectPortal = (portal: V4PortalMeta) => {
    if (!portal.requiresGrant) {
      navigate("/public");
      return;
    }
    navigate(`/login/${portal.slug}`);
  };

  return (
    <main className="mx-auto w-full max-w-[1300px] flex-1 px-6 pb-10">
      <section
        className="v4-hero my-6 flex items-center justify-between gap-6 overflow-hidden rounded-3xl p-8 md:p-11 text-white"
        style={{ "--nc-accent": "#087f80" } as CSSProperties}
      >
        <div>
          <small className="text-xs font-semibold uppercase tracking-wider text-[#b7f2ee]">
            CONNECTED CARE • ONE HOSPITAL
          </small>
          <h1 className="mt-2 max-w-[680px] text-3xl md:text-5xl font-bold tracking-tight">
            Every department. One connected hospital.
          </h1>
          <p className="mt-3 max-w-[600px] text-sm md:text-base text-[#e1f6f6]">
            Choose a dedicated workspace to explore the NextCare digital
            ecosystem.
          </p>
        </div>
        <PortalArt portal={V4_PORTALS[0]} />
      </section>

      <div className="mb-4">
        <h2 className="text-xl font-bold text-ink">
          {language === "te"
            ? "మీ విభాగాన్ని ఎంచుకోండి"
            : "Choose your workspace"}
        </h2>
        <p className="text-sm text-muted">
          Separate experiences, centralized Django IAM identity, and shared
          patient records.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3.5">
        {V4_PORTALS.map((portal) => (
          <PortalCard
            key={portal.slug}
            portal={portal}
            onSelect={handleSelectPortal}
          />
        ))}
      </div>
    </main>
  );
}
