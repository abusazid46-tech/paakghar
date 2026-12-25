export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";
export const BACKEND_ORIGIN = API_BASE.replace(/\/api\/v1\/?$/, "");
export const WS_BASE =
  process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000/api/v1/ws";

export function resolveMediaUrl(url?: string | null): string | null {
  if (!url) return null;
  if (url.startsWith("http://") || url.startsWith("https://") || url.startsWith("data:")) {
    return url;
  }
  return `${BACKEND_ORIGIN}${url.startsWith("/") ? "" : "/"}${url}`;
}

export async function uploadMenuImage(itemId: string, file: File): Promise<{ id: string; image_url: string }> {
  const token = getToken();
  const formData = new FormData();
  formData.append("file", file);
  const res = await fetch(`${API_BASE}/menu/items/${itemId}/image`, {
    method: "POST",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    body: formData,
  });
  if (!res.ok) {
    let msg = `Upload failed (${res.status})`;
    try {
      const err = await res.json();
      msg = err.detail || msg;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json();
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("paakghar_access_token");
}

export function setTokens(access: string, refresh?: string) {
  if (typeof window === "undefined") return;
  localStorage.setItem("paakghar_access_token", access);
  if (refresh) localStorage.setItem("paakghar_refresh_token", refresh);
}

export function clearTokens() {
  if (typeof window === "undefined") return;
  localStorage.removeItem("paakghar_access_token");
  localStorage.removeItem("paakghar_refresh_token");
}

export async function apiFetch<T = unknown>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token && !headers["Authorization"]) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      message = err.detail || message;
    } catch {
      // ignore json parse failure
    }
    throw new Error(message);
  }
  const ct = res.headers.get("content-type") || "";
  if (ct.includes("application/json")) {
    return (await res.json()) as T;
  }
  return (await res.text()) as unknown as T;
}

// Offline POS draft queue with idempotency keys
const OFFLINE_QUEUE_KEY = "paakghar_offline_orders";

export interface OfflineOrderDraft {
  idempotency_key: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export function queueOfflineOrder(draft: OfflineOrderDraft) {
  if (typeof window === "undefined") return;
  const existing = getOfflineOrders();
  existing.push(draft);
  localStorage.setItem(OFFLINE_QUEUE_KEY, JSON.stringify(existing));
}

export function getOfflineOrders(): OfflineOrderDraft[] {
  if (typeof window === "undefined") return [];
  try {
    return JSON.parse(localStorage.getItem(OFFLINE_QUEUE_KEY) || "[]");
  } catch {
    return [];
  }
}

export async function syncOfflineOrders(): Promise<number> {
  const drafts = getOfflineOrders();
  if (drafts.length === 0) return 0;
  const remaining: OfflineOrderDraft[] = [];
  let synced = 0;
  for (const d of drafts) {
    try {
      await apiFetch("/orders", {
        method: "POST",
        body: JSON.stringify({ ...d.payload, idempotency_key: d.idempotency_key }),
      });
      synced += 1;
    } catch {
      remaining.push(d);
    }
  }
  localStorage.setItem(OFFLINE_QUEUE_KEY, JSON.stringify(remaining));
  return synced;
}

