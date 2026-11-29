"""Compare a new demo variant with the saved baseline and candidate on the 32 dev rows.

Run from the repository root:
  python -m scripts.dev_arm_report <variant> <output directory> [--engine] [--saved]

--saved   builds the new arm by applying the variant's post-processor to the saved candidate rows.
--engine  runs the 32 dev queries through app.engine (loads models), checks that the engine's
          candidate windows match the saved candidate, and uses the engine's rows for the arm.
          With both flags, the two ways of building the arm must give the same windows.
Saved predictions, labels and the calibration report are only read. Outputs are new files.
"""
import argparse
import json
from pathlib import Path
from statistics import mean, median

from scripts.team_final_dev import labels_for, top_iou
from vi.eval.transcript_eval import key_for
from vi.schema import SearchResult
from vi.transcript_pilot import file_sha256

RUN = Path("index/team-final-dev")
CALIBRATION = Path("index/public-calibration/ytcommentqa/calibration.json")
THRESHOLD = 0.9908270025851997  # public pilot value for both saved systems
CUTOFF = 0.5
WINDOW_TOLERANCE_S = 1e-6


def require(condition, message):
    if not condition:
        raise ValueError(message)


def windows(row):
    return [(w.start_s, w.end_s) for w in row["result"].results]


def same_windows(first, second):
    return len(first) == len(second) and all(
        abs(a - c) <= WINDOW_TOLERANCE_S and abs(b - d) <= WINDOW_TOLERANCE_S
        for (a, b), (c, d) in zip(first, second))


def saved_rows(name):
    report = json.loads((RUN / f"{name}-predictions.json").read_bytes())
    return {tuple(row["key"]): {"result": SearchResult.model_validate(row["result"]), "audit": row["audit"]}
            for row in report["predictions"]}


def accepted(result, threshold):
    answered = not result.abstained and bool(result.results)
    return answered and (threshold is None or result.confidence >= threshold)


def summarize(labels, rows):
    positives = [q for q in labels if q.answerable]
    negatives = [q for q in labels if not q.answerable]
    ious = {key_for(q): top_iou(q, rows[key_for(q)]["result"].results[:1]) for q in positives}
    hits = {key for key, value in ious.items() if value >= CUTOFF}
    summary = {
        "answerable": len(positives), "unanswerable": len(negatives),
        "rank_one_hits": len(hits), "mean_iou": mean(ious.values()),
        "top_five_hits": sum(top_iou(q, rows[key_for(q)]["result"].results) >= CUTOFF for q in positives),
    }
    for name, threshold in (("raw", None), ("public_threshold", THRESHOLD)):
        taken = {key for key, row in rows.items() if accepted(row["result"], threshold)}
        summary[name] = {
            "accepted_correct_hits": len(hits & taken),
            "false_answers": sum(key_for(q) in taken for q in negatives),
            "false_abstentions": sum(key_for(q) not in taken for q in positives),
        }
    for name, chosen in (("all_rank_one", labels),):
        lengths = [windows(rows[key_for(q)])[0] for q in chosen if rows[key_for(q)]["result"].results]
        values = [end - start for start, end in lengths]
        summary[f"{name}_window_s"] = {"mean": mean(values), "median": median(values),
                                       "min": min(values), "max": max(values), "count": len(values)}
    spoken = [windows(row)[0] for row in rows.values()
              if row["result"].results and row["audit"]["ranked"][0]["modality"] == "transcript"]
    if spoken:
        values = [end - start for start, end in spoken]
        summary["speech_rank_one_window_s"] = {"mean": mean(values), "median": median(values),
                                               "min": min(values), "max": max(values), "count": len(values)}
    return summary


