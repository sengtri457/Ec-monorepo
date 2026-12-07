import { getStorageItem, setStorageItem, removeStorageItem } from "@/lib/storage";

const K8S_NODE_PORTS = new Set(["30000", "30001", "30080"]);
let refreshPromise: Promise<string | null> | null = null;

/**
 * Resolves the API gateway base URL dynamically across SSR (cluster DNS),
 * Kubernetes NodePort browser access (:30000/:30001/:30080), and local dev.
 */
export function getApiBase(): string {
  if (typeof window === "undefined") {
    return (
      process.env.INTERNAL_API_URL ||
      process.env.NEXT_PUBLIC_API_URL ||
      "http://127.0.0.1/api/v1"
    );
  }

  const { protocol, hostname, port } = window.location;
  if (K8S_NODE_PORTS.has(port)) {
    return `${protocol}//${hostname}:30080/api/v1`;
  }

  return process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1/api/v1";
}

export const API_BASE = getApiBase();

async function refreshAccessToken(refreshToken: string): Promise<string | null> {
  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const res = await fetch(`${getApiBase()}/auth/refresh/`, {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ refresh: refreshToken }),
        });
        if (!res.ok) return null;
        const data = (await res.json().catch(() => ({}))) as {
          access?: string;
          refresh?: string;
          tokens?: { access?: string; refresh?: string };
        };
        const nextAccess = data.access || data.tokens?.access;
        if (!nextAccess) return null;
        setStorageItem("clothes_auth_token", nextAccess);
        const nextRefresh = data.refresh || data.tokens?.refresh;
        if (nextRefresh) {
          setStorageItem("clothes_refresh_token", nextRefresh);
        }
        return nextAccess;
      } catch {
        return null;
      } finally {
        refreshPromise = null;
      }
    })();
  }
  return refreshPromise;
}

export interface RequestOptions extends RequestInit {
  params?: Record<string, string | number | boolean | undefined>;
  skipAuth?: boolean;
}

/**
 * Centralized API client for Next.js frontend with:
 * - Automatic Bearer token injection from localStorage
 * - Automatic Session Key forwarding
 * - Graceful 401 Unauthorized handling & auth-expired event dispatch
 * - Centralized response parsing and error extraction
 */
export async function apiClient<T>(
  endpoint: string,
  options: RequestOptions = {}
): Promise<T> {
  const { params, skipAuth = false, headers = {}, ...rest } = options;

  let url = endpoint.startsWith("http")
    ? endpoint
    : `${getApiBase()}${endpoint.startsWith("/") ? "" : "/"}${endpoint}`;

  if (params) {
    const searchParams = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") {
        searchParams.append(k, String(v));
      }
    });
    const qs = searchParams.toString();
    if (qs) {
      url += `${url.includes("?") ? "&" : "?"}${qs}`;
    }
  }

  const mergedHeaders: Record<string, string> = {
    Accept: "application/json",
    "Content-Type": "application/json",
    ...(headers as Record<string, string>),
  };

  // Inject Bearer token from client-side storage if available
  if (!skipAuth && typeof window !== "undefined") {
    const token = getStorageItem<string | null>("clothes_auth_token", null);
    if (token && !mergedHeaders["Authorization"]) {
      mergedHeaders["Authorization"] = `Bearer ${token}`;
    }
    const sessionKey = getStorageItem<string | null>("clothes_session_key", null);
    if (sessionKey && !mergedHeaders["X-Session-Key"]) {
      mergedHeaders["X-Session-Key"] = sessionKey;
    }
  }

  let res = await fetch(url, {
    headers: mergedHeaders,
    ...rest,
  });

  // Attempt single-flight silent JWT refresh on 401 before expiring session
  const isAuthEndpoint =
    endpoint.includes("/auth/refresh/") ||
    endpoint.includes("/auth/login/") ||
    endpoint.includes("/auth/register/");
  if (res.status === 401 && typeof window !== "undefined") {
    const refreshToken = !skipAuth && !isAuthEndpoint
      ? getStorageItem<string | null>("clothes_refresh_token", null)
      : null;

    if (refreshToken) {
      const nextToken = await refreshAccessToken(refreshToken);
      if (nextToken) {
        mergedHeaders["Authorization"] = `Bearer ${nextToken}`;
        res = await fetch(url, {
          headers: mergedHeaders,
          ...rest,
        });
      }
    }

    if (res.status === 401) {
      removeStorageItem("clothes_auth_token");
      removeStorageItem("clothes_refresh_token");
      window.dispatchEvent(new Event("clothes:auth-expired"));
    }
  }

  if (!res.ok) {
    const errorBody = await res.json().catch(() => ({}));
    const message =
      errorBody.detail ||
      errorBody.error?.message ||
      errorBody.message ||
      (Array.isArray(errorBody) ? errorBody[0] : null) ||
      `Request failed with status ${res.status}`;
    throw new Error(message);
  }

  if (res.status === 204 || res.status === 205 || res.headers?.get?.("content-length") === "0") {
    return undefined as T;
  }

  return res.json() as Promise<T>;
}
