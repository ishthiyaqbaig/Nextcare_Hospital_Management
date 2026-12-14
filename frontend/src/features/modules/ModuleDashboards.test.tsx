import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";

import { findPortalBySlug } from "@/features/iam/portals";
import { ModuleDashboard, ModuleDirectory } from "./ModuleDashboards";
import { MODULE_BY_CODE } from "./moduleRegistry";

const emergency = findPortalBySlug("emergency")!;
const emergencyModule = MODULE_BY_CODE.get("ER")!;

describe("module dashboard access", () => {
  it("shows the role restriction before opening a mock module", () => {
    render(
      <ModuleDashboard
        module={emergencyModule}
        portal={emergency}
        roleCode="R-01"
        scopeId="grant-1"
        departmentId={null}
        language="en"
        grants={[]}
        effectivePermissions={[{ module_code: "FR-ER", resource_code: "visit", action: "view", scope_type: "hospital" }]}
        onNavigatePath={() => {}}
      />,
    );
    expect(screen.getByText(/module preview restricted/i)).toBeInTheDocument();
    expect(screen.getByText(/demo-only screen mapping/i)).toBeInTheDocument();
  });

  it("marks unavailable mock roles as restricted in the module directory", () => {
    render(
      <MemoryRouter>
        <ModuleDirectory portal={emergency} roleCode="R-01" effectivePermissions={[{ module_code: "FR-ER", resource_code: "visit", action: "view", scope_type: "hospital" }]} />
      </MemoryRouter>,
    );
    expect(
      screen.getByText("Emergency & Casualty Management"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /permission restricted/i }),
    ).toBeDisabled();
  });
});
