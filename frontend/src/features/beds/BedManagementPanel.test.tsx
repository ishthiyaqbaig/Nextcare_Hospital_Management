import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { V4_PORTALS } from "@/features/iam/portals";

import { BedManagementPanel } from "./BedManagementPanel";
import { IpdBedsWorkspace } from "./IpdBedsWorkspace";
import * as bedsApi from "./api";
import type { BedOccupancyBoard } from "./types";

const IPD_PORTAL = V4_PORTALS.find((p) => p.slug === "ipd")!;

const SAMPLE_BOARD: BedOccupancyBoard = {
  summary: {
    total_beds: 2,
    available: 1,
    reserved: 0,
    occupied: 0,
    cleaning_required: 1,
    cleaning_in_progress: 0,
    isolation_blocked: 0,
    out_of_service: 0,
    occupancy_percent: 0,
    valid_statuses: [
      "available",
      "reserved",
      "occupied",
      "cleaning_required",
      "cleaning_in_progress",
      "isolation_blocked",
      "out_of_service",
    ],
  },
  wards: [
    {
      id: "ward-1",
      hospital_id: "hosp-1",
      department_id: "dept-opd",
      department_code: "OPD-GEN",
      department_name: "General Medicine",
      code: "WARD-GEN",
      name: "General Medicine Ward",
      ward_type: "general",
      floor_label: "Floor 2",
      gender_policy: "any",
      is_active: true,
      created_at: "2026-12-10T09:00:00Z",
      updated_at: "2026-12-10T09:00:00Z",
    },
  ],
  rooms: [
    {
      id: "room-1",
      hospital_id: "hosp-1",
      ward_id: "ward-1",
      ward_code: "WARD-GEN",
      ward_name: "General Medicine Ward",
      room_number: "201-A",
      room_type: "general_bay",
      floor_label: "Floor 2",
      bed_capacity: 4,
      is_isolation_room: false,
      is_active: true,
      created_at: "2026-12-10T09:00:00Z",
      updated_at: "2026-12-10T09:00:00Z",
    },
  ],
  beds: [
    {
      id: "bed-clean",
      hospital_id: "hosp-1",
      ward_id: "ward-1",
      ward_code: "WARD-GEN",
      ward_name: "General Medicine Ward",
      ward_type: "general",
      department_id: "dept-opd",
      department_name: "General Medicine",
      room_id: "room-1",
      room_number: "201-A",
      room_type: "general_bay",
      bed_code: "BED-GEN-01",
      bed_label: "Gen Bay Bed 1",
      bed_type: "standard",
      status: "available",
      is_clean: true,
      is_isolation_bed: false,
      status_reason: "",
      last_cleaned_at: "2026-12-10T08:00:00Z",
      last_cleaned_by_name: "Demo Nurse",
      daily_charge_service_id: null,
      daily_charge_service_code: null,
      version: 1,
      is_active: true,
      active_allocation: null,
      created_at: "2026-12-10T08:00:00Z",
      updated_at: "2026-12-10T08:00:00Z",
    },
    {
      id: "bed-dirty",
      hospital_id: "hosp-1",
      ward_id: "ward-1",
      ward_code: "WARD-GEN",
      ward_name: "General Medicine Ward",
      ward_type: "general",
      department_id: "dept-opd",
      department_name: "General Medicine",
      room_id: "room-1",
      room_number: "201-A",
      room_type: "general_bay",
      bed_code: "BED-GEN-02",
      bed_label: "Gen Bay Bed 2",
      bed_type: "standard",
      status: "cleaning_required",
      is_clean: false,
      is_isolation_bed: false,
      status_reason: "Post-discharge cleaning required",
      last_cleaned_at: null,
      last_cleaned_by_name: null,
      daily_charge_service_id: null,
      daily_charge_service_code: null,
      version: 2,
      is_active: true,
      active_allocation: null,
      created_at: "2026-12-10T08:00:00Z",
      updated_at: "2026-12-10T08:00:00Z",
    },
  ],
};

