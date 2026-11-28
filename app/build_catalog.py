"""Build app/catalog.json and app/fits.json from the frozen dev attestation.

Run from the repo root:  python -m app.build_catalog
Reads only inputs.json (videos mapping), protocol.json (encoders and reference
pointers) and the two public reference reports. Never opens labels or queries.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app"
INPUTS = ROOT / "index/team-final-dev/inputs.json"
PROTOCOL = ROOT / "index/team-final-dev/protocol.json"
ALLOW = ["ac-03-lacemaking", "ac-09-origami", "mx-02-motion-capture",
         "mx-09-fantasy-art", "sp-01-jane-goodall", "sp-07-noam-chomsky"]
TITLES = {"ac-03-lacemaking": "Lacemaking", "ac-09-origami": "Origami crane",
          "mx-02-motion-capture": "Motion capture in Blender",
          "mx-09-fantasy-art": "Fantasy art with Midjourney",
          "sp-01-jane-goodall": "Jane Goodall interview", "sp-07-noam-chomsky": "Noam Chomsky on NATO"}
EXPOSED = {"sp-01-jane-goodall", "sp-07-noam-chomsky"}
NOTE = "Previously exposed during design; do not cite as evidence of performance."
QUESTIONS = {
    "ac-03-lacemaking": [
        "When does she adjust the wooden bobbins wound with silver thread?",
        "When does she hold up a piece of cream-coloured lace?",
        "When are the thread spools arranged in front of the patterned backdrop?",
        "When does someone cut open a round cheese in floral paper?",
        "When does the narrator explain the price of the lace?"],
    "ac-09-origami": [
        "When does a hand first lift the golden paper off the table?",
        "When is the paper folded into a triangle?",
        "When is a crease pressed along the diagonal?",
        "When is the finished model shaped into a small bird?",
        "When does he stir a cup of tea?"],
    "mx-02-motion-capture": [
        "What does the narrator say about downloading the add-on?",
        "Where does the narrator say the data gets sent to the armature?",
        "When does the node tree appear on screen?",
        "When does he open the mocap layout and explain the node structure?",
        "What does the narrator say about exporting to Unity?"],
    "mx-09-fantasy-art": [
        "Who does he thank for the ideas behind this method?",
        "What does he say the prompt formula should depict?",
        "When does a Discord chat window appear?",
        "When does he paste the formula into a new chat?",
        "What does he say about subscription pricing?"],
    "sp-01-jane-goodall": [
        "What is her second reason for hope?",
        "What does she compare to cracks in a brick wall?",
        "What happened when she began studying chimpanzees in 1960?",
        "Who formed groups at universities and schools?",
        "What does she say about elephants?"],
    "sp-07-noam-chomsky": [
        "What was the agreement between Gorbachev and the US about NATO?",
        "What did Clinton do after taking office?",
        "Why does he say there is no defence against Soviet aggression?",
        "What does he say about the collapse of the Soviet Union?",
        "What does he say about the war in Iraq?"],
}


def fail(message):
    print(f"build_catalog: {message}", file=sys.stderr)
    raise SystemExit(1)


def safe(path):
    text = str(path).replace("\\", "/").lower()
    if "queries" in text or "label" in text:
        fail(f"refusing to read label-like path {path}")
    return Path(path)


def sha(path):
    h = hashlib.sha256()
    with open(safe(path), "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_json(path):
    return json.loads(safe(path).read_bytes())


def posix(path):
    return str(path).replace("\\", "/")


def existing_playback():
    path = APP / "catalog.json"
    if not path.exists():
        return {}
    return {v["id"]: v.get("playback_sha256") for v in load_json(path)["videos"]}


def main():
    for p in (INPUTS, PROTOCOL):
        if not p.exists():
            fail(f"missing {p}")
    inputs_videos = load_json(INPUTS)["videos"]
    extra = [v for v in inputs_videos if v not in ALLOW]
    missing = [v for v in ALLOW if v not in inputs_videos]
    if missing:
        fail(f"allow-listed ids missing from inputs.json: {missing}")
    if extra:
        fail(f"id(s) not in allow-list: {extra}")
    protocol = load_json(PROTOCOL)
    speech_path = ROOT / protocol["speech_reference"]
    visual_path = ROOT / protocol["visual_reference"]
    if sha(speech_path) != protocol["speech_reference_sha256"]:
        fail("speech reference sha256 mismatch")
    if sha(visual_path) != protocol["visual_reference_sha256"]:
        fail("visual reference sha256 mismatch")
    speech_ref = load_json(speech_path)
    sys.path.insert(0, str(ROOT))
    from vi.eval.visual_eval import charades_reference
    frame_ref = charades_reference(visual_path)["system_reports"]["B2"]["fit"]
    standardization = frame_ref["standardization"]
    population = frame_ref["population"]
    fit = speech_ref["b1_fit"]
    speech_fit = {**fit, "scale": float(fit["sd"]) or 1.0}

    playback = existing_playback()
    entries = []
    for vid in ALLOW:
        row = inputs_videos[vid]
        meta = row["video"]
        if meta["video_id"] != vid:
            fail(f"video id mismatch for {vid}")
        media = ROOT / meta["path"]
        if not media.exists():
            fail(f"media missing for {vid}: {media}")
        if sha(media) != meta["sha256"]:
            fail(f"media sha256 mismatch for {vid}")
        indexes = {}
        for mod in ("B1", "B2", "B3"):
            item = row["inputs"].get(mod)
            if item and "path" in item:
                p = ROOT / item["path"]
                if not p.is_dir():
                    fail(f"index path missing for {vid} {mod}: {p}")
                for name in item["files"]:
                    if not (p / name).exists():
                        fail(f"index file missing for {vid} {mod}: {name}")
                indexes[mod] = {"path": posix(item["path"]), "index_video_id": item["index_video_id"]}
            else:
                indexes[mod] = None
        if indexes["B1"] is None or indexes["B2"] is None:
            fail(f"{vid} lacks B1 or B2 index")
        b1 = row["inputs"]["B1"]
        entries.append({
            "id": vid, "title": TITLES[vid], "duration_s": meta["duration_s"],
            "media_path": posix(meta["path"]), "media_sha256": meta["sha256"],
            "playback_path": f"app/media/{vid}.mp4", "playback_sha256": playback.get(vid),
            "has_speech": b1["status"] == "speech",
            "has_frames": row["inputs"]["B2"]["status"] == "indexed",
            "has_captions": indexes["B3"] is not None and row["inputs"]["B3"]["status"] == "indexed",
            "speech_status": b1["status"], "indexes": indexes,
            "note": NOTE if vid in EXPOSED else None,
            "example_questions": QUESTIONS[vid], "dataset": "team", "split": "dev"})

    fits_path = APP / "fits.json"
    bands = load_json(fits_path).get("bands") if fits_path.exists() else None  # later work order
    fits = {
        "version": 1, "speech_fit": speech_fit, "speech_settings": speech_ref["b1_settings"],
        "frame_fit": standardization, "frame_population_config": population["config"],
        "logit_scale": population["scoring"]["logit_scale"],
        "logit_bias": population["scoring"]["logit_bias"],
        "encoders": protocol["encoders"],
        "sources": {"speech_reference": protocol["speech_reference"],
                    "speech_reference_sha256": protocol["speech_reference_sha256"],
                    "visual_reference": protocol["visual_reference"],
                    "visual_reference_sha256": protocol["visual_reference_sha256"]},
        "bands": bands}
    (APP / "catalog.json").write_text(json.dumps({"version": 1, "videos": entries}, indent=2) + "\n", encoding="utf-8")
    fits_path.write_text(json.dumps(fits, indent=2) + "\n", encoding="utf-8")
    print(f"wrote app/catalog.json ({len(entries)} videos) and app/fits.json")


if __name__ == "__main__":
    main()