def compare(labels, arms, new):
    table = []
    for q in labels:
        key = key_for(q)
        row = {"video_id": q.video_id, "qid": q.qid, "qtype": q.qtype, "answerable": q.answerable}
        for name, rows in arms.items():
            result = rows[key]["result"]
            iou = top_iou(q, result.results[:1]) if q.answerable else None
            row[name] = {"route": result.route, "window": list(windows(rows[key])[0]) if result.results else None,
                         "confidence": result.confidence, "iou": iou,
                         "hit": None if iou is None else iou >= CUTOFF}
        row["changed_from_candidate"] = not same_windows(windows(arms["candidate"][key])[:1],
                                                         windows(arms[new][key])[:1])
        table.append(row)
    paired = {}
    for other in ("candidate", "baseline"):
        label = lambda r: f"{r['video_id']} {r['qid']}"  # noqa: E731
        paired[other] = {
            "gained": [label(r) for r in table if r[new]["hit"] and not r[other]["hit"]],
            "lost": [label(r) for r in table if r[other]["hit"] and not r[new]["hit"]]}
    return table, paired


def engine_rows(labels, variant, saved_candidate):
    from app.engine import Engine

    engine = Engine()
    rows = {}
    for q in labels:
        candidate = engine.search(q.video_id, q.query, "candidate")
        require(same_windows(windows({"result": candidate.result}), windows(saved_candidate[key_for(q)])),
                f"Engine candidate differs from the saved prediction: {q.video_id} {q.qid}")
        found = engine.search(q.video_id, q.query, variant)
        rows[key_for(q)] = {"result": found.result, "audit": found.audit}
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("variant")
    parser.add_argument("output")
    parser.add_argument("--engine", action="store_true")
    parser.add_argument("--saved", action="store_true")
    args = parser.parse_args(argv)
    require(args.engine or args.saved, "Choose --engine, --saved or both")

    from app.variants import apply_postprocess, get_variant

    variant = get_variant(args.variant)
    labels = labels_for(json.loads((RUN / "inputs.json").read_bytes()))
    arms = {"baseline": saved_rows("baseline"), "candidate": saved_rows("candidate")}
    for rows in arms.values():
        require(set(rows) == {key_for(q) for q in labels}, "Saved prediction keys differ from the labels")
    built = {}
    if args.saved:
        require(variant.release_variant == "candidate" and not variant.search,
                "--saved needs a variant that only post-processes the candidate")
        built["saved"] = {}
        for key, row in arms["candidate"].items():
            result, audit = apply_postprocess(variant, row["result"], row["audit"])
            built["saved"][key] = {"result": result, "audit": audit}
    if args.engine:
        built["engine"] = engine_rows(labels, variant.key, arms["candidate"])
    if len(built) == 2:
        for key, row in built["saved"].items():
            require(same_windows(windows(row), windows(built["engine"][key])),
                    f"Engine and saved post-processing differ: {key}")
    arms[variant.key] = built.get("engine") or built["saved"]
    table, paired = compare(labels, arms, variant.key)

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    predictions = [{"key": list(key), "result": row["result"].model_dump(), "audit": row["audit"]}
                   for key, row in sorted(arms[variant.key].items())]
    report = {
        "variant": variant.key, "iou_cutoff": CUTOFF, "public_threshold": THRESHOLD,
        "built_by": sorted(built), "engine_candidate_matches_saved": True if args.engine else None,
        "inputs_sha256": {path.as_posix(): file_sha256(path) for path in (
            RUN / "baseline-predictions.json", RUN / "candidate-predictions.json",
            Path("data/tl/queries_dev.jsonl"), CALIBRATION, Path("app/variants.py"))},
        "summary": {name: summarize(labels, rows) for name, rows in arms.items()},
        "paired": paired, "changed_rank_one": sum(r["changed_from_candidate"] for r in table),
        "rows": table,
    }
    for name, content in (("predictions.json", predictions), ("report.json", report)):
        with (output / name).open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(content, indent=1) + "\n")
    print(json.dumps({"summary": report["summary"], "paired": paired,
                      "changed_rank_one": report["changed_rank_one"]}, indent=1))


if __name__ == "__main__":
    main()
