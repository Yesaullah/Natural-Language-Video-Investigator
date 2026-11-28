import type { ReactNode } from "react";
import { AlertTriangle, Info, WifiOff, XCircle } from "lucide-react";
import { cn } from "@/lib/utils";

type Tone = "info" | "warning" | "error" | "offline";
const ICON = { info: Info, warning: AlertTriangle, error: XCircle, offline: WifiOff };
const TONE: Record<Tone, string> = {
  info: "border-primary/25 bg-accent/40",
  warning: "border-possible/30 bg-possible/8",
  error: "border-destructive/35 bg-destructive/8",
  offline: "border-destructive/35 bg-destructive/8",
};
const ICON_TONE: Record<Tone, string> = { info: "text-primary", warning: "text-possible", error: "text-destructive", offline: "text-destructive" };

export function StateBanner({ tone, title, children, action }: { tone: Tone; title: string; children?: ReactNode; action?: ReactNode }) {
  const Icon = ICON[tone];
  return (
    <div role={tone === "error" || tone === "offline" ? "alert" : "status"} className={cn("grid grid-cols-[auto_minmax(0,1fr)] gap-3 rounded-xl border p-4 animate-in fade-in duration-300 sm:grid-cols-[auto_minmax(0,1fr)_auto]", TONE[tone])}>
      <Icon className={cn("mt-0.5 h-5 w-5 shrink-0", ICON_TONE[tone])} aria-hidden />
      <div className="min-w-0">
        <p className="font-medium">{title}</p>
        {children && <div className="mt-1 text-sm text-muted-foreground">{children}</div>}
      </div>
      {action && <div className="col-span-2 sm:col-span-1 sm:self-center">{action}</div>}
    </div>
  );
}
