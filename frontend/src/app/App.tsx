import { useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { Topbar } from "@/components/shared/Topbar";
import { AuthProvider } from "@/features/iam/AuthContext";
import { useAuth } from "@/features/iam/authContextHelpers";
import { PortalGateway } from "@/features/iam/PortalGateway";
import { PortalLogin } from "@/features/iam/PortalLogin";
import { WorkspaceView } from "@/features/iam/WorkspaceView";
import { PublicWebsitePage } from "@/features/public/PublicWebsitePage";
import { I18nProvider, useI18n } from "@/lib/i18n/translations";

function ShellRoutes() {
  const { user, logout } = useAuth();
  const { language, toggleLanguage, t } = useI18n();
  const [dark, setDark] = useState(false);

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
  };

  return (
    <div className="min-h-screen bg-canvas text-ink flex flex-col">
      <Topbar
        language={language}
        onToggleLanguage={toggleLanguage}
        dark={dark}
        onToggleTheme={toggleTheme}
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
    <I18nProvider>
      <BrowserRouter>
        <AuthProvider>
          <ShellRoutes />
        </AuthProvider>
      </BrowserRouter>
    </I18nProvider>
  );
}

export default App;
