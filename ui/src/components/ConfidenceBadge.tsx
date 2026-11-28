import type { Band } from "@/api/types";
import { cn } from "@/lib/utils";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";

const STYLES: Record<Band, string> = {
  strong: "border-strong/30 bg-strong/12 text-strong",
  possible: "border-possible/30 bg-possible/12 text-possible",
  weak: "border-border bg-muted text-muted-foreground",
};
const BAR: Record<Band, string> = { strong: "bg-strong", possible: "bg-possible", weak: "bg-weak/60" };

export function ConfidenceBadge({ band, label }: { band: Band; label: string }) {
  const badge = (
    <span className={cn("inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium", STYLES[band])}>{label}</span>
  );
  if (band !== "weak") return badge;
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span tabIndex={0} className="rounded-full focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring" aria-label={`${label}. Low confidence: this may not answer the question.`}>
          {badge}
        </span>
      </TooltipTrigger>
      <TooltipContent>Low confidence: this may not answer the question.</TooltipContent>
    </Tooltip>
  );
}

export function StrengthBar({ band, value }: { band: Band; value: number }) {
  const v = Math.max(0, Math.min(1, value));
  return (
    <div className="flex items-center gap-3">
      <div className="h-1.5 w-28 overflow-hidden rounded-full bg-muted" aria-hidden>
        <div className={cn("h-full rounded-full transition-[width] duration-500", BAR[band])} style={{ width: `${v * 100}%` }} />
      </div>
      <span className="text-xs text-muted-foreground">relative to the best result</span>
    </div>
  );
}
