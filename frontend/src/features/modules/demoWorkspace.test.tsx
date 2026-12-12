import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { MODULE_BY_CODE } from "./moduleRegistry";
import { DemoWorkspace } from "./demoWorkspace";
import { loadDemoRecords } from "./demoData";

const emergency = MODULE_BY_CODE.get("ER")!;
const beds = MODULE_BY_CODE.get("BED")!;
const telemedicine = MODULE_BY_CODE.get("TEL")!;

beforeEach(() => localStorage.clear());
afterEach(cleanup);

describe("isolated module demo workspaces", () => {
  it("keeps synthetic records local and advances only the selected module row", () => {
    render(<DemoWorkspace module={emergency} roleCode="R-03" />);
    expect(
      screen.getByText(/DEMO WORKSPACE · SYNTHETIC DATA/i),
    ).toBeInTheDocument();
    expect(screen.getByText(/never affect a patient/i)).toBeInTheDocument();
    const row = screen.getByRole("row", { name: /DEMO-ER-01/ });
    fireEvent.click(
      within(row).getByRole("button", { name: /review triage/i }),
    );
    expect(within(row).getByText("Triage review")).toBeInTheDocument();
    expect(
      localStorage.getItem("nextcare.demo.module.ER.standalone.v1"),
    ).toContain("Triage review");
    expect(
      localStorage.getItem("nextcare.demo.module.BED.standalone.v1"),
    ).toBeNull();
  });

  it("rejects duplicate bed identifiers in the isolated bed preview", () => {
    render(<DemoWorkspace module={beds} roleCode="R-13" />);
    fireEvent.click(screen.getByRole("button", { name: /add demo record/i }));
    fireEvent.change(screen.getByLabelText("Bed"), {
      target: { value: "DEMO-BED-01" },
    });
    fireEvent.change(screen.getByLabelText("Ward"), {
      target: { value: "Synthetic ward" },
    });
    fireEvent.change(screen.getByLabelText("Class"), {
      target: { value: "General" },
    });
    fireEvent.change(screen.getByLabelText("Occupancy"), {
      target: { value: "Available" },
    });
    fireEvent.click(screen.getByRole("button", { name: /save locally/i }));
    expect(screen.getByRole("status")).toHaveTextContent(/already registered/i);
    expect(loadDemoRecords(beds)).toHaveLength(3);
  });

  it("keeps auditor previews read-only and lets patient roles submit requests only", () => {
    const auditor = render(
      <DemoWorkspace module={emergency} roleCode="R-15" />,
    );
    expect(
      screen.getByRole("button", { name: /add demo record/i }),
    ).toBeDisabled();
    expect(
      screen
        .getAllByRole("button", { name: /view only/i })
        .every((button) => (button as HTMLButtonElement).disabled),
    ).toBe(true);
    auditor.unmount();

    render(<DemoWorkspace module={telemedicine} roleCode="R-14" />);
    expect(
      screen.getByRole("button", { name: /add demo record/i }),
    ).toBeEnabled();
    expect(
      screen
        .getAllByRole("button", { name: /view only/i })
        .every((button) => (button as HTMLButtonElement).disabled),
    ).toBe(true);
  });
});
