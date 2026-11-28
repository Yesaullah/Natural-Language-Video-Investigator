"""Query-only routing and release playback over verified, preloaded indexes."""

from dataclasses import dataclass, replace
import re

import numpy as np
from scipy.special import expit

from vi.schema import CandidateWindow, Evidence, SearchResult
from vi.search.b2_playback import FIXED_PLAYBACK_WIDTH_S, fixed_window
from vi.search.dense import cosine_scores
from vi.search.lexical import LexicalIndex, tokenize, weighted_bm25


SPEECH = re.compile(r"\b(?:say|says|explain|explains|narrator|why|recommend|choose|parameter)\b", re.I)
VISUAL = re.compile(
    r"\b(?:show(?:n|s|ing)?|visible|look(?:s|ed|ing)?\s+like|screens?|"
    r"click(?:s|ed|ing)?|switch(?:es|ed|ing)?|select(?:s|ed|ing)?|chang(?:e|es|ed|ing)|"
    r"mov(?:e|es|ed|ing)|fold(?:s|ed|ing)?|hold(?:s|ing)?|held|push(?:es|ed|ing)?|"
    r"pull(?:s|ed|ing)?|send(?:s|ing)?|sent)\b", re.I,
)
PUNCTUATION = re.compile(r"""[.!?]["'’”\])}]*$""")
CAUSAL = re.compile(r"\b(?:why|what (?:is|was) the reason|for what reason)\b", re.I)
CONTINUATION = re.compile(r"^(?:because|so that|in order to)\b", re.I)


def route_query(query: str, *, speech: bool, frames: bool) -> tuple[str, str]:
    if not query.strip():
        raise ValueError("Query must contain non-whitespace text")
    spoken, visual = bool(SPEECH.search(query)), bool(VISUAL.search(query))
    if spoken and visual:
        requested = "mixed"
    elif spoken or (not visual and speech):
        requested = "spoken"
    else:
        requested = "visual"
    if speech and frames:
        return requested, requested
    return requested, "spoken" if speech else "visual" if frames else "empty"


def sentence_ranges(words):
    """Return half-open word ranges on the global timeline."""
    start = 0
    for pos in range(1, len(words)):
        previous = words[pos - 1]
        if (PUNCTUATION.search(previous.text.rstrip()) or pos - start == 30
                or words[pos].start_s - previous.end_s >= 1):
            yield start, pos
            start = pos
    if words:
        yield start, len(words)


def bounds(window):
    return window.start_s, window.end_s


@dataclass(frozen=True)
class Ranked:
    window: CandidateWindow
    modality: str
    source: tuple[int, ...]
    rank: int
    confidence: float
    evidence_bounds: tuple[float, float]
    raw_score: float
    details: dict

    def audit(self):
        return {"modality": self.modality, "source": self.source, "rank": self.rank,
                "raw_score": self.raw_score, "confidence": self.confidence,
                "evidence_bounds_s": self.evidence_bounds, "playback_bounds_s": bounds(self.window),
                **self.details}


def distinct(items):
    seen = set()
    for item in items:
        key = bounds(item.window)
        if key not in seen:
            seen.add(key)
            yield item


