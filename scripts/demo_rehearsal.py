"""Rehearse the demo's example questions on every variant against a running local server.

Run from the repository root while run_demo.ps1 (without uploads) is READY:
  python -B -m scripts.demo_rehearsal --out results/demo-rehearsal/rehearsal-2026-11-29 \
      --previous results/demo-rehearsal/rehearsal-2026-11-27.json
Checks latency, structure, anomalies, failure behaviours and the rules each variant promises.
Answer correctness is NOT checked. No labels or evaluation queries are read.
"""
import argparse
import json
import statistics
import time
import urllib.error
import urllib.request
from collections import Counter
from pathlib import Path

from app.build_catalog import ALLOW, EXTRA
from app.dto import UNCERTAIN_NOTE
from app.variants import COMPACT_OVERLAP
from vi.search.release import SPEECH, VISUAL

LOCAL = ("http://127.0.0.1:", "http://localhost:")
ORDER = ["candidate", "baseline", "candidate-compact", "candidate-complete", "candidate-both"]
PROMOTED_TEXT = "Shown first because"
LONG_WINDOW_S = 40


def overlap_share(a, b):
    """Overlap as a share of the shorter of two result windows."""
    shorter = min(a["end_s"] - a["start_s"], b["end_s"] - b["start_s"])
    overlap = min(a["end_s"], b["end_s"]) - max(a["start_s"], b["start_s"])
    return max(0.0, overlap) / shorter if shorter > 0 else 0.0


def repeated_ranks(results):
    """The UI's rule (ui/src/lib/overlap.ts): the higher kept rank each result nearly repeats."""
    kept, output = [], []
    for result in results:
        earlier = next((k for k in kept if overlap_share(result, k) > COMPACT_OVERLAP), None)
        if earlier is None:
            kept.append(result)
        output.append(None if earlier is None else earlier["rank"])
    return output


def span(result):
    return result["start_s"], result["end_s"]


def anomalies(status, response):
    if status != 200:
        return [f"http {status}"]
    results = response["results"]
    if not results:
        return ["zero results"]
    found = []
    if all(r["band"] == "weak" for r in results):
        found.append("all weak/low")
    if any(r["duration_s"] > LONG_WINDOW_S for r in results):
        found.append("window >40s")
    if response["took_ms"] > 8000:
        found.append("took >8s")
    found += [f"overlap>80% ranks {a['rank']}/{b['rank']}" for i, a in enumerate(results)
              for b in results[i + 1:] if overlap_share(a, b) > COMPACT_OVERLAP]
    return found


def record(video, question, variant, phase, status, wall_ms, response, frames_ok):
    results = response.get("results", []) if status == 200 else []
    shares = [overlap_share(a, b) for i, a in enumerate(results) for b in results[i + 1:]]
    return {
        "video": video, "question": question, "variant": variant, "phase": phase, "status": status,
        "wall_ms": wall_ms, "response": response, "anomalies": anomalies(status, response),
        "took_ms": response.get("took_ms") and round(response["took_ms"]), "n": len(results),
        "route": response.get("route"), "notice": response.get("notice"),
        "bands": [r["band"] for r in results], "frame_urls_ok": frames_ok,
        "fields": {name: sum(bool(r.get(key)) for r in results) for name, key in
                   (("transcript", "transcript"), ("captions", "captions"), ("frame", "frame"))},
        "top": [results[0]["start_s"], results[0]["end_s"], results[0]["duration_s"]] if results else None,
        "max_overlap": round(max(shares), 3) if shares else 0,
    }


def check_compact(candidate, compact):
    problems = []
    if any(r is not None for r in repeated_ranks(compact)):
        problems.append("a pair still overlaps by more than 80%")
    expected = [span(r) for r, again in zip(candidate, repeated_ranks(candidate)) if again is None]
    if [span(r) for r in compact] != expected:
        problems.append("differs from the candidate minus the results the UI marks as repeats")
    return problems


def check_complete(candidate, complete):
    problems = []
    if sorted(map(span, candidate)) != sorted(map(span, complete)):
        problems.append("windows differ from the candidate")
    if not candidate or not complete:
        return problems
    first, top = candidate[0], complete[0]
    if not (top["start_s"] <= first["start_s"] and top["end_s"] >= first["end_s"]):
        problems.append("rank 1 does not contain the candidate's rank 1")
    moved = span(top) != span(first)
    if (PROMOTED_TEXT in top["why"]) != moved:
        problems.append("promotion note does not match whether a window moved")
    if any(PROMOTED_TEXT in r["why"] for r in complete[1:]):
        problems.append("promotion note below rank 1")
    return problems


def expects_both(question, video):
    return bool(video["has_speech"] and video["has_frames"]
                and not SPEECH.search(question) and not VISUAL.search(question))


def check_both(candidate, both, expected):
    noted = both["route"]["note"] == UNCERTAIN_NOTE
    problems = []
    if noted != expected:
        problems.append("uncertain-route note does not match the question's cues")
    if expected and both["route"]["used"] != "mixed":
        problems.append("uncertain question was not searched both ways")
    if not expected and [span(r) for r in both["results"]] != [span(r) for r in candidate["results"]]:
        problems.append("a question with a cue changed windows")
    return problems


