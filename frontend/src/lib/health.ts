/** Typed client for the backend health endpoints (mirrors backend/app/api/health.py). */

export type DependencyStatus = {
  name: string;
  status: "ok" | "error";
  latency_ms: number;
  detail: string | null;
};

export type HealthResponse = {
  status: "ok" | "degraded";
  service: string;
  version: string;
  checks: DependencyStatus[];
};

export type HealthResult =
  | { kind: "ok" | "degraded"; health: HealthResponse }
  | { kind: "unreachable"; error: string };

export function apiBaseUrl(): string {
  return process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
}

function isHealthResponse(value: unknown): value is HealthResponse {
  if (typeof value !== "object" || value === null) return false;
  const v = value as Record<string, unknown>;
  return (v.status === "ok" || v.status === "degraded") && Array.isArray(v.checks);
}

export async function fetchReadiness(
  baseUrl: string,
  fetchImpl: typeof fetch = fetch,
): Promise<HealthResult> {
  try {
    // 503 is an expected answer (degraded) and still carries a body.
    const res = await fetchImpl(`${baseUrl}/health/ready`, { cache: "no-store" });
    const body: unknown = await res.json();
    if (!isHealthResponse(body)) {
      return { kind: "unreachable", error: `Unexpected response (HTTP ${res.status})` };
    }
    return { kind: body.status, health: body };
  } catch (err) {
    return { kind: "unreachable", error: err instanceof Error ? err.message : String(err) };
  }
}
