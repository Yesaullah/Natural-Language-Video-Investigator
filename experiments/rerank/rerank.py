"""Reranker attempt 1: reorder the candidate's saved spoken top five on the dev questions.

The rule, the model and the success criterion are in EXPERIMENTS.md, "Reranker attempt 1",
written before any scoring. Run from the repository root:

    python -B -m experiments.rerank.rerank fetch
    python -B -m experiments.rerank.rerank score results/rerank-attempt1

`fetch` downloads the six pinned model files and needs the maintainer's approval first.
`score` runs offline on this laptop and refuses to write over an earlier result.
This folder is outside vi/, scripts/ and app/, so the freeze record still applies.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path
import platform
import time

from scripts.dev_arm_report import RUN, THRESHOLD, compare, require, saved_rows, summarize, windows
from scripts.team_final_dev import labels_for
from vi.eval.transcript_eval import key_for

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "index" / "pilot-model-cache" / "hub"
LABELS = ROOT / "data" / "tl" / "queries_dev.jsonl"

ARM = "candidate-rerank"
MODEL = "cross-encoder/ms-marco-MiniLM-L6-v2"
REVISION = "233902d25c440f23af6f7d6e94d2946bac0bee0a"
FILES = ("config.json", "model.safetensors", "special_tokens_map.json",
         "tokenizer.json", "tokenizer_config.json", "vocab.txt")
WEIGHTS_SHA256 = "821d1aa69520101d6e0737f78a042ae25b19e5cb9160701909d10434f4aeb0ae"
PREDICTIONS_SHA256 = "8ef076f1abbd533d57ec0aa516654f65c0ae4bb7a76ab546ce8969e90c414126"
LABELS_SHA256 = "788255199bfe45da8a45da0317a9f8eba9a1bc3e5db52cdd378924d6f70d535a"
MAX_TOKENS = 512


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def passages(row):
    """The reranker's passages for a spoken row, after checking audit and windows line up."""
    found, ranked = row["result"].results, row["audit"]["ranked"]
    require(len(ranked) == len(found), "Audit and results differ in length")
    texts = []
    for window, entry in zip(found, ranked):
        start, end = entry["playback_bounds_s"]
        require(entry["modality"] == "transcript", "A spoken row holds a window that is not speech")
        require(math.isclose(start, window.start_s, abs_tol=1e-6)
                and math.isclose(end, window.end_s, abs_tol=1e-6),
                "Audit and results are in a different order")
        text = " ".join(window.evidence.transcript).strip()
        require(text, "A spoken window has no transcript text")
        texts.append(text)
    return texts


def reorder(row, query, score):
    """Sort one saved spoken row by reranker score; ties keep the candidate's order.

    Rows on other routes are returned as they are, without calling the scorer. The result's
    confidence, abstention, route and set of windows stay the candidate's.
    """
    result = row["result"]
    if result.route != "spoken" or not result.results:
        return row
    texts = passages(row)
    scores = [float(value) for value in score(query, texts)]
    require(len(scores) == len(texts) and all(map(math.isfinite, scores)),
            "The scorer must return one finite score for each window")
    order = sorted(range(len(scores)), key=lambda i: (-scores[i], i))
    return {
        "result": result.model_copy(update={"results": [result.results[i] for i in order]}),
        "audit": {**row["audit"],
                  "ranked": [row["audit"]["ranked"][i] for i in order],
                  "rerank": {"order": order, "scores": scores}},
    }


def verdict(summaries, paired):
    """Apply the registered criterion (a) and report the release localization gate."""
    against, release = paired["candidate"], paired["baseline"]
    more = summaries[ARM]["rank_one_hits"] > summaries["candidate"]["rank_one_hits"]
    return {
        "criterion_a_more_hits_and_none_lost": more and not against["lost"],
        "criterion_b_completeness": "not reviewed",
        "release_localization_gate_against_baseline": bool(release["gained"]) and not release["lost"],
        "held_out_system": "baseline, unchanged by this attempt",
    }


def evaluate(labels, candidate, baseline, score):
    """Return the report body and the reranked rows for the given labels and saved rows."""
    reranked, seconds = {}, {}
    for q in labels:
        key = key_for(q)
        started = time.perf_counter()
        reranked[key] = reorder(candidate[key], q.query, score)
        if reranked[key] is not candidate[key]:
            seconds[f"{q.video_id} {q.qid}"] = time.perf_counter() - started
    arms = {"baseline": baseline, "candidate": candidate, ARM: reranked}
    summaries = {name: summarize(labels, rows) for name, rows in arms.items()}
    table, paired = compare(labels, arms, ARM)
    require(summaries[ARM]["top_five_hits"] == summaries["candidate"]["top_five_hits"],
            "Reordering changed the top-five hits")
    for key, row in reranked.items():
        old, new = candidate[key]["result"], row["result"]
        require((old.confidence, old.abstained, old.route) == (new.confidence, new.abstained, new.route)
                and sorted(windows(candidate[key])) == sorted(windows(row)),
                f"Reordering changed more than the order: {key}")
    body = {
        "public_threshold": THRESHOLD,
        "summaries": summaries,
        "paired": paired,
        "verdict": verdict(summaries, paired),
        "spoken_rows_reranked": len(seconds),
        "changed_first_window": [f"{r['video_id']} {r['qid']}" for r in table
                                 if r["changed_from_candidate"]],
        "rerank_seconds": seconds,
        "rows": table,
    }
    return body, reranked


