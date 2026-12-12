import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ConfirmDialog } from "@/components/shared/StateViews";
import { App } from "./App";

describe("NextCare public site and account access", () => {
  beforeEach(() => {
    localStorage.clear();
    history.replaceState({}, "", "/");
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const path = new URL(String(input), window.location.href).pathname;
      const envelope = (data: unknown) => Response.json({ data, meta: { request_id: null, timestamp: "", pagination: { page: 1, page_size: 20, total_count: 0, total_pages: 1 } }, links: null });
      if (path.endsWith("/auth/portals/")) return envelope([]);
      if (path.endsWith("/auth/me/")) return Response.json({ error: { code: "AUTH_REQUIRED", message: "Authentication required" } }, { status: 401 });
      if (path.endsWith("/auth/unified-login/")) return envelope({
        user: { id: "user-1", username: "testuser", full_name: "Test User", identity_type: "staff" },
        active_workspace: { grant_id: "grant-doctor", slug: "doctor", name: "Doctor", portal_index: 3, audience: "staff", role_code: "R-03" },
      });
      if (path.endsWith("/auth/workspaces/")) return envelope([
        { grant_id: "grant-doctor", workspace_slug: "doctor", workspace_name: "Doctor", portal_index: 3, role_code: "R-03", department_id: null },
      ]);
      if (path.includes("/appointments/public-doctors/")) return Response.json({
        data: [{ id: "d1", display_name: "Dr Test", department_name: "Medicine" }],
        meta: { pagination: { total_pages: 1 } },
      });
      return envelope([]);
    });
  });

  it("lets visitors choose a doctor before login", async () => {
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Dr Test" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Book appointment" })).toHaveAttribute("href", "/login?doctor=d1");
    expect(screen.getByRole("link", { name: /staff login/i })).toHaveAttribute("href", "/staff-login");
  });

  it.each(["/login", "/staff-login"])("signs in through %s and opens the assigned workspace", async (path) => {
    history.replaceState({}, "", path);
    render(<App />);
    fireEvent.change(screen.getByLabelText("Email or username"), { target: { value: "testuser" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "testpass" } });
    fireEvent.click(screen.getByRole("button", { name: /^Login/i }));
    expect(await screen.findByText("No assigned consultations")).toBeInTheDocument();
    expect(location.pathname).toBe("/portal/doctor");
    const loginCall = vi.mocked(fetch).mock.calls.find(([url]) => String(url).endsWith("/auth/unified-login/"));
    expect(JSON.parse(String(loginCall?.[1]?.body))).toEqual({
      identifier: "testuser", password: "testpass", ...(path === "/staff-login" && { audience: "staff" }),
    });
  });

  it("keeps the selected doctor on the phone registration link", () => {
    history.replaceState({}, "", "/login?doctor=d1");
    render(<App />);
    expect(screen.getByRole("link", { name: "Register by phone" })).toHaveAttribute("href", "/phone-booking?doctor=d1");
    expect(screen.getByLabelText("Password")).toBeRequired();
  });

  it.each([["1", "te", "ltr"], ["2", "hi", "ltr"], ["3", "ur", "rtl"]])(
    "persists language selection %s and direction across visits", (value, language, direction) => {
      history.replaceState({}, "", "/login");
      const first = render(<App />);
      fireEvent.change(screen.getByRole("combobox", { name: "Language" }), { target: { value } });
      first.unmount();
      render(<App />);
      expect(document.documentElement.lang).toBe(language);
      expect(document.documentElement.dir).toBe(direction);
      expect(screen.getByRole("combobox")).toHaveValue(value);
    },
  );
  it("closes ConfirmDialog on Escape key press", () => {
    const onCancel = vi.fn();
    render(
      <ConfirmDialog
        open={true}
        title="Confirm action"
        message="Proceed with check?"
        onConfirm={vi.fn()}
        onCancel={onCancel}
      />,
    );
    fireEvent.keyDown(window, { key: "Escape" });
    expect(onCancel).toHaveBeenCalledTimes(1);
  });
});
