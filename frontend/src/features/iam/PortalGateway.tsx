import { useState, type CSSProperties, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { FormField } from "@/components/shared/FormControls";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { apiRequest } from "@/lib/api/client";
import { getCoreText } from "@/lib/i18n/translations";

import { extractApiErrorMessage, useAuth } from "./authContextHelpers";
import { PortalArt } from "./PortalArt";
import { V4_PORTALS } from "./portals";

interface UnifiedLoginResponse {
  active_workspace: { slug: string };
}

export function PortalGateway({ language }: { language: "en" | "te" }) {
  const navigate = useNavigate();
  const { refreshSession } = useAuth();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setErrorMsg(null);
    if (!identifier.trim() || !password) {
      setErrorMsg("Enter your identifier and password.");
      return;
    }

    setSubmitting(true);
    try {
      await apiRequest("/auth/portals/");
      const response = await apiRequest<UnifiedLoginResponse>(
        "/auth/unified-login/",
        {
          method: "POST",
          body: JSON.stringify({ identifier: identifier.trim(), password }),
        },
      );
      await refreshSession();
      navigate(`/portal/${response.data.active_workspace.slug}`);
    } catch (error) {
      setErrorMsg(extractApiErrorMessage(error));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <main className="mx-auto w-full max-w-[1300px] flex-1 px-6 pb-10">
      <section
        className="v4-hero my-6 flex items-center justify-between gap-6 overflow-hidden rounded-3xl p-8 md:p-11 text-white"
        style={{ "--nc-accent": "#087f80" } as CSSProperties}
      >
        <div>
          <small className="text-xs font-semibold uppercase tracking-wider text-[#b7f2ee]">
            {getCoreText(language, "heroEyebrow")}
          </small>
          <h1 className="mt-2 max-w-[680px] text-3xl font-bold tracking-tight md:text-5xl">
            Secure NextCare sign in
          </h1>
          <p className="mt-3 max-w-[600px] text-sm text-[#e1f6f6] md:text-base">
            Patients and authorised hospital staff use one sign-in. Your account
            determines the workspace you can access.
          </p>
        </div>
        <PortalArt portal={V4_PORTALS[0]} />
      </section>

      <Card className="mx-auto max-w-[470px] rounded-2xl p-7 shadow-lg">
        <form className="space-y-4" noValidate onSubmit={handleSubmit}>
          <div>
            <h2 className="text-xl font-bold text-ink">Sign in</h2>
            <p className="text-sm text-muted">
              Use your username, Employee ID, Patient ID, registered mobile
              number, or registered email address.
            </p>
          </div>

          <FormField id="unified-login-identifier" label="Identifier" required>
            <input
              id="unified-login-identifier"
              type="text"
              autoComplete="username"
              value={identifier}
              onChange={(event) => setIdentifier(event.target.value)}
              required
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2.5 text-sm text-ink"
            />
          </FormField>

          <FormField id="unified-login-password" label="Password" required>
            <input
              id="unified-login-password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2.5 text-sm text-ink"
            />
          </FormField>

          {errorMsg && (
            <p
              role="alert"
              className="rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-900 dark:bg-red-950 dark:text-red-200"
            >
              {errorMsg}
            </p>
          )}

          <Button type="submit" disabled={submitting} className="w-full">
            {submitting ? "Signing in…" : "Sign in"}
          </Button>
        </form>
      </Card>
    </main>
  );
}
