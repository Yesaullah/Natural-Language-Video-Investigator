import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode, type RefObject } from "react";
import { ExternalLink, Pause, Play, VideoOff } from "lucide-react";
import { Button } from "@/components/ui/button";
import { drawMockFrame } from "@/api/mock";
import { fmtTime } from "@/lib/format";

export type PlayerStatus = "idle" | "loading" | "playing" | "stopped" | "continuing" | "paused" | "error";

export interface PlayerMoment {
  key: string;
  videoId: string;
  title: string;
  label: string;
  url: string;
  externalUrl: string | null;
  start: number;
  end: number;
  duration: number;
  poster: string | null;
}

interface PlayerApi {
  moment: PlayerMoment | null;
  status: PlayerStatus;
  time: number;
  videoRef: RefObject<HTMLVideoElement | null>;
  canvasRef: RefObject<HTMLCanvasElement | null>;
  containerRef: RefObject<HTMLDivElement | null>;
  playMoment: (m: PlayerMoment) => void;
  continuePlaying: () => void;
  togglePlay: () => void;
  seek: (t: number) => void;
  openFull: () => void;
  reset: () => void;
}

const Ctx = createContext<PlayerApi | null>(null);
export function usePlayer() {
  const v = useContext(Ctx);
  if (!v) throw new Error("usePlayer must be used inside PlayerProvider");
  return v;
}

const isMock = (m: PlayerMoment | null) => !!m && m.url.startsWith("mock-media:");
const STOP_EPSILON = 0.05;

function waitForMetadata(v: HTMLVideoElement) {
  return new Promise<void>((resolve, reject) => {
    if (v.readyState >= 1) return resolve();
    const ok = () => { cleanup(); resolve(); };
    const bad = () => { cleanup(); reject(new Error("video error")); };
    const cleanup = () => { v.removeEventListener("loadedmetadata", ok); v.removeEventListener("error", bad); };
    v.addEventListener("loadedmetadata", ok);
    v.addEventListener("error", bad);
  });
}

export function PlayerProvider({ children }: { children: ReactNode }) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [moment, setMoment] = useState<PlayerMoment | null>(null);
  const [status, setStatus] = useState<PlayerStatus>("idle");
  const [time, setTime] = useState(0);
  const momentRef = useRef<PlayerMoment | null>(null);
  const boundRef = useRef<number | null>(null);
  const clock = useRef({ time: 0, playing: false, last: 0 });

  const pauseMedia = useCallback(() => {
    clock.current.playing = false;
    videoRef.current?.pause();
  }, []);

  const checkBound = useCallback((t: number) => {
    const b = boundRef.current;
    if (b !== null && t >= b - STOP_EPSILON) {
      boundRef.current = null;
      pauseMedia();
      setStatus("stopped");
    }
  }, [pauseMedia]);

  const watchWithFrameCallback = useCallback((v: HTMLVideoElement) => {
    if (!("requestVideoFrameCallback" in v)) return; // timeupdate + rAF fallback below
    const cb: VideoFrameRequestCallback = (_now, meta) => {
      checkBound(meta.mediaTime);
      if (!v.paused && boundRef.current !== null) v.requestVideoFrameCallback(cb);
    };
    v.requestVideoFrameCallback(cb);
  }, [checkBound]);

  // rAF loop: drives the mock test pattern, UI time, and acts as the fallback end-of-moment check.
  useEffect(() => {
    let raf = 0;
    let lastShown = -1;
    const tick = (now: number) => {
      const m = momentRef.current;
      if (m) {
        let t: number;
        if (isMock(m)) {
          const c = clock.current;
          if (c.playing) c.time += (now - c.last) / 1000;
          c.last = now;
          if (c.time >= m.duration) { c.time = m.duration; if (c.playing) { c.playing = false; setStatus("paused"); } }
          t = c.time;
          const ctx = canvasRef.current?.getContext("2d");
          if (ctx) drawMockFrame(ctx, m.videoId, m.title, t, m.duration);
          if (c.playing) checkBound(t);
        } else {
          const v = videoRef.current;
          t = v?.currentTime ?? 0;
          if (v && !v.paused) checkBound(t);
        }
        if (Math.abs(t - lastShown) > 0.1) { lastShown = t; setTime(t); }
      }
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    const v = videoRef.current;
    const onTime = () => v && checkBound(v.currentTime);
    v?.addEventListener("timeupdate", onTime);
    return () => { cancelAnimationFrame(raf); v?.removeEventListener("timeupdate", onTime); };
  }, [checkBound]);

  const playMoment = useCallback(async (m: PlayerMoment) => {
    momentRef.current = m;
    setMoment(m);
    boundRef.current = m.end;
    setStatus("loading");
    pauseMedia();
    if (m.url.startsWith("mock-media-broken")) { boundRef.current = null; setStatus("error"); return; }
    if (isMock(m)) {
      clock.current = { time: m.start, playing: true, last: performance.now() };
      setStatus("playing");
      return;
    }
    const v = videoRef.current;
    if (!v) return;
    try {
      if (v.getAttribute("src") !== m.url) { v.src = m.url; }
      await waitForMetadata(v);
      v.currentTime = m.start;
      await v.play();
      if (momentRef.current?.key !== m.key) return;
      setStatus("playing");
      watchWithFrameCallback(v);
    } catch {
      if (momentRef.current?.key === m.key) { boundRef.current = null; setStatus("error"); }
    }
  }, [pauseMedia, watchWithFrameCallback]);

  const resume = useCallback(async (next: PlayerStatus) => {
    boundRef.current = null;
    const m = momentRef.current;
    if (!m) return;
    if (isMock(m)) {
      clock.current.playing = true;
      clock.current.last = performance.now();
      setStatus(next);
      return;
    }
    try { await videoRef.current?.play(); setStatus(next); } catch { setStatus("error"); }
  }, []);

  const api = useMemo<PlayerApi>(() => ({
    moment, status, time, videoRef, canvasRef, containerRef,
    playMoment: (m) => void playMoment(m),
    continuePlaying: () => void resume("continuing"),
    togglePlay: () => {
      if (status === "playing" || status === "continuing") { boundRef.current = null; pauseMedia(); setStatus("paused"); }
      else void resume("continuing");
    },
    seek: (t) => {
      boundRef.current = null;
      if (isMock(momentRef.current)) clock.current.time = t;
      else if (videoRef.current) videoRef.current.currentTime = t;
      setTime(t);
      if (status === "stopped") setStatus("paused");
    },
    openFull: () => {
      boundRef.current = null;
      setStatus("paused");
      containerRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
      containerRef.current?.querySelector<HTMLButtonElement>("[data-player-toggle]")?.focus({ preventScroll: true });
    },
    reset: () => { pauseMedia(); momentRef.current = null; boundRef.current = null; setMoment(null); setStatus("idle"); },
  }), [moment, status, time, playMoment, resume, pauseMedia]);

  return <Ctx.Provider value={api}>{children}</Ctx.Provider>;
}

