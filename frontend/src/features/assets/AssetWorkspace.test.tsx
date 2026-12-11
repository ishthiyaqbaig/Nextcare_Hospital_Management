import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { V4PortalMeta } from "@/features/iam/portals";

import * as api from "./api";
import { AssetWorkspace } from "./AssetWorkspace";

vi.mock("./api", async () => {
  const actual = await vi.importActual<typeof import("./api")>("./api");
  return {
    ...actual,
    fetchAssetOverview: vi.fn(),
    fetchAssetCategories: vi.fn(),
    fetchAssets: vi.fn(),
    fetchAssetTransfers: vi.fn(),
    fetchMaintenancePlans: vi.fn(),
    fetchWorkOrders: vi.fn(),
    fetchBreakdowns: vi.fn(),
    fetchCalibrations: vi.fn(),
    fetchContracts: vi.fn(),
    fetchVerifications: vi.fn(),
    fetchDisposals: vi.fn(),
    generateDueWorkOrders: vi.fn(),
  };
});

const facilitiesPortal: V4PortalMeta = {
  index: 19,
  slug: "facilities",
  name: "Facilities",
  symbol: "⌂",
  accent: "#526879",
  tagline: "Assets and hospital services",
  tabs: ["Overview", "Assets", "Cleaning", "Dietary", "CSSD"],
  audience: "staff",
  requiresGrant: true,
  demoPriority: "P2",
};

describe("AssetWorkspace (FR-AST)", () => {
  it("renders dashboard metrics, asset register, and generates due PM work orders", async () => {
    vi.mocked(api.fetchAssetOverview).mockResolvedValue({
      total_assets: 18,
      operational_assets: 15,
      under_maintenance_assets: 2,
      quarantined_assets: 1,
      disposed_assets: 0,
      total_net_book_value: "2450000.00",
      open_work_orders: 3,
      open_breakdowns: 1,
      overdue_pm_plans: 1,
      overdue_calibrations: 0,
      expiring_contracts_30d: 2,
    });
    vi.mocked(api.fetchAssetCategories).mockResolvedValue([
      {
        id: "c1",
        code: "CAT-VENT",
        name: "ICU Ventilators",
        requires_calibration: true,
        default_useful_life_years: 10,
        default_depreciation_method: "straight_line",
      },
    ]);
    vi.mocked(api.fetchAssets).mockResolvedValue([
      {
        id: "a1",
        asset_code: "AST-000001",
        asset_tag_number: "TAG-VENT-001",
        serial_number: "SN-DRG-9981",
        barcode_value: "TAG-VENT-001",
        qr_code_payload: "LKSH:ASSET:AST-000001:TAG-VENT-001",
        name: "Drager Evita V600 Ventilator",
        category: "c1",
        category_name: "ICU Ventilators",
        manufacturer: "Drager",
        model_number: "Evita V600",
        acquisition_source: "purchase",
        acquisition_cost: "1200000.00",
        net_book_value: "1200000.00",
        current_department: "d1",
        department_name: "ICU",
        location_label: "ICU Bay 3",
        responsible_employee_name: "Kiran Verma",
        operational_status: "operational",
        condition: "good",
      },
    ]);
    vi.mocked(api.fetchAssetTransfers).mockResolvedValue([]);
    vi.mocked(api.fetchMaintenancePlans).mockResolvedValue([]);
    vi.mocked(api.fetchWorkOrders).mockResolvedValue([]);
    vi.mocked(api.fetchBreakdowns).mockResolvedValue([]);
    vi.mocked(api.fetchCalibrations).mockResolvedValue([]);
    vi.mocked(api.fetchContracts).mockResolvedValue([]);
    vi.mocked(api.fetchVerifications).mockResolvedValue([]);
    vi.mocked(api.fetchDisposals).mockResolvedValue([]);
    vi.mocked(api.generateDueWorkOrders).mockResolvedValue([]);

    render(<AssetWorkspace portal={facilitiesPortal} />);

    await waitFor(() => {
      expect(screen.getByText("18")).toBeInTheDocument();
      expect(screen.getByText("₹2450000.00")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Asset Register & Transfers" }));
    await waitFor(() => {
      expect(screen.getByText("Drager Evita V600 Ventilator")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "PM, Breakdowns & WOs" }));
    fireEvent.click(screen.getByRole("button", { name: "Generate Due WOs" }));
    await waitFor(() => {
      expect(api.generateDueWorkOrders).toHaveBeenCalled();
    });
  });
});
