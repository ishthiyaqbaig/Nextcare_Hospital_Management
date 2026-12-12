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
        onNavigatePath={() => {}}
      />,
    );
    expect(screen.getByText(/module preview restricted/i)).toBeInTheDocument();
    expect(screen.getByText(/frontend preview aid/i)).toBeInTheDocument();
  });

  it("marks unavailable mock roles as restricted in the module directory", () => {
    render(
      <MemoryRouter>
        <ModuleDirectory portal={emergency} roleCode="R-01" />
      </MemoryRouter>,
    );
    expect(
      screen.getByText("Emergency & Casualty Management"),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: /role preview restricted/i }),
    ).toBeDisabled();
  });
});
