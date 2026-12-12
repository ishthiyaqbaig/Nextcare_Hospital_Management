import type { ApiSuccessEnvelope } from "@/lib/api/client";

export const isMockMode = import.meta.env.VITE_API_MODE === "mock";

export interface MockRecord {
  id: string;
  title: string;
  status: "pending" | "active" | "approved" | "completed" | "cancelled";
  updated_at: string;
  owner_role?: string;
}

export interface MockStore {
  records: Record<string, MockRecord[]>;
  audit: Array<{ id: string; action: string; at: string }>;
}

const storageKey = "nextcare.mock.store.v1";
const initialStore: MockStore = {
  records: {
    appointments: [
      { id: "APT-24001", title: "Ananya Rao — General Medicine", status: "pending", updated_at: "2026-12-12T09:30:00Z" },
      { id: "APT-24002", title: "Rahul Kumar — Cardiology", status: "approved", updated_at: "2026-12-12T08:45:00Z" },
    ],
    patients: [
      { id: "PAT-10021", title: "Ananya Rao / UHID LKSH-10021", status: "active", updated_at: "2026-12-12T09:00:00Z" },
      { id: "PAT-10022", title: "Rahul Kumar / UHID LKSH-10022", status: "active", updated_at: "2026-12-12T08:00:00Z" },
    ],
    tasks: [
      { id: "TSK-100", title: "Review pending operational work", status: "pending", updated_at: "2026-12-12T09:15:00Z" },
    ],
  },
  audit: [],
};

function clone<T>(value: T): T { return JSON.parse(JSON.stringify(value)) as T; }

export function getMockStore(): MockStore {
  const raw = localStorage.getItem(storageKey);
  if (!raw) return clone(initialStore);
  try { return JSON.parse(raw) as MockStore; } catch { return clone(initialStore); }
}

function save(store: MockStore) { localStorage.setItem(storageKey, JSON.stringify(store)); }

export function resetMockStore() { localStorage.removeItem(storageKey); }

export async function mockList(resource: string): Promise<MockRecord[]> {
  await new Promise((resolve) => setTimeout(resolve, 180));
  return getMockStore().records[resource] ?? [];
}

export async function mockCreate(resource: string, title: string): Promise<MockRecord> {
  const store = getMockStore();
  const record: MockRecord = { id: `${resource.slice(0, 3).toUpperCase()}-${Date.now()}`, title, status: "pending", updated_at: new Date().toISOString() };
  store.records[resource] = [record, ...(store.records[resource] ?? [])];
  store.audit.unshift({ id: crypto.randomUUID(), action: `Created ${resource}: ${title}`, at: record.updated_at });
  save(store);
  return record;
}

export async function mockTransition(resource: string, id: string, status: MockRecord["status"]): Promise<MockRecord> {
  const store = getMockStore();
  const record = (store.records[resource] ?? []).find((item) => item.id === id);
  if (!record) throw new Error("Mock record was not found.");
  record.status = status;
  record.updated_at = new Date().toISOString();
  store.audit.unshift({ id: crypto.randomUUID(), action: `${id} changed to ${status}`, at: record.updated_at });
  save(store);
  return record;
}

