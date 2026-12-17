export class ApiError extends Error {
  status: number;
  code: string;
  details?: unknown;

  constructor(message: string, status: number, code = "api_error", details?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";

const STORAGE_KEYS = {
  accessToken: "supplysync_access_token",
  refreshToken: "supplysync_refresh_token",
};

export function getStoredTokens(): { accessToken: string | null; refreshToken: string | null } {
  return {
    accessToken: localStorage.getItem(STORAGE_KEYS.accessToken),
    refreshToken: localStorage.getItem(STORAGE_KEYS.refreshToken),
  };
}

export function setStoredTokens(accessToken: string, refreshToken: string): void {
  localStorage.setItem(STORAGE_KEYS.accessToken, accessToken);
  localStorage.setItem(STORAGE_KEYS.refreshToken, refreshToken);
}

export function clearStoredTokens(): void {
  localStorage.removeItem(STORAGE_KEYS.accessToken);
  localStorage.removeItem(STORAGE_KEYS.refreshToken);
}

async function parseError(response: Response): Promise<ApiError> {
  try {
    const data = await response.json();
    if (data?.error) {
      return new ApiError(
        data.error.message || "Request failed",
        response.status,
        data.error.code || "api_error",
        data.error.details
      );
    }
    return new ApiError(data?.detail || response.statusText, response.status);
  } catch {
    return new ApiError(response.statusText || "Network error", response.status);
  }
}

let refreshPromise: Promise<string | null> | null = null;

async function attemptTokenRefresh(): Promise<string | null> {
  const { refreshToken } = getStoredTokens();
  if (!refreshToken) return null;

  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch(`${API_BASE}/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh_token: refreshToken }),
        });
        if (!res.ok) {
          clearStoredTokens();
          return null;
        }
        const data = await res.json();
        setStoredTokens(data.access_token, data.refresh_token);
        return data.access_token as string;
      } catch {
        clearStoredTokens();
        return null;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { skipAuth?: boolean } = {}
): Promise<T> {
  const { skipAuth = false, headers = {}, ...rest } = options;
  const reqHeaders = new Headers(headers);

  if (!reqHeaders.has("Content-Type") && !(rest.body instanceof FormData)) {
    reqHeaders.set("Content-Type", "application/json");
  }

  if (!skipAuth) {
    const { accessToken } = getStoredTokens();
    if (accessToken) {
      reqHeaders.set("Authorization", `Bearer ${accessToken}`);
    }
  }

  let response = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers: reqHeaders,
  });

  if (response.status === 401 && !skipAuth) {
    const newAccessToken = await attemptTokenRefresh();
    if (newAccessToken) {
      reqHeaders.set("Authorization", `Bearer ${newAccessToken}`);
      response = await fetch(`${API_BASE}${path}`, {
        ...rest,
        headers: reqHeaders,
      });
    }
  }

  if (!response.ok) {
    throw await parseError(response);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}
