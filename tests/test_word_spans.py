from types import SimpleNamespace

import numpy as np
import pytest

from vi.search.index import TimedWord, WordTimeline
from vi.search.settings import SearchSettings
from vi.search.word_spans import WordSpanSearch


def test_subsecond_proposals_respect_passage_ranges_and_deduplicate():
    words = (TimedWord(0.1, 0.3, " orbit"), TimedWord(0.3, 0.6, " probe"),
             TimedWord(8.2, 8.5, " satellite"))
    index = SimpleNamespace(
        timeline=WordTimeline(words, ((0, 2), (1, 2), (2, 3)), "speech"),
        passages=[SimpleNamespace(text=t) for t in ("orbit probe", "probe", "satellite")],
        provenance=None, embeddings=np.empty((3, 0)),
    )
    search = WordSpanSearch(index, SearchSettings(dense_weight=0))
    spans = search.rank("satellite", None)
    assert (spans[0].start, spans[0].end) == (8.2, 8.5)
    assert sorted((s.start, s.end) for s in spans) == [
        (0.1, 0.3), (0.1, 0.6), (0.3, 0.6), (8.2, 8.5)
    ]


def test_word_span_variant_requires_timing():
    with pytest.raises(ValueError, match="word-timed"):
        WordSpanSearch(SimpleNamespace(timeline=None), SearchSettings(dense_weight=0))
