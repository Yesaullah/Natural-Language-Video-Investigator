import { useCallback, useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, Moon, RefreshCw, ScanSearch, Sun } from "lucide-react";
import { api, ApiError, USE_MOCK } from "@/api/client";
import { setScenario, type Scenario } from "@/api/mock";
import type { Health, SearchResponse } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { TooltipProvider } from "@/components/ui/tooltip";
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from "@/components/ui/collapsible";
import { DropdownMenu, DropdownMenuContent, DropdownMenuLabel, DropdownMenuRadioGroup, DropdownMenuRadioItem, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { StatusDot, type SystemState } from "./StatusDot";
import { VideoPicker, VideoPickerSkeleton, QuestionChips } from "./VideoPicker";
import { UploadTile } from "./UploadTile";
import { QuestionBox } from "./QuestionBox";
import { ResultCard, ResultCardSkeleton } from "./ResultCard";
import { StateBanner } from "./StateBanner";
import { QueryDiagnostics } from "./DiagnosticsPanel";
import { PlayerProvider, SharedPlayer, usePlayer } from "./Player";
import { DevSwitcher } from "./DevSwitcher";
import { repeatedRanks } from "@/lib/overlap";

type SearchState =
  | { kind: "idle" }
  | { kind: "loading"; query: string }
  | { kind: "done"; data: SearchResponse; id: number }
  | { kind: "error"; error: ApiError; query: string; videoId: string };

const ERROR_COPY: Record<string, { title: string; body: string }> = {
  offline: { title: "Can't reach the search service", body: "The backend isn't responding. Check that it's running and reachable, then retry." },
  engine_not_ready: { title: "The engine is still warming up", body: "Models are loading. Wait a moment and try the search again." },
  unknown_video: { title: "This video isn't in the index", body: "The selected video can't be searched. Pick another video from the list." },
  empty_query: { title: "Type a question first", body: "The question box is empty. Ask something about the video, or pick a suggestion." },
  query_too_long: { title: "That question is too long", body: "Shorten the question to a sentence or two and search again." },
  internal_error: { title: "Something went wrong in the search engine", body: "The search failed unexpectedly. Retrying usually helps." },
};

function systemStateOf(status: string, health: Health | undefined): SystemState {
  if (status === "error") return "offline";
  if (!health) return "checking";
  return health.state === "ready" ? "ready" : health.state === "warming" ? "warming" : "error";
}

function ThemeToggle() {
  const [dark, setDark] = useState(true);
  useEffect(() => { document.documentElement.classList.toggle("dark", dark); }, [dark]);
  return (
    <Button variant="ghost" size="icon" onClick={() => setDark((d) => !d)} aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}>
      {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
    </Button>
  );
}

export function InvestigatorPage() {
  return (
    <TooltipProvider delayDuration={200}>
      <PlayerProvider>
        <Investigator />
      </PlayerProvider>
    </TooltipProvider>
  );
}

function Investigator() {
  const qc = useQueryClient();
  const player = usePlayer();
  const health = useQuery({
    queryKey: ["health"],
    queryFn: ({ signal }) => api.getHealth(signal),
    retry: false,
    refetchInterval: (q) => (q.state.data?.state === "warming" && q.state.status !== "error" ? 700 : 4000),
  });
  const videos = useQuery({ queryKey: ["videos"], queryFn: ({ signal }) => api.getVideos(signal), retry: false });
  const variants = useQuery({ queryKey: ["variants"], queryFn: ({ signal }) => api.getVariants(signal), retry: false });

  const sys = systemStateOf(health.status, health.data);
  const [videoId, setVideoId] = useState<string | null>(null);
  const video = videos.data?.find((v) => v.id === videoId) ?? videos.data?.[0] ?? null;
  const [variantKey, setVariantKey] = useState<string | null>(null);
  const effectiveVariant = variantKey ?? health.data?.default_variant ?? variants.data?.find((v) => v.default)?.key ?? null;
  const variantLabel = variants.data?.find((v) => v.key === effectiveVariant)?.label ?? effectiveVariant ?? "default";

  const [query, setQuery] = useState("");
  const [search, setSearch] = useState<SearchState>({ kind: "idle" });
  const [slow, setSlow] = useState(false);
  const abortRef = useRef<AbortController | null>(null);
  const searchId = useRef(0);

  const runSearch = useCallback(async (vid: string, q: string) => {
    abortRef.current?.abort();
    const ac = new AbortController();
    abortRef.current = ac;
    setSearch({ kind: "loading", query: q });
    setSlow(false);
    try {
      const data = await api.search({ video_id: vid, query: q, ...(effectiveVariant ? { variant: effectiveVariant } : {}) }, ac.signal);
      if (ac.signal.aborted) return;
      searchId.current += 1;
      setSearch({ kind: "done", data, id: searchId.current });
    } catch (e) {
      if (ac.signal.aborted) return;
      const error = e instanceof ApiError ? e : new ApiError("internal_error", String(e), true, 0);
      setSearch({ kind: "error", error, query: q, videoId: vid });
      if (error.code === "offline" || error.code === "engine_not_ready") void qc.invalidateQueries({ queryKey: ["health"] });
    }
  }, [effectiveVariant, qc]);

  useEffect(() => {
    if (search.kind !== "loading") return;
    const t = setTimeout(() => setSlow(true), 15000);
    return () => clearTimeout(t);
  }, [search]);

  const cancel = () => { abortRef.current?.abort(); setSearch({ kind: "idle" }); };
  const searching = search.kind === "loading";
  const canSearch = !!video && sys === "ready" && !searching;

  const submit = (q = query) => {
    if (!video) return;
    setQuery(q);
    void runSearch(video.id, q);
  };

  const selectVideo = (id: string) => {
    if (id === video?.id) return;
    abortRef.current?.abort();
    setVideoId(id);
    setSearch({ kind: "idle" });
    player.reset();
  };

  const retryConnection = () => { void qc.invalidateQueries(); };

  const showUpload = async (id: string) => {
    await qc.invalidateQueries({ queryKey: ["videos"] });
    selectVideo(id);
  };

  const applyScenario = (s: Scenario) => {
    setScenario(s);
    void qc.invalidateQueries();
    player.reset();
    const fallbackQ = query || video?.example_questions[0] || "What happens here?";
    if (s === "warming" || s === "offline" || s === "normal" || s === "video_error") { abortRef.current?.abort(); setSearch({ kind: "idle" }); return; }
    if (s === "no_speech") {
      const q = "What does the mechanic say about the chain?";
      setVideoId("demo-bike"); setQuery(q); void runSearch("demo-bike", q); return;
    }
    if (video) { setQuery(fallbackQ); void runSearch(video.id, fallbackQ); }
  };

  // Short viewports (projectors) keep the top 3 expanded and fold the rest.
  const [shortViewport, setShortViewport] = useState(false);
  useEffect(() => {
    const check = () => setShortViewport(window.innerHeight < 1100);
    check();
    window.addEventListener("resize", check);
    return () => window.removeEventListener("resize", check);
  }, []);

  const liveMessage =
    sys === "offline" ? "Search service offline." :
    sys === "warming" ? "Loading models." :
    searching ? (slow ? "Still working." : "Searching.") :
    search.kind === "done" ? (search.data.results.length ? `Found ${search.data.results.length} moments.` : "No moments found.") :
    search.kind === "error" ? (ERROR_COPY[search.error.code]?.title ?? search.error.message) : sys === "ready" ? "Ready." : "";

  return (
    <div className="min-h-screen">
      <div aria-live="polite" className="sr-only">{liveMessage}</div>
      <header className="sticky top-0 z-20 border-b border-border bg-background/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-[1680px] items-center gap-3 px-6 py-3.5">
          <ScanSearch className="h-5 w-5 text-primary" aria-hidden />
          <h1 className="text-lg font-semibold tracking-tight">Video Investigator</h1>
          <span className="rounded-full border border-primary/30 bg-accent/40 px-2.5 py-0.5 text-[11px] font-medium text-accent-foreground">Development version</span>
          {USE_MOCK && <span className="hidden font-mono text-[11px] text-muted-foreground md:inline">mock data</span>}
          <div className="ml-auto flex items-center gap-2">
            <StatusDot state={sys} />
            <ThemeToggle />
          </div>
        </div>
      </header>

      <main className="mx-auto grid max-w-[1680px] gap-8 px-6 py-8 lg:grid-cols-[320px_minmax(0,1fr)] 2xl:grid-cols-[360px_minmax(0,1fr)]">
        <aside className="space-y-8 lg:sticky lg:top-24 lg:self-start">
          <section aria-labelledby="videos-h">
            <h2 id="videos-h" className="mb-3 text-xs font-semibold uppercase tracking-wider text-muted-foreground">Video</h2>
            {videos.data ? (
              <VideoPicker videos={videos.data} selectedId={video?.id ?? null} onSelect={selectVideo} />
            ) : videos.isError ? (
              <p className="text-sm text-muted-foreground">Videos couldn't be loaded.</p>
            ) : <VideoPickerSkeleton />}
            {health.data && <UploadTile mode={health.data.upload_mode ?? "off"} onReady={(id) => void showUpload(id)} />}
          </section>
          {video && video.example_questions.length > 0 && (
            <section aria-labelledby="try-h">
              <h2 id="try-h" className="mb-3 text-xs font-semibold uppercase tracking-wider text-muted-foreground">Try asking</h2>
              <QuestionChips questions={video.example_questions} onPick={(q) => submit(q)} disabled={!canSearch} />
            </section>
          )}
        </aside>

        <div className="min-w-0 space-y-5">
          <QuestionBox
            value={query}
            onChange={setQuery}
            onSubmit={() => submit()}
            disabled={!canSearch}
            busy={searching}
            placeholder={video ? `Ask about "${video.title}"…` : "Ask a question about the video…"}
          />
          <div className="flex flex-wrap items-center gap-3">
            <span className="rounded-md border border-border bg-surface px-2 py-1 font-mono text-[11px] text-muted-foreground">Retrieval: {variantLabel}</span>
            {variants.data && (
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="ghost" size="sm" className="h-7 text-xs text-muted-foreground">Developer <ChevronDown className="h-3 w-3" /></Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="start" className="w-72">
                  <DropdownMenuLabel>Retrieval variant</DropdownMenuLabel>
                  <DropdownMenuSeparator />
                  <DropdownMenuRadioGroup value={effectiveVariant ?? ""} onValueChange={setVariantKey}>
                    {variants.data.map((v) => (
                      <DropdownMenuRadioItem key={v.key} value={v.key} className="flex-col items-start">
                        <span>{v.label}{v.default ? " (default)" : ""}</span>
                        <span className="text-xs text-muted-foreground">{v.description}</span>
                      </DropdownMenuRadioItem>
                    ))}
                  </DropdownMenuRadioGroup>
                </DropdownMenuContent>
              </DropdownMenu>
            )}
          </div>

          <SharedPlayer />

          <section aria-label="Results" className="space-y-4">
            {sys === "offline" ? (
              <StateBanner tone="offline" title="The search service is offline" action={<Button variant="outline" onClick={retryConnection}><RefreshCw className="h-4 w-4" /> Retry</Button>}>
                The app couldn't reach the backend. Make sure the API server is running and reachable from this computer, then press Retry. The status light turns green when it's back.
              </StateBanner>
            ) : sys === "warming" || sys === "checking" ? (
              <WarmingPanel health={health.data} />
            ) : (
              <Results
                search={search}
                slow={slow}
                onCancel={cancel}
                onRetry={() => search.kind === "error" && void runSearch(search.videoId, search.query)}
                onPick={(q) => submit(q)}
                examples={video?.example_questions ?? []}
                video={video}
                foldExtra={shortViewport}
              />
            )}
          </section>

          <DevSwitcher onApply={applyScenario} />
        </div>
      </main>
    </div>
  );
}

function WarmingPanel({ health }: { health: Health | undefined }) {
  const steps = health?.steps ?? [];
  const done = steps.filter((s) => s.done).length;
  const pct = steps.length ? (done / steps.length) * 100 : 0;
  return (
    <>
      <div className="rounded-xl border border-border bg-card p-5" role="status">
        <div className="flex items-baseline justify-between gap-4">
          <p className="font-medium">Loading models (first start can take a minute)</p>
          {health?.eta_s != null && <span className="font-mono text-xs tabular-nums text-muted-foreground">about {health.eta_s} s left</span>}
        </div>
        <Progress value={pct} className="mt-4 h-1.5" aria-label="Warm-up progress" />
        <ol className="mt-4 grid gap-2 sm:grid-cols-2">
          {steps.map((s) => (
            <li key={s.name} className="flex items-center gap-2 text-sm">
              <span className={s.done ? "h-2 w-2 rounded-full bg-strong" : "h-2 w-2 rounded-full bg-muted-foreground/40"} aria-hidden />
              <span className={s.done ? "" : "text-muted-foreground"}>{s.name}</span>
              <span className="sr-only">{s.done ? "done" : "pending"}</span>
            </li>
          ))}
        </ol>
      </div>
      <ResultCardSkeleton />
      <ResultCardSkeleton />
    </>
  );
}

function Results({ search, slow, onCancel, onRetry, onPick, examples, video, foldExtra }: {
  search: SearchState; slow: boolean; onCancel: () => void; onRetry: () => void; onPick: (q: string) => void;
  examples: string[]; video: import("@/api/types").VideoInfo | null; foldExtra: boolean;
}) {
  if (search.kind === "idle") {
    return <p className="py-10 text-center text-sm text-muted-foreground">Ask a question, or pick one of the suggestions, to find matching moments.</p>;
  }
  if (search.kind === "loading") {
    return (
      <>
        {slow && (
          <StateBanner tone="info" title="Still working..." action={<Button variant="outline" onClick={onCancel}>Cancel</Button>}>
            This search is taking longer than usual.
          </StateBanner>
        )}
        {[0, 1, 2].map((i) => <ResultCardSkeleton key={i} />)}
      </>
    );
  }
  if (search.kind === "error") {
    const copy = ERROR_COPY[search.error.code] ?? { title: "Search failed", body: search.error.message };
    return (
      <StateBanner
        tone={search.error.code === "offline" ? "offline" : "error"}
        title={copy.title}
        action={search.error.retryable ? <Button variant="outline" onClick={onRetry}><RefreshCw className="h-4 w-4" /> Retry</Button> : undefined}
      >
<span title={search.error.code}>{copy.body}</span>
      </StateBanner>
    );
  }
  const { data } = search;
  const routeNote = data.route.note;
  const head = foldExtra ? data.results.slice(0, 3) : data.results;
  const rest = foldExtra ? data.results.slice(3) : [];
  const queryKey = `${search.id}:${data.query}`;
  const repeats = repeatedRanks(data.results);
  return (
    <>
      {(routeNote || data.notice) && (
        <StateBanner tone="warning" title={routeNote ?? data.notice ?? ""}>
          {routeNote && data.notice && data.notice !== routeNote ? data.notice : null}
        </StateBanner>
      )}
      {data.results.length === 0 ? (
        <div className="rounded-xl border border-border bg-card p-6">
          <p className="font-medium">{data.empty_reason ?? "No moment found."}</p>
          <p className="mt-1 text-sm text-muted-foreground">Try rephrasing, or ask one of these:</p>
          <div className="mt-4"><QuestionChips questions={examples} onPick={onPick} /></div>
        </div>
      ) : video && (
        <>
          {head.map((r, i) => <ResultCard key={`${queryKey}-${r.rank}`} result={r} video={video} queryKey={queryKey} index={i} repeats={repeats[i] ?? null} />)}
          {rest.length > 0 && (
            <Collapsible className="space-y-4">
              <CollapsibleTrigger asChild>
                <Button variant="outline" className="group w-full">
                  More moments ({rest.length}) <ChevronDown className="h-4 w-4 transition-transform group-data-[state=open]:rotate-180" />
                </Button>
              </CollapsibleTrigger>
              <CollapsibleContent className="space-y-4">
                {rest.map((r, i) => <ResultCard key={`${queryKey}-${r.rank}`} result={r} video={video} queryKey={queryKey} index={i} repeats={repeats[head.length + i] ?? null} />)}
              </CollapsibleContent>
            </Collapsible>
          )}
          <p className="text-xs text-muted-foreground">Match strength is a development heuristic, not calibrated.</p>
        </>
      )}
      <QueryDiagnostics data={data} />
    </>
  );
}
