import { expect, test } from "@playwright/test";

test("unauthenticated ICU workspace access is redirected to real login", async ({ page }) => {
  const portalsResponse = page.waitForResponse((response) => response.url().includes("/auth/portals/"));
  const meResponse = page.waitForResponse((response) => response.url().includes("/auth/me/"));
  await page.goto("/portal/icu");
  expect((await portalsResponse).ok()).toBeTruthy();
  expect((await meResponse).status()).toBe(401);
  await expect(page).toHaveURL(/\/login\/icu$/);
  await expect(page.getByRole("heading", { name: "Login" })).toBeVisible();
});

test("real unified login restores the authorized workspace and logout revokes access", async ({ page }) => {
  const identifier = process.env.NEXTCARE_E2E_IDENTIFIER;
  const password = process.env.NEXTCARE_E2E_PASSWORD;
  const workspaceSlug = process.env.NEXTCARE_E2E_WORKSPACE_SLUG;
  test.skip(!identifier || !password || !workspaceSlug, "Configure synthetic E2E account credentials in the environment.");

  const loginResponsePromise = page.waitForResponse((response) =>
    response.url().includes("/auth/unified-login/") && response.request().method() === "POST",
  );
  const meResponsePromise = page.waitForResponse((response) =>
    response.url().includes("/auth/me/") && response.status() === 200,
  );
  await page.goto("/login");
  await page.getByLabel("Email or username").fill(identifier!);
  await page.getByLabel("Password").fill(password!);
  await page.getByRole("button", { name: /^Login/i }).click();

  const loginResponse = await loginResponsePromise;
  await page.getByLabel("Password").fill("");
  expect(loginResponse.ok(), `Login API returned ${loginResponse.status()}: ${await loginResponse.text()}`).toBeTruthy();
  const loginPayload = await loginResponse.json();
  expect(loginPayload.data.active_workspace.slug).toBe(workspaceSlug);

  const meResponse = await meResponsePromise;
  const session = (await meResponse.json()).data;
  expect(session.active_workspace.slug).toBe(workspaceSlug);
  expect(session.roles).toContain(session.active_workspace.role_code);
  expect(Array.isArray(session.effective_permissions)).toBeTruthy();
  await expect(page).toHaveURL(new RegExp(`/portal/${workspaceSlug}(?:$|[/?#])`));

  const logoutPromise = page.waitForResponse((response) =>
    response.url().includes("/auth/logout/") && response.request().method() === "POST",
  );
  await page.getByRole("button", { name: /sign out|logout/i }).click();
  expect((await logoutPromise).ok()).toBeTruthy();
  await page.goto(`/portal/${workspaceSlug}`);
  await expect(page).toHaveURL(new RegExp(`/login/${workspaceSlug}$`));
});

test("administrator sees persisted login time and audit event across browser contexts", async ({ page }) => {
  const identifier = process.env.NEXTCARE_E2E_IDENTIFIER;
  const password = process.env.NEXTCARE_E2E_PASSWORD;
  const adminIdentifier = process.env.NEXTCARE_E2E_ADMIN_IDENTIFIER;
  const adminPassword = process.env.NEXTCARE_E2E_ADMIN_PASSWORD;
  test.skip(
    !identifier || !password || !adminIdentifier || !adminPassword,
    "Configure synthetic staff and administrator accounts in the environment.",
  );

  const loginResponsePromise = page.waitForResponse((response) =>
    response.url().includes("/auth/unified-login/") && response.request().method() === "POST",
  );
  const identityResponsePromise = page.waitForResponse((response) =>
    response.url().includes("/auth/me/") && response.status() === 200,
  );
  await page.goto("/login");
  await page.getByLabel("Email or username").fill(identifier!);
  await page.getByLabel("Password").fill(password!);
  await page.getByRole("button", { name: /^Login/i }).click();
  const loginResponse = await loginResponsePromise;
  await page.getByLabel("Password").fill("");
  expect(loginResponse.ok()).toBeTruthy();
  const identity = (await identityResponsePromise).json();
  const identityData = (await identity).data;
  expect(identityData.last_login_at).toBeTruthy();
  const successfulLoginAt = identityData.last_login_at as string;

  const browser = page.context().browser();
  expect(browser).toBeTruthy();
  const invalidContext = await browser!.newContext();
  const invalidPage = await invalidContext.newPage();
  const invalidLoginPromise = invalidPage.waitForResponse((response) =>
    response.url().includes("/auth/unified-login/") && response.request().method() === "POST",
  );
  await invalidPage.goto("/login");
  await invalidPage.getByLabel("Email or username").fill(identifier!);
  await invalidPage.getByLabel("Password").fill(`${password!}_invalid`);
  await invalidPage.getByRole("button", { name: /^Login/i }).click();
  const invalidLogin = await invalidLoginPromise;
  await invalidPage.getByLabel("Password").fill("");
  expect(invalidLogin.status()).toBe(401);
  await invalidContext.close();

  const adminContext = await browser!.newContext();
  const adminPage = await adminContext.newPage();
  const adminIdentityResponsePromise = adminPage.waitForResponse((response) =>
    response.url().includes("/auth/me/") && response.status() === 200,
  );
  await adminPage.goto("/login");
  await adminPage.getByLabel("Email or username").fill(adminIdentifier!);
  await adminPage.getByLabel("Password").fill(adminPassword!);
  await adminPage.getByRole("button", { name: /^Login/i }).click();
  await adminPage.getByLabel("Password").fill("");
  const adminIdentity = (await adminIdentityResponsePromise).json();
  expect((await adminIdentity).data.active_workspace.slug).toBe("administration");

  const insuranceReads = await adminPage.evaluate(async () => {
    const [claims, preauths] = await Promise.all([
      fetch("/api/v1/insurance/claims/?page=1&page_size=100"),
      fetch("/api/v1/insurance/preauths/?page=1&page_size=100"),
    ]);
    return {
      claimsStatus: claims.status,
      claims: await claims.json(),
      preauthsStatus: preauths.status,
      preauths: await preauths.json(),
    };
  });
  expect(insuranceReads.claimsStatus).toBe(200);
  expect(insuranceReads.preauthsStatus).toBe(200);
  expect(Array.isArray(insuranceReads.claims.data)).toBeTruthy();
  expect(Array.isArray(insuranceReads.preauths.data)).toBeTruthy();

  const userActivityResponsePromise = adminPage.waitForResponse((response) =>
    response.url().includes("/iam/users/") && response.status() === 200,
  );
  await adminPage.getByRole("button", { name: "Accounts", exact: true }).click();
  const userActivityResponse = await userActivityResponsePromise;
  const activityEnvelope = await userActivityResponse.json();
  const actor = activityEnvelope.data.find((account: { username: string }) => account.username === identifier);
  expect(Date.parse(actor?.last_login_at)).toBe(Date.parse(successfulLoginAt));
  const activityRow = adminPage.getByRole("row").filter({ hasText: identifier! });
  await expect(activityRow).toBeVisible();
  await expect(activityRow).not.toContainText("Never");

  const auditPayload = await adminPage.evaluate(async (actorUsername) => {
    const response = await fetch(`/api/v1/audit/events/?module_code=FR-IAM&search=${encodeURIComponent(actorUsername)}&page=1&page_size=100`);
    return { status: response.status, body: await response.json() };
  }, identifier!);
  expect(auditPayload.status).toBe(200);
  expect(auditPayload.body.data.some((event: { actor_username: string; action: string }) =>
    event.actor_username === identifier && event.action === "auth.login",
  )).toBeTruthy();

  const refreshedActivityResponsePromise = adminPage.waitForResponse((response) =>
    response.url().includes("/iam/users/") && response.status() === 200,
  );
  await adminPage.reload();
  const refreshedActivity = await refreshedActivityResponsePromise;
  const refreshedEnvelope = await refreshedActivity.json();
  const refreshedActor = refreshedEnvelope.data.find((account: { username: string }) => account.username === identifier);
  expect(Date.parse(refreshedActor?.last_login_at)).toBe(Date.parse(successfulLoginAt));
  await adminContext.close();
});

