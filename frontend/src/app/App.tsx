import { useState, type FormEvent } from "react";
import {
  BrowserRouter,
  Navigate,
  Route,
  Routes,
  useLocation,
  useNavigate,
  useParams,
} from "react-router-dom";

import { AuthProvider } from "@/features/iam/AuthContext";
import { useAuth } from "@/features/iam/authContextHelpers";
import { WorkspaceView } from "@/features/iam/WorkspaceView";
import type { PreferredLanguage } from "@/features/patients/types";
import type { ApiErrorEnvelope } from "@/lib/api/client";

import { PhoneBooking } from "./PhoneBooking";
import { PublicCare } from "./PublicCare";
import { PreferencesProvider } from "./preferences";
import { usePreferences } from "./usePreferences";

function LoginRoute() {
  const navigate = useNavigate();
  const location = useLocation();
  const { slug } = useParams();
  const { user, activeWorkspace, unifiedLogin } = useAuth();
  const { lang, controls } = usePreferences();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const staff =
    location.pathname === "/staff-login" || Boolean(slug && slug !== "patient");
  const translations = [
    [
      "Email or username",
      "ఈమెయిల్ లేదా యూజర్ పేరు",
      "ईमेल या उपयोगकर्ता नाम",
      "ای میل یا صارف نام",
    ],
    ["Password", "పాస్‌వర్డ్", "पासवर्ड", "پاس ورڈ"],
    ["Login", "లాగిన్", "लॉगिन", "لاگ ان"],
    [
      "Enter your hospital account details.",
      "మీ ఖాతా వివరాలను నమోదు చేయండి.",
      "अपने खाते का विवरण दर्ज करें।",
      "اپنے اکاؤنٹ کی تفصیلات درج کریں۔",
    ],
  ];
  const tr = (index: number) =>
    translations[index][lang] ?? translations[index][0];

  if (user && activeWorkspace)
    return <Navigate to={`/portal/${activeWorkspace.slug}`} replace />;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const workspace = await unifiedLogin({
        identifier: String(form.get("identifier") ?? "").trim(),
        password: String(form.get("password") ?? ""),
        ...(staff ? { audience: "staff" as const } : {}),
      });
      navigate(`/portal/${workspace.slug}`, { replace: true });
    } catch (reason) {
      const apiError = reason as ApiErrorEnvelope;
      setError(
        apiError?.error?.message ||
          (reason instanceof Error ? reason.message : "Unable to sign in."),
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="login">
      <button className="back" type="button" onClick={() => navigate("/")}>
        ← Back to hospital website
      </button>
      {controls}
      <section>
        <aside>
          <span className="brand inverse">
            <b>✚</b>NextCare
          </span>
          <span className="eyebrow dark">ONE ACCOUNT, CONNECTED CARE</span>
          <h1>
            Your care.
            <br />
            One trusted platform.
          </h1>
          <p>Your hospital identity routes you to an authorised workspace.</p>
          <small>
            Protected health information
            <br />
            Server-resolved access
            <br />
            Connected care journeys
          </small>
        </aside>
        <form onSubmit={submit} noValidate>
          <h2>Login</h2>
          <p>{tr(3)}</p>
          <label>
            {tr(0)}
            <input name="identifier" required autoComplete="username" />
          </label>
          <label>
            {tr(1)}
            <input
              name="password"
              required
              type="password"
              autoComplete="current-password"
            />
          </label>
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <button className="primary wide" disabled={busy}>
            {busy ? "Logging in…" : tr(2)} <i>→</i>
          </button>
          <div className="login-links">
            <button
              type="button"
              onClick={() =>
                setError(
                  "Password recovery is not available through the current backend contract.",
                )
              }
            >
              Forgot password?
            </button>
            <a href={"/phone-booking" + location.search}>Register by phone</a>
          </div>
          <small>
            Patients and hospital teams use the same protected login form.
          </small>
        </form>
      </section>
    </div>
  );
}

function RoutedApplication() {
  const { lang } = usePreferences();
  const language: PreferredLanguage = lang === 1 ? "te" : "en";
  return (
    <Routes>
      <Route path="/" element={<PublicCare />} />
      <Route path="/public" element={<PublicCare />} />
      <Route path="/login" element={<LoginRoute />} />
      <Route path="/login/:slug" element={<LoginRoute />} />
      <Route path="/staff-login" element={<LoginRoute />} />
      <Route path="/gateway" element={<Navigate to="/login" replace />} />
      <Route path="/phone-booking" element={<PhoneBooking />} />
      <Route
        path="/portal/:slug/modules/:moduleId"
        element={<WorkspaceView language={language} />}
      />
      <Route
        path="/portal/:slug/modules"
        element={<WorkspaceView language={language} />}
      />
      <Route
        path="/portal/:slug"
        element={<WorkspaceView language={language} />}
      />
      <Route path="/workspace/:slug" element={<LegacyWorkspaceRedirect />} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

function LegacyWorkspaceRedirect() {
  const { slug } = useParams();
  return <Navigate to={slug ? `/portal/${slug}` : "/login"} replace />;
}

export function App() {
  return (
    <BrowserRouter>
      <PreferencesProvider>
        <AuthProvider>
          <RoutedApplication />
        </AuthProvider>
      </PreferencesProvider>
    </BrowserRouter>
  );
}
