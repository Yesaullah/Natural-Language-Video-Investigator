"""Experimental B1 word-span retrieval and local labeled-pilot evaluation."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path

from vi.eval.metrics import best_iou_with_gold
from vi.search.dense import QwenQueryEncoder
from vi.search.index import load_transcript_index
from vi.search.lexical import LexicalIndex, tokenize
from vi.search.pipeline import TranscriptSearch
from vi.search.settings import SearchSettings


@dataclass(frozen=True)
class Span:
    start: float
    end: float
    text: str
    parent_score: float


class WordSpanSearch:
    """Refine five B1 passages using fixed word counts and local BM25 evidence."""

    widths = (1, 2, 4, 8, 16, 32)

    def __init__(self, index, settings):
        if index.timeline is None:
            raise ValueError("Word-span search requires a word-timed transcript index")
        self.timeline = index.timeline
        self.search = TranscriptSearch(index, settings)

    def rank(self, query, encoder):
        scores = self.search.score(query, encoder).combined
        parents = sorted(range(len(scores)), key=lambda i: (-scores[i], i))[:5]
        candidates = {}
        for parent in parents:
            first, stop = self.timeline.ranges[parent]
            words = self.timeline.words
            for i in range(first, stop):
                for width in self.widths:
                    if i + width > stop:
                        break
                    selected = words[i:i + width]
                    start = selected[0].start_s
                    end = max(word.end_s for word in selected)
                    key = (start, end)
                    if end <= start or key in candidates:
                        continue
                    text = "".join(word.text for word in selected).strip()
                    candidates[key] = Span(start, end, text, float(scores[parent]))
        spans = list(candidates.values())
        if not spans:
            return []
        terms = tokenize(query)
        lexical = LexicalIndex([s.text for s in spans], self.search.settings.lexical)
        local = lexical.score(terms) / max(1, len(terms))
        return [
            spans[i] for i in sorted(range(len(spans)), key=lambda i: (
                -(spans[i].parent_score + local[i]), spans[i].start, spans[i].end
            ))
        ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("index", "labels", "baseline", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    index = load_transcript_index(args.index, "b1-modal-pilot", synthetic=False)
    settings = SearchSettings.model_validate(json.loads(args.baseline.read_text())["scoring_settings"])
    search = WordSpanSearch(index, settings)
    encoder = QwenQueryEncoder(index.meta.revisions["text_embed"])
    rows = []
    for label in json.loads(args.labels.read_text(encoding="utf-8")):
        spans = search.rank(label["query"], encoder)
        ious = [best_iou_with_gold((s.start, s.end), label["gold_windows"]) for s in spans]
        first_hit = next((i for i, score in enumerate(ious, 1) if score >= 0.5), None)
        rows.append(dict(id=label["id"], query=label["query"], candidates=len(spans),
                         first_hit_rank=first_hit, best_iou=max(ious, default=0),
                         top_iou=ious[0] if spans else 0, top=vars(spans[0]) if spans else None))
    report = dict(variant="B1-word-span", widths=search.widths, settings=settings.model_dump(),
                  index_hashes=index.file_hashes, queries=len(rows),
                  candidate_hits=sum(r["first_hit_rank"] is not None for r in rows),
                  rank_one_hits=sum(r["first_hit_rank"] == 1 for r in rows), results=rows)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