test("insurance dashboard loads claims and pre-authorizations from the live API", async ({ page }) => {
  const identifier = process.env.NEXTCARE_E2E_INSURANCE_IDENTIFIER;
  const password = process.env.NEXTCARE_E2E_INSURANCE_PASSWORD;
  test.skip(!identifier || !password, "Configure the synthetic billing/insurance account in the environment.");

  const loginPromise = page.waitForResponse((response) =>
    response.url().includes("/auth/unified-login/") && response.request().method() === "POST",
  );
  await page.goto("/login");
  await page.getByLabel("Email or username").fill(identifier!);
  await page.getByLabel("Password").fill(password!);
  await page.getByRole("button", { name: /^Login/i }).click();
  const login = await loginPromise;
  await page.getByLabel("Password").fill("");
  expect(login.ok()).toBeTruthy();

  const claimsPromise = page.waitForResponse((response) =>
    response.url().includes("/insurance/claims/?page_size=100"),
  );
  const preauthsPromise = page.waitForResponse((response) =>
    response.url().includes("/insurance/preauths/?page_size=100"),
  );
  await page.goto("/portal/insurance/modules/INS");
  await expect(page.getByText("No insurance claims are recorded.")).toBeVisible();
  const [claimsResponse, preauthsResponse] = await Promise.all([claimsPromise, preauthsPromise]);
  expect(claimsResponse.status()).toBe(200);
  expect(preauthsResponse.status()).toBe(200);
  expect(Array.isArray((await claimsResponse.json()).data)).toBeTruthy();
  expect(Array.isArray((await preauthsResponse.json()).data)).toBeTruthy();
  await page.getByRole("button", { name: /sign out|logout/i }).click();
});

test("management RPT dashboard reads role-scoped aggregate reports without patient drilldown", async ({ page }) => {
  const identifier = process.env.NEXTCARE_E2E_ADMIN_IDENTIFIER;
  const password = process.env.NEXTCARE_E2E_ADMIN_PASSWORD;
  test.skip(!identifier || !password, "Configure the synthetic administrator account in the environment.");

  const loginPromise = page.waitForResponse((response) =>
    response.url().includes("/auth/unified-login/") && response.request().method() === "POST",
  );
  await page.goto("/login");
  await page.getByLabel("Email or username").fill(identifier!);
  await page.getByLabel("Password").fill(password!);
  await page.getByRole("button", { name: /^Login/i }).click();
  const login = await loginPromise;
  await page.getByLabel("Password").fill("");
  expect(login.ok()).toBeTruthy();

  const reportPromise = page.waitForResponse((response) =>
    response.url().includes("/reports/dashboard/") && response.request().method() === "GET",
  );
  const patientDrilldownRequests: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("/reports/patient-drilldown/")) patientDrilldownRequests.push(request.url());
  });
  await page.goto("/portal/management/modules/RPT");
  await expect(page.getByRole("heading", { name: "Live management reporting" })).toBeVisible();
  const reportResponse = await reportPromise;
  expect(reportResponse.status()).toBe(200);
  const report = (await reportResponse.json()).data;
  expect(report.includes_patient_data).toBe(false);
  expect(report.role_scope.aggregate_only).toBe(true);
  expect(patientDrilldownRequests).toHaveLength(0);
});
