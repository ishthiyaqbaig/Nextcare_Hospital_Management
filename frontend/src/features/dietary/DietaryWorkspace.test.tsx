import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import type { V4PortalMeta } from "@/features/iam/portals";

import * as api from "./api";
import { DietaryWorkspace } from "./DietaryWorkspace";

vi.mock("./api", async () => {
  const actual = await vi.importActual<typeof import("./api")>("./api");
  return {
    ...actual,
    fetchDietaryOverview: vi.fn(),
    fetchDietCategories: vi.fn(),
    fetchDietaryProfiles: vi.fn(),
    fetchDietOrders: vi.fn(),
    fetchMealSchedules: vi.fn(),
    fetchMenuItems: vi.fn(),
    fetchKitchenBatches: vi.fn(),
    fetchQualityInspections: vi.fn(),
    fetchMealAllocations: vi.fn(),
    fetchFoodWastage: vi.fn(),
    dispatchMealAllocation: vi.fn(),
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

describe("DietaryWorkspace (FR-DIE)", () => {
  it("renders dashboard metrics, diet orders with NPO badge, and dispatches allocated meal", async () => {
    vi.mocked(api.fetchDietaryOverview).mockResolvedValue({
      service_date: "2026-12-11",
      active_diet_orders: 14,
      npo_orders: 2,
      therapeutic_orders: 9,
      meals_allocated: 12,
      meals_dispatched: 8,
      meals_delivered: 6,
      meals_exceptions: 0,
      batches_preparing: 3,
      batches_ready: 4,
      batches_rejected: 0,
    });
    vi.mocked(api.fetchDietCategories).mockResolvedValue([]);
    vi.mocked(api.fetchDietaryProfiles).mockResolvedValue([]);
    vi.mocked(api.fetchDietOrders).mockResolvedValue([
      {
        id: "o1",
        order_number: "DIEO-000001",
        patient: "p1",
        patient_uhid: "NC-2026-990001",
        patient_name: "Ramesh Babu",
        ward_label: "Ward A",
        bed_label: "Bed 12",
        diet_category: "c1",
        diet_category_code: "NPO",
        diet_category_name: "Nil by Mouth",
        is_npo: true,
        priority: "urgent",
        effective_date: "2026-12-11",
        status: "active",
        meal_instructions: "",
      },
    ]);
    vi.mocked(api.fetchMealSchedules).mockResolvedValue([]);
    vi.mocked(api.fetchMenuItems).mockResolvedValue([]);
    vi.mocked(api.fetchKitchenBatches).mockResolvedValue([]);
    vi.mocked(api.fetchQualityInspections).mockResolvedValue([]);
    vi.mocked(api.fetchMealAllocations).mockResolvedValue([
      {
        id: "a1",
        tray_number: "TRAY-000001",
        patient_uhid: "NC-2026-990002",
        patient_name: "Sita Devi",
        menu_item_name: "Low GI Millet Meal",
        diet_category_name: "Diabetic Diet",
        service_date: "2026-12-11",
        meal_slot: "lunch",
        ward_label: "Ward B",
        bed_label: "Bed 4",
        status: "allocated",
        delivery_confirmed_by_name: "",
      },
    ]);
    vi.mocked(api.fetchFoodWastage).mockResolvedValue([]);
    vi.mocked(api.dispatchMealAllocation).mockResolvedValue({
      id: "a1",
      tray_number: "TRAY-000001",
      patient_uhid: "NC-2026-990002",
      patient_name: "Sita Devi",
      menu_item_name: "Low GI Millet Meal",
      diet_category_name: "Diabetic Diet",
      service_date: "2026-12-11",
      meal_slot: "lunch",
      ward_label: "Ward B",
      bed_label: "Bed 4",
      status: "dispatched",
      delivery_confirmed_by_name: "",
    });

    render(<DietaryWorkspace portal={facilitiesPortal} />);

    await waitFor(() => {
      expect(screen.getByText("14 (2 NPO)")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Diet Orders & Profiles" }));
    await waitFor(() => {
      expect(screen.getByText("DIEO-000001")).toBeInTheDocument();
      expect(screen.getByText("NPO")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Meal Dispatch & Delivery" }));
    fireEvent.click(screen.getByRole("button", { name: "Dispatch" }));
    await waitFor(() => {
      expect(api.dispatchMealAllocation).toHaveBeenCalledWith("a1");
    });
  });
});
