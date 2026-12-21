"use client";

import { useEffect, useState } from "react";

import { apiBaseUrl, fetchReadiness, type HealthResult } from "@/lib/health";

const POLL_MS = 5000;

const BADGE: Record<HealthResult["kind"] | "loading", string> = {
  ok: "bg-emerald-100 text-emerald-800 dark:bg-emerald-900/40 dark:text-emerald-300",
  degraded: "bg-amber-100 text-amber-800 dark:bg-amber-900/40 dark:text-amber-300",
  unreachable: "bg-rose-100 text-rose-800 dark:bg-rose-900/40 dark:text-rose-300",
  loading: "bg-zinc-100 text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300",
};

export function SystemStatus() {
  const [result, setResult] = useState<HealthResult | null>(null);

  useEffect(() => {
    let active = true;
    const poll = async () => {
      const next = await fetchReadiness(apiBaseUrl());
      if (active) setResult(next);
    };
    void poll();
    const timer = setInterval(poll, POLL_MS);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, []);

  const kind = result?.kind ?? "loading";

  return (
    <section aria-labelledby="status-heading" className="w-full max-w-md">
      <div className="flex items-center justify-between">
        <h2 id="status-heading" className="text-sm font-medium text-zinc-500">
          Backend status
        </h2>
        <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${BADGE[kind]}`}>
          {kind}
        </span>
      </div>
      {result?.kind === "unreachable" && (
        <p className="mt-3 text-sm text-zinc-500">Cannot reach {apiBaseUrl()}: {result.error}</p>
      )}
      {result && result.kind !== "unreachable" && (
        <ul className="mt-3 divide-y divide-zinc-200 rounded-lg border border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800">
          {result.health.checks.map((check) => (
            <li key={check.name} className="flex justify-between px-4 py-2 text-sm">
              <span className="font-mono">{check.name}</span>
              <span className={check.status === "ok" ? "text-emerald-600" : "text-rose-600"}>
                {check.status} · {check.latency_ms} ms
              </span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
