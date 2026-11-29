"""Count the saved release comparison by question type, for the report.

Reads the saved paired report (dev rows only) and writes results/report/by-query-type.json.
Nothing is searched or scored again; hits, routes and confidences are the saved ones.

  python -B -m scripts.report_tables
"""
import hashlib
import json
from collections import Counter
from pathlib import Path

SOURCE = Path("index/team-final-dev/paired-report.json")
OUTPUT = Path("results/report/by-query-type.json")
THRESHOLD = 0.9908270025851997


def summarize(rows, system):
    sides = [(row["answerable"], row[system]) for row in rows]
    accepted = [side["confidence"] is not None and side["confidence"] >= THRESHOLD for _, side in sides]
    return {
        "rows": len(sides),
        "raw_hits": sum(bool(answerable and side["hit"]) for answerable, side in sides),
        "accepted_hits": sum(bool(answerable and side["hit"] and ok)
                             for (answerable, side), ok in zip(sides, accepted)),
        "false_answers_raw": sum(not answerable and not side["raw_abstention"] for answerable, side in sides),
        "false_answers_at_threshold": sum(not answerable and ok
                                          for (answerable, _), ok in zip(sides, accepted)),
        "false_abstentions_at_threshold": sum(bool(answerable and not ok)
                                              for (answerable, _), ok in zip(sides, accepted)),
        "routes": dict(sorted(Counter(side["route"] for _, side in sides).items())),
    }


def tables(report):
    groups = {}
    for row in report["paired_rows"]:
        groups.setdefault(row["qtype"] or "unanswerable", []).append(row)
    return {name: {system: summarize(rows, system) for system in ("baseline", "candidate")}
            for name, rows in sorted(groups.items())}


def main():
    raw = SOURCE.read_bytes()
    result = {"source": SOURCE.as_posix(), "source_sha256": hashlib.sha256(raw).hexdigest(),
              "threshold": THRESHOLD, "split": "dev",
              "note": "Question types come from the dev labels. The router has no temporal route.",
              "by_type": tables(json.loads(raw))}
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result["by_type"]))
    print(result["source_sha256"])


if __name__ == "__main__":
    main()
