import { expect, test } from "@playwright/test";

const roleWorkspaces = [
  { role: "R-01", username: "demo.admin", workspace: "administration" },
  { role: "R-02", username: "demo.director", workspace: "management" },
  { role: "R-03", username: "demo.doctor", workspace: "doctor" },
  { role: "R-04", username: "demo.nurse", workspace: "nursing" },
  { role: "R-05", username: "demo.reception", workspace: "reception" },
  { role: "R-06", username: "demo.pharmacist", workspace: "pharmacy" },
  { role: "R-07", username: "demo.labtech", workspace: "laboratory" },
  { role: "R-08", username: "demo.labapprover", workspace: "laboratory" },
  { role: "R-09", username: "demo.radiologist", workspace: "radiology" },
  { role: "R-10", username: "demo.billing", workspace: "insurance" },
  { role: "R-11", username: "demo.finance", workspace: "finance" },
  { role: "R-12", username: "demo.hr", workspace: "hrms" },
  { role: "R-13", username: "demo.inventory", workspace: "supply-chain" },
  { role: "R-14", username: "demo.patient", workspace: "patient" },
  { role: "R-15", username: "demo.auditor", workspace: "management" },
  { role: "R-16", username: "demo.itadmin", workspace: "administration" },
] as const;

for (const account of roleWorkspaces) {
  test(`${account.role} ${account.workspace} workspace login and dashboard`, async ({ page }) => {
    const password = process.env.NEXTCARE_E2E_ROLE_PASSWORD;
    test.skip(!password, "Use the existing isolated synthetic demo account password from the local secret store.");

    const loginResponsePromise = page.waitForResponse((response) =>
      response.url().includes("/auth/login/") && response.request().method() === "POST",
    );
    const identityResponsePromise = page.waitForResponse((response) =>
      response.url().includes("/auth/me/") && response.status() === 200,
    );
    await page.goto(`/login/${account.workspace}`);
    await page.getByLabel("Email or username").fill(account.username);
    await page.getByLabel("Password").fill(password!);
    await page.getByRole("button", { name: /^Login/i }).click();

    const loginResponse = await loginResponsePromise;
    await page.getByLabel("Password").fill("");
    expect(loginResponse.ok(), `${account.role} login returned ${loginResponse.status()}`).toBeTruthy();
    const loginBody = await loginResponse.json();
    expect(loginBody.data.active_workspace.slug).toBe(account.workspace);
    expect(loginBody.data.active_workspace.role_code).toBe(account.role);

    const identity = await identityResponsePromise;
    const session = (await identity.json()).data;
    expect(session.active_workspace.slug).toBe(account.workspace);
    expect(session.roles).toContain(account.role);
    expect(Array.isArray(session.effective_permissions)).toBeTruthy();
    await expect(page).toHaveURL(new RegExp(`/portal/${account.workspace}(?:$|[/?#])`));
    await expect(page.locator("h1, h2").first()).toBeVisible();
  });
}

test("patient role is redirected from an unauthorized OT workspace", async ({ page }) => {
  const password = process.env.NEXTCARE_E2E_ROLE_PASSWORD;
  test.skip(!password, "Use the existing isolated synthetic demo account password from the local secret store.");

  await page.goto("/login/patient");
  await page.getByLabel("Email or username").fill("demo.patient");
  await page.getByLabel("Password").fill(password!);
  await page.getByRole("button", { name: /^Login/i }).click();
  await expect(page).toHaveURL(/\/portal\/patient(?:$|[/?#])/);
  await page.goto("/portal/operation-theatre/modules/OT");
  await expect(page).toHaveURL(/\/login\/operation-theatre$/);
});
