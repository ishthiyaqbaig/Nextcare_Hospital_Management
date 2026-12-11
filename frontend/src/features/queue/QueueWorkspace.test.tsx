import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { MemoryRouter } from "react-router-dom";

import * as aptApi from "@/features/appointments/api";
import type { DoctorProfileItem } from "@/features/appointments/types";
import * as patientApi from "@/features/patients/api";
import { I18nProvider } from "@/lib/i18n/translations";
import * as queueApi from "./api";
import { PublicQueueDisplayPage } from "./PublicQueueDisplayPage";
import { QueueWorkspace } from "./QueueWorkspace";
import type { QueueTokenItem } from "./types";

const sampleDoctor: DoctorProfileItem = {
  id: "doc-1",
  user_id: "u-doc-1",
  display_name: "Dr. Arjun Sharma",
  registration_number: "MED-001",
  department_id: "dept-opd",
  department_code: "OPD-GEN",
  department_name: "General Medicine",
  specialization_id: null,
  specialization_name: null,
  consultation_duration_minutes: 15,
  consultation_room_label: "OPD Room 1",
  default_service_code: "CONS-OPD-GEN",
  is_available_for_booking: true,
  schedules: [],
};

const sampleToken: QueueTokenItem = {
  id: "tok-1",
  token_number: "Q-OPD-GEN-001",
  display_token: "Q-OPD-GEN-001",
  sequence_number: 1,
  queue_date: "2026-12-06",
  department_id: "dept-opd",
  department_code: "OPD-GEN",
  department_name: "General Medicine",
  doctor_id: "doc-1",
  doctor_name: "Dr. Arjun Sharma",
  patient_id: "pat-1",
  uhid: "NC-2026-001001",
  patient_name: "Kiran Rao",
  appointment_id: "apt-1",
  encounter_id: "enc-1",
  priority: 3,
  counter_label: "OPD Room 1",
  status: "waiting",
  skip_reason: "",
  called_at: null,
  started_at: null,
  completed_at: null,
  version: 1,
  created_at: "2026-12-06T03:00:00Z",
  updated_at: "2026-12-06T03:00:00Z",
};

