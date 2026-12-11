import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { Topbar } from "@/components/shared/Topbar";
import { AuthProvider } from "@/features/iam/AuthContext";
import { useAuth } from "@/features/iam/authContextHelpers";
import { PortalGateway } from "@/features/iam/PortalGateway";
import { PortalLogin } from "@/features/iam/PortalLogin";
import { WorkspaceView } from "@/features/iam/WorkspaceView";
import { apiRequest } from "@/lib/api/client";
import { I18nProvider, useI18n } from "@/lib/i18n/translations";
import { ThemeProvider, useTheme } from "@/lib/theme/ThemeProvider";

import { PhoneBooking } from "./PhoneBooking";
import { PublicCare } from "./PublicCare";

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  return (await apiRequest<T>(path, init)).data;
}

function ShellRoutes() {
  const { user, logout } = useAuth();
  const { language, toggleLanguage, t } = useI18n();
  const { preference, setPreference } = useTheme();

  return (
    <div className="min-h-screen bg-canvas text-ink flex flex-col">
      <Topbar language={language} onToggleLanguage={toggleLanguage}
        dark={preference === "dark"}
        onToggleTheme={() => setPreference(preference === "dark" ? "light" : "dark")}
        authenticatedUserName={user?.full_name || null} onLogout={logout} />
      <Routes>
        <Route path="/gateway" element={<PortalGateway language={language} />} />
        <Route path="/login/:slug" element={<PortalLogin />} />
        <Route path="/portal/:slug" element={<WorkspaceView language={language} />} />
        <Route path="/phone-booking" element={<PhoneBooking />} />
        <Route path="*" element={<Navigate to="/gateway" replace />} />
      </Routes>
      <footer className="border-t border-line py-4 text-center text-xs text-muted">{t("footerCopy")}</footer>
    </div>
  );
}

export function App() {
  return (
    <ThemeProvider>
      <I18nProvider>
        <BrowserRouter>
          <AuthProvider>
            <Routes>
              <Route path="/" element={<PublicCare />} />
              <Route path="/public" element={<PublicCare />} />
              <Route path="/login" element={<Navigate to="/gateway" replace />} />
              <Route path="/staff-login" element={<Navigate to="/gateway" replace />} />
              <Route path="/*" element={<ShellRoutes />} />
            </Routes>
          </AuthProvider>
        </BrowserRouter>
      </I18nProvider>
    </ThemeProvider>
  );
}

export default App;
