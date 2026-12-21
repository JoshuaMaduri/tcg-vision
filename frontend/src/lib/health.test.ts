import { describe, expect, it } from "vitest";

import { fetchReadiness, type HealthResponse } from "./health";

const body = (status: HealthResponse["status"]): HealthResponse => ({
  status,
  service: "tcg-vision-backend",
  version: "0.1.0",
  checks: [{ name: "postgres", status: status === "ok" ? "ok" : "error", latency_ms: 1, detail: null }],
});

const respond = (payload: unknown, status = 200): typeof fetch =>
  (async () => new Response(JSON.stringify(payload), { status })) as typeof fetch;

describe("fetchReadiness", () => {
  it("reports ok", async () => {
    const result = await fetchReadiness("http://api", respond(body("ok")));
    expect(result.kind).toBe("ok");
  });

  it("treats a 503 with a health body as degraded, not unreachable", async () => {
    const result = await fetchReadiness("http://api", respond(body("degraded"), 503));
    expect(result.kind).toBe("degraded");
  });

  it("reports unreachable on network errors", async () => {
    const failing = (async () => {
      throw new TypeError("fetch failed");
    }) as typeof fetch;
    expect(await fetchReadiness("http://api", failing)).toEqual({
      kind: "unreachable",
      error: "fetch failed",
    });
  });

  it("rejects unexpected payloads", async () => {
    const result = await fetchReadiness("http://api", respond({ hello: "world" }, 200));
    expect(result.kind).toBe("unreachable");
  });
});
