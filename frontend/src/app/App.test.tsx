import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ConfirmDialog } from "@/components/shared/StateViews";
import { App } from "./App";

describe("NextCare public site and account access", () => {
  beforeEach(() => {
    localStorage.clear();
    history.replaceState({}, "", "/");
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockResolvedValue(Response.json({
      data: [{ id: "d1", display_name: "Dr Test", department_name: "Medicine" }],
      meta: { pagination: { total_pages: 1 } },
    }));
  });

  it("lets visitors choose a doctor before login", async () => {
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Dr Test" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Book appointment" })).toHaveAttribute("href", "/login?doctor=d1");
    expect(screen.getByRole("link", { name: /staff login/i })).toHaveAttribute("href", "/staff-login");
  });

  it.each(["/login", "/staff-login"])("signs in through %s and opens the assigned workspace", async (path) => {
    history.replaceState({}, "", path);
    vi.mocked(fetch).mockResolvedValueOnce(Response.json({ data: [] }))
      .mockResolvedValueOnce(Response.json({ data: {
        user: { full_name: "Test User" }, active_workspace: { name: "Doctor", slug: "doctor" },
      } }));
    render(<App />);
    fireEvent.change(screen.getByLabelText("Email or username"), { target: { value: "testuser" } });
    fireEvent.change(screen.getByLabelText("Password"), { target: { value: "testpass" } });
    fireEvent.click(screen.getByRole("button", { name: /^Login/i }));
    expect(await screen.findByRole("heading", { name: "Welcome, Test User." })).toBeInTheDocument();
    expect(location.pathname).toBe("/workspace/doctor");
    expect(JSON.parse(String(vi.mocked(fetch).mock.calls[1][1]?.body))).toEqual({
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
