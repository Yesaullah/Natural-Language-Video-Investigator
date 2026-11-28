"""Verify the blinded packet and privately aggregate returned judgments."""

import argparse
from collections import Counter
import csv
from io import StringIO
import json
from pathlib import Path
import random
import re

from scripts import team_final_dev as release, team_final_inputs as inputs
from vi.transcript_pilot import file_sha256, probe_media

FIELDS = ("review_id", "arm", "judgment", "missing_evidence", "reviewer")


def aggregate(sheet, key, labels):
    expected = {(review_id, arm) for review_id in key for arm in "AB"}
    with sheet.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        release.require(tuple(reader.fieldnames or ()) == FIELDS, "Changed judgment sheet columns")
        answers = {}
        for row in reader:
            release.require(set(row) == set(FIELDS) and None not in row.values(), "Malformed judgment row")
            slot = row["review_id"], row["arm"]
            release.require(slot in expected and slot not in answers, "Invalid or duplicate judgment slot")
            judgment, note, reviewer = [row[field].strip() for field in FIELDS[2:]]
            release.require(judgment in {"", "complete", "incomplete", "uncertain"}, "Invalid judgment")
            release.require(not judgment or reviewer, "A marked judgment requires a reviewer")
            release.require(judgment not in {"incomplete", "uncertain"} or note,
                            "Incomplete or uncertain judgment requires evidence notes")
            answers[slot] = judgment
    release.require(set(answers) == expected, "Judgment sheet is missing review slots")

    counts = Counter(answers.values())
    complete = dict.fromkeys(release.SYSTEMS, 0)
    losses, gains, unresolved = [], [], []
    for review_id, identity in key.items():
        pair = {system: answers[review_id, arm] for arm, system in identity["arms"].items()}
        label = labels[tuple(identity["query_key"])]
        for system in complete:
            complete[system] += label.answerable and pair[system] == "complete"
        if any(j in {"", "uncertain"} for j in pair.values()) or (
            not label.answerable and "complete" in pair.values()
        ):
            unresolved.append(review_id)
        elif label.answerable and pair["baseline"] != pair["candidate"]:
            (losses if pair["baseline"] == "complete" else gains).append(review_id)
    status = "pending" if unresolved else "passed" if not losses and (
        complete["candidate"] >= complete["baseline"]
    ) else "failed"
    return {"status": status, "rows": len(answers), "blank": counts[""], "uncertain": counts["uncertain"],
            "unresolved_pairs": unresolved, "complete_answerable": complete,
            "preservation_losses": losses, "completeness_gains": gains}


def verify(directory, sheet):
    protocol, protocol_hash, _ = release.protocol_at(directory / "protocol.json")
    attestation = release.stage_inputs(directory, protocol_hash)
    labels = release.labels_for(attestation)
    paired = inputs.read(directory / "paired-report.json")
    provenance = paired["provenance"]
    release.require(provenance["protocol_sha256"] == protocol_hash and
                    provenance["inputs_sha256"] == file_sha256(directory / "inputs.json"),
                    "Paired report provenance changed")
    predictions = {}
    for variant in release.SYSTEMS:
        release.require(file_sha256(release.predictions_path(directory, variant)) ==
                        paired["prediction_sha256"][variant], f"{variant} predictions changed")
        predictions[variant] = release.read_predictions(directory, variant, provenance, labels)

    packet = directory / "review"
    media = inputs.read(directory / "review-media.json")
    key = inputs.read(directory / "review-identity-key.json")
    videos = attestation["videos"]
    release.require(set(media) == set(videos), "Review media coverage changed")
    playable = {}
    for vid, row in videos.items():
        source = row["video"]
        playback = Path(media[vid]["playback_path"])
        original_hash = file_sha256(Path(source["path"]))
        release.require(original_hash == source["sha256"] == media[vid]["original_sha256"] and
                        file_sha256(playback) == media[vid]["playback_sha256"], "Review media changed")
        duration, _ = probe_media(playback)
        release.require(abs(duration - source["duration_s"]) <= 0.1, "Playback duration changed")
        playable[vid] = playback

    expected_key, sections = {}, []
    seed = protocol["metrics"]["review_seed"]
    release.write_review_rows(StringIO(), packet, labels, videos, predictions, playable,
                              random.Random(seed), expected_key, sections)
    normalized_key = json.loads(json.dumps(expected_key))
    release.require(key == {"seed": seed, "rows": normalized_key}, "Review identity key changed")
    html = (packet / "index.html").read_text(encoding="utf-8")
    release.require(re.findall(r"<section>.*?</section>", html, re.DOTALL) == sections and
                    'href="judgments.csv"' in html, "Packet content differs from frozen review rows")
    return {
        "packet_pairs": len(sections), "playback_media": len(playable),
        "raw_localization_gate": paired["decision"]["rank_one_improved"]
        and paired["decision"]["all_baseline_hits_preserved"],
        "completeness": aggregate(sheet, normalized_key, {release.key_for(q): q for q in labels}),
        "reviewer_independence_requires_custodian_confirmation": True,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=inputs.OUT)
    parser.add_argument("--sheet", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, args.sheet or args.directory / "review/judgments.csv"), indent=2))
