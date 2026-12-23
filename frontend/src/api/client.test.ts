import { describe, expect, it, vi } from "vitest";
import { ApiClient, ApiClientError } from "./client";
import type { TokenStore } from "./tokenStorage";

class InMemoryTokenStore implements TokenStore {
  private access: string | null;
  private refresh: string | null;

  public constructor(access: string | null, refresh: string | null) {
    this.access = access;
    this.refresh = refresh;
  }

  public getAccessToken(): string | null {
    return this.access;
  }

  public getRefreshToken(): string | null {
    return this.refresh;
  }

  public setTokens(accessToken: string, refreshToken: string): void {
    this.access = accessToken;
    this.refresh = refreshToken;
  }

  public clear(): void {
    this.access = null;
    this.refresh = null;
  }
}

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

describe("ApiClient single-flight refresh lock", () => {
  it("executes strictly ONE refresh request when multiple parallel calls hit 401", async () => {
    const store = new InMemoryTokenStore("expired-access", "refresh-v1");
    let refreshCalls = 0;

    const mockFetch = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/refresh")) {
        refreshCalls += 1;
        // Simulate real network latency so concurrent 401 calls overlap
        await new Promise((resolve) => setTimeout(resolve, 25));
        return jsonResponse({
          access_token: "fresh-access-v2",
          refresh_token: "refresh-v2",
          token_type: "bearer",
          expires_in: 900,
        });
      }

      const headers = (init?.headers ?? {}) as Record<string, string>;
      if (headers.Authorization === "Bearer fresh-access-v2") {
        return jsonResponse({ ok: true, endpoint: url });
      }
      return jsonResponse({ detail: "Expired access token" }, 401);
    });

    const client = new ApiClient({
      baseUrl: "http://localhost:8010",
      store,
      fetchImpl: mockFetch as unknown as typeof fetch,
    });

    const results = await Promise.all([
      client.request<{ ok: boolean }>("/api/v1/analytics/volume"),
      client.request<{ ok: boolean }>("/api/v1/analytics/bodyweight"),
      client.request<{ ok: boolean }>("/api/v1/analytics/recommendations"),
      client.request<{ ok: boolean }>("/api/v1/exercises"),
    ]);

    expect(refreshCalls).toBe(1);
    expect(results).toHaveLength(4);
    expect(results.every((r) => r.ok)).toBe(true);
    expect(store.getAccessToken()).toBe("fresh-access-v2");
    expect(store.getRefreshToken()).toBe("refresh-v2");
  });

  it("clears tokens and triggers onAuthFailure when refresh fails", async () => {
    const store = new InMemoryTokenStore("expired-access", "revoked-refresh");
    const onAuthFailure = vi.fn();

    const mockFetch = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/refresh")) {
        return jsonResponse(
          { detail: "Refresh token reuse detected", error_code: "token_reuse_detected" },
          401
        );
      }
      return jsonResponse({ detail: "Unauthorized" }, 401);
    });

    const client = new ApiClient({
      baseUrl: "http://localhost:8010",
      store,
      fetchImpl: mockFetch as unknown as typeof fetch,
      onAuthFailure,
    });

    await expect(client.request("/api/v1/auth/me")).rejects.toBeInstanceOf(ApiClientError);
    expect(store.getAccessToken()).toBeNull();
    expect(store.getRefreshToken()).toBeNull();
    expect(onAuthFailure).toHaveBeenCalledTimes(1);
  });
});
