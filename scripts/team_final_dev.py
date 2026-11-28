"""Run the frozen, local-only comparison. Call from the repository root."""

import argparse
from collections import Counter
import csv
from functools import cache
from html import escape
import json
import math
import os
from pathlib import Path
import random
from statistics import mean
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import quote

import numpy as np

from scripts import team_final_inputs as inputs
from vi.eval.metrics import best_iou_with_gold, false_abstain_rate, false_answer_rate, risk_coverage_curve
from vi.eval.run_eval import _write_report
from vi.eval.transcript_eval import VideoDraws, check_prediction_keys, key_for
from vi.eval.validate_labels import check_gold_window_bounds, check_unique_query_keys, check_video_coverage, load_labels_from_jsonl
from vi.eval.visual_eval import charades_reference
from vi.manifest import verify_manifest_integrity
from vi.schema import SearchResult, SplitManifest, VideoMetadata
from vi.search.caption_index import load_caption_index
from vi.search.dense import QwenQueryEncoder
from vi.search.frame_index import load_frame_index
from vi.search.frame_search import FrameSearch
from vi.search.index import MODEL_DIMENSION, UNIT_NORM_ATOL, load_transcript_index
from vi.search.pipeline import TranscriptSearch
from vi.search.release import ReleaseSearch
from vi.search.settings import SearchSettings, Standardization
from vi.search.visual_models import SiglipEncoder
from vi.search.visual_provenance import VisualConfig, digest
from vi.transcript_pilot import file_sha256, probe_media

SYSTEMS = ("baseline", "candidate")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def publish_new(source, destination):
    """Publish a complete file without overwriting an existing destination."""
    if os.name == "nt":
        os.rename(source, destination)
    else:
        os.link(source, destination)


def immutable(path, report):
    """Publish a completed JSON atomically. Identical reports may be reused."""
    with TemporaryDirectory(dir=path.parent) as scratch:
        candidate = Path(scratch) / "completed.json"
        _write_report(candidate, report)
        try:
            publish_new(candidate, path)
        except FileExistsError:
            require(candidate.read_bytes() == path.read_bytes(), f"Refusing to replace {path}")


def protocol_at(path):
    protocol_hash = file_sha256(path)
    require(path.with_suffix(".sha256").read_text().strip() == protocol_hash, "Protocol SHA-256 mismatch")
    protocol = inputs.read(path)
    initial = path.parent / "initial-inventory.json"
    require(file_sha256(initial) == protocol["initial_inventory_sha256"], "Initial inventory SHA-256 mismatch")
    return protocol, protocol_hash, inputs.read(initial)


def seal(out, protocol_hash, initial):
    inventory = inputs.inventory()
    for key in ("query_counts", "input_hashes"):
        require(inventory[key] == initial[key], f"Frozen {key} changed")
    for video_id, row in inventory["videos"].items():
        previous = initial["videos"][video_id]
        require(row["video"] == previous["video"], f"Frozen media changed for {video_id}")
        for modality, artifact in row["inputs"].items():
            old = previous["inputs"][modality]
            require(artifact["status"] != "build required", f"Missing {video_id} {modality} index")
            if old["status"] != "build required":
                require(artifact == old, f"Frozen {video_id} {modality} artifact changed")
            else:
                require(artifact["path"] == old["path"], f"Unexpected {video_id} {modality} index path")
    immutable(out / "inputs.json", {"protocol_sha256": protocol_hash, **inventory})


def stage_inputs(out, protocol_hash):
    attestation = inputs.read(out / "inputs.json")
    require(attestation["protocol_sha256"] == protocol_hash, "Input attestation protocol mismatch")
    return attestation


