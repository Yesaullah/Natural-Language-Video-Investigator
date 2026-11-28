import { Upload } from "lucide-react";
import type { VideoInfo } from "@/api/types";
import { mediaUrl } from "@/api/client";
import { fmtTime } from "@/lib/format";
import { cn } from "@/lib/utils";

function Badge({ children, muted }: { children: string; muted?: boolean }) {
  return (
    <span className={cn("rounded-md border px-1.5 py-0.5 text-[11px] font-medium", muted ? "border-dashed border-border text-muted-foreground" : "border-border bg-secondary text-secondary-foreground")}>
      {children}
    </span>
  );
}

export function VideoPicker({ videos, selectedId, onSelect, showUploadTile }: { videos: VideoInfo[]; selectedId: string | null; onSelect: (id: string) => void; showUploadTile: boolean }) {
  return (
    <div className="grid gap-3" role="radiogroup" aria-label="Choose a video">
      {videos.map((v) => {
        const selected = v.id === selectedId;
        const poster = mediaUrl(v.poster_url);
        return (
          <button
            key={v.id}
            role="radio"
            aria-checked={selected}
            onClick={() => onSelect(v.id)}
            className={cn(
              "group grid grid-cols-[96px_minmax(0,1fr)] gap-3 rounded-xl border p-2.5 text-left transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
              selected ? "border-primary/60 bg-accent/40" : "border-border bg-card hover:border-primary/30",
            )}
          >
            <div className="relative aspect-video overflow-hidden rounded-lg bg-muted">
              {poster && <img src={poster} alt="" className="h-full w-full object-cover" />}
              <span className="absolute bottom-1 right-1 rounded bg-background/80 px-1 font-mono text-[10px] tabular-nums">{fmtTime(v.duration_s)}</span>
            </div>
            <div className="min-w-0">
              <p className="truncate text-sm font-medium">{v.title}</p>
              <div className="mt-1.5 flex flex-wrap gap-1">
                {v.has_speech ? <Badge>Speech</Badge> : <Badge muted>No speech track</Badge>}
                {v.has_frames && <Badge>Frames</Badge>}
                {v.has_captions && <Badge>Captions</Badge>}
              </div>
              {v.note && <p className="mt-1.5 text-[11px] leading-snug text-muted-foreground">{v.note}</p>}
            </div>
          </button>
        );
      })}
      {showUploadTile && (
        <div aria-disabled="true" className="flex items-center gap-3 rounded-xl border border-dashed border-border p-3 text-sm text-muted-foreground opacity-70">
          <Upload className="h-4 w-4" aria-hidden />
          Upload a clip (coming soon)
        </div>
      )}
    </div>
  );
}

export function VideoPickerSkeleton() {
  return (
    <div className="grid gap-3">
      {[0, 1, 2].map((i) => <div key={i} className="shimmer h-[78px] rounded-xl" />)}
    </div>
  );
}

export function QuestionChips({ questions, onPick, disabled }: { questions: string[]; onPick: (q: string) => void; disabled?: boolean }) {
  return (
    <div className="flex flex-wrap gap-2">
      {questions.map((q) => (
        <button
          key={q}
          disabled={disabled}
          onClick={() => onPick(q)}
          className="rounded-full border border-border bg-card px-3 py-1.5 text-left text-xs transition-colors hover:border-primary/40 hover:bg-accent/40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:pointer-events-none disabled:opacity-50"
        >
          {q}
        </button>
      ))}
    </div>
  );
}
