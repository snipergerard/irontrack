import type { ApiErrorPayload, TokenPairResponse } from "../types/api";
import { tokenStore, type TokenStore } from "./tokenStorage";

export class ApiClientError extends Error {
  public readonly status: number;
  public readonly errorCode: string | null;

  public constructor(message: string, status: number, errorCode: string | null = null) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.errorCode = errorCode;
  }
}

export interface HttpClientConfig {
  baseUrl: string;
  store: TokenStore;
  fetchImpl?: typeof fetch;
  onAuthFailure?: () => void;
}

export interface RequestOptions {
  method?: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  body?: unknown;
  query?: Record<string, string | number | boolean | string[] | null | undefined>;
  auth?: boolean;
  signal?: AbortSignal;
}

function buildUrl(
  baseUrl: string,
  path: string,
  query?: RequestOptions["query"]
): string {
  const normalizedBase = baseUrl.replace(/\/+$/, "");
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const url = new URL(`${normalizedBase}${normalizedPath}`);

  if (query) {
    for (const [key, rawValue] of Object.entries(query)) {
      if (rawValue === undefined || rawValue === null) {
        continue;
      }
      if (Array.isArray(rawValue)) {
        for (const item of rawValue) {
          url.searchParams.append(key, item);
        }
      } else {
        url.searchParams.append(key, String(rawValue));
      }
    }
  }

  return url.toString();
}

async function parseErrorResponse(response: Response): Promise<ApiClientError> {
  let message = `Request failed with status ${response.status}`;
  let errorCode: string | null = null;

  try {
    const payload = (await response.json()) as ApiErrorPayload;
    if (typeof payload.error_code === "string") {
      errorCode = payload.error_code;
    }
    if (typeof payload.detail === "string" && payload.detail.trim().length > 0) {
      message = payload.detail;
    } else if (Array.isArray(payload.detail) && payload.detail.length > 0) {
      const first = payload.detail[0];
      if (first && typeof first.msg === "string") {
        message = first.msg;
      }
    }
  } catch {
    // Keep fallback status message when response body is not JSON
  }

  return new ApiClientError(message, response.status, errorCode);
}

export class ApiClient {
  private readonly baseUrl: string;
  private readonly store: TokenStore;
  private readonly fetchImpl: typeof fetch;
  private onAuthFailure?: () => void;
  /**
   * Single-flight refresh lock: ensures concurrent 401 responses trigger strictly
   * ONE POST /api/v1/auth/refresh call, preventing false-positive reuse detection
   * under strict refresh token rotation.
   */
  private activeRefreshPromise: Promise<string | null> | null = null;

  public constructor(config: HttpClientConfig) {
    this.baseUrl = config.baseUrl;
    this.store = config.store;
    this.fetchImpl = config.fetchImpl ?? window.fetch.bind(window);
    this.onAuthFailure = config.onAuthFailure;
  }

  public setOnAuthFailure(handler: (() => void) | undefined): void {
    this.onAuthFailure = handler;
  }

  public async refreshSessionSingleFlight(): Promise<string | null> {
    if (this.activeRefreshPromise !== null) {
      return this.activeRefreshPromise;
    }

    const refreshToken = this.store.getRefreshToken();
    if (!refreshToken) {
      this.store.clear();
      this.onAuthFailure?.();
      return null;
    }

    const refreshExecution = (async (): Promise<string | null> => {
      try {
        const response = await this.fetchImpl(
          buildUrl(this.baseUrl, "/api/v1/auth/refresh"),
          {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              Accept: "application/json",
            },
            body: JSON.stringify({ refresh_token: refreshToken }),
          }
        );

        if (!response.ok) {
          this.store.clear();
          this.onAuthFailure?.();
          return null;
        }

        const pair = (await response.json()) as TokenPairResponse;
        this.store.setTokens(pair.access_token, pair.refresh_token);
        return pair.access_token;
      } catch {
        this.store.clear();
        this.onAuthFailure?.();
        return null;
      } finally {
        this.activeRefreshPromise = null;
      }
    })();

    this.activeRefreshPromise = refreshExecution;
    return refreshExecution;
  }

  public async request<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const { method = "GET", body, query, auth = true, signal } = options;
    const url = buildUrl(this.baseUrl, path, query);

    const executeFetch = async (accessToken: string | null): Promise<Response> => {
      const headers: Record<string, string> = {
        Accept: "application/json",
      };
      if (body !== undefined) {
        headers["Content-Type"] = "application/json";
      }
      if (auth && accessToken) {
        headers.Authorization = `Bearer ${accessToken}`;
      }

      return this.fetchImpl(url, {
        method,
        headers,
        body: body !== undefined ? JSON.stringify(body) : undefined,
        signal,
      });
    };

    let currentAccessToken = auth ? this.store.getAccessToken() : null;

    // If access token is absent in memory (e.g. page reload) but refresh token exists,
    // silently rotate once before issuing the authenticated call.
    if (auth && !currentAccessToken && this.store.getRefreshToken()) {
      currentAccessToken = await this.refreshSessionSingleFlight();
    }

    let response = await executeFetch(currentAccessToken);

    if (response.status === 401 && auth) {
      const refreshedToken = await this.refreshSessionSingleFlight();
      if (refreshedToken) {
        response = await executeFetch(refreshedToken);
      } else {
        throw await parseErrorResponse(response);
      }
    }

    if (!response.ok) {
      throw await parseErrorResponse(response);
    }

    if (response.status === 204) {
      return undefined as T;
    }

    return (await response.json()) as T;
  }
}

const DEFAULT_API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.trim() || "http://localhost:8010";

export const apiClient = new ApiClient({
  baseUrl: DEFAULT_API_BASE_URL,
  store: tokenStore,
});
