"""Compare a role-and-name clip with saved ordinal/sentence playback locally."""

import json
import re
from pathlib import Path

from vi.eval.metrics import best_iou_with_gold
from vi.search.index import load_transcript_index


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def playback(query, words, prediction, previous):
    window = previous["playback_window"]
    if previous["rule"] != "sentence" or not re.match(r"^who\s+(?:is|was)\b", query, re.I):
        return window, previous["rule"]

    # A comma-delimited name follows the queried role in the same sentence.
    role_end = re.findall(r"\w+", query.casefold())[-1]
    start, end = prediction["phrase_window"]
    lead = [w for w in words if window[0] <= w.start_s and w.end_s <= start]
    name = [w for w in words if start <= w.start_s and w.end_s <= end]
    if (lead and lead[-1].text.strip().casefold() == role_end + ","
            and name and all(w.text.strip()[:1].isupper() for w in name)
            and name[-1].text.rstrip().endswith(",") and end < window[1]):
        return [window[0], end], "role-and-name"
    return window, previous["rule"]


def compare(root, labels):
    frozen = read_jsonl(root / "labels-before-index.jsonl")
    assert frozen == [row for row in labels if row["video_id"] == frozen[0]["video_id"]]
    words = load_transcript_index(root / "index", "b1-modal-pilot", synthetic=False).timeline.words

    def predictions(filename):
        report = json.loads((root / filename).read_text(encoding="utf-8"))
        return {row["qid"]: row for row in report["results"]}

    qa = predictions("expanded-qa-report.json")
    previous = predictions("ordinal-playback-report.json")
    rows = []
    for label in frozen:
        qid = label["qid"]
        prior = previous[qid]
        answer = qa[qid]["expanded"]
        window, rule = playback(label["query"], words, answer, prior)
        gold = label["gold_windows"]
        assert gold == prior["gold"] == qa[qid]["gold"]
        assert window[0] <= answer["phrase_window"][0] < answer["phrase_window"][1] <= window[1]
        score = best_iou_with_gold(window, gold)
        clip = " ".join(w.text.strip() for w in words if window[0] <= w.start_s and w.end_s <= window[1])
        rows.append(dict(qid=qid, query=label["query"], gold=gold, answer=answer["answer"],
                         phrase_window=answer["phrase_window"], previous_window=prior["playback_window"],
                         previous_iou=prior["playback_iou"], playback_window=window, rule=rule,
                         playback_text=clip, playback_iou=score))
        print(f"{root.name} {qid} {window} {rule} {prior['playback_iou']:.3f} -> {score:.3f}")
    hits = {key: sum(row[key] >= 0.5 for row in rows) for key in ("previous_iou", "playback_iou")}
    (root / "identity-playback-report.json").write_text(
        json.dumps(dict(hits_at_0_5=hits, results=rows), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    labels = read_jsonl(Path("data/tl/queries_dev.jsonl"))
    for folder in ("sp01-diagnostic", "sp07-diagnostic"):
        compare(Path("index") / folder, labels)