def stable(response):
    return {k: v for k, v in response.items() if k not in ("took_ms", "timings_ms")}


def request(url, method="GET", body=None, headers=None):
    data = None if body is None else json.dumps(body).encode()
    headers = {**({"Content-Type": "application/json"} if data else {}), **(headers or {})}
    call = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(call, timeout=120) as reply:
            return reply.status, dict(reply.headers), reply.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read()


def search(base, video, question, variant):
    started = time.perf_counter()
    status, _, body = request(f"{base}/api/search", "POST",
                              {"video_id": video, "query": question, "variant": variant})
    return status, round((time.perf_counter() - started) * 1000), json.loads(body)


def failure_checks(base, video):
    def ask(**changes):
        body = {"video_id": video, "query": "When is a hand shown?", "variant": "candidate", **changes}
        return request(f"{base}/api/search", "POST", body)

    media = f"{base}/api/media/{video}"
    cases = [
        ("unknown video", 404, ask(video_id="nope")),
        ("unknown variant", 400, ask(variant="nope")),
        ("empty query", 422, ask(query="")),
        ("blank query", 422, ask(query="   ")),
        ("501 characters", 422, ask(query="a" * 501)),
        ("500 characters", 200, ask(query="a" * 500)),
        ("media range", 206, request(media, headers={"Range": "bytes=0-1023"})),
        ("range past the end", 416, request(media, headers={"Range": "bytes=9999999999-"})),
        ("media head", 200, request(media, "HEAD")),
        ("upload while off", 403, request(f"{base}/api/uploads", "POST", {})),
        ("upload status while off", 403, request(f"{base}/api/uploads/upload-000000000000")),
        ("unknown API path", 404, request(f"{base}/api/nope")),
    ]
    return [{"check": name, "expected": want, "got": reply[0]} for name, want, reply in cases]


def wait_for_health(base, seconds):
    """Health once the server answers and stops loading, or the last answer at the deadline."""
    deadline = time.monotonic() + seconds
    while True:
        try:
            health = json.loads(request(f"{base}/api/health")[2])
        except OSError:
            health = {"state": "unreachable", "upload_mode": None}
        if health["state"] not in ("unreachable", "warming") or time.monotonic() >= deadline:
            return health
        time.sleep(2)


def run(base, wait_s=0):
    started = time.monotonic()
    health = wait_for_health(base, wait_s)
    print(f"server {health['state']} after {time.monotonic() - started:.0f} s of waiting", flush=True)
    if health["state"] != "ready" or health["upload_mode"] != "off":
        raise SystemExit(f"Start the demo without uploads and wait for READY: {health}")
    videos = {v["id"]: v for v in json.loads(request(f"{base}/api/videos")[2])}
    offered = [v["key"] for v in json.loads(request(f"{base}/api/variants")[2])]
    if offered != ORDER:
        raise SystemExit(f"Server variants {offered} differ from the rehearsal list {ORDER}")
    questions = [(vid, q) for vid in ALLOW + EXTRA for q in videos[vid]["example_questions"]]
    frames, records = {}, []

    def frames_ok(response):
        ok = True
        for result in response.get("results", []):
            url = (result.get("frame") or {}).get("url")
            if url:
                if url not in frames:
                    status, headers, _ = request(base + url)
                    kind = {k.lower(): v for k, v in headers.items()}.get("content-type", "")
                    frames[url] = status == 200 and kind.startswith("image/jpeg")
                ok = ok and frames[url]
        return ok

    for variant, phase in [(v, "cold" if v in ORDER[:2] else "first") for v in ORDER] + [("candidate", "warm")]:
        for vid, question in questions:
            status, wall, response = search(base, vid, question, variant)
            records.append(record(vid, question, variant, phase, status, wall, response, frames_ok(response)))
        print(f"{variant} {phase}: {len(questions)} questions done", flush=True)
    return records, failure_checks(base, ALLOW[0]), videos, len(frames)


def variant_checks(records, videos):
    by_key = {(r["video"], r["question"], r["variant"]): r for r in records if r["phase"] != "warm"}
    problems, counts = [], Counter()
    for (vid, question, variant), row in by_key.items():
        base = by_key[vid, question, "candidate"]
        if variant in ("candidate", "baseline") or row["status"] != 200 or base["status"] != 200:
            continue
        mine, theirs = row["response"], base["response"]
        if variant == "candidate-compact":
            found = check_compact(theirs["results"], mine["results"])
            counts["compact: queries with results removed"] += len(mine["results"]) < len(theirs["results"])
        elif variant == "candidate-complete":
            found = check_complete(theirs["results"], mine["results"])
            counts["complete: queries with a new rank 1"] += row["top"] != base["top"]
        else:
            expected = expects_both(question, videos[vid])
            found = check_both(theirs, mine, expected)
            counts["both: uncertain questions"] += expected
            counts["both: uncertain questions with a new rank 1"] += expected and row["top"] != base["top"]
        problems += [{"video": vid, "question": question, "variant": variant, "problem": p} for p in found]
    return problems, dict(counts)