class SentenceSearch:
    def __init__(self, transcript, corpus_vectors):
        self.transcript = transcript
        timeline = transcript.index.timeline
        self.words = timeline.words
        self.sentences = list(sentence_ranges(self.words))
        self.ranges = self.sentences + [
            (left[0], right[1]) for left, right in zip(self.sentences, self.sentences[1:])
        ]
        self.texts = [self.excerpt(pair) for pair in self.ranges]
        self.lexical = LexicalIndex(self.texts, transcript.settings.lexical)
        self.corpus_vectors = corpus_vectors
        self.vectors = None
        self.following = {first: stop for first, stop in self.sentences}

    def excerpt(self, pair):
        return "".join(word.text for word in self.words[slice(*pair)]).strip()

    def interval(self, pair):
        first, stop = pair
        duration = self.transcript.index.video.duration_s
        return max(0.0, self.words[first].start_s), min(duration, self.words[stop - 1].end_s)

    def rank(self, query, encoder, fit):
        index = self.transcript.index
        scores = self.transcript.score(query, encoder)
        passages = sorted(range(len(index.passages)),
                          key=lambda i: (-scores.combined[i], index.passages[i].unit_id))[:3]
        anchors = [index.timeline.ranges[i] for i in passages]
        touched = {pos for pos, (first, stop) in enumerate(self.sentences)
                   if any(first < end and start < stop for start, end in anchors)}
        count = len(self.sentences)
        candidates = sorted(touched | {count + pos for pos in range(count - 1)
                                      if pos in touched or pos + 1 in touched})
        if not candidates:
            return []
        if self.vectors is None:
            self.vectors = self.corpus_vectors(self.texts)
        terms = tokenize(query)
        lexical = weighted_bm25(self.lexical.score(terms), len(terms), 0.5)
        dense = cosine_scores(self.vectors, encoder(query))
        ranked = []
        for pos in candidates:
            pair = self.ranges[pos]
            start, end = self.interval(pair)
            if start >= end:
                continue
            raw = float(lexical[pos] + 0.5 * dense[pos])
            score = (raw - fit.mean) / fit.scale
            window = CandidateWindow(start_s=start, end_s=end, score=raw,
                                     path_scores={"transcript": raw},
                                     evidence=Evidence(transcript=[self.texts[pos]]))
            ranked.append(Ranked(window, "transcript", pair, 0, float(expit(score)), (start, end), raw,
                                 {"passage_ids": passages, "bm25_contribution": float(lexical[pos]),
                                  "cosine": float(dense[pos]), "standardized_score": score}))
        ranked.sort(key=lambda item: (-item.raw_score, duration(item), item.window.start_s, item.source))
        output = []
        for rank, item in enumerate(ranked, 1):
            item = replace(item, rank=rank)
            stop = item.source[1]
            if CAUSAL.search(query) and stop in self.following:
                continuation = stop, self.following[stop]
                if CONTINUATION.search(self.excerpt(continuation)):
                    expanded = item.source[0], continuation[1]
                    _, end = self.interval(expanded)
                    if end > item.window.end_s:
                        window = item.window.model_copy(update={"end_s": end,
                                                               "evidence": Evidence(transcript=[self.excerpt(expanded)])})
                        item = replace(item, window=window, details={**item.details, "playback_word_range": expanded})
            output.append(item)
        return take_five(output)


def duration(item):
    return item.window.end_s - item.window.start_s


def take_five(items):
    return list(distinct(items))[:5]


def local_captions(window, anchor, captions):
    local = []
    start, end = bounds(window)
    for unit_id, text, samples in captions:
        times = [time for time in samples if start <= time < end]
        if times:
            nearest = min(times, key=lambda time: (abs(time - anchor), time))
            local.append((abs(nearest - anchor), unit_id, nearest, text))
    return [{"caption_id": unit_id, "timestamp_s": time, "text": text}
            for _, unit_id, time, text in sorted(local)[:3]]


def frame_candidates(search, query, captions):
    bins, frames, _ = search.project(query)
    ranked = []
    for rank, (window, frame) in enumerate(search.ranked_anchors(bins, frames), 1):
        original = bounds(window)
        start, end = fixed_window(frame.t_s, search.index.video.duration_s, FIXED_PLAYBACK_WIDTH_S)
        window = window.model_copy(update={"start_s": start, "end_s": end})
        local = local_captions(window, frame.t_s, captions)
        evidence = window.evidence.model_copy(update={"captions": [cap["text"] for cap in local]})
        window = window.model_copy(update={"evidence": evidence})
        raw = window.path_scores["frame"]
        ranked.append(Ranked(window, "frame", (frame.frame_id,), rank, raw, (frame.t_s, frame.t_s), raw,
                             {"original_bounds_s": original, "local_captions": local,
                              "anchor_timestamp_s": frame.t_s, "standardized_score": window.score}))
    return take_five(ranked)


