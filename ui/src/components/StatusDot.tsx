import { cn } from "@/lib/utils";

export type SystemState = "checking" | "warming" | "ready" | "offline" | "error";

const MAP: Record<SystemState, { label: string; dot: string }> = {
  checking: { label: "Connecting", dot: "bg-possible animate-pulse" },
  warming: { label: "Warming up", dot: "bg-possible animate-pulse" },
  ready: { label: "Ready", dot: "bg-strong" },
  offline: { label: "Offline", dot: "bg-destructive" },
  error: { label: "Engine error", dot: "bg-destructive" },
};

export function StatusDot({ state }: { state: SystemState }) {
  const s = MAP[state];
  return (
    <span className="inline-flex items-center gap-2 rounded-full border border-border bg-surface px-3 py-1 text-xs font-medium">
      <span className={cn("h-2 w-2 rounded-full", s.dot)} aria-hidden />
      {s.label}
    </span>
  );
}
