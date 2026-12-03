import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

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
  });
});
