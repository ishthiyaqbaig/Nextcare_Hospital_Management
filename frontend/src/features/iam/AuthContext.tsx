import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

import { apiRequest, type ApiErrorEnvelope } from "@/lib/api/client";

export interface AuthenticatedUser {
  id: string;
  username: string;
  full_name: string;
  identity_type: "staff" | "patient";
}

export interface ActiveWorkspaceInfo {
  grant_id: string;
  slug: string;
  name: string;
  portal_index: number;
  audience: "staff" | "patient" | "public";
  role_code: string;
  role_name?: string;
  department_id: string | null;
  department_name?: string | null;
}

export interface WorkspaceGrantSummary {
  grant_id: string;
  workspace_slug: string;
  workspace_name: string;
  portal_index: number;
  role_code: string;
  department_id: string | null;
}

interface MeResponse {
  id: string;
  username: string;
  full_name: string;
  identity_type: "staff" | "patient";
  active_workspace: ActiveWorkspaceInfo | null;
}

interface LoginResponse {
  user: AuthenticatedUser;
  active_workspace: ActiveWorkspaceInfo;
}

interface AuthContextValue {
  loading: boolean;
  user: AuthenticatedUser | null;
  activeWorkspace: ActiveWorkspaceInfo | null;
  grants: WorkspaceGrantSummary[];
  refreshSession: () => Promise<void>;
  loginToPortal: (params: {
    username: string;
    password: string;
    workspace_slug: string;
  }) => Promise<ActiveWorkspaceInfo>;
  switchWorkspace: (grantId: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [loading, setLoading] = useState(true);
  const [user, setUser] = useState<AuthenticatedUser | null>(null);
  const [activeWorkspace, setActiveWorkspace] =
    useState<ActiveWorkspaceInfo | null>(null);
  const [grants, setGrants] = useState<WorkspaceGrantSummary[]>([]);

  const refreshSession = useCallback(async () => {
    setLoading(true);
    try {
      // Prime CSRF cookie safely via non-sensitive portal endpoint
      await apiRequest("/auth/portals/");
      const me = await apiRequest<MeResponse>("/auth/me/");
      setUser({
        id: me.data.id,
        username: me.data.username,
        full_name: me.data.full_name,
        identity_type: me.data.identity_type,
      });
      setActiveWorkspace(me.data.active_workspace);
      const wsList = await apiRequest<WorkspaceGrantSummary[]>("/auth/workspaces/");
      setGrants(wsList.data);
    } catch {
      setUser(null);
      setActiveWorkspace(null);
      setGrants([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshSession();
  }, [refreshSession]);

  const loginToPortal = useCallback(
    async ({
      username,
      password,
      workspace_slug,
    }: {
      username: string;
      password: string;
      workspace_slug: string;
    }) => {
      // Ensure CSRF cookie exists before POST
      await apiRequest("/auth/portals/");
      const res = await apiRequest<LoginResponse>("/auth/login/", {
        method: "POST",
        body: JSON.stringify({ username, password, workspace_slug }),
      });
      setUser(res.data.user);
      setActiveWorkspace(res.data.active_workspace);
      const wsList = await apiRequest<WorkspaceGrantSummary[]>("/auth/workspaces/");
      setGrants(wsList.data);
      return res.data.active_workspace;
    },
    [],
  );

  const switchWorkspace = useCallback(
    async (grantId: string) => {
      await apiRequest("/auth/workspaces/select/", {
        method: "POST",
        body: JSON.stringify({ grant_id: grantId }),
      });
      await refreshSession();
    },
    [refreshSession],
  );

  const logout = useCallback(async () => {
    try {
      await apiRequest("/auth/logout/", { method: "POST" });
    } finally {
      setUser(null);
      setActiveWorkspace(null);
      setGrants([]);
    }
  }, []);

  return (
    <AuthContext.Provider
      value={{
        loading,
        user,
        activeWorkspace,
        grants,
        refreshSession,
        loginToPortal,
        switchWorkspace,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}

export function extractApiErrorMessage(err: unknown): string {
  const apiErr = err as ApiErrorEnvelope | undefined;
  if (apiErr?.error?.message) {
    return apiErr.error.message;
  }
  return "Authentication request failed. Please try again.";
}
