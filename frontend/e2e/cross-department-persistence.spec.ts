import { expect, test, type Page } from "@playwright/test";

type Envelope<T> = { data: T };

async function api<T>(page: Page, path: string, method = "GET", body?: unknown, idempotencyKey?: string) {
  return page.evaluate(async ({ path, method, body, idempotencyKey }) => {
    const headers: Record<string, string> = { Accept: "application/json" };
    if (body !== undefined) headers["Content-Type"] = "application/json";
    if (idempotencyKey) headers["Idempotency-Key"] = idempotencyKey;
    if (method !== "GET" && method !== "HEAD") {
      const csrf = document.cookie.split("; ").find((cookie) => cookie.startsWith("csrftoken="));
      if (csrf) headers["X-CSRFToken"] = decodeURIComponent(csrf.slice("csrftoken=".length));
    }
    const response = await fetch(`/api/v1${path}`, {
      method,
      credentials: "include",
      headers,
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
    return { status: response.status, payload: await response.json() };
  }, { path, method, body, idempotencyKey });
}

async function login(page: Page, workspace: string, username: string, password: string) {
  const response = page.waitForResponse((item) =>
    item.url().includes("/auth/login/") && item.request().method() === "POST",
  );
  await page.goto(`/login/${workspace}`);
  await page.getByLabel("Email or username").fill(username);
  await page.getByLabel("Password").fill(password);
  await page.getByRole("button", { name: /^Login/i }).click();
  expect((await response).ok()).toBeTruthy();
  await page.getByLabel("Password").fill("");
  await expect(page).toHaveURL(new RegExp(`/portal/${workspace}(?:$|[/?#])`));
}

function istDateAfter(daysAhead: number): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Kolkata", year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(new Date());
  const value = Object.fromEntries(parts.map(({ type, value }) => [type, value]));
  const date = new Date(Date.UTC(Number(value.year), Number(value.month) - 1, Number(value.day) + daysAhead));
  return date.toISOString().slice(0, 10);
}

test("reception registration and appointment are visible to the assigned doctor after a new login", async ({ browser }) => {
  const password = process.env.NEXTCARE_E2E_CROSS_WORKFLOW_PASSWORD;
  test.skip(!password, "Configure a temporary password for synthetic accounts in the isolated integration database.");

  const reception = await browser.newPage();
  await login(reception, "reception", "demo.reception", password!);

  const patient = await api<Envelope<{ id: string; uhid: string }>>(
    reception,
    "/patients/",
    "POST",
    { first_name: "Synthetic", last_name: "Integration", approximate_age: 34, sex: "female", preferred_language: "en" },
    crypto.randomUUID(),
  );
  expect(patient.status).toBe(201);
  const patientData = (patient.payload as Envelope<{ id: string; uhid: string }>).data;
  expect(patientData.id).toBeTruthy();
  expect(patientData.uhid).toBeTruthy();

  const doctorsResult = await api<Envelope<Array<{ id: string; department_id: string; is_available_for_booking: boolean }>>>(
    reception, "/appointments/doctors/?available_only=true&page_size=100",
  );
  expect(doctorsResult.status).toBe(200);
  const doctor = (doctorsResult.payload as Envelope<Array<{ id: string; department_id: string; is_available_for_booking: boolean }>>).data[0];
  expect(doctor?.id).toBeTruthy();

  let availableSlot: { start_at: string; end_at: string } | undefined;
  let appointmentDate = "";
  for (let day = 1; day <= 14 && !availableSlot; day += 1) {
    appointmentDate = istDateAfter(day);
    const availability = await api<Envelope<{ slots?: Array<{ start_at: string; end_at: string; status: string }> }>>(
      reception,
      `/appointments/availability/?doctor_id=${doctor.id}&department_id=${doctor.department_id}&date=${appointmentDate}`,
    );
    expect(availability.status).toBe(200);
    availableSlot = (availability.payload as Envelope<{ slots?: Array<{ start_at: string; end_at: string; status: string }> }>).data.slots?.find((slot) => slot.status === "available");
  }
  expect(availableSlot, "An available demo schedule slot should exist within 14 days").toBeTruthy();

  const booked = await api<Envelope<{ id: string; status: string; patient_id: string }>>(
    reception,
    "/appointments/",
    "POST",
    {
      patient_id: patientData.id,
      doctor_id: doctor.id,
      department_id: doctor.department_id,
      start_at: availableSlot!.start_at,
      end_at: availableSlot!.end_at,
      visit_type: "new",
      booking_source: "counter",
      remarks: "Synthetic cross-department acceptance",
    },
    crypto.randomUUID(),
  );
  expect(booked.status).toBe(201);
  const appointment = (booked.payload as Envelope<{ id: string; status: string; patient_id: string }>).data;
  expect(appointment.patient_id).toBe(patientData.id);

  await reception.close();
  const doctorPage = await browser.newPage();
  await login(doctorPage, "doctor", "demo.doctor", password!);
  const visibleAppointment = await api<Envelope<{ id: string; status: string; patient_id: string }>>(
    doctorPage,
    `/appointments/${appointment.id}/`,
  );
  expect(visibleAppointment.status).toBe(200);
  expect((visibleAppointment.payload as Envelope<{ id: string; status: string; patient_id: string }>).data).toMatchObject({
    id: appointment.id,
    patient_id: patientData.id,
  });
  await doctorPage.reload();
  const persistedAppointment = await api<Envelope<{ id: string; patient_id: string }>>(
    doctorPage,
    `/appointments/${appointment.id}/`,
  );
  expect(persistedAppointment.status).toBe(200);
  expect((persistedAppointment.payload as Envelope<{ id: string; patient_id: string }>).data.patient_id).toBe(patientData.id);
  await doctorPage.close();
});
