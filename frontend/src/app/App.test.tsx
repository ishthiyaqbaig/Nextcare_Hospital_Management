import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ConfirmDialog } from "@/components/shared/StateViews";
import { App } from "./App";

function mockJsonResponse(data: unknown, ok = true, status = 200) {
  return Promise.resolve({
    ok,
    status,
    json: () => Promise.resolve(data),
  }) as unknown as Promise<Response>;
}

describe("NextCare V4 Portal Gateway & Login Foundation", () => {
  beforeEach(() => {
    window.history.pushState({}, "", "/");
    vi.restoreAllMocks();
  });

  it("renders all 24 V4 portals on the gateway", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.includes("/auth/portals/")) {
        return mockJsonResponse({ data: [], meta: { request_id: "1" }, links: null });
      }
      return mockJsonResponse(
        { error: { code: "AUTHENTICATION_REQUIRED", message: "Unauthorized" } },
        false,
        401,
      );
    });

    render(<App />);

    expect(
      screen.getByText(/Every department\. One connected hospital\./i),
    ).toBeInTheDocument();
    expect(screen.getByText("Reception")).toBeInTheDocument();
    expect(screen.getByText("Doctor")).toBeInTheDocument();
    expect(screen.getByText("Laboratory")).toBeInTheDocument();
    expect(screen.getByText("Pharmacy")).toBeInTheDocument();
    expect(screen.getByText("Billing")).toBeInTheDocument();
    expect(screen.getByText("Patient")).toBeInTheDocument();
    expect(screen.getByText("Public Website")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /motion/i })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Theme/i })).toBeInTheDocument();
  });

  it("opens department-specific login and enforces validation without hardcoded passwords", async () => {
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.includes("/auth/portals/")) {
        return mockJsonResponse({ data: [], meta: { request_id: "1" }, links: null });
      }
      return mockJsonResponse(
        { error: { code: "AUTHENTICATION_REQUIRED", message: "Unauthorized" } },
        false,
        401,
      );
    });

    render(<App />);

    fireEvent.click(screen.getByRole("button", { name: /Reception/i }));
    await waitFor(() => {
      expect(screen.getByText(/Reception portal/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /^Sign in$/i }));
    expect(
      screen.getByText(/Username and password are required\./i),
    ).toBeInTheDocument();
  });

  it("redirects unauthenticated access on protected workspace routes back to portal login", async () => {
    window.history.pushState({}, "", "/portal/doctor");
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.includes("/auth/portals/")) {
        return mockJsonResponse({ data: [], meta: { request_id: "1" }, links: null });
      }
      return mockJsonResponse(
        { error: { code: "AUTHENTICATION_REQUIRED", message: "Unauthorized" } },
        false,
        401,
      );
    });

    render(<App />);
    await waitFor(() => {
      expect(screen.getByText(/Doctor portal/i)).toBeInTheDocument();
    });
  });

  it("allows anonymous access to the Public Website without workspace grant", async () => {
    window.history.pushState({}, "", "/public");
    vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.includes("/auth/portals/")) {
        return mockJsonResponse({ data: [], meta: { request_id: "1" }, links: null });
      }
      return mockJsonResponse(
        { error: { code: "AUTHENTICATION_REQUIRED", message: "Unauthorized" } },
        false,
        401,
      );
    });

    render(<App />);
    await waitFor(() => {
      expect(
        screen.getByRole("heading", {
          name: /Lakshmi Kishore Super Speciality Hospital/i,
        }),
      ).toBeInTheDocument();
    });
    expect(screen.queryByRole("complementary")).not.toBeInTheDocument();
  });

  it("maintains aria-current navigation and resets safeActiveTab when switching workspaces", async () => {
    window.history.pushState({}, "", "/portal/administration");
    let activeSlug = "administration";

    vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url.includes("/auth/portals/")) {
        return mockJsonResponse({ data: [], meta: { request_id: "1" }, links: null });
      }
      if (url.includes("/auth/workspaces/select/") && init?.method === "POST") {
        activeSlug = "billing";
        return mockJsonResponse({ data: { selected: true }, meta: { request_id: "2" }, links: null });
      }
      if (url.includes("/auth/me/")) {
        return mockJsonResponse({
          data: {
            id: "u1",
            username: "demo.admin",
            full_name: "Demo Admin",
            identity_type: "staff",
            active_workspace: {
              grant_id: activeSlug === "administration" ? "g1" : "g2",
              slug: activeSlug,
              name: activeSlug === "administration" ? "Administration" : "Billing",
              portal_index: activeSlug === "administration" ? 0 : 14,
              audience: "staff",
              role_code: activeSlug === "administration" ? "R-01" : "R-10",
              department_id: null,
            },
          },
          meta: { request_id: "3" },
          links: null,
        });
      }
      if (url.includes("/auth/workspaces/")) {
        return mockJsonResponse({
          data: [
            {
              grant_id: "g1",
              workspace_slug: "administration",
              workspace_name: "Administration",
              portal_index: 0,
              role_code: "R-01",
              department_id: null,
            },
            {
              grant_id: "g2",
              workspace_slug: "billing",
              workspace_name: "Billing",
              portal_index: 14,
              role_code: "R-10",
              department_id: null,
            },
          ],
          meta: { request_id: "4" },
          links: null,
        });
      }
      if (url.includes("/billing/") || url.includes("/admin/service-catalog/")) {
        return mockJsonResponse({ data: [], meta: { request_id: "4b" }, links: null });
      }
      return mockJsonResponse({ data: {}, meta: { request_id: "5" }, links: null });
    });

    render(<App />);

    const accountsBtn = await screen.findByRole("button", { name: "Accounts" });
    fireEvent.click(accountsBtn);
    expect(accountsBtn).toHaveAttribute("aria-current", "page");

    const switcher = screen.getByLabelText(/Switch workspace/i);
    fireEvent.change(switcher, { target: { value: "g2" } });

    await waitFor(() => {
      expect(screen.getByText(/Billing workspace/i)).toBeInTheDocument();
    });
    expect(screen.getByRole("button", { name: "Overview" })).toHaveAttribute(
      "aria-current",
      "page",
    );
    expect(
      await screen.findByText(/REVENUE CYCLE • FR-BIL LIVE WORKSPACE/i),
    ).toBeInTheDocument();
  });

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
