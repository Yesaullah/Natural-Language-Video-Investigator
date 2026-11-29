"""Timing measurements and parity of Engine against the frozen LocalSearches path.

Run from the repository root:  python -m app.parity_check
Loads real models offline (several minutes). Writes nothing under index/.
"""
import time

T_START = time.perf_counter()

import json  # noqa: E402
import math  # noqa: E402
import os  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

from app.engine import APP_VECTORS, ROOT, Engine  # noqa: E402
from app.variants import VARIANTS, run_search  # noqa: E402

TOLERANCE = 1e-9


def peak_rss_mb():
    try:
        import psutil  # noqa: F401
        return f"{psutil.Process().memory_info().peak_wset / 2**20:.0f}" if os.name == "nt" else "n/a"
    except ImportError:
        pass
    if os.name != "nt":
        return "n/a"
    try:
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]

        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(Counters), wintypes.DWORD]
        if psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
            return f"{counters.PeakWorkingSetSize / 2**20:.0f}"
    except Exception:
        pass
    return "n/a"


def differences(a, b, path="$"):
    """Yield mismatch descriptions; floats compare within TOLERANCE, everything else exactly."""
    if isinstance(a, dict) and isinstance(b, dict):
        for key in sorted(set(a) | set(b), key=str):
            if key not in a or key not in b:
                yield f"{path}.{key}: key present on one side only"
            else:
                yield from differences(a[key], b[key], f"{path}.{key}")
    elif isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        if len(a) != len(b):
            yield f"{path}: length {len(a)} != {len(b)}"
        for pos, (left, right) in enumerate(zip(a, b)):
            yield from differences(left, right, f"{path}[{pos}]")
    elif isinstance(a, float) or isinstance(b, float):
        try:
            same = (math.isnan(a) and math.isnan(b)) or abs(a - b) <= TOLERANCE
        except TypeError:
            same = False
        if not same:
            yield f"{path}: {a!r} != {b!r}"
    elif a != b:
        yield f"{path}: {a!r} != {b!r}"


def jsonable(value):
    import numpy as np

    if isinstance(value, dict):
        return {k: jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return jsonable(value.tolist())
    return value


class CacheMiss(RuntimeError):
    pass


class NoCorpus:
    """Delegates to the shared encoder but refuses to build sentence vectors (no cache writes)."""

    def __init__(self, encoder):
        self._encoder = encoder

    def __call__(self, text):
        return self._encoder(text)

    def corpus(self, texts):
        raise CacheMiss("frozen sentence-vector cache miss; aborting rather than writing under index/")

    def __getattr__(self, name):
        return getattr(self._encoder, name)


def timed(function, *args):
    start = time.perf_counter()
    value = function(*args)
    return value, (time.perf_counter() - start) * 1000


def measure(engine, timings):
    print("## Timings (MEASURED, 4 torch threads, CPU)\n")
    _, speech_ms = timed(engine.encoders.load_speech)
    _, frame_ms = timed(engine.encoders.load_frame)
    ready_s = time.perf_counter() - T_START
    _, open_ms = timed(lambda: [engine.get(v) for v in engine.entries])
    rows = []
    for vid, entry in engine.entries.items():
        questions = entry["example_questions"][:2]
        for key in VARIANTS:
            first = engine.search(vid, questions[0], key).timings_ms["total"]
            second_new = engine.search(vid, questions[1], key).timings_ms["total"]
            repeat = engine.search(vid, questions[0], key).timings_ms["total"]
            rows.append((vid, key, first, second_new, repeat))
    print("| Stage | Value |\n|---|---|")
    print(f"| process start to encoders constructed + both models loaded (s) | {ready_s:.1f} |")
    print(f"| text model (Qwen) load (s) | {speech_ms / 1000:.1f} |")
    print(f"| frame model (SigLIP) load (s) | {frame_ms / 1000:.1f} |")
    print(f"| open all {len(engine.entries)} videos (s) | {open_ms / 1000:.1f} |")
    print(f"| peak RSS so far (MB) | {peak_rss_mb()} |\n")
    print("Query times in ms. first = first query for that video/variant (includes lazy SentenceSearch and "
          "sentence-vector load for candidate speech); new text = second example question, models warm; "
          "repeat = first question again (query-vector caches hit).\n")
    print("| video | variant | first | new text | repeat |\n|---|---|---:|---:|---:|")
    for vid, key, first, second_new, repeat in rows:
        print(f"| {vid} | {key} | {first:.0f} | {second_new:.0f} | {repeat:.0f} |")
    print()
    timings["rows"] = rows


def parity(engine):
    print("## Parity against frozen LocalSearches (MEASURED)\n")
    from scripts.team_final_dev import LocalSearches, protocol_at, stage_inputs

    out = Path("index/team-final-dev")
    protocol, protocol_hash, _ = protocol_at(out / "protocol.json")
    attestation = stage_inputs(out, protocol_hash)
    searches = LocalSearches(protocol, attestation, out)
    searches.speech_encoder = NoCorpus(engine.encoders.speech)
    searches.frame_model = engine.encoders.frame
    # The extra demo videos are not in the frozen attestation. The same frozen search class runs
    # on their own inputs.json and builds its sentence vectors under index/demo-extra/.
    extra_out = Path("index/demo-extra")
    extra = LocalSearches(protocol, json.loads((extra_out / "inputs.json").read_bytes()), extra_out)
    extra.speech_encoder = engine.encoders.speech
    extra.frame_model = engine.encoders.frame
    repeated = set(attestation["videos"]) & set(extra.videos)
    if repeated:
        raise ValueError(f"video listed twice: {sorted(repeated)}")
    before = set(APP_VECTORS.glob("*.npy")) if APP_VECTORS.exists() else set()
    compared = mismatches = 0
    routes = {}
    for vid, entry in engine.entries.items():
        source = extra if vid in extra.videos else searches
        for question in entry["example_questions"]:
            for key, variant in VARIANTS.items():
                try:
                    # App-side searches and post-processors run on both sides.
                    frozen_result, frozen_audit = run_search(source.open(vid), variant, question)
                except CacheMiss as exc:
                    print(f"ABORT {vid} {key}: {exc}")
                    return 2
                got = engine.search(vid, question, key)
                left = jsonable({"result": got.result.model_dump(), "audit": got.audit})
                right = jsonable({"result": frozen_result.model_dump(), "audit": frozen_audit})
                diffs = list(differences(left, right))
                compared += 1
                routes[(got.result.route, key)] = routes.get((got.result.route, key), 0) + 1
                if diffs:
                    mismatches += 1
                    print(f"MISMATCH {vid} {key} {question!r}")
                    for line in diffs:
                        print("   ", line)
    after = set(APP_VECTORS.glob("*.npy")) if APP_VECTORS.exists() else set()
    print(f"comparisons: {compared} (videos x example questions x variants)")
    print(f"mismatches: {mismatches}")
    print(f"route counts: {sorted(routes.items())}")
    print(f"engine sentence-vector cache writes under app/cache: {len(after - before)}")
    print(f"peak RSS at end (MB): {peak_rss_mb()}")
    return 1 if mismatches else 0


def main():
    os.chdir(ROOT)
    engine = Engine()
    timings = {}
    measure(engine, timings)
    code = parity(engine)
    print(f"exit code: {code}")
    return code


if __name__ == "__main__":
    sys.exit(main())
