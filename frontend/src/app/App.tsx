import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { Topbar } from "@/components/shared/Topbar";
import { AuthProvider } from "@/features/iam/AuthContext";
import { useAuth } from "@/features/iam/authContextHelpers";
import { PortalGateway } from "@/features/iam/PortalGateway";
import { PortalLogin } from "@/features/iam/PortalLogin";
import { WorkspaceView } from "@/features/iam/WorkspaceView";
import { PublicWebsitePage } from "@/features/public/PublicWebsitePage";
import { PublicQueueDisplayPage } from "@/features/queue/PublicQueueDisplayPage";
import { I18nProvider, useI18n } from "@/lib/i18n/translations";
import { ThemeProvider, useTheme } from "@/lib/theme/ThemeProvider";

function ShellRoutes() {
  const { user, logout } = useAuth();
  const { language, toggleLanguage, t } = useI18n();
  const { preference, setPreference } = useTheme();

  return (
    <div className="min-h-screen bg-canvas text-ink flex flex-col">
      <Topbar
        language={language}
        onToggleLanguage={toggleLanguage}
        dark={preference === "dark"}
        onToggleTheme={() =>
          setPreference(preference === "dark" ? "light" : "dark")
        }
        authenticatedUserName={user?.full_name || null}
        onLogout={logout}
      />
      <Routes>
        <Route path="/" element={<PortalGateway language={language} />} />
        <Route path="/login/:slug" element={<PortalLogin />} />
        <Route
          path="/portal/:slug"
          element={<WorkspaceView language={language} />}
        />
        <Route path="/public" element={<PublicWebsitePage />} />
        <Route path="/queue-display" element={<PublicQueueDisplayPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <footer className="border-t border-line py-4 text-center text-xs text-muted">
        {t("footerCopy")}
      </footer>
    </div>
  );
}

export function App() {
  return (
    <ThemeProvider>
      <I18nProvider>
        <BrowserRouter>
          <AuthProvider>
            <ShellRoutes />
          </AuthProvider>
        </BrowserRouter>
      </I18nProvider>
    </ThemeProvider>
  );
}

export default App;
