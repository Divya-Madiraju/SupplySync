import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import {
  apiRequest,
  clearStoredTokens,
  getStoredTokens,
  setStoredTokens,
} from "../api/client";
import type { AuthTokenResponse, Organization, User } from "../types/api";

interface AuthState {
  user: User | null;
  organization: Organization | null;
  permissions: string[];
  loading: boolean;
}

export interface RegisterOrgPayload {
  organization_name: string;
  organization_slug: string;
  industry?: string;
  country: string;
  base_currency: string;
  timezone: string;
  admin_full_name: string;
  admin_email: string;
  admin_password: string;
}

interface AuthContextValue extends AuthState {
  login: (email: string, password: string, organizationSlug?: string) => Promise<void>;
  registerOrganization: (payload: RegisterOrgPayload) => Promise<void>;
  logout: () => Promise<void>;
  hasPermission: (permission: string) => boolean;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [state, setState] = useState<AuthState>({
    user: null,
    organization: null,
    permissions: [],
    loading: true,
  });

  const hydrateSession = useCallback(async () => {
    const { accessToken } = getStoredTokens();
    if (!accessToken) {
      setState({ user: null, organization: null, permissions: [], loading: false });
      return;
    }
    try {
      const me = await apiRequest<{
        user: User;
        organization: Organization;
        permissions: string[];
      }>("/auth/me");
      setState({
        user: me.user,
        organization: me.organization,
        permissions: me.permissions,
        loading: false,
      });
    } catch {
      clearStoredTokens();
      setState({ user: null, organization: null, permissions: [], loading: false });
    }
  }, []);

  useEffect(() => {
    void hydrateSession();
  }, [hydrateSession]);

  const applyTokenResponse = useCallback((res: AuthTokenResponse) => {
    setStoredTokens(res.access_token, res.refresh_token);
    setState({
      user: res.user,
      organization: res.organization,
      permissions: res.permissions,
      loading: false,
    });
  }, []);

  const login = useCallback(
    async (email: string, password: string, organizationSlug?: string) => {
      const res = await apiRequest<AuthTokenResponse>("/auth/login", {
        method: "POST",
        skipAuth: true,
        body: JSON.stringify({
          email,
          password,
          organization_slug: organizationSlug || undefined,
        }),
      });
      applyTokenResponse(res);
    },
    [applyTokenResponse]
  );

  const registerOrganization = useCallback(
    async (payload: RegisterOrgPayload) => {
      const res = await apiRequest<AuthTokenResponse>("/auth/register", {
        method: "POST",
        skipAuth: true,
        body: JSON.stringify(payload),
      });
      applyTokenResponse(res);
    },
    [applyTokenResponse]
  );

  const logout = useCallback(async () => {
    const { refreshToken } = getStoredTokens();
    try {
      await apiRequest<void>("/auth/logout", {
        method: "POST",
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
    } catch {
      // Clear local session regardless of network state
    } finally {
      clearStoredTokens();
      setState({ user: null, organization: null, permissions: [], loading: false });
    }
  }, []);

  const hasPermission = useCallback(
    (permission: string) => {
      if (state.user?.is_org_admin) return true;
      return state.permissions.includes(permission);
    },
    [state.permissions, state.user]
  );

  return (
    <AuthContext.Provider
      value={{
        ...state,
        login,
        registerOrganization,
        logout,
        hasPermission,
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