def compare_previous(records, previous):
    old = {(r["video"], r["question"], r["variant"]): r["response"] for r in previous if r["phase"] == "cold"}
    new = {(r["video"], r["question"], r["variant"]): r["response"] for r in records if r["phase"] == "cold"}
    shared = sorted(old.keys() & new.keys())
    return len(shared), [list(key) for key in shared if stable(old[key]) != stable(new[key])]


def summary(records, ids):
    rows = []
    for variant, phase in dict.fromkeys((r["variant"], r["phase"]) for r in records):
        group = [r for r in records if (r["variant"], r["phase"]) == (variant, phase) and r["video"] in ids]
        took = [r["took_ms"] for r in group if r["status"] == 200]
        bands = Counter(r["bands"][0] for r in group if r["bands"])
        routes = Counter(r["route"]["used"] for r in group if r["route"])
        rows.append(
            f"| {variant} | {phase} | {len(group)} | {sum(r['status'] != 200 for r in group)} | "
            f"{sum(r['n'] == 0 for r in group)} | {min(took)}/{statistics.median(took):g}/{max(took)} | "
            f"{bands['strong']}/{bands['possible']}/{bands['weak']} | {dict(sorted(routes.items()))} | "
            f"{sum('all weak/low' in r['anomalies'] for r in group)} | "
            f"{sum(sum(a.startswith('overlap') for a in r['anomalies']) for r in group)} | "
            f"{sum('window >40s' in r['anomalies'] for r in group)} | "
            f"{sum(not r['frame_urls_ok'] for r in group)} |")
    head = ("| variant | phase | n | errors | empty | took_ms min/med/max | rank 1 strong/possible/weak | "
            "route used | all weak | overlapping pairs | window >40s | bad frames |\n" + "|---" * 12 + "|")
    return head + "\n" + "\n".join(rows)


def report(records, failures, videos, frame_count, previous_name, comparison):
    problems, counts = variant_checks(records, videos)
    lines = [
        "# Demo rehearsal", "",
        "Answer correctness is NOT checked (no labels used, footage not compared). Development videos only. "
        "Only the candidate and baseline first passes are labelled cold; later variants reuse query encodings.",
        "", "## The 30 rehearsal questions (six original videos)", "", summary(records, ALLOW),
        "", "## The 20 questions of the four added demo videos", "", summary(records, EXTRA),
        "", "## Variant rules", "",
        *[f"- {name}: {value}" for name, value in counts.items()],
        f"- rule violations: {len(problems)}",
        *[f"  - {p['variant']} | {p['video']} | {p['question']} | {p['problem']}" for p in problems],
        "", "## Failure behaviours", "", "| check | expected | got |", "|---|---|---|",
        *[f"| {f['check']} | {f['expected']} | {f['got']} |" for f in failures],
        "", f"Distinct frame URLs checked: {frame_count}.",
    ]
    if comparison:
        shared, changed = comparison
        lines += ["", f"## Against {previous_name}", "",
                  f"{shared} candidate and baseline responses compared (timings excluded); "
                  f"{len(changed)} differ.", *[f"- {' | '.join(key)}" for key in changed]]
    lines += ["", "## Candidate rank 1 per question", "",
              "| video | question | route | window (s) | band | anomalies |", "|---|---|---|---|---|---|"]
    lines += [f"| {r['video']} | {r['question']} | {r['route']['requested']}>{r['route']['used']} | "
              f"{r['top'][0]:.1f}-{r['top'][1]:.1f} | {r['bands'][0]} | {'; '.join(r['anomalies'])} |"
              for r in records if r["variant"] == "candidate" and r["phase"] == "cold" and r["n"]]
    return "\n".join(lines) + "\n", problems


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--out", required=True, help="output path without a suffix")
    parser.add_argument("--previous", help="an earlier rehearsal JSON to compare with")
    parser.add_argument("--wait", type=int, default=0, help="seconds to wait for READY")
    args = parser.parse_args(argv)
    base = args.url.rstrip("/")
    if not base.startswith(LOCAL):
        parser.error("only a server on this computer")
    json_path, md_path = Path(f"{args.out}.json"), Path(f"{args.out}.md")
    if json_path.exists() or md_path.exists():
        parser.error("output already exists; choose a new name")
    records, failures, videos, frame_count = run(base, args.wait)
    comparison = previous_name = None
    if args.previous:
        previous_name = Path(args.previous).name
        comparison = compare_previous(records, json.loads(Path(args.previous).read_bytes()))
    text, problems = report(records, failures, videos, frame_count, previous_name, comparison)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(records, indent=1), encoding="utf-8")
    md_path.write_text(text, encoding="utf-8")
    bad = [f for f in failures if f["got"] != f["expected"]]
    errors = sum(r["status"] != 200 for r in records)
    print(f"{len(records)} searches, {errors} errors, {len(problems)} rule violations, "
          f"{len(bad)} failure checks off" + (f", {len(comparison[1])}/{comparison[0]} changed" if comparison else ""))
    print(f"wrote {json_path} and {md_path}")
    return 1 if errors or problems or bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
