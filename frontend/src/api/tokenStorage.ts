const REFRESH_TOKEN_STORAGE_KEY = "irontrack_refresh_token";

export interface TokenStore {
  getAccessToken(): string | null;
  getRefreshToken(): string | null;
  setTokens(accessToken: string, refreshToken: string): void;
  clear(): void;
}

class MemoryAndStorageTokenStore implements TokenStore {
  private accessToken: string | null = null;

  public getAccessToken(): string | null {
    return this.accessToken;
  }

  public getRefreshToken(): string | null {
    try {
      return window.localStorage.getItem(REFRESH_TOKEN_STORAGE_KEY);
    } catch {
      return null;
    }
  }

  public setTokens(accessToken: string, refreshToken: string): void {
    this.accessToken = accessToken;
    try {
      window.localStorage.setItem(REFRESH_TOKEN_STORAGE_KEY, refreshToken);
    } catch {
      // Fallback to in-memory access token if storage is unavailable
    }
  }

  public clear(): void {
    this.accessToken = null;
    try {
      window.localStorage.removeItem(REFRESH_TOKEN_STORAGE_KEY);
    } catch {
      // Ignore storage access errors
    }
  }
}

export const tokenStore: TokenStore = new MemoryAndStorageTokenStore();
