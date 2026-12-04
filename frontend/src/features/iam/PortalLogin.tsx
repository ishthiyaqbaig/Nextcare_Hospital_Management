import { useState, type CSSProperties, type FormEvent } from "react";
import { Link, Navigate, useNavigate, useParams } from "react-router-dom";

import { FormField } from "@/components/shared/FormControls";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

import { extractApiErrorMessage, useAuth } from "./authContextHelpers";
import { PortalArt } from "./PortalArt";
import { findPortalBySlug } from "./portals";

export function PortalLogin() {
  const { slug } = useParams();
  const navigate = useNavigate();
  const { user, activeWorkspace, loginToPortal } = useAuth();

  const portal = findPortalBySlug(slug);
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  if (!portal) {
    return <Navigate to="/" replace />;
  }

  if (!portal.requiresGrant) {
    return <Navigate to="/public" replace />;
  }

  if (user && activeWorkspace?.slug === portal.slug) {
    return <Navigate to={`/portal/${portal.slug}`} replace />;
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    if (!username.trim() || !password) {
      setErrorMsg("Username and password are required.");
      return;
    }

    setSubmitting(true);
    try {
      await loginToPortal({
        username: username.trim(),
        password,
        workspace_slug: portal.slug,
      });
      navigate(`/portal/${portal.slug}`);
    } catch (err) {
      setErrorMsg(extractApiErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const isPatientPortal = portal.audience === "patient";

  return (
    <main className="mx-auto w-full max-w-[1300px] flex-1 px-6 pb-10">
      <section
        className="v4-hero my-6 flex items-center justify-between gap-6 overflow-hidden rounded-3xl p-8 md:p-11 text-white"
        style={{ "--nc-accent": portal.accent } as CSSProperties}
      >
        <div>
          <small className="text-xs font-semibold uppercase tracking-wider text-[#b7f2ee]">
            CONNECTED CARE • ONE HOSPITAL
          </small>
          <h1 className="mt-2 text-3xl md:text-4xl font-bold tracking-tight">
            {portal.name} portal
          </h1>
          <p className="mt-2 text-sm md:text-base text-[#e1f6f6]">
            {portal.tagline} • Secure workspace access
          </p>
        </div>
        <PortalArt portal={portal} />
      </section>

      <Card className="v4-reveal mx-auto max-w-[470px] rounded-2xl p-7 shadow-lg">
        <form onSubmit={handleSubmit} className="space-y-4" noValidate>
          <div>
            <h2 className="text-xl font-bold text-ink">
              {isPatientPortal ? "Patient Portal Sign In" : "Sign in"}
            </h2>
            <p className="text-sm text-muted">
              Central NextCare IAM • Server-verified {portal.name} access
            </p>
          </div>

          <FormField id="login-username" label="Username" required>
            <input
              id="login-username"
              type="text"
              autoComplete="username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2.5 text-sm text-ink"
            />
          </FormField>

          <FormField id="login-password" label="Password" required>
            <input
              id="login-password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              className="w-full rounded-lg border border-line bg-canvas px-3 py-2.5 text-sm text-ink"
            />
          </FormField>

          {errorMsg && (
            <div
              role="alert"
              className="rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-900 dark:bg-red-950 dark:text-red-200"
            >
              {errorMsg}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-2 pt-1">
            <Button
              type="submit"
              disabled={submitting}
              style={{ backgroundColor: portal.accent }}
            >
              {submitting ? "Signing in..." : "Sign in"}
            </Button>
            <Link
              to="/"
              className="inline-flex items-center justify-center rounded-md border border-line bg-surface px-4 py-2.5 text-sm font-medium text-ink hover:bg-canvas"
            >
              Back to gateway
            </Link>
          </div>

          <p className="rounded-lg bg-canvas p-3 text-xs text-muted">
            {isPatientPortal
              ? "Patient portal accounts are isolated from staff workspaces. Assisted registration is available at Reception without an email address."
              : "Staff credentials and workspace grants are validated by the centralized Django IAM service. Unauthorized portal access is denied and audited."}
          </p>
        </form>
      </Card>
    </main>
  );
}
