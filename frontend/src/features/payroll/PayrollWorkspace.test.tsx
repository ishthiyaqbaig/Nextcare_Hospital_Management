import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { V4PortalMeta } from "@/features/iam/portals";

import * as api from "./api";
import { PayrollWorkspace } from "./PayrollWorkspace";

vi.mock("./api", async () => {
  const actual = await vi.importActual<typeof import("./api")>("./api");
  return {
    ...actual,
    fetchPayrollOverview: vi.fn(),
    fetchPayrollPeriods: vi.fn(),
    fetchPayrollRuns: vi.fn(),
    fetchPayrollEmployeeRecords: vi.fn(),
    fetchSalaryComponents: vi.fn(),
    fetchSalaryStructures: vi.fn(),
    fetchStatutoryConfigs: vi.fn(),
    fetchPayrollProfiles: vi.fn(),
    fetchEmployeeCompensations: vi.fn(),
    fetchDeductionAdvances: vi.fn(),
    fetchAccountingBatches: vi.fn(),
    runPayrollAction: vi.fn(),
  };
});

const mockPortal: V4PortalMeta = {
  index: 17,
  slug: "hrms",
  name: "HRMS",
  symbol: "👥",
  audience: "staff",
  accent: "#52638c",
  tagline: "HR, attendance, and payroll",
  tabs: ["Overview", "Employees", "Attendance", "Payroll"],
  requiresGrant: true,
  demoPriority: "P1",
};

describe("PayrollWorkspace (FR-PRL)", () => {
  it("renders dashboard metrics and runs payroll calculation + submission", async () => {
    vi.mocked(api.fetchPayrollOverview).mockResolvedValue({
      eligible_employees_count: 42,
      active_advances_count: 3,
      pending_approvals_count: 1,
      latest_period: { id: "p1", code: "2026-03", name: "March 2026", status: "in_progress" },
      latest_run: {
        id: "r1",
        run_number: "PRL-000001",
        status: "calculated",
        employee_count: 42,
        flagged_count: 0,
        total_gross: "1850000.00",
        total_deductions: "150000.00",
        total_net_pay: "1700000.00",
      },
    });
    vi.mocked(api.fetchPayrollPeriods).mockResolvedValue([
      {
        id: "p1",
        code: "2026-03",
        name: "March 2026",
        period_year: 2026,
        period_month: 3,
        start_date: "2026-03-01",
        end_date: "2026-03-31",
        payment_due_date: null,
        standard_working_days: 30,
        status: "in_progress",
      },
    ]);
    vi.mocked(api.fetchPayrollRuns).mockResolvedValue([
      {
        id: "r1",
        run_number: "PRL-000001",
        period: "p1",
        period_code: "2026-03",
        period_name: "March 2026",
        is_adjustment_run: false,
        status: "calculated",
        employee_count: 1,
        flagged_count: 0,
        total_gross: "71400.00",
        total_deductions: "3000.00",
        total_net_pay: "68400.00",
        total_employer_contributions: "1800.00",
        rejection_reason: "",
        notes: "",
        created_at: "2026-03-31T10:00:00Z",
      },
    ]);
    vi.mocked(api.fetchPayrollEmployeeRecords).mockResolvedValue([
      {
        id: "rec1",
        payroll_run: "r1",
        run_number: "PRL-000001",
        run_status: "calculated",
        period: "p1",
        period_code: "2026-03",
        employee: "e1",
        employee_code: "EMP-PRL-001",
        employee_name: "Asha Rao",
        department_name: "General Medicine",
        designation_name: "Consultant",
        payslip_number: "PS-000001",
        working_days: 30,
        payable_days: "30.00",
        present_days: "26.00",
        paid_leave_days: "4.00",
        unpaid_leave_days: "0.00",
        overtime_hours: "2.00",
        night_shifts_count: 1,
        validation_flags: [],
        has_blocking_flags: false,
        earnings_breakdown: { BASIC: "50000.00", HRA: "20000.00" },
        deductions_breakdown: { "PF-2026": "1800.00" },
        base_salary: "50000.00",
        gross_earnings: "71400.00",
        statutory_deductions: "2000.00",
        other_deductions: "1000.00",
        total_deductions: "3000.00",
        net_pay: "68400.00",
        is_paid: false,
        paid_at: null,
      },
    ]);
    vi.mocked(api.fetchSalaryComponents).mockResolvedValue([]);
    vi.mocked(api.fetchSalaryStructures).mockResolvedValue([]);
    vi.mocked(api.fetchStatutoryConfigs).mockResolvedValue([]);
    vi.mocked(api.fetchPayrollProfiles).mockResolvedValue([]);
    vi.mocked(api.fetchEmployeeCompensations).mockResolvedValue([]);
    vi.mocked(api.fetchDeductionAdvances).mockResolvedValue([]);
    vi.mocked(api.fetchAccountingBatches).mockResolvedValue([]);
    vi.mocked(api.runPayrollAction).mockResolvedValue({
      id: "r1",
      run_number: "PRL-000001",
      period: "p1",
      period_code: "2026-03",
      period_name: "March 2026",
      is_adjustment_run: false,
      status: "under_review",
      employee_count: 1,
      flagged_count: 0,
      total_gross: "71400.00",
      total_deductions: "3000.00",
      total_net_pay: "68400.00",
      total_employer_contributions: "1800.00",
      rejection_reason: "",
      notes: "",
      created_at: "2026-03-31T10:00:00Z",
    });

    render(<PayrollWorkspace portal={mockPortal} />);

    await waitFor(() => {
      expect(screen.getByText("42")).toBeInTheDocument();
      expect(screen.getByText("₹1700000.00")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Payroll Runs & Payslips" }));
    await waitFor(() => {
      expect(screen.getByText("Asha Rao")).toBeInTheDocument();
      expect(screen.getByText("PS-000001")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Submit" }));
    await waitFor(() => {
      expect(api.runPayrollAction).toHaveBeenCalledWith("r1", "submit", {});
    });
  });
});
