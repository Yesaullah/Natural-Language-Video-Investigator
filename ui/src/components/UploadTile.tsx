import { useEffect, useRef, useState } from "react";
import { Upload } from "lucide-react";
import { api, ApiError } from "@/api/client";
import type { UploadJob, UploadMode } from "@/api/types";
import { Progress } from "@/components/ui/progress";
import { fmtTime } from "@/lib/format";

const WHERE: Record<Exclude<UploadMode, "off">, string> = {
  modal: "The first 2 minutes are indexed on Modal, which receives only the video.",
  local: "The first 2 minutes are indexed on this laptop. A full clip can take 10 minutes or more.",
};

type State =
  | { kind: "idle" }
  | { kind: "sending" }
  | { kind: "indexing"; job: UploadJob }
  | { kind: "ready"; title: string }
  | { kind: "failed"; message: string };

const messageOf = (e: unknown) => (e instanceof ApiError ? e.message : "The upload failed.");

export function UploadTile({ mode, onReady, pollMs = 2000 }: { mode: UploadMode; onReady: (videoId: string) => void; pollMs?: number }) {
  const [state, setState] = useState<State>({ kind: "idle" });
  const [seconds, setSeconds] = useState(0);
  const ready = useRef(onReady);
  ready.current = onReady;
  const busy = state.kind === "sending" || state.kind === "indexing";

  useEffect(() => {
    if (!busy) return;
    const started = Date.now();
    setSeconds(0);
    const t = setInterval(() => setSeconds((Date.now() - started) / 1000), 1000);
    return () => clearInterval(t);
  }, [busy]);

  const jobId = state.kind === "indexing" ? state.job.job_id : null;
  useEffect(() => {
    if (!jobId) return;
    let stopped = false;
    let timer: ReturnType<typeof setTimeout>;
    const poll = async () => {
      try {
        const job = await api.getUpload(jobId);
        if (stopped) return;
        if (job.state === "failed") return setState({ kind: "failed", message: job.message ?? "Indexing failed." });
        if (job.state === "ready" && job.video) {
          setState({ kind: "ready", title: job.video.title });
          return ready.current(job.video.id);
        }
        setState({ kind: "indexing", job });
      } catch (e) {
        if (stopped) return;
        if (!(e instanceof ApiError && e.retryable)) return setState({ kind: "failed", message: messageOf(e) });
      }
      timer = setTimeout(poll, pollMs);
    };
    timer = setTimeout(poll, pollMs);
    return () => { stopped = true; clearTimeout(timer); };
  }, [jobId, pollMs]);

  const send = async (file: File) => {
    setState({ kind: "sending" });
    try {
      setState({ kind: "indexing", job: await api.createUpload(file) });
    } catch (e) {
      setState({ kind: "failed", message: messageOf(e) });
    }
  };

  if (mode === "off") {
    return (
      <div aria-disabled="true" title="Start the demo with upload turned on to use this." className="mt-3 rounded-xl border border-dashed border-border p-3 text-sm text-muted-foreground opacity-70">
        <p className="flex items-center gap-3"><Upload className="h-4 w-4" aria-hidden />Upload a clip</p>
        <p className="mt-1 text-[11px] leading-snug">Upload is turned off for this session.</p>
      </div>
    );
  }

  return (
    <div className="mt-3 rounded-xl border border-dashed border-border p-3 text-sm">
      <label className="flex cursor-pointer items-center gap-3 font-medium focus-within:outline-2 focus-within:outline-ring has-[:disabled]:cursor-default has-[:disabled]:opacity-60">
        <Upload className="h-4 w-4" aria-hidden />
        Upload a clip
        <input
          type="file"
          accept=".mp4,.m4v,.mov,.webm,.mkv,.ogv"
          className="sr-only"
          disabled={busy}
          onChange={(e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (file) void send(file);
          }}
        />
      </label>
      <p className="mt-1 text-[11px] leading-snug text-muted-foreground">{WHERE[mode]}</p>
      {busy && (
        <div role="status" className="mt-3">
          <Progress value={state.kind === "indexing" ? state.job.progress * 100 : 2} className="h-1.5" aria-label="Upload progress" />
          <p className="mt-1.5 text-xs">{state.kind === "indexing" ? state.job.message : "Sending the file"}</p>
          <p className="font-mono text-[11px] tabular-nums text-muted-foreground">{fmtTime(seconds)} elapsed. You can keep searching the other videos.</p>
        </div>
      )}
      {state.kind === "ready" && <p role="status" className="mt-2 text-xs">{state.title} is ready and selected.</p>}
      {state.kind === "failed" && <p role="alert" className="mt-2 text-xs text-destructive">{state.message}</p>}
    </div>
  );
}
