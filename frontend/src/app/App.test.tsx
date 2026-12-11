import { render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { App } from "./App";

function unauthenticatedApi() {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(
    Response.json({ error: { message: "Authentication required" } }, { status: 401 }),
  );
}

describe("canonical application routing", () => {
  beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
  });

  it("renders the public hospital homepage", async () => {
    history.replaceState({}, "", "/");
    unauthenticatedApi();
    render(<App />);
    expect(await screen.findByRole("heading", { name: /exceptional care/i })).toBeInTheDocument();
  });

  it("keeps the internal workspace gateway on its explicit route", async () => {
    history.replaceState({}, "", "/gateway");
    unauthenticatedApi();
    render(<App />);
    expect(await screen.findByRole("heading", { name: /every department/i })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /laboratory/i })).toBeInTheDocument();
  });

  it("redirects an unauthenticated protected route to its portal login", async () => {
    history.replaceState({}, "", "/portal/laboratory");
    unauthenticatedApi();
    render(<App />);
    await waitFor(() => expect(location.pathname).toBe("/login/laboratory"));
    expect(screen.getByRole("heading", { name: /laboratory portal/i })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Sign in" })).toBeInTheDocument();
  });

  it("keeps the legacy public route available", async () => {
    history.replaceState({}, "", "/public");
    unauthenticatedApi();
    render(<App />);
    expect(await screen.findByRole("heading", { name: /exceptional care/i })).toBeInTheDocument();
  });
});
