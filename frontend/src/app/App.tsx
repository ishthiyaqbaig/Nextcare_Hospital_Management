import { BrowserRouter, Navigate, Route, Routes, useParams } from "react-router-dom";

import { AuthProvider } from "@/features/iam/AuthContext";
import { PortalLogin } from "@/features/iam/PortalLogin";
import { WorkspaceView } from "@/features/iam/WorkspaceView";
import type { PreferredLanguage } from "@/features/patients/types";

import { PublicCare } from "./PublicCare";
import { PreferencesProvider } from "./preferences";
import { usePreferences } from "./usePreferences";

function RoutedApplication() {
  const { lang } = usePreferences();
  const language: PreferredLanguage = lang === 1 ? "te" : "en";

  return (
    <Routes>
      <Route path="/" element={<PublicCare />} />
      <Route path="/public" element={<PublicCare />} />
      <Route path="/login" element={<PortalLogin />} />
      <Route path="/login/:slug" element={<PortalLogin />} />
      <Route path="/staff-login" element={<Navigate to="/login" replace />} />
      <Route path="/gateway" element={<Navigate to="/login" replace />} />
      <Route path="/phone-booking" element={<Navigate to="/login" replace />} />
      <Route path="/portal/:slug/modules/:moduleId" element={<WorkspaceView language={language} />} />
      <Route path="/portal/:slug/modules" element={<WorkspaceView language={language} />} />
      <Route path="/portal/:slug/consultation/:encounterId" element={<WorkspaceView language={language} />} />
      <Route path="/portal/:slug/patients/:patientProfileId" element={<WorkspaceView language={language} />} />
      <Route path="/portal/:slug" element={<WorkspaceView language={language} />} />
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
