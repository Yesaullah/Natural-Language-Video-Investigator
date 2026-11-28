import { ChevronRight } from "lucide-react";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import type { SearchResponse } from "@/api/types";

const ORDER = ["confidence_raw", "standardized_score", "raw_score", "source", "evidence_bounds_s", "playback_bounds_s", "selection_reason", "bm25_contribution", "cosine", "passage_ids", "original_bounds_s", "anchor_timestamp_s", "corroborated"];

function fmt(v: unknown): string {
  if (v === null || v === undefined) return "—";
  if (typeof v === "boolean") return v ? "true" : "false";
  if (typeof v === "number") return Number.isInteger(v) ? String(v) : String(Math.round(v * 1000) / 1000);
  if (Array.isArray(v)) return v.length ? `[${v.map(fmt).join(", ")}]` : "[]";
  if (typeof v === "object") return JSON.stringify(v);
  return String(v);
}

function KvTable({ rows }: { rows: Array<[string, unknown]> }) {
  return (
    <table className="w-full text-xs">
      <tbody>
        {rows.map(([k, v]) => (
          <tr key={k} className="border-b border-border/60 last:border-0">
            <th scope="row" className="py-1.5 pr-4 text-left font-mono font-normal text-muted-foreground">{k}</th>
            <td className="py-1.5 text-right font-mono tabular-nums break-all">{fmt(v)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Panel({ title, rows }: { title: string; rows: Array<[string, unknown]> }) {
  return (
    <Collapsible className="rounded-lg border border-border bg-surface/60">
      <CollapsibleTrigger className="group flex w-full items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-muted-foreground hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring">
        <ChevronRight className="h-3.5 w-3.5 transition-transform group-data-[state=open]:rotate-90" aria-hidden />
        {title}
      </CollapsibleTrigger>
      <CollapsibleContent className="px-3 pb-2">
        <KvTable rows={rows} />
      </CollapsibleContent>
    </Collapsible>
  );
}

export function DiagnosticsPanel({ diagnostics }: { diagnostics: object }) {
  const d = diagnostics as Record<string, unknown>;
  const extra = Object.keys(d).filter((k) => !ORDER.includes(k));
  const rows = [...ORDER, ...extra].map((k) => [k, d[k]] as [string, unknown]);
  return <Panel title="Diagnostics" rows={rows} />;
}

export function QueryDiagnostics({ data }: { data: SearchResponse }) {
  const rows: Array<[string, unknown]> = [
    ["route.requested", data.route.requested],
    ["route.used", data.route.used],
    ["variant", `${data.variant.key} (${data.variant.label})`],
    ["took_ms", data.took_ms],
    ...Object.entries(data.timings_ms).map(([k, v]) => [`timings_ms.${k}`, v] as [string, unknown]),
  ];
  return <Panel title="Query diagnostics" rows={rows} />;
}
