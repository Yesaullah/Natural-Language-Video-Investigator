import { ExternalLink, Loader2, Play, RotateCcw, StepForward, Maximize2 } from "lucide-react";
import type { Result, VideoInfo } from "@/api/types";
import { externalVideoLink, mediaUrl } from "@/api/client";
import { mockDurationFor } from "@/api/mock";
import { fmtDuration, fmtTime } from "@/lib/format";
import { Button } from "@/components/ui/button";
import { ConfidenceBadge, StrengthBar } from "./ConfidenceBadge";
import { DiagnosticsPanel } from "./DiagnosticsPanel";
import { usePlayer, type PlayerMoment } from "./Player";
import { cn } from "@/lib/utils";

const MATCHED: Record<Result["matched_on"], string> = { speech: "Matched on speech", frames: "Matched on frames", both: "Matched on both" };

export function ResultCard({ result, video, queryKey, index, repeats = null }: { result: Result; video: VideoInfo; queryKey: string; index: number; repeats?: number | null }) {
  const player = usePlayer();
  const key = `${queryKey}#${result.rank}`;
  const active = player.moment?.key === key;
  const thumb = mediaUrl(result.frame?.url ?? null);
  const moment: PlayerMoment = {
    key, videoId: video.id, title: video.title, label: `Moment #${result.rank}`,
    url: mediaUrl(video.playback_url) ?? "", externalUrl: externalVideoLink(video.playback_url, result.start_s),
    start: result.start_s, end: result.end_s, duration: video.duration_s || mockDurationFor(video.id), poster: thumb,
  };
  const weak = result.band === "weak";

  return (
    <article
      aria-label={`Result ${result.rank}, ${fmtTime(result.start_s)} to ${fmtTime(result.end_s)}`}
      className={cn("rounded-xl border bg-card p-5 shadow-sm animate-in fade-in slide-in-from-bottom-2 fill-mode-both duration-500", active ? "border-primary/50" : "border-border", weak && "bg-card/70")}
      style={{ animationDelay: `${index * 70}ms` }}
    >
      <header className="flex flex-wrap items-center gap-2">
        <span className="inline-flex h-7 min-w-7 items-center justify-center rounded-md bg-secondary px-2 font-mono text-sm font-medium">#{result.rank}</span>
        <span className="font-mono text-sm tabular-nums">{fmtTime(result.start_s)} to {fmtTime(result.end_s)}</span>
        <span className="font-mono text-xs tabular-nums text-muted-foreground">({fmtDuration(result.duration_s)})</span>
        <span className="rounded-full border border-border px-2.5 py-0.5 text-xs text-muted-foreground">{MATCHED[result.matched_on]}</span>
        <span className="ml-auto"><ConfidenceBadge band={result.band} label={result.band_label} /></span>
      </header>
      <div className="mt-3"><StrengthBar band={result.band} value={result.relative_strength} /></div>
      {repeats != null && (
        <p className="mt-3 text-xs text-muted-foreground">Mostly the same moment as #{repeats}: their times overlap by more than 80% of the shorter one.</p>
      )}

      <div className={cn("mt-4 grid gap-5", thumb && "md:grid-cols-[220px_minmax(0,1fr)]")}>
        {thumb && result.frame && (
          <figure className="min-w-0">
            <img src={thumb} alt={result.captions[0]?.text ?? `Video frame at ${fmtTime(result.frame.t_s)}`} loading="lazy" className="aspect-video w-full rounded-lg border border-border object-cover" />
            <figcaption className="mt-1.5 font-mono text-[11px] tabular-nums text-muted-foreground">
              {result.frame.kind === "matched" ? "Matched" : "Nearest"} frame at {fmtTime(result.frame.t_s)}
            </figcaption>
          </figure>
        )}
        <div className={cn("min-w-0 space-y-3", weak && "text-muted-foreground")}>
          {result.transcript && (
            <blockquote className="border-l-2 border-primary/60 pl-4 text-[15px] leading-relaxed italic">“{result.transcript}”</blockquote>
          )}
          {result.captions.length > 0 && (
            <ul className="space-y-1">
              {result.captions.map((c) => (
                <li key={`${c.timestamp_s}-${c.text}`} className="text-sm">
                  <span className="mr-2 font-mono text-xs tabular-nums text-muted-foreground">{fmtTime(c.timestamp_s)}</span>{c.text}
                </li>
              ))}
            </ul>
          )}
          <p className="text-sm"><span className="font-medium text-foreground">Why this result: </span>{result.why}</p>
        </div>
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        <PlayControls active={active} moment={moment} />
      </div>
      <div className="mt-4"><DiagnosticsPanel diagnostics={result.diagnostics} /></div>
    </article>
  );
}

function PlayControls({ active, moment }: { active: boolean; moment: PlayerMoment }) {
  const p = usePlayer();
  const playBtn = (
    <Button onClick={() => p.playMoment(moment)} size="lg">
      <Play className="h-4 w-4" aria-hidden /> Play {fmtTime(moment.start)} to {fmtTime(moment.end)}
    </Button>
  );
  if (!active || p.status === "idle") return playBtn;
  switch (p.status) {
    case "loading":
      return <Button size="lg" disabled><Loader2 className="h-4 w-4 animate-spin" aria-hidden /> Loading</Button>;
    case "playing":
      return <Button size="lg" variant="secondary" onClick={p.togglePlay}><span className="h-2 w-2 animate-pulse rounded-full bg-primary" aria-hidden /> Playing… (pause)</Button>;
    case "error":
      return (
        <>
          <span className="text-sm text-muted-foreground">Video unavailable.</span>
          {moment.externalUrl && (
            <a href={moment.externalUrl} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 rounded-md text-sm font-medium text-primary hover:underline focus-visible:outline-2 focus-visible:outline-ring">
              Open video at {fmtTime(moment.start)} <ExternalLink className="h-3.5 w-3.5" aria-hidden />
            </a>
          )}
        </>
      );
    default:
      return (
        <>
          <Button size="lg" onClick={() => p.playMoment(moment)}><RotateCcw className="h-4 w-4" aria-hidden /> Replay</Button>
          <Button size="lg" variant="secondary" onClick={p.continuePlaying}><StepForward className="h-4 w-4" aria-hidden /> Continue playing</Button>
          <Button size="lg" variant="ghost" onClick={p.openFull}><Maximize2 className="h-4 w-4" aria-hidden /> Open full video here</Button>
        </>
      );
  }
}

export function ResultCardSkeleton() {
  return (
    <div className="rounded-xl border border-border bg-card p-5">
      <div className="flex gap-2"><div className="shimmer h-7 w-10 rounded-md" /><div className="shimmer h-7 w-40 rounded-md" /><div className="shimmer ml-auto h-7 w-28 rounded-full" /></div>
      <div className="mt-5 grid gap-5 md:grid-cols-[220px_minmax(0,1fr)]">
        <div className="shimmer aspect-video rounded-lg" />
        <div className="space-y-2.5"><div className="shimmer h-4 w-full rounded" /><div className="shimmer h-4 w-5/6 rounded" /><div className="shimmer h-4 w-2/3 rounded" /></div>
      </div>
      <div className="shimmer mt-5 h-10 w-48 rounded-md" />
    </div>
  );
}