const mockSessionKey = "nextcare.mock.session.v1";
const roleByIdentifier: Record<string, { slug: string; code: string; name: string; identity: "staff" | "patient" }> = {
  "demo.admin": { slug: "administration", code: "R-01", name: "Hospital Administrator", identity: "staff" },
  "demo.director": { slug: "management", code: "R-02", name: "Hospital Director", identity: "staff" },
  "demo.doctor": { slug: "doctor", code: "R-03", name: "Doctor", identity: "staff" },
  "demo.nurse": { slug: "nursing", code: "R-04", name: "Nurse", identity: "staff" },
  "demo.reception": { slug: "reception", code: "R-05", name: "Receptionist", identity: "staff" },
  "demo.pharmacist": { slug: "pharmacy", code: "R-06", name: "Pharmacist", identity: "staff" },
  "demo.labtech": { slug: "laboratory", code: "R-07", name: "Laboratory Technician", identity: "staff" },
  "demo.labapprover": { slug: "laboratory", code: "R-08", name: "Laboratory Approver", identity: "staff" },
  "demo.radiologist": { slug: "radiology", code: "R-09", name: "Radiologist", identity: "staff" },
  "demo.billing": { slug: "billing", code: "R-10", name: "Billing Executive", identity: "staff" },
  "demo.accountant": { slug: "finance", code: "R-11", name: "Accountant", identity: "staff" },
  "demo.hr": { slug: "hrms", code: "R-12", name: "HR Manager", identity: "staff" },
  "demo.inventory": { slug: "supply-chain", code: "R-13", name: "Inventory Manager", identity: "staff" },
  "demo.patient": { slug: "patient", code: "R-14", name: "Patient", identity: "patient" },
  "demo.auditor": { slug: "administration", code: "R-15", name: "Auditor", identity: "staff" },
  "demo.it": { slug: "administration", code: "R-16", name: "IT Administrator", identity: "staff" },
  "admin@gmail": { slug: "administration", code: "R-01", name: "Hospital Administrator", identity: "staff" },
  "director@gmail": { slug: "management", code: "R-02", name: "Hospital Director", identity: "staff" },
  "doctor@gmail": { slug: "doctor", code: "R-03", name: "Doctor", identity: "staff" },
  "nurse@gmail": { slug: "nursing", code: "R-04", name: "Nurse", identity: "staff" },
  "reception@gmail": { slug: "reception", code: "R-05", name: "Receptionist", identity: "staff" },
  "pharmacist@gmail": { slug: "pharmacy", code: "R-06", name: "Pharmacist", identity: "staff" },
  "labtech@gmail": { slug: "laboratory", code: "R-07", name: "Laboratory Technician", identity: "staff" },
  "labapprover@gmail": { slug: "laboratory", code: "R-08", name: "Laboratory Approver", identity: "staff" },
  "radiologist@gmail": { slug: "radiology", code: "R-09", name: "Radiologist", identity: "staff" },
  "billing@gmail": { slug: "billing", code: "R-10", name: "Billing Executive", identity: "staff" },
  "accountant@gmail": { slug: "finance", code: "R-11", name: "Accountant", identity: "staff" },
  "hr@gmail": { slug: "hrms", code: "R-12", name: "HR Manager", identity: "staff" },
  "inventory@gmail": { slug: "supply-chain", code: "R-13", name: "Inventory Manager", identity: "staff" },
  "patient@gmail": { slug: "patient", code: "R-14", name: "Patient", identity: "patient" },
  "auditor@gmail": { slug: "administration", code: "R-15", name: "Auditor", identity: "staff" },
  "itadmin@gmail": { slug: "administration", code: "R-16", name: "IT Administrator", identity: "staff" },
};

function activeSession() { const raw = localStorage.getItem(mockSessionKey); return raw ? JSON.parse(raw) as { username: string; profile: typeof roleByIdentifier[string] } : null; }

export async function mockApiRequest<T>(path: string, options: RequestInit = {}): Promise<ApiSuccessEnvelope<T>> {
  const now = new Date().toISOString();
  let data: unknown = path === "/auth/portals/" ? [] : null;
  if (path === "/auth/unified-login/" || path === "/auth/login/") {
    const body = JSON.parse(String(options.body || "{}")) as { identifier?: string; username?: string; password?: string };
    const username = body.identifier || body.username || "";
    const normalizedIdentifier = username.toLowerCase();
    const profile = roleByIdentifier[normalizedIdentifier] ?? roleByIdentifier[normalizedIdentifier.replace(/@gmail\.com$/, "@gmail")];
    if (!profile || body.password !== "Demo@123") throw { error: { message: "Invalid demonstration credentials.", code: "INVALID_CREDENTIALS" } };
    localStorage.setItem(mockSessionKey, JSON.stringify({ username, profile }));
    data = { user: { id: `mock-${profile.code}`, username, full_name: profile.name, identity_type: profile.identity }, active_workspace: { grant_id: `mock-${profile.code}`, slug: profile.slug, name: profile.name, portal_index: 0, audience: profile.identity === "patient" ? "patient" : "staff", role_code: profile.code } };
  } else if (path === "/auth/me/") {
    const session = activeSession();
    if (!session) throw { error: { message: "Sign in required.", code: "AUTH_REQUIRED" } };
    data = { id: `mock-${session.profile.code}`, username: session.username, full_name: session.profile.name, identity_type: session.profile.identity, active_workspace: { grant_id: `mock-${session.profile.code}`, slug: session.profile.slug, name: session.profile.name, portal_index: 0, audience: session.profile.identity === "patient" ? "patient" : "staff", role_code: session.profile.code } };
  } else if (path === "/auth/workspaces/") {
    const session = activeSession();
    data = session ? [{ grant_id: `mock-${session.profile.code}`, workspace_slug: session.profile.slug, workspace_name: session.profile.name, portal_index: 0, role_code: session.profile.code, department_id: null }] : [];
  } else if (path === "/auth/logout/") {
    localStorage.removeItem(mockSessionKey); data = {};
  }
  return { data: data as T, meta: { request_id: "mock-request", timestamp: now, pagination: null }, links: null };
}