describe("BedManagementPanel", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(bedsApi, "getBedOccupancyApi").mockResolvedValue({
      data: SAMPLE_BOARD,
      meta: { request_id: "r1", timestamp: "2026-12-10T09:00:00Z", pagination: null },
      links: null,
    });
    vi.spyOn(bedsApi, "listBedHistoryApi").mockResolvedValue({
      data: [],
      meta: { request_id: "r2", timestamp: "2026-12-10T09:00:00Z", pagination: null },
      links: null,
    });
    vi.spyOn(bedsApi, "listAdmissionHandoffsApi").mockResolvedValue({
      data: [
        {
          id: "rec-1",
          recommendation_number: "ADMREC-2026-001001",
          encounter_id: "enc-1",
          patient_id: "pat-1",
          patient_uhid: "NC-2026-001001",
          patient_name: "Ravi Kumar",
          department_id: "dept-opd",
          department_code: "OPD-GEN",
          department_name: "General Medicine",
          target_ward_type: "General Ward",
          urgency: "urgent",
          clinical_reason: "Observation and IV hydration",
          status: "recommended",
          created_at: "2026-12-10T09:00:00Z",
        },
      ],
      meta: { request_id: "r3", timestamp: "2026-12-10T09:00:00Z", pagination: null },
      links: null,
    });
  });

  it("renders occupancy summary, clean gating badge, and blocks allocation controls on dirty beds", async () => {
    render(<BedManagementPanel language="en" canConfigure={false} />);

    await waitFor(() => {
      expect(screen.getByText(/BED-GEN-01 — Gen Bay Bed 1/)).toBeInTheDocument();
    });
    expect(screen.getByText("Clean & Ready")).toBeInTheDocument();
    expect(screen.getByText("Unclean — Allocation Blocked")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Allocate Bed" })).toHaveLength(1);
    expect(screen.getByRole("button", { name: "Complete Cleaning" })).toBeInTheDocument();
  });

  it("allocates a clean bed from an OPD admission recommendation handoff", async () => {
    const allocSpy = vi.spyOn(bedsApi, "allocateBedApi").mockResolvedValue({
      data: {
        id: "alloc-1",
        allocation_number: "BED-2026-001001",
        hospital_id: "hosp-1",
        bed_id: "bed-clean",
        bed_code: "BED-GEN-01",
        ward_name: "General Medicine Ward",
        room_number: "201-A",
        patient_id: "pat-1",
        patient_uhid: "NC-2026-001001",
        patient_name: "Ravi Kumar",
        admission_id: null,
        encounter_id: "enc-1",
        admission_recommendation_id: "rec-1",
        source_context: "opd_recommendation",
        allocation_status: "active",
        reserved_at: null,
        allocated_at: "2026-12-10T09:05:00Z",
        released_at: null,
        expected_discharge_at: null,
        isolation_precaution: false,
        notes: "Ward admit",
        release_reason: "",
        cancel_reason: "",
        allocated_by_name: "Demo Nurse",
        released_by_name: null,
        created_at: "2026-12-10T09:05:00Z",
        updated_at: "2026-12-10T09:05:00Z",
      },
      meta: { request_id: "r4", timestamp: "2026-12-10T09:05:00Z", pagination: null },
      links: null,
    });

    render(<BedManagementPanel language="en" />);
    await waitFor(() => {
      expect(screen.getByText("Assign This Patient")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Assign This Patient" }));
    fireEvent.click(screen.getByRole("button", { name: "Allocate Bed" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm Action" }));

    await waitFor(() => {
      expect(allocSpy).toHaveBeenCalledWith(
        "bed-clean",
        expect.objectContaining({
          patient_id: "pat-1",
          encounter_id: "enc-1",
          admission_recommendation_id: "rec-1",
          source_context: "opd_recommendation",
        }),
      );
    });
  });

  it("supports complete_cleaning status transition and Telugu localization", async () => {
    const transitionSpy = vi.spyOn(bedsApi, "transitionBedStatusApi").mockResolvedValue({
      data: {
        ...SAMPLE_BOARD.beds[1],
        status: "available",
        is_clean: true,
        version: 3,
      },
      meta: { request_id: "r5", timestamp: "2026-12-10T09:10:00Z", pagination: null },
      links: null,
    });

    render(<BedManagementPanel language="te" />);
    await waitFor(() => {
      expect(screen.getByText("శుభ్రమైన ఖాళీ పడకలు")).toBeInTheDocument();
    });
    expect(screen.getByText("అపరిశుభ్రం — కేటాయింపు నిలిపివేత")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "శుభ్రత పూర్తయింది" }));
    await waitFor(() => {
      expect(transitionSpy).toHaveBeenCalledWith("bed-dirty", {
        action: "complete_cleaning",
        expected_version: 2,
        reason: "Status transition: complete_cleaning",
      });
    });
  });

  it("renders IPD workspace Admissions tab with Phase 3 FR-IPD notice and navigation CTA", async () => {
    const onNavigateTab = vi.fn();
    render(
      <IpdBedsWorkspace
        portal={IPD_PORTAL}
        activeTab="Admissions"
        roleCode="R-04"
        language="en"
        onNavigateTab={onNavigateTab}
      />,
    );

    expect(
      screen.getByText("Inpatient Admission & Discharge (FR-IPD — Phase 3)"),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Manage Live Bed Board" }));
    expect(onNavigateTab).toHaveBeenCalledWith("Beds");
  });
});
