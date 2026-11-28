import { useState } from "react";
import { FlaskConical } from "lucide-react";
import { SCENARIOS, useScenario, type Scenario } from "@/api/mock";
import { USE_MOCK } from "@/api/client";

/** Hidden developer tool for reaching every state in mock mode. */
export function DevSwitcher({ onApply }: { onApply: (s: Scenario) => void }) {
  const [open, setOpen] = useState(false);
  const scenario = useScenario();
  if (!USE_MOCK) return null;
  return (
    <div className="mt-16 border-t border-border pt-4 text-xs text-muted-foreground">
      <button onClick={() => setOpen((o) => !o)} aria-expanded={open} className="inline-flex items-center gap-1.5 rounded opacity-50 hover:opacity-100 focus-visible:opacity-100 focus-visible:outline-2 focus-visible:outline-ring">
        <FlaskConical className="h-3.5 w-3.5" aria-hidden /> Mock states
      </button>
      {open && (
        <div className="mt-3 flex flex-wrap gap-1.5" role="group" aria-label="Mock state">
          {SCENARIOS.map((s) => (
            <button
              key={s.key}
              onClick={() => onApply(s.key)}
              aria-pressed={scenario === s.key}
              className="rounded-md border border-border px-2 py-1 hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring aria-pressed:border-primary/60 aria-pressed:text-foreground"
            >
              {s.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
