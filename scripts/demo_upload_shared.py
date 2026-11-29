"""Helpers used by the Modal jobs and by the app. Imports neither modal nor torch."""
import json
import re

MAX_CLIP_S = 120.0
SIGLIP = "google/siglip2-so400m-patch16-384"
SIGLIP_REVISION = "dd658faac399427308559e2c3ac1e99cbe43845d"
JOB_ID = re.compile(r"upload-[0-9a-f]{12}")


def check_job(video, config=None):
    """Both workers accept a short uploaded demo clip and, for frames, the pinned SigLIP only."""
    if ((video.dataset, video.split) != ("demo", "upload") or not JOB_ID.fullmatch(video.video_id)
            or video.path != f"app/uploads/{video.video_id}/clip.mp4"
            or not 0 < video.duration_s <= MAX_CLIP_S + 0.5):
        raise ValueError("This worker accepts a normalized uploaded demo clip only")
    if config is not None and (
            config.system != "B2" or config.device != "cuda" or config.precision != "float32"
            or config.models != {"siglip": SIGLIP} or config.revisions != {"siglip": SIGLIP_REVISION}):
        raise ValueError("This worker accepts the pinned frame index settings on a GPU only")


def save_raw(directory, result):
    """Store a worker result as JSON, a plain .npy array and JPEG files (no pickle)."""
    import numpy as np

    directory.mkdir(parents=True, exist_ok=True)
    report = {key: value for key, value in result.items() if key not in ("vectors", "jpegs")}
    if "vectors" in result:
        np.save(directory / "vectors.npy", result["vectors"], allow_pickle=False)
        for position, content in enumerate(result["jpegs"]):
            (directory / f"{position:05d}.jpg").write_bytes(content)
        report["jpeg_count"] = len(result["jpegs"])
    text = json.dumps(report, default=lambda value: value.tolist())  # numpy scalars
    (directory / "report.json").write_text(text, encoding="utf-8")  # written last: marks completion


def load_raw(directory):
    import numpy as np

    report = json.loads((directory / "report.json").read_bytes())
    count = report.pop("jpeg_count", None)
    if count is not None:
        report["vectors"] = np.load(directory / "vectors.npy", allow_pickle=False)
        report["jpegs"] = [(directory / f"{position:05d}.jpg").read_bytes() for position in range(count)]
    return report