/** The one shared player on the page. */
export function SharedPlayer() {
  const { moment, status, time, videoRef, canvasRef, containerRef, togglePlay, seek } = usePlayer();
  const mock = isMock(moment);
  const playing = status === "playing" || status === "continuing";
  const statusText: Record<PlayerStatus, string> = {
    idle: "", loading: "Loading…", playing: "Playing moment", stopped: "Moment finished",
    continuing: "Playing", paused: "Paused", error: "Video unavailable",
  };

  return (
    <div ref={containerRef} className="overflow-hidden rounded-xl border border-border bg-card shadow-sm">
      <div className={moment ? "relative aspect-video w-full bg-surface" : "relative h-[120px] w-full bg-surface"}>
        <video ref={videoRef} preload="metadata" playsInline className={mock || !moment || status === "error" ? "hidden" : "h-full w-full bg-background object-contain"} />
        <canvas ref={canvasRef} width={960} height={540} className={mock && status !== "error" ? "h-full w-full" : "hidden"} />
        {!moment && (
          <div className="absolute inset-0 flex flex-col items-center justify-center gap-2 text-muted-foreground">
            <Play className="h-8 w-8 opacity-50" aria-hidden />
            <p className="text-sm">Press Play on a result to watch that moment here.</p>
          </div>
        )}
        {moment && status === "error" && (
          <div className="absolute inset-0">
            {moment.poster && <img src={moment.poster} alt="" className="h-full w-full object-cover opacity-50" />}
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-background/60 p-6 text-center">
              <VideoOff className="h-7 w-7 text-muted-foreground" aria-hidden />
              <p className="text-sm font-medium">The video couldn't be loaded.</p>
              <p className="font-mono text-sm tabular-nums text-muted-foreground">{fmtTime(moment.start)} to {fmtTime(moment.end)}</p>
              {moment.externalUrl && (
                <a href={moment.externalUrl} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1.5 rounded-md text-sm font-medium text-primary underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-ring">
                  Open video at {fmtTime(moment.start)} <ExternalLink className="h-3.5 w-3.5" aria-hidden />
                </a>
              )}
            </div>
          </div>
        )}
      </div>
      {moment && status !== "error" && (
        <div className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-3 border-t border-border px-3 py-2">
          <Button data-player-toggle size="icon" variant="ghost" onClick={togglePlay} aria-label={playing ? "Pause" : "Play"}>
            {playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
          </Button>
          <input
            type="range" min={0} max={moment.duration} step={0.1} value={Math.min(time, moment.duration)}
            onChange={(e) => seek(Number(e.target.value))}
            aria-label="Seek" className="w-full accent-primary"
          />
          <span className="font-mono text-xs tabular-nums text-muted-foreground">{fmtTime(time)} / {fmtTime(moment.duration)}</span>
          <p className="col-span-3 truncate text-xs text-muted-foreground">
            <span className="text-foreground">{statusText[status]}</span> · {moment.label} · {moment.title}
          </p>
        </div>
      )}
    </div>
  );
}
