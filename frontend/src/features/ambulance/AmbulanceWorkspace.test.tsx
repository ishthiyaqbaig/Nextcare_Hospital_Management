import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { findPortalBySlug } from "@/features/iam/portals";

import { AmbulanceWorkspace } from "./AmbulanceWorkspace";

vi.mock("./api", () => ({
  extractAmbulanceError: vi.fn((e) => String(e)),
  fetchAmbulanceOverview: vi.fn().mockResolvedValue({
    total_ambulances: 2,
    available_ambulances: 1,
    on_duty_ambulances: 0,
    dispatched_ambulances: 1,
    on_trip_ambulances: 0,
    under_maintenance_ambulances: 0,
    unavailable_ambulances: 0,
    pending_requests: 1,
    active_requests: 1,
    completed_trips: 4,
    cancelled_trips: 0,
    available_drivers: 2,
    total_distance_km: 85,
    total_fuel_liters: "40.00",
    total_operational_expense: "4200.00",
    total_maintenance_cost: "1500.00",
    avg_response_minutes: 9.5,
    expiring_documents_count: 0,
    expiring_licences_count: 0,
  }),
  fetchAmbulanceCategories: vi.fn().mockResolvedValue([
    { id: "cat-1", code: "ALS", name: "Advanced Life Support", description: "", requires_paramedic: true, min_staff_count: 1, is_active: true },
  ]),
  fetchAmbulanceFleet: vi.fn().mockResolvedValue([
    {
      id: "amb-1",
      ambulance_code: "AMB-2026-001001",
      registration_number: "TS09EM1001",
      asset: null,
      asset_code: "",
      category: "cat-1",
      category_name: "Advanced Life Support",
      make: "Force",
      model_name: "Traveller",
      vehicle_type: "Van",
      manufacturing_year: 2025,
      capacity: 2,
      status: "available",
      last_known_location: "Main Gate",
      last_location_at: null,
      current_odometer: 1200,
      is_active: true,
      remarks: "",
    },
  ]),
  fetchAmbulanceDrivers: vi.fn().mockResolvedValue([]),
  fetchEmergencyRequests: vi.fn().mockResolvedValue([]),
  fetchAmbulanceTrips: vi.fn().mockResolvedValue([]),
  fetchPatientTransports: vi.fn().mockResolvedValue([]),
  fetchFuelExpenses: vi.fn().mockResolvedValue([]),
  fetchMaintenanceLogs: vi.fn().mockResolvedValue([]),
  fetchComplianceDocuments: vi.fn().mockResolvedValue([]),
  registerAmbulance: vi.fn().mockResolvedValue({}),
  createEmergencyRequest: vi.fn().mockResolvedValue({}),
  cancelEmergencyRequest: vi.fn().mockResolvedValue({}),
  dispatchAmbulance: vi.fn().mockResolvedValue({}),
  transitionTrip: vi.fn().mockResolvedValue({}),
  createFuelExpense: vi.fn().mockResolvedValue({}),
  returnAmbulanceToService: vi.fn().mockResolvedValue({}),
  getTripsCsvUrl: vi.fn(() => "/api/v1/ambulance/trips/export.csv"),
}));

describe("AmbulanceWorkspace (FR-AMB)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders dashboard metrics and switches to fleet tab", async () => {
    const portal = findPortalBySlug("facilities")!;
    render(<AmbulanceWorkspace portal={portal} />);

    await waitFor(() => {
      expect(screen.getByText(/Ambulance & Emergency Transport/i)).toBeInTheDocument();
      expect(screen.getByText("1 / 2")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Fleet & Registration" }));
    expect(screen.getByText("TS09EM1001")).toBeInTheDocument();
  });
});
