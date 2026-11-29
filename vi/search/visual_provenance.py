"""Content identities for independently publishable frame and caption indexes."""

import hashlib
import json
from pathlib import Path
import re
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from vi.schema import IndexMeta, VideoMetadata

SIGLIP_MODELS = {
    "google/siglip2-so400m-patch16-384": 1152,
    "google/siglip2-base-patch16-224": 768,
}
CAPTION_MODELS = {"Qwen/Qwen3-VL-4B-Instruct", "Qwen/Qwen3-VL-2B-Instruct"}
TEXT_MODEL = "Qwen/Qwen3-Embedding-0.6B"


def digest(data) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


class VisualConfig(BaseModel, frozen=True, extra="forbid"):
    system: Literal["B2", "B3"]
    models: dict[str, str]
    revisions: dict[str, str]
    dimension: int = Field(gt=0)
    device: Literal["cpu", "cuda"]
    precision: Literal["float32", "float16", "bfloat16"]
    indexing: dict

    @model_validator(mode="after")
    def check_models(self):
        expected = {"siglip"} if self.system == "B2" else {"caption", "text_embed"}
        if self.models.keys() != expected or self.revisions.keys() != expected:
            raise ValueError("Real visual model roles do not match the modality")
        if any(not re.fullmatch(r"[0-9a-f]{40}", value) for value in self.revisions.values()):
            raise ValueError("Real visual models require full commit revisions")
        if self.system == "B2":
            if SIGLIP_MODELS.get(self.models["siglip"]) != self.dimension:
                raise ValueError("Invalid SigLIP model or vector dimension")
        elif (self.models["caption"] not in CAPTION_MODELS
              or self.models["text_embed"] != TEXT_MODEL or self.dimension != 1024):
            raise ValueError("Invalid caption or text embedding model or dimension")
        if not self.indexing:
            raise ValueError("Missing visual indexing settings")
        return self

    @property
    def config_hash(self) -> str:
        return digest(self.model_dump(mode="json"))

    def directory(self, parent: Path, video: VideoMetadata) -> Path:
        return parent / self.system / digest([video.sha256, self.config_hash])[:24]


def check_real_metadata(raw: dict, meta: IndexMeta, config: VisualConfig) -> int:
    if (meta.config_hash != config.config_hash or raw.get("visual_config") != config.model_dump(mode="json")
            or meta.models != config.models or meta.revisions != config.revisions):
        raise ValueError("Visual model or configuration provenance mismatch")
    return config.dimension


def check_real_video(raw: dict, video: VideoMetadata, expected: VideoMetadata | None = None,
                     *, allow_reserved: bool = False) -> None:
    source = video.dataset, video.split
    dev = source in {("charades-sta", "dev"), ("team", "dev"), ("demo", "upload")}
    reserved = allow_reserved and expected is not None and source in {
        ("team", "test"), ("charades-sta", "cal"), ("tvr", "cal"), ("ytcommentqa", "cal"),
    }
    if (not (dev or reserved)
            or not re.fullmatch(r"[0-9a-f]{64}", video.sha256)
            or raw.get("media_sha256") != video.sha256
            or (expected is not None and video != expected)):
        raise ValueError("Visual media or split provenance mismatch")


def check_real_artifacts(raw, checked_hashes):
    if raw.get("content_sha256") != checked_hashes:
        raise ValueError("Real visual index content SHA-256 mismatch")
