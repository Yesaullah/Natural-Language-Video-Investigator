"""Server-side registry of retrieval variants.

Adding a variant needs only a new entry in VARIANTS; the key is what the UI
sends and ``release_variant`` is the string handed to ReleaseSearch.search.
"""
from dataclasses import dataclass


class UnknownVariant(KeyError):
    """Raised when a variant key is not in the registry."""


@dataclass(frozen=True)
class Variant:
    key: str
    label: str
    description: str
    default: bool = False
    release_variant: str = ""
    postprocess: str = ""  # name of an app-side result post-processor; "" = none
    search: str = ""  # name of an app-side search that replaces ReleaseSearch.search; "" = none

    def __post_init__(self):
        if not self.release_variant:
            object.__setattr__(self, "release_variant", self.key)

    def public(self):
        return {"key": self.key, "label": self.label, "description": self.description,
                "default": self.default}


COMPACT_OVERLAP = 0.8


def overlaps_too_much(a, b, threshold=COMPACT_OVERLAP):
    """True when the temporal overlap exceeds ``threshold`` of the SHORTER window.

    Same overlap definition as vi.search.release.agrees (min end - max start against
    the shorter duration) but strict ``>`` and 0.8. Purely temporal: modality is ignored.
    """
    overlap = min(a.end_s, b.end_s) - max(a.start_s, b.start_s)
    return overlap > threshold * min(a.end_s - a.start_s, b.end_s - b.start_s)


def compact_duplicates(result, audit):
    """Drop nested near-duplicate windows, keeping the best-ranked of each group.

    Walks results in rank order and discards a window overlapping an already kept one
    by more than 80% of the shorter duration. ``audit["ranked"]`` is filtered by the
    same indexes so it stays aligned; ``route_candidates`` and every other audit key are
    untouched. Inputs are not mutated. Ranks are positional downstream, so they are
    contiguous from 1. ``confidence``/``abstained``/``route``/``winning_modality`` come
    from rank 1, which is always kept.
    """
    windows = result.results
    ranked = audit.get("ranked", [])
    if len(windows) != len(ranked):
        raise ValueError("result windows and audit entries differ in length")
    keep = []
    for i, window in enumerate(windows):
        if not any(overlaps_too_much(window, windows[j]) for j in keep):
            keep.append(i)
    if windows:
        assert keep and keep[0] == 0, "rank 1 must survive compaction"
    if len(keep) == len(windows):
        return result, audit
    return (result.model_copy(update={"results": [windows[i] for i in keep]}),
            {**audit, "ranked": [ranked[i] for i in keep]})


def prefer_complete(result, audit):
    """Move the best-ranked transcript window that contains a transcript rank one to rank one.

    Speech candidates are single sentences and adjacent pairs, so a container adds the sentence
    before or after. The other windows keep their order. ``confidence`` and ``abstained`` stay
    those of the original rank one, and no window is added, changed or removed. Inputs are not
    mutated; each audit entry keeps its original ``rank``.
    """
    windows = result.results
    ranked = audit.get("ranked", [])
    if len(windows) != len(ranked):
        raise ValueError("result windows and audit entries differ in length")
    if not windows or ranked[0]["modality"] != "transcript":
        return result, audit
    first = windows[0]
    found = next((i for i in range(1, len(windows))
                  if ranked[i]["modality"] == "transcript"
                  and windows[i].start_s <= first.start_s and windows[i].end_s >= first.end_s), None)
    if found is None:
        return result, audit
    order = [found, *(i for i in range(len(windows)) if i != found)]
    entries = [ranked[i] for i in order]
    entries[0] = {**entries[0], "promoted_from_rank": found + 1}
    return (result.model_copy(update={"results": [windows[i] for i in order]}),
            {**audit, "ranked": entries})


POSTPROCESSORS = {"compact": compact_duplicates, "complete": prefer_complete}


VARIANTS = {
    "candidate": Variant(
        "candidate", label="Candidate (development)",
        description="Bounded windows with sentence-level speech ranking and frame captions.",
        default=True),
    "baseline": Variant(
        "baseline", label="Baseline (development)",
        description="Frozen B1/B2 playback without sentence ranking or frame captions.",
        default=False),
    "candidate-compact": Variant(
        "candidate-compact", label="Candidate, merged duplicates (development)",
        description="The candidate ranking with nested near-duplicate windows merged "
                    "(overlap above 80% of the shorter window); may return fewer than five.",
        default=False, release_variant="candidate", postprocess="compact"),
    "candidate-complete": Variant(
        "candidate-complete", label="Candidate, fuller spoken answers (development)",
        description="The candidate ranking, but a longer spoken result that contains the top "
                    "match and a neighbouring sentence is shown first.",
        default=False, release_variant="candidate", postprocess="complete"),
    "candidate-both": Variant(
        "candidate-both", label="Candidate, search both when unsure (development)",
        description="The candidate, but a question that does not say whether to search speech "
                    "or picture searches both.",
        default=False, release_variant="candidate", search="both-when-uncertain"),
}


def apply_postprocess(variant, result, audit):
    if not variant.postprocess:
        return result, audit
    return POSTPROCESSORS[variant.postprocess](result, audit)


def _both_when_uncertain(searcher, query):
    from app.uncertain import search_both_when_uncertain  # loads the retrieval modules

    return search_both_when_uncertain(searcher, query)


SEARCHERS = {"both-when-uncertain": _both_when_uncertain}


def run_search(searcher, variant, query):
    """One variant's search over one video's searcher, including any post-processor."""
    if variant.search:
        result, audit = SEARCHERS[variant.search](searcher, query)
    else:
        result, audit = searcher.search(query, variant.release_variant)
    return apply_postprocess(variant, result, audit)


def default_variant():
    defaults = [v for v in VARIANTS.values() if v.default]
    if len(defaults) != 1:
        raise RuntimeError("Exactly one default variant is required")
    return defaults[0]


def get_variant(key=None):
    if key is None:
        return default_variant()
    try:
        return VARIANTS[key]
    except (KeyError, TypeError):
        raise UnknownVariant(f"unknown_variant: {key!r}") from None


def list_variants():
    return [v.public() for v in VARIANTS.values()]
