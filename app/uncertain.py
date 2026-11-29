"""Search speech and frames together when the query text gives the router no cue."""
from vi.schema import SearchResult
from vi.search.release import SPEECH, VISUAL, frame_candidates, mix_candidates


def uncertain(searcher, query):
    """No speech cue, no visual cue, and both kinds of index available for this video."""
    both = bool(searcher.transcript.index.passages) and bool(searcher.frames.index.frames)
    return both and not SPEECH.search(query) and not VISUAL.search(query)


def search_both_when_uncertain(searcher, query):
    """The candidate search, except that an uncertain query takes the candidate's mixed path."""
    if not uncertain(searcher, query):
        return searcher.search(query, "candidate")
    speech = searcher.candidate_speech(query)
    frames = frame_candidates(searcher.frames, query, searcher.captions)
    ranked = mix_candidates(speech, frames)
    return SearchResult(abstained=not ranked, confidence=ranked[0].confidence if ranked else 0,
                        route="mixed", results=[item.window for item in ranked]), {
        "requested_route": "mixed", "winning_modality": ranked[0].modality if ranked else None,
        "ranked": [item.audit() for item in ranked],
        "route_candidates": {"transcript": [item.audit() for item in speech],
                             "frame": [item.audit() for item in frames]},
        "route_uncertain": True,
    }
