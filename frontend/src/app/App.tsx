import { useState } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import { Topbar } from "@/components/shared/Topbar";
import { AuthProvider, useAuth } from "@/features/iam/AuthContext";
import { PortalGateway } from "@/features/iam/PortalGateway";
import { PortalLogin } from "@/features/iam/PortalLogin";
import { WorkspaceView } from "@/features/iam/WorkspaceView";
import { PublicWebsitePage } from "@/features/public/PublicWebsitePage";

function ShellRoutes() {
  const { user, logout } = useAuth();
  const [language, setLanguage] = useState<"en" | "te">("en");
  const [dark, setDark] = useState(false);
  const [motionOff, setMotionOff] = useState(false);

  const toggleLanguage = () => {
    const next = language === "en" ? "te" : "en";
    setLanguage(next);
    document.documentElement.lang = next;
  };

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
  };

  const toggleMotion = () => {
    const next = !motionOff;
    setMotionOff(next);
    document.body.classList.toggle("motion-off", next);
  };

  return (
    <div className="min-h-screen bg-canvas text-ink flex flex-col">
      <Topbar
        language={language}
        onToggleLanguage={toggleLanguage}
        motionOff={motionOff}
        onToggleMotion={toggleMotion}
        dark={dark}
        onToggleTheme={toggleTheme}
        authenticatedUserName={user?.full_name || null}
        onLogout={logout}
      />
      <Routes>
        <Route path="/" element={<PortalGateway language={language} />} />
        <Route path="/login/:slug" element={<PortalLogin />} />
        <Route path="/portal/:slug" element={<WorkspaceView />} />
        <Route path="/public" element={<PublicWebsitePage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      <footer className="border-t border-line py-4 text-center text-xs text-muted">
        NextCare • Lakshmi Kishore Super Speciality Hospital • Fictional demonstration only
      </footer>
    </div>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ShellRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