def fetch():
    """Download the pinned files into the project's model cache, sending no access token."""
    from huggingface_hub import hf_hub_download

    for name in FILES:
        hf_hub_download(MODEL, name, revision=REVISION, cache_dir=CACHE, token=False)
    folder = snapshot()
    print(f"Downloaded and verified {len(FILES)} files in {folder}")


def snapshot():
    """Return the local folder of the pinned files, verifying the weights."""
    from huggingface_hub import hf_hub_download

    paths = [Path(hf_hub_download(MODEL, name, revision=REVISION, cache_dir=CACHE,
                                  local_files_only=True)) for name in FILES]
    require(len({path.parent for path in paths}) == 1, "Model files are not in one snapshot folder")
    require(sha256(paths[FILES.index("model.safetensors")]) == WEIGHTS_SHA256,
            "Model weights differ from the pinned SHA-256")
    return paths[0].parent


def load_scorer():
    """Load the pinned model on the CPU. Returns (score function, provenance, truncation counter)."""
    import torch
    import transformers
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    started = time.perf_counter()
    folder = snapshot()
    tokenizer = AutoTokenizer.from_pretrained(folder, local_files_only=True)
    model = AutoModelForSequenceClassification.from_pretrained(
        folder, local_files_only=True, use_safetensors=True, dtype=torch.float32)
    model.eval()
    counted = {"pairs": 0, "truncated_pairs": 0}

    def score(query, texts):
        queries = [query] * len(texts)
        counted["pairs"] += len(texts)
        counted["truncated_pairs"] += sum(
            len(ids) > MAX_TOKENS for ids in tokenizer(queries, texts, truncation=False)["input_ids"])
        batch = tokenizer(queries, texts, padding=True, truncation=True, max_length=MAX_TOKENS,
                          return_tensors="pt")
        with torch.inference_mode():
            logits = model(**batch).logits
        require(tuple(logits.shape) == (len(texts), 1), "The model must give one logit per pair")
        return logits[:, 0].tolist()

    provenance = {
        "model": MODEL, "revision": REVISION, "weights_sha256": WEIGHTS_SHA256,
        "max_tokens": MAX_TOKENS, "dtype": "float32", "device": "cpu",
        "torch": torch.__version__, "transformers": transformers.__version__,
        "python": platform.python_version(), "torch_threads": torch.get_num_threads(),
        "load_seconds": time.perf_counter() - started,
    }
    return score, provenance, counted


def run(output):
    output = Path(output)
    require(not output.exists(), f"{output} already exists; the attempt is scored once")
    predictions = RUN / "candidate-predictions.json"
    require(sha256(predictions) == PREDICTIONS_SHA256, "Saved candidate predictions changed")
    require(sha256(LABELS) == LABELS_SHA256, "Dev labels changed")
    labels = labels_for(json.loads((RUN / "inputs.json").read_bytes()))
    candidate, baseline = saved_rows("candidate"), saved_rows("baseline")
    score, provenance, counted = load_scorer()
    body, reranked = evaluate(labels, candidate, baseline, score)
    report = {
        "system": ARM,
        "attempt": 1,
        "provenance": {**provenance, "candidate_predictions_sha256": PREDICTIONS_SHA256,
                       "dev_labels_sha256": LABELS_SHA256, "script_sha256": sha256(__file__)},
        "tokenized": counted,
        **body,
    }
    saved = {"system": ARM, "predictions": [
        {"key": list(key), "result": row["result"].model_dump(mode="json"), "audit": row["audit"]}
        for key, row in reranked.items()]}
    output.mkdir(parents=True)
    for name, content in (("report.json", report), ("predictions.json", saved)):
        (output / name).write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in
                      ("summaries", "paired", "verdict", "changed_first_window", "tokenized")},
                     indent=2))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("fetch", help="download the pinned model files")
    commands.add_parser("score", help="rerank the saved dev rows once").add_argument("output")
    args = parser.parse_args(argv)
    if args.command == "fetch":
        fetch()
    else:
        run(args.output)


if __name__ == "__main__":
    main()
