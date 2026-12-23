import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { apiClient } from "../api/client";
import { authApi } from "../api/endpoints";
import { tokenStore } from "../api/tokenStorage";
import type { LoginRequest, RegisterRequest, UserResponse } from "../types/api";

interface AuthContextValue {
  user: UserResponse | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (payload: LoginRequest) => Promise<void>;
  register: (payload: RegisterRequest) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }): React.JSX.Element {
  const [user, setUser] = useState<UserResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(true);

  const handleForcedLogout = useCallback(() => {
    tokenStore.clear();
    setUser(null);
  }, []);

  useEffect(() => {
    apiClient.setOnAuthFailure(handleForcedLogout);
    return () => {
      apiClient.setOnAuthFailure(undefined);
    };
  }, [handleForcedLogout]);

  useEffect(() => {
    let active = true;

    async function hydrateSession(): Promise<void> {
      const hasToken =
        tokenStore.getAccessToken() !== null || tokenStore.getRefreshToken() !== null;
      if (!hasToken) {
        if (active) {
          setIsLoading(false);
        }
        return;
      }

      try {
        const profile = await authApi.me();
        if (active) {
          setUser(profile);
        }
      } catch {
        tokenStore.clear();
        if (active) {
          setUser(null);
        }
      } finally {
        if (active) {
          setIsLoading(false);
        }
      }
    }

    void hydrateSession();
    return () => {
      active = false;
    };
  }, []);

  const login = useCallback(async (payload: LoginRequest): Promise<void> => {
    const response = await authApi.login(payload);
    tokenStore.setTokens(response.tokens.access_token, response.tokens.refresh_token);
    setUser(response.user);
  }, []);

  const register = useCallback(async (payload: RegisterRequest): Promise<void> => {
    const response = await authApi.register(payload);
    tokenStore.setTokens(response.tokens.access_token, response.tokens.refresh_token);
    setUser(response.user);
  }, []);

  const logout = useCallback(async (): Promise<void> => {
    const refreshToken = tokenStore.getRefreshToken();
    tokenStore.clear();
    setUser(null);
    if (refreshToken) {
      try {
        await authApi.logout(refreshToken);
      } catch {
        // Ignore network/already-revoked errors during local sign-out
      }
    }
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isLoading,
      isAuthenticated: user !== null,
      login,
      register,
      logout,
    }),
    [user, isLoading, login, register, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
