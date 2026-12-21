import { SystemStatus } from "@/components/SystemStatus";

export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col items-start justify-center gap-10 px-6">
      <header>
        <h1 className="text-3xl font-semibold tracking-tight">TCG Vision</h1>
        <p className="mt-2 text-zinc-500">
          Physical-to-digital trading card game tracking. Phase 0: project foundation.
        </p>
      </header>
      <SystemStatus />
    </main>
  );
}
