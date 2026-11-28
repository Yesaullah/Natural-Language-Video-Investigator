"""Pinned visual retrieval encoders and pixel-only caption generation."""

from dataclasses import asdict
from functools import lru_cache

import numpy as np

from vi.search.dense import EncoderIdentity

CAPTION_PROMPT = (
    "These frames are consecutive moments from a video, in order. In one sentence, describe "
    "what happens: who or what is present, what they do, and what changes. "
    "Mention any readable on-screen text."
)
PROBE_TEXT = "A person moves an object indoors."


def pooled(output):
    return output if hasattr(output, "norm") else output.pooler_output


class SiglipEncoder:
    def __init__(self, config, *, query=False, use_pread=False):
        import torch
        from transformers import AutoModel, AutoProcessor

        self.torch = torch
        self.device = config.indexing.get("query_device", config.device) if query else config.device
        self.dtype = getattr(torch, config.precision)
        self.text_lowercase = config.indexing["text_lowercase"]
        self.text_tokens = config.indexing["text_tokens"]
        model, revision = config.models["siglip"], config.revisions["siglip"]
        self.identity = EncoderIdentity(model, revision, config.dimension, None, False)
        self.processor = AutoProcessor.from_pretrained(model, revision=revision)
        if use_pread:
            from huggingface_hub import hf_hub_download
            from safetensors.torch import load_file
            from transformers import SiglipConfig, SiglipModel

            # The Windows custodian runtime can crash while slicing mapped tensors.
            weights = hf_hub_download(model, "model.safetensors", revision=revision, local_files_only=True)
            state = load_file(weights, backend="pread")
            model_config = SiglipConfig.from_pretrained(model, revision=revision, local_files_only=True)
            loaded = SiglipModel.from_pretrained(None, config=model_config, state_dict=state, dtype=self.dtype)
        else:
            loaded = AutoModel.from_pretrained(model, revision=revision, dtype=self.dtype)
        self.model = loaded.eval().to(self.device)
        self.scale = float(self.model.logit_scale.detach().float().exp().item())
        self.bias = float(self.model.logit_bias.detach().float().item())

    def image_inputs(self, images):
        return self.processor(images=images, return_tensors="pt").to(self.device, dtype=self.dtype)

    def text_inputs(self, texts):
        if self.text_lowercase:
            texts = [text.lower() for text in texts]
        return self.processor(text=texts, padding="max_length", max_length=self.text_tokens,
                              truncation=True, return_tensors="pt").to(self.device)

    def normalize(self, tensor):
        return self.torch.nn.functional.normalize(tensor.float()).cpu().numpy()

    def images(self, images):
        with self.torch.inference_mode():
            return self.normalize(pooled(self.model.get_image_features(**self.image_inputs(images))))

    def texts(self, texts):
        with self.torch.inference_mode():
            return self.normalize(pooled(self.model.get_text_features(**self.text_inputs(texts))))

    def direct(self, images, text):
        with self.torch.inference_mode():
            output = self.model(**self.image_inputs(images), **self.text_inputs([text]))
            return output.logits_per_image.float().sigmoid().cpu().numpy()[:, 0]


class CaptionEncoder:
    def __init__(self, config):
        from sentence_transformers import SentenceTransformer

        model, revision = config.models["text_embed"], config.revisions["text_embed"]
        self.device = config.indexing["embedding_device"]
        self.precision = config.indexing["embedding_precision"]
        self.identity = EncoderIdentity(model, revision, config.dimension, "query", False)
        self.model = SentenceTransformer(model, revision=revision, device=self.device,
                                         model_kwargs={"dtype": self.precision})
        self.model.default_prompt_name = None

    def corpus(self, texts):
        return self.model.encode(texts, normalize_embeddings=True).astype(np.float32)

    def texts(self, texts):
        return self.model.encode(texts, prompt_name="query", normalize_embeddings=True).astype(np.float32)


class PixelCaptioner:
    def __init__(self, config):
        import torch
        from transformers import AutoProcessor, Qwen3VLForConditionalGeneration

        self.torch = torch
        self.device = config.device
        self.dtype = getattr(torch, config.precision)
        model, revision = config.models["caption"], config.revisions["caption"]
        self.processor = AutoProcessor.from_pretrained(model, revision=revision)
        self.processor.tokenizer.padding_side = "left"
        self.model = Qwen3VLForConditionalGeneration.from_pretrained(
            model, revision=revision, dtype=self.dtype,
        ).eval().to(self.device)

    def generate(self, windows, prompt, cap):
        messages = [[{"role": "user", "content":
                     [{"type": "image", "image": frame} for frame in frames]
                     + [{"type": "text", "text": prompt}]}] for frames in windows]
        inputs = self.processor.apply_chat_template(
            messages, tokenize=True, add_generation_prompt=True, return_dict=True,
            return_tensors="pt", padding=True,
        ).to(self.device, dtype=self.dtype)
        with self.torch.inference_mode():
            output = self.model.generate(**inputs, do_sample=False, max_new_tokens=cap)
        tokens = output[:, inputs["input_ids"].shape[1]:]
        texts = self.processor.batch_decode(tokens, skip_special_tokens=True, clean_up_tokenization_spaces=False)
        image_id = self.model.config.image_token_id
        image_counts = (inputs["input_ids"] == image_id).sum(dim=1).tolist()
        eos = self.model.generation_config.eos_token_id
        eos_ids = {eos} if isinstance(eos, int) else set(eos or [])
        truncated = [len(row) == cap and not eos_ids.intersection(row) for row in tokens.tolist()]
        return [(text.strip(), count, hit_cap)
                for text, count, hit_cap in zip(texts, image_counts, truncated, strict=True)]


@lru_cache(maxsize=2)
def _load_encoder(config_json):
    from vi.search.visual_provenance import VisualConfig

    config = VisualConfig.model_validate_json(config_json)
    return SiglipEncoder(config, query=True) if config.system == "B2" else CaptionEncoder(config)


def query_vectors(config, texts):
    from time import perf_counter

    start = perf_counter()
    model = _load_encoder(config.model_dump_json())
    # Fixed batches keep the query vectors identical across fit, standalone and combined runs.
    vectors = {}
    ordered = sorted(set(texts))
    for offset in range(0, len(ordered), 16):
        batch = ordered[offset:offset + 16]
        vectors.update(zip(batch, model.texts(batch), strict=True))
    identity = {
        **asdict(model.identity), "device": model.device,
        "precision": config.indexing["embedding_precision"] if config.system == "B3" else config.precision,
    }
    return vectors, identity, model, perf_counter() - start


def query_cache_identity(config, texts):
    from vi.search.visual_provenance import digest

    identity = {"config_sha256": config.config_hash, "texts_sha256": digest(sorted(set(texts)))}
    return identity, digest(identity)[:24]