def agrees(a, b):
    overlap = min(a.window.end_s, b.window.end_s) - max(a.window.start_s, b.window.start_s)
    return overlap >= 0.5 * min(duration(a), duration(b))


def mix_candidates(speech, frames):
    ranked = []
    for primary, opposite in ((speech, frames), (frames, speech)):
        for item in primary:
            partner = next((other for other in opposite if agrees(item, other)), None)
            vote = 1 / (60 + item.rank)
            notes = {"selection_reason": "mixed own-route vote"}
            evidence = item.window.evidence
            if partner is not None:
                vote += 1 / (60 + partner.rank)
                notes = {"selection_reason": "mixed overlap corroboration",
                         "corroboration": partner.audit()}
                other = partner.window.evidence
                evidence = Evidence(frames=evidence.frames + other.frames,
                                    transcript=evidence.transcript + other.transcript,
                                    captions=evidence.captions + other.captions)
            window = item.window.model_copy(update={"score": vote, "evidence": evidence})
            ranked.append(replace(item, window=window, details={**item.details, **notes}))
    ranked.sort(key=lambda item: (-item.window.score, duration(item), item.window.start_s,
                                  item.modality != "transcript", item.source))
    return take_five(ranked)


class ReleaseSearch:
    def __init__(self, transcript, encoder, speech_fit, frames, corpus_vectors, captions=()):
        self.transcript = transcript
        self.encoder = encoder
        self.speech_fit = speech_fit
        self.frames = frames
        self.captions = captions
        self.sentences = None
        self.corpus_vectors = corpus_vectors

    def baseline_speech(self, query):
        result = self.transcript.search(query, self.encoder, self.speech_fit)
        return [Ranked(window, "transcript", (rank,), rank, float(expit(window.score)), bounds(window),
                       window.score * self.speech_fit.scale + self.speech_fit.mean,
                       {"selection_reason": "B1 playback", "standardized_score": window.score})
                for rank, window in enumerate(result.results, 1) if window.evidence.transcript]

    def baseline_frames(self, query):
        result = self.frames.search(query, playback="fixed-8s")
        bins, frames, _ = self.frames.project(query)
        original = self.frames.ranked_anchors(bins, frames)
        return [Ranked(window, "frame", (frame.frame_id,), rank, window.path_scores["frame"],
                       (frame.t_s, frame.t_s), window.path_scores["frame"],
                       {"selection_reason": "B2 playback", "anchor_timestamp_s": frame.t_s,
                        "original_bounds_s": bounds(raw)})
                for rank, (window, (raw, frame)) in enumerate(zip(result.results, original, strict=True), 1)]

    def candidate_speech(self, query):
        if self.sentences is None:
            if self.transcript.index.timeline is None:
                return self.baseline_speech(query)[:1]
            self.sentences = SentenceSearch(self.transcript, self.corpus_vectors)
        return self.sentences.rank(query, self.encoder, self.speech_fit) or self.baseline_speech(query)[:1]

    def search(self, query: str, variant: str) -> tuple[SearchResult, dict]:
        requested, route = route_query(query, speech=bool(self.transcript.index.passages),
                                       frames=bool(self.frames.index.frames))
        speech, frames = [], []
        if variant == "baseline":
            if route == "spoken":
                speech = self.baseline_speech(query)
            elif route != "empty":
                frames = self.baseline_frames(query)
            ranked = speech or frames
        elif variant == "candidate":
            if route in {"spoken", "mixed"}:
                speech = self.candidate_speech(query)
            if route in {"visual", "mixed"}:
                frames = frame_candidates(self.frames, query, self.captions)
            ranked = mix_candidates(speech, frames) if route == "mixed" else speech or frames
        else:
            raise ValueError(f"Unknown release variant: {variant}")
        return SearchResult(abstained=not ranked, confidence=ranked[0].confidence if ranked else 0,
                            route=route, results=[item.window for item in ranked]), {
            "requested_route": requested, "winning_modality": ranked[0].modality if ranked else None,
            "ranked": [item.audit() for item in ranked],
            "route_candidates": {"transcript": [item.audit() for item in speech],
                                 "frame": [item.audit() for item in frames]},
        }