def labels_for(attestation):
    for pathname, expected in attestation["input_hashes"].items():
        require(file_sha256(Path(pathname)) == expected, f"Frozen input changed: {pathname}")
    manifest = SplitManifest.model_validate_json(inputs.MANIFEST.read_bytes())
    verify_manifest_integrity(manifest)
    videos = {vid: VideoMetadata.model_validate(row["video"]) for vid, row in attestation["videos"].items()}
    require(set(videos) <= {r.video_id for r in manifest.records if r.split == "dev"},
            "Selected videos must be in the manifest dev split")
    labels = sorted(load_labels_from_jsonl(inputs.LABELS), key=key_for)
    check_unique_query_keys(labels)
    check_video_coverage(labels, list(videos))
    check_gold_window_bounds(labels, videos)
    require(len(labels) == 32 and sum(q.answerable for q in labels) == 24, "Frozen label counts changed")
    return labels


class SpeechEncoder(QwenQueryEncoder):
    def load(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(
                self.identity.model, revision=self.identity.revision, local_files_only=True,
                truncate_dim=self.identity.dimension, device="cpu",
            )
            self._model.default_prompt_name = None
        return self._model

    @cache
    def __call__(self, text):
        return self.load().encode(text, prompt_name=self.identity.query_prompt, normalize_embeddings=True)

    def corpus(self, texts):
        return self.load().encode(texts, normalize_embeddings=True, batch_size=8).astype(np.float32)


class LocalSearches:
    def __init__(self, protocol, attestation, out, *, allow_reserved=False):
        import torch

        torch.set_num_threads(4)
        self.videos = attestation["videos"]
        self.allow_reserved = allow_reserved
        self.cache_dir = out / "sentence-vectors"
        b1 = Path(protocol["speech_reference"])
        require(file_sha256(b1) == protocol["speech_reference_sha256"], "Speech reference changed")
        speech_ref = inputs.read(b1)
        self.speech_fit = Standardization.model_validate(speech_ref["b1_fit"])
        self.speech_settings = SearchSettings.model_validate(speech_ref["b1_settings"])
        self.speech_encoder = SpeechEncoder(protocol["encoders"]["text_embed"])
        b2 = Path(protocol["visual_reference"])
        require(file_sha256(b2) == protocol["visual_reference_sha256"], "Visual reference changed")
        frame_ref = charades_reference(b2)["system_reports"]["B2"]["fit"]
        self.frame_fit = Standardization.model_validate(frame_ref["standardization"])
        self.frame_population = frame_ref["population"]
        self.frame_model = None

    @cache
    def frame_query(self, text):
        return self.frame_model.texts([text])[0]

    def sentence_vectors(self, index, texts):
        key = digest({"index": index.file_hashes, "video_sha256": index.video.sha256,
                      "segment_policy": "timed-sentences-v1", "texts": texts,
                      "model": vars(self.speech_encoder.identity), "corpus_prompt": None})
        path = self.cache_dir / f"{key}.npy"
        if path.exists():
            vectors = np.load(path, allow_pickle=False)
        else:
            vectors = self.speech_encoder.corpus(texts)
        require(vectors.dtype == np.float32 and vectors.shape == (len(texts), MODEL_DIMENSION)
                and np.isfinite(vectors).all()
                and np.allclose(np.linalg.norm(vectors.astype(np.float64), axis=1), 1,
                                rtol=0, atol=UNIT_NORM_ATOL),
                f"Invalid sentence vectors {path}")
        if not path.exists():
            path.parent.mkdir(exist_ok=True)
            with TemporaryDirectory(dir=path.parent) as scratch:
                temporary = Path(scratch) / path.name
                np.save(temporary, vectors, allow_pickle=False)
                try:
                    publish_new(temporary, path)
                except FileExistsError:
                    require(np.array_equal(vectors, np.load(path, allow_pickle=False)),
                            f"Concurrent sentence vector files differ: {path}")
        return vectors

    @cache
    def open(self, vid):
        row = self.videos[vid]
        video = VideoMetadata.model_validate(row["video"])
        require(file_sha256(Path(video.path)) == video.sha256, f"Media identity changed for {vid}")
        paths = {}
        for modality, item in row["inputs"].items():
            if "path" in item:
                paths[modality] = Path(item["path"])
                require(inputs.artifact(vid, video, modality, paths[modality],
                                        allow_reserved=self.allow_reserved) == item,
                        f"Unexpected artifact provenance for {vid} {modality}")
        b1 = load_transcript_index(paths["B1"], row["inputs"]["B1"]["index_video_id"], synthetic=False)
        frame_meta = inputs.read(paths["B2"] / "meta.json")
        config = VisualConfig.model_validate(frame_meta["visual_config"])
        expected = self.frame_population["config"]
        require(config.model_dump(exclude={"device"}) == {k: v for k, v in expected.items() if k != "device"},
                f"Frame score fit configuration mismatch for {vid}")
        b2 = load_frame_index(paths["B2"], vid, config=config, expected=video,
                              allow_reserved=self.allow_reserved)
        scores = self.frame_population["scoring"]
        frozen_logits = [scores["logit_scale"], scores["logit_bias"]]
        require(np.allclose([frame_meta["logit_scale"], frame_meta["logit_bias"]], frozen_logits,
                            atol=1e-6, rtol=1e-6), f"Frame logit parameters changed for {vid}")
        if self.frame_model is None:
            self.frame_model = SiglipEncoder(config, query=True,
                                             use_pread=self.allow_reserved and os.name == "nt")
            require(np.allclose([self.frame_model.scale, self.frame_model.bias], frozen_logits,
                                atol=1e-6, rtol=1e-6), "Frame query model logit mismatch")
        captions = []
        if "B3" in paths:
            caption_meta = inputs.read(paths["B3"] / "meta.json")
            caption_config = VisualConfig.model_validate(caption_meta["visual_config"])
            b3 = load_caption_index(paths["B3"], vid, config=caption_config, expected=video)
            for caption, raw in zip(b3.captions, caption_meta["caption_windows"], strict=True):
                require((caption.text, caption.start_s, caption.end_s) ==
                        (raw["text"], raw["start_s"], raw["end_s"]), "Caption timestamp provenance mismatch")
                times = tuple(raw["sample_times_s"])
                require(times and all(0 <= time < video.duration_s for time in times),
                        "Caption sample timestamp outside media bounds")
                captions.append((caption.unit_id, caption.text, times))
        return ReleaseSearch(TranscriptSearch(b1, self.speech_settings), self.speech_encoder,
                             self.speech_fit, FrameSearch(b2, self.frame_query,
                             logit_scale=scores["logit_scale"], logit_bias=scores["logit_bias"],
                             standardization=self.frame_fit),
                             lambda texts: self.sentence_vectors(b1, texts), captions)


def infer(searches, queries, variant):
    """Accept only (video ID, query text) pairs at the inference boundary."""
    return [searches.open(vid).search(text, variant) for vid, text in queries]


def predictions_path(out, variant):
    return out / f"{variant}-predictions.json"


def read_predictions(out, variant, provenance, labels):
    path = predictions_path(out, variant)
    report = inputs.read(path)
    require(report["system"] == variant and report["provenance"] == provenance,
            f"Prediction provenance mismatch: {path}")
    keys = [tuple(row["key"]) for row in report["predictions"]]
    require(keys == [key_for(q) for q in labels], f"Prediction key order or coverage mismatch: {path}")
    return {key: SearchResult.model_validate(row["result"])
            for key, row in zip(keys, report["predictions"], strict=True)}


def predict(out, protocol, provenance, attestation, labels):
    searches = LocalSearches(protocol, attestation, out)
    queries = [(q.video_id, q.query) for q in labels]
    for variant in SYSTEMS:
        path = predictions_path(out, variant)
        if path.exists():
            read_predictions(out, variant, provenance, labels)
            print(f"Using existing {path}", flush=True)
            continue
        results = infer(searches, queries, variant)
        rows = [{"key": key_for(q), "result": result.model_dump(), "audit": audit}
                for q, (result, audit) in zip(labels, results, strict=True)]
        immutable(path, {"system": variant, "provenance": provenance, "predictions": rows})
        print(f"Published {variant}: {len(rows)} queries", flush=True)


def fit_threshold(labels, predictions, manifest, reserved_hashes, calibration_hashes):
    """Fit the public acceptance rule on authenticated calibration inputs only."""
    verify_manifest_integrity(manifest)
    require(manifest.dataset in {"charades-sta", "tvr", "nmsqa", "ytcommentqa"},
            "Threshold fitting requires a supported public dataset")
    records = {record.video_id for record in manifest.records if record.split == "cal"}
    video_ids = {q.video_id for q in labels}
    require(video_ids and video_ids <= records and video_ids == calibration_hashes.keys(),
            "Calibration labels or video provenance do not match the public calibration split")
    require(not set(calibration_hashes.values()) & set(reserved_hashes),
            "Calibration video content overlaps reserved media")
    require(all(len(h) == 64 and all(c in "0123456789abcdef" for c in h)
                for h in calibration_hashes.values()), "Invalid calibration media hash")
    require(all(q.answerable or (q.verifier and q.neg_type == "near_miss") for q in labels),
            "Calibration negatives require verified in-domain near misses")
    check_prediction_keys(labels, predictions)
    counts = Counter((predictions[key_for(q)].route, q.answerable) for q in labels)
    required = {(route, answerable) for route in ("spoken", "visual", "mixed") for answerable in (True, False)}
    require(required <= counts.keys(), "Calibration requires positives and negatives on every route")
    negatives = [predictions[key_for(q)] for q in labels if not q.answerable]
    thresholds = sorted({0.0, *(math.nextafter(p.confidence, math.inf)
                               for p in negatives if p.results and not p.abstained)})
    threshold = next(t for t in thresholds
                     if 5 * sum(bool(p.results) and not p.abstained and p.confidence >= t
                                for p in negatives) <= len(negatives))
    require(threshold <= 1.0, "The false-answer target requires rejecting confidence 1")
    return {"threshold": threshold, "route_label_counts": [
        {"route": route, "answerable": answerable, "count": counts[route, answerable]}
        for route, answerable in sorted(counts)
    ]}


def calibration_inventory():
    root = inputs.CHAR
    path = root / "manifest.json"
    manifest = SplitManifest.model_validate_json(path.read_bytes())
    verify_manifest_integrity(manifest)
    buckets = {split: {row.video_id for row in manifest.records if row.split == split}
               for split in ("dev", "cal", "test")}
    require(all(not buckets[left] & buckets[right] for left, right in
                (("dev", "cal"), ("test", "cal"), ("dev", "test"))), "Charades split overlap")
    annotations = root / "source/train.txt"
    positive_count = sum(line.split(maxsplit=1)[0] in buckets["cal"]
                         for line in annotations.read_text(encoding="utf-8").splitlines() if line.strip())
    candidate_indexes = root / "indexes"
    indexed = sorted(vid for vid in buckets["cal"] if (candidate_indexes / vid).is_dir())
    media = sorted(path.stem for path in (root / "media").iterdir()
                   if path.is_file() and path.stem in buckets["cal"])
    nmsqa = []
    for folder in ("nmsqa-dev-comparison", "nmsqa-human-test"):
        sample = Path("index") / folder / "sample.json"
        data = inputs.read(sample)
        nmsqa.append({"sample": sample.as_posix(), "sha256": file_sha256(sample),
                      "splits": sorted({video["split"] for video in data["videos"]}),
                      "positive_questions": len(data["labels"]), "verified_negatives": 0})
    tvr = Path("index/tvr-feasibility/tvr_val_release.jsonl")
    tvr_positives = sum(bool(json.loads(line).get("ts")) for line in tvr.read_bytes().splitlines() if line.strip())
    return {
        "status": "unvalidated", "thresholds": None,
        "policy": "lowest threshold answering at most 20% of disjoint public calibration negatives",
        "charades_sta": {"manifest": path.as_posix(), "manifest_sha256": file_sha256(path),
                        "annotations": annotations.as_posix(), "annotations_sha256": file_sha256(annotations),
                        "split_disjoint_by_id": True, "calibration_videos": len(buckets["cal"]),
                        "source_positives": positive_count, "verified_negatives": 0,
                        "calibration_videos_with_local_media": media,
                        "calibration_videos_with_index_directories": indexed,
                        "verified_counts_by_route": None},
        "nmsqa": {"samples": nmsqa, "calibration_split_available": False},
        "tvr": {"annotations": tvr.as_posix(), "sha256": file_sha256(tvr), "source_positives": tvr_positives,
                "verified_negatives": 0, "paired_media_available": False, "release_indexes_available": False},
        "missing": ["Verified public near-miss negatives", "Indexed disjoint public speech, visual and mixed cases",
                    "Verified played-media identities for those calibration labels"],
        "team_positives_or_negatives_used_for_threshold": False,
    }


def top_iou(label, windows):
    return max((best_iou_with_gold((w.start_s, w.end_s), label.gold_windows) for w in windows), default=0.0)


def summarize(labels, results, draws, cutoff):
    positives = [q for q in labels if q.answerable]
    ordered = [results[key_for(q)] for q in labels]
    ious = {key_for(q): top_iou(q, results[key_for(q)].results[:1]) for q in positives}
    hits = {key: float(iou >= cutoff) for key, iou in ious.items()}
    return {
        "answerable": len(positives), "unanswerable": len(labels) - len(positives),
        "rank_one_hits": int(sum(hits.values())), "rank_one_recall": draws.summarize(hits),
        "mean_iou": mean(ious.values()) if ious else None,
        "top_five_oracle_hits": sum(top_iou(q, results[key_for(q)].results) >= cutoff for q in positives),
        "raw_unthresholded_operating_point": {
            "false_answers": false_answer_rate(labels, ordered).numerator,
            "false_abstentions": false_abstain_rate(labels, ordered).numerator,
            "accepted_correct_hits": sum(hits[key_for(q)] and not results[key_for(q)].abstained for q in positives),
        },
        "validated_operating_point": None,
        "risk_coverage": risk_coverage_curve(labels, ordered, cutoff),
    }


def paired_score(labels, predictions, *, cutoff, count, seed):
    draws = VideoDraws(labels, count, seed)
    for results in predictions.values():
        check_prediction_keys(labels, results)
    groups = {
        "all": labels,
        "interviews": [q for q in labels if q.video_id in inputs.HIST],
        "new": [q for q in labels if q.video_id in inputs.NEW],
        "new_spoken_mixed": [q for q in labels if q.video_id in inputs.NEW and q.qtype in ("spoken", "mixed")],
        **{vid: [q for q in labels if q.video_id == vid] for vid in draws.videos},
    }
    paired_rows = []
    for q in labels:
        key = key_for(q)
        row = {"key": key, "answerable": q.answerable, "qtype": q.qtype}
        for variant in SYSTEMS:
            result = predictions[variant][key]
            iou = top_iou(q, result.results[:1]) if q.answerable else None
            row[variant] = {"route": result.route, "window": (
                [result.results[0].start_s, result.results[0].end_s] if result.results else None),
                "confidence": result.confidence, "raw_abstention": result.abstained,
                "iou": iou, "hit": iou >= cutoff if iou is not None else None}
        paired_rows.append(row)
    gains = [r["key"] for r in paired_rows if r["candidate"]["hit"] and not r["baseline"]["hit"]]
    losses = [r["key"] for r in paired_rows if r["baseline"]["hit"] and not r["candidate"]["hit"]]
    grouped = {}
    for name, group in groups.items():
        keys = {key_for(q) for q in group if q.answerable}
        differences = {r["key"]: float(r["candidate"]["hit"]) - float(r["baseline"]["hit"])
                       for r in paired_rows if r["key"] in keys}
        grouped[name] = {variant: summarize(group, predictions[variant], draws, cutoff)
                         for variant in SYSTEMS}
        grouped[name]["paired_recall_delta"] = draws.summarize(differences)
        grouped[name]["pooled_top_five_oracle_hits"] = sum(
            max(top_iou(q, predictions[variant][key_for(q)].results) for variant in SYSTEMS) >= cutoff
            for q in group if q.answerable)
    improves = len(gains) > len(losses)
    preserves = not losses
    return {"groups": grouped, "gained_keys": gains, "lost_keys": losses, "paired_rows": paired_rows,
            "decision": {"status": "pending_review" if improves and preserves else "retain_baseline",
                         "rank_one_improved": improves, "all_baseline_hits_preserved": preserves,
                         "human_completeness": "pending", "calibrated_rejection": "unvalidated",
                         "tuning": "stopped"}}


def review_media(packet_dir, video):
    """Preserve the original link and make Theora playable in common browsers."""
    original = Path(video["path"])
    require(file_sha256(original) == video["sha256"], f"Review media changed: {original}")
    if original.suffix.lower() != ".ogv":
        return original
    destination = packet_dir / f"{original.stem}.mp4"
    if not destination.exists():
        with TemporaryDirectory(dir=packet_dir) as scratch:
            rendered = Path(scratch) / destination.name
            subprocess.run([
                "ffmpeg", "-nostdin", "-v", "error", "-i", str(original), "-map", "0:v:0", "-map", "0:a:0?",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p",
                "-threads", "2", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(rendered),
            ], check=True)
            duration, _ = probe_media(rendered)
            require(abs(duration - video["duration_s"]) <= 0.1, f"Review proxy duration mismatch: {original}")
            publish_new(rendered, destination)
    return destination


def review_packet(out, labels, videos, results, seed):
    rng = random.Random(seed)
    packet_dir = out / "review"
    packet_dir.mkdir(exist_ok=True)
    playable = {vid: review_media(packet_dir, row["video"]) for vid, row in videos.items()}
    key = {}
    forms = []
    with TemporaryDirectory(dir=packet_dir) as scratch:
        sheet = Path(scratch) / "judgments.csv"
        with sheet.open("w", encoding="utf-8", newline="") as stream:
            write_review_rows(stream, packet_dir, labels, videos, results, playable, rng, key, forms)
        try:
            publish_new(sheet, packet_dir / sheet.name)
        except FileExistsError:
            pass
    immutable(out / "review-identity-key.json", {"seed": seed, "rows": key})
    immutable(out / "review-media.json", {vid: {"original_sha256": videos[vid]["video"]["sha256"],
              "playback_path": path.as_posix(), "playback_sha256": file_sha256(path)}
              for vid, path in playable.items()})
    write_review_html(packet_dir, forms)


def write_review_rows(stream, packet_dir, labels, videos, results, playable, rng, key, forms):
    writer = csv.writer(stream)
    writer.writerow(("review_id", "arm", "judgment", "missing_evidence", "reviewer"))
    for pos, q in enumerate(labels, 1):
        review_id = f"R{pos:02d}"
        vid = videos[q.video_id]["video"]
        media = quote(Path(os.path.relpath(vid["path"], packet_dir)).as_posix(), safe="/.")
        ordering = list(SYSTEMS)
        rng.shuffle(ordering)
        key[review_id] = {"query_key": key_for(q), "arms": dict(zip("AB", ordering, strict=True))}
        playback = quote(Path(os.path.relpath(playable[q.video_id], packet_dir)).as_posix(), safe="/.")
        player = f'<video id="v{pos}" controls preload="none" data-src="{escape(playback)}"></video>'
        clips = []
        for arm, variant in zip("AB", ordering, strict=True):
            writer.writerow((review_id, arm, "", "", ""))
            result = results[variant][key_for(q)]
            if result.results:
                window = result.results[0]
                start, end = window.start_s, window.end_s
                clips.append(f'<button onclick="clip(\'v{pos}\',{start},{end})">Play {arm}</button>'
                             f' [{start:.3f}, {end:.3f}) s')
            else:
                clips.append(f"<span>{arm}: No returned clip</span>")
        forms.append(f'<section><h2>{review_id} · {escape(q.query)}</h2><p>'
                     f'<a href="{escape(media)}">Original media</a></p>'
                     f'<div>{" &nbsp; ".join(clips)}</div>{player}</section>')


def write_review_html(packet_dir, forms):
    packet = """<!doctype html><meta charset="utf-8"><title>Blinded retrieval playback review</title>
<style>body{font:16px system-ui;margin:2rem auto;max-width:50rem;padding:0 1rem}
section{border-top:1px solid #bbb;padding:1rem 0}h2{font-size:1rem}
video{display:block;width:100%;max-height:25rem;margin-top:1rem}video:not([src]){display:none}</style>
<h1>Blinded playback review</h1>
<p>Play both clips and record complete, incomplete, or uncertain for each arm in
<a href="judgments.csv">the judgments sheet</a>. For incomplete or uncertain clips, describe the
missing evidence. A sequence must include both actions in order. A why question must include the
reason. Record your name with each judgment. Use the original media if you need more context
and assess each returned clip on its own bounds.</p>
<script>
function clip(id,start,end) {
  const player=document.getElementById(id);
  document.querySelectorAll('video').forEach(other=>{if(other!==player) other.pause();});
  player.ontimeupdate=()=>{if(player.currentTime>=end) player.pause();};
  player.src=player.dataset.src+'#t='+start+','+end;
  player.play().catch(()=>{});
}
</script>
"""
    document = packet + "\n".join(forms)
    with TemporaryDirectory(dir=packet_dir) as scratch:
        page = Path(scratch) / "index.html"
        page.write_text(document, encoding="utf-8")
        try:
            publish_new(page, packet_dir / page.name)
        except FileExistsError:
            require((packet_dir / page.name).read_text(encoding="utf-8") == document,
                    "Existing review packet differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--protocol", type=Path, required=True)
    parser.add_argument("--stage", choices=("seal", "predict", "score", "review-packet", "query"), required=True)
    parser.add_argument("--variant", choices=SYSTEMS)
    parser.add_argument("--video-id")
    parser.add_argument("--query")
    args = parser.parse_args()
    out = args.protocol.parent
    protocol, protocol_hash, initial = protocol_at(args.protocol)
    if args.stage == "seal":
        seal(out, protocol_hash, initial)
        return
    attestation = stage_inputs(out, protocol_hash)
    if args.stage in {"predict", "query"}:
        os.environ.setdefault("HF_HOME", str(Path("index/pilot-model-cache").resolve()))
        os.environ["HF_HUB_OFFLINE"] = "1"
        os.environ["TRANSFORMERS_OFFLINE"] = "1"
    if args.stage == "query":
        require(args.variant and args.video_id and args.query, "Query requires --variant, --video-id and --query")
        searches = LocalSearches(protocol, attestation, out)
        (result, audit), = infer(searches, [(args.video_id, args.query)], args.variant)
        print(json.dumps({"result": result.model_dump(), "audit": audit}, indent=2, allow_nan=False))
        return
    labels = labels_for(attestation)
    provenance = {"protocol_sha256": protocol_hash, "inputs_sha256": file_sha256(out / "inputs.json"),
                  "artifact_hashes": {vid: {system: item.get("files", {})
                                           for system, item in row["inputs"].items()}
                                      for vid, row in attestation["videos"].items()}}
    if args.stage == "predict":
        predict(out, protocol, provenance, attestation, labels)
        return
    results = {variant: read_predictions(out, variant, provenance, labels) for variant in SYSTEMS}
    settings = protocol["metrics"]
    if args.stage == "review-packet":
        review_packet(out, labels, attestation["videos"], results, settings["review_seed"])
        return
    report = paired_score(labels, results, cutoff=settings["iou_cutoff"],
                          count=settings["bootstrap_draws"], seed=settings["bootstrap_seed"])
    report.update(provenance=provenance, calibration=calibration_inventory(), prediction_sha256={
        variant: file_sha256(predictions_path(out, variant)) for variant in SYSTEMS
    })
    for variant in SYSTEMS:
        immutable(out / f"{variant}-report.json", {"provenance": provenance, "system": variant,
                  "groups": {name: row[variant] for name, row in report["groups"].items()},
                  "calibration": report["calibration"], "prediction_sha256": report["prediction_sha256"][variant]})
    immutable(out / "paired-report.json", report)
    print(json.dumps({**report["decision"], "gained": report["gained_keys"],
                      "lost": report["lost_keys"]}, indent=2))


if __name__ == "__main__":
    main()