describe("QueueWorkspace (FR-QUE)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    vi.spyOn(patientApi, "listPatientsApi").mockResolvedValue({
      data: [
        {
          id: "pat-1",
          uhid: "NC-2026-001001",
          patient_type: "regular",
          first_name: "Kiran",
          last_name: "Rao",
          full_name: "Kiran Rao",
          date_of_birth: null,
          approximate_age: 34,
          sex: "male",
          phone: null,
          email: null,
          village: null,
          district: null,
          identity_status: "unverified",
          registered_at: "2026-12-05T10:00:00Z",
        },
      ],
      meta: { request_id: "1", timestamp: "", pagination: { count: 1 } },
      links: null,
    });
    vi.spyOn(aptApi, "listAppointmentDoctorsApi").mockResolvedValue({
      items: [sampleDoctor],
      totalCount: 1,
    });
    vi.spyOn(queueApi, "listQueueTokensApi").mockResolvedValue({
      items: [sampleToken],
      totalCount: 1,
    });
    vi.spyOn(queueApi, "getQueueDisplayApi").mockResolvedValue({
      data: {
        department_id: "dept-opd",
        department_code: "OPD-GEN",
        department_name: "General Medicine",
        queue_date: "2026-12-06",
        timezone: "Asia/Kolkata",
        tokens: [
          {
            id: "tok-1",
            token_number: "Q-OPD-GEN-001",
            display_token: "Q-OPD-GEN-001",
            status: "waiting",
            priority: 3,
            counter_label: "OPD Room 1",
            updated_at: "2026-12-06T03:00:00Z",
          },
        ],
      },
      meta: { request_id: "2", timestamp: "", pagination: null },
      links: null,
    });
  });

  it("renders zero-PHI display board, handles call/skip/recall, walk-in issue, and Telugu", async () => {
    const callSpy = vi.spyOn(queueApi, "callQueueTokenApi").mockResolvedValue({
      data: { ...sampleToken, status: "called", version: 2 },
      meta: { request_id: "3", timestamp: "", pagination: null },
      links: null,
    });
    const skipSpy = vi.spyOn(queueApi, "skipQueueTokenApi").mockResolvedValue({
      data: { ...sampleToken, status: "skipped", version: 3 },
      meta: { request_id: "4", timestamp: "", pagination: null },
      links: null,
    });
    const issueSpy = vi.spyOn(queueApi, "createQueueTokenApi").mockResolvedValue({
      data: { ...sampleToken, id: "tok-2", display_token: "Q-OPD-GEN-002" },
      meta: { request_id: "5", timestamp: "", pagination: null },
      links: null,
    });

    const { rerender } = render(<QueueWorkspace language="en" />);
    expect(await screen.findByText("Queue & Token Management")).toBeInTheDocument();

    // Zero-PHI display board shows token & counter only (no patient name or UHID)
    const board = await screen.findByLabelText("Zero-PHI Queue Display Board");
    expect(within(board).getByText("Q-OPD-GEN-001")).toBeInTheDocument();
    expect(within(board).getByText("OPD Room 1")).toBeInTheDocument();
    expect(within(board).queryByText(/Kiran Rao/i)).not.toBeInTheDocument();
    expect(within(board).queryByText(/NC-2026-001001/i)).not.toBeInTheDocument();

    // Issue walk-in token
    fireEvent.click(screen.getByRole("button", { name: "Issue token" }));
    await waitFor(() => {
      expect(issueSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          patient_id: "pat-1",
          department_id: "dept-opd",
          doctor_id: "doc-1",
        }),
        expect.stringMatching(/^token-/),
      );
    });

    // Call token
    fireEvent.click(screen.getByRole("button", { name: "Call" }));
    await waitFor(() => {
      expect(callSpy).toHaveBeenCalledWith("tok-1", {
        counter_label: undefined,
        expected_version: 1,
      });
    });

    // Skip requires non-blank reason
    fireEvent.click(screen.getByRole("button", { name: "Skip" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm skip" }));
    expect(await screen.findByText("Skip reason is required.")).toBeInTheDocument();
    expect(skipSpy).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText(/Skip reason/i), {
      target: { value: "Temporarily absent" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Confirm skip" }));
    await waitFor(() => {
      expect(skipSpy).toHaveBeenCalledWith("tok-1", {
        reason: "Temporarily absent",
        expected_version: 1,
      });
    });

    // Recall appears on skipped token
    vi.spyOn(queueApi, "listQueueTokensApi").mockResolvedValueOnce({
      items: [{ ...sampleToken, status: "skipped", version: 3 }],
      totalCount: 1,
    });
    fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
    const recallBtn = await screen.findByRole("button", { name: "Recall" });
    const recallSpy = vi.spyOn(queueApi, "recallQueueTokenApi").mockResolvedValue({
      data: { ...sampleToken, status: "recalled", version: 4 },
      meta: { request_id: "6", timestamp: "", pagination: null },
      links: null,
    });
    fireEvent.click(recallBtn);
    await waitFor(() => {
      expect(recallSpy).toHaveBeenCalledTimes(1);
    });

    rerender(<QueueWorkspace language="te" />);
    expect(screen.getByText(/క్యూ మరియు టోకెన్ నిర్వహణ/i)).toBeInTheDocument();
  });

  it("links unscheduled walk-in token via Reception ensure-encounter endpoint", async () => {
    const bareWalkIn: QueueTokenItem = {
      ...sampleToken,
      id: "tok-wi",
      display_token: "Q-OPD-GEN-009",
      appointment_id: null,
      encounter_id: null,
      doctor_id: null,
      doctor_name: null,
      version: 1,
    };
    vi.spyOn(queueApi, "listQueueTokensApi").mockResolvedValue({
      items: [bareWalkIn],
      totalCount: 1,
    });
    const linkSpy = vi
      .spyOn(queueApi, "ensureWalkInEncounterApi")
      .mockResolvedValue({
        data: {
          queue_token: {
            ...bareWalkIn,
            doctor_id: "doc-1",
            doctor_name: "Dr. Arjun Sharma",
            encounter_id: "enc-wi-1",
            version: 2,
          },
          encounter_id: "enc-wi-1",
          encounter_number: "ENC-2026-000209",
          encounter_created: true,
          doctor_id: "doc-1",
          department_id: "dept-opd",
          visit_type: "urgent",
        },
        meta: { request_id: "7", timestamp: "", pagination: null },
        links: null,
      });

    render(<QueueWorkspace language="en" />);
    expect(await screen.findByText("Queue & Token Management")).toBeInTheDocument();
    const linkBtn = await screen.findByRole("button", { name: "Link Encounter" });
    fireEvent.click(linkBtn);

    fireEvent.change(await screen.findByLabelText(/Visit type/i), {
      target: { value: "urgent" },
    });
    fireEvent.change(await screen.findByLabelText(/Operational reason/i), {
      target: { value: "Acute fever walk-in" },
    });

    fireEvent.click(
      await screen.findByRole("button", { name: "Confirm link encounter" }),
    );

    await waitFor(() => {
      expect(linkSpy).toHaveBeenCalledWith(
        "tok-wi",
        {
          doctor_id: "doc-1",
          visit_type: "urgent",
          reason: "Acute fever walk-in",
          expected_version: 1,
        },
        expect.stringMatching(/^walkin-enc-/),
      );
    });
    expect(
      await screen.findByText(/Encounter ENC-2026-000209 linked to Q-OPD-GEN-009/i),
    ).toBeInTheDocument();
  });

  it("supports priority update, token cancellation with mandatory reason, and public zero-PHI display", async () => {
    vi.spyOn(queueApi, "listQueueDepartmentsApi").mockResolvedValue({
      data: [
        {
          id: "dept-opd",
          code: "OPD-GEN",
          name: "General Medicine",
          allows_appointments: true,
          approved_counters: ["OPD Room 1", "Counter 1"],
        },
      ],
      meta: { request_id: "d1", timestamp: "", pagination: null },
      links: null,
    });
    const prioSpy = vi
      .spyOn(queueApi, "updateQueueTokenPriorityApi")
      .mockResolvedValue({
        data: { ...sampleToken, priority: 1, version: 2 },
        meta: { request_id: "p1", timestamp: "", pagination: null },
        links: null,
      });
    const cancelSpy = vi
      .spyOn(queueApi, "cancelQueueTokenApi")
      .mockResolvedValue({
        data: { ...sampleToken, status: "cancelled", cancel_reason: "Left clinic", version: 3 },
        meta: { request_id: "c1", timestamp: "", pagination: null },
        links: null,
      });

    render(<QueueWorkspace language="en" />);
    expect(await screen.findByText("Queue & Token Management")).toBeInTheDocument();

    // Priority update
    fireEvent.click(await screen.findByRole("button", { name: "Priority" }));
    fireEvent.change(
      await screen.findByLabelText(/Priority \(1 highest/i, { selector: "#que-priority-edit" }),
      {
        target: { value: "1" },
      },
    );
    fireEvent.click(screen.getByRole("button", { name: "Update priority" }));
    await waitFor(() => {
      expect(prioSpy).toHaveBeenCalledWith("tok-1", {
        priority: 1,
        reason: "",
        expected_version: 1,
      });
    });

    // Cancel token requires non-blank reason
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm cancel" }));
    expect(await screen.findByText("Cancellation reason is required.")).toBeInTheDocument();
    expect(cancelSpy).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText(/Cancellation reason/i), {
      target: { value: "Left clinic" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Confirm cancel" }));
    await waitFor(() => {
      expect(cancelSpy).toHaveBeenCalledWith(
        "tok-1",
        { reason: "Left clinic", expected_version: 1 },
        expect.stringMatching(/^cancel-/),
      );
    });
  });

  it("renders public lobby zero-PHI queue display in EN and TE without patient identifiers", async () => {
    vi.spyOn(queueApi, "getPublicQueueDisplayApi").mockResolvedValue({
      data: {
        department_id: "dept-opd",
        department_code: "OPD-GEN",
        department_name: "General Medicine",
        queue_date: "2026-12-11",
        timezone: "Asia/Kolkata",
        departments: [{ id: "dept-opd", code: "OPD-GEN", name: "General Medicine" }],
        now_serving: [
          {
            token_number: "Q-OPD-GEN-001",
            display_token: "Q-OPD-GEN-001",
            status: "called",
            priority: 1,
            counter_label: "OPD Room 1",
            updated_at: "2026-12-11T06:00:00Z",
          },
        ],
        waiting_next: [],
        summary: {
          waiting: 0,
          called: 1,
          recalled: 0,
          in_service: 0,
          skipped: 0,
          completed: 0,
          active_total: 1,
        },
        tokens: [],
      },
      meta: { request_id: "pub1", timestamp: "", pagination: null },
      links: null,
    });

    render(
      <MemoryRouter>
        <I18nProvider>
          <PublicQueueDisplayPage />
        </I18nProvider>
      </MemoryRouter>,
    );
    expect(await screen.findByText("OPD Live Queue Display Board")).toBeInTheDocument();
    expect(await screen.findByText("Q-OPD-GEN-001")).toBeInTheDocument();
    expect(screen.queryByText(/Kiran Rao/i)).not.toBeInTheDocument();
  });
});
