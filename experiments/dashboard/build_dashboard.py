"""Build report/dashboard.html from saved result files. Aggregate numbers only.

    python -B experiments/dashboard/build_dashboard.py

Team dev numbers come from results/. The Charades-STA and NMSQA tables are read from
report/draft.md sections 4.1 and 4.2. The held-out section appears only when
results/heldout/aggregate.json holds the counts line printed after the one-time run.
"""

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "report/dashboard.html"
HELDOUT = "results/heldout/aggregate.json"


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8-sig"))


def esc(value):
    return html.escape(str(value))


def table(head, rows):
    cells = lambda tag, row: "".join(f"<{tag}>{esc(v)}</{tag}>" for v in row)
    body = "".join(f"<tr>{cells('td', row)}</tr>" for row in rows)
    return f"<div class=scroll><table><thead><tr>{cells('th', head)}</tr></thead><tbody>{body}</tbody></table></div>"


def bars(rows, top, series=()):
    """rows: (label, [(value, shown text), ...]); one bar per series in each row."""
    out = []
    if series:
        keys = "".join(f"<span><i class=s{n}></i>{esc(name)}</span>" for n, name in enumerate(series, 1))
        out.append(f"<div class=legend>{keys}</div>")
    for label, values in rows:
        group = []
        for n, (value, shown) in enumerate(values, 1):
            name = f"{series[n - 1]}: " if series else ""
            group.append(f"<div class=bar data-tip=\"{esc(label)}. {esc(name + shown)}\">"
                         f"<div class=track><div class='fill s{n}' style='width:{100 * value / top:.2f}%'></div></div>"
                         f"<span class=value>{esc(shown)}</span></div>")
        out.append(f"<div class=row><div class=label>{esc(label)}</div><div>{''.join(group)}</div></div>")
    return "".join(out)


def section(title, note, *parts):
    return f"<section><h2>{esc(title)}</h2><p class=note>{esc(note)}</p>{''.join(parts)}</section>"


def report_table(text, number):
    block = text.split(f"### {number} ", 1)[1].split("\n###", 1)[0]
    lines = [line for line in block.splitlines() if line.startswith("|")]
    cells = [[c.strip() for c in line.strip("|").split("|")] for line in lines]
    return cells[0], cells[2:]


def percent(cell):
    found = re.search(r"([\d.]+)%", cell)
    if found:
        return float(found.group(1))
    hits, total = re.search(r"(\d+)/(\d+)", cell).groups()
    return 100 * int(hits) / int(total)


def team_dev():
    base = load("results/rerank-attempt1/report.json")["summaries"]
    variants = dict(base)
    variants["candidate-complete"] = load("results/o2-candidate-complete/report.json")["summary"]["candidate-complete"]
    variants["candidate-both"] = load("results/o3-candidate-both/report.json")["summary"]["candidate-both"]
    order = ["baseline", "candidate", "candidate-complete", "candidate-both", "candidate-rerank"]
    total = variants["baseline"]["answerable"]
    chart = bars([(name, [(variants[name]["rank_one_hits"], f"{variants[name]['rank_one_hits']}/{total}")])
                  for name in order], total)
    rows = [(name, variants[name]["rank_one_hits"], variants[name]["top_five_hits"],
             f"{variants[name]['mean_iou']:.3f}") for name in order]
    return section(
        "Team development questions: first-result hits",
        "32 questions on six videos, 24 answerable; a hit is IoU 0.5 or more. Development data only. "
        "The last three variants were designed after seeing earlier dev results and none was adopted. "
        "candidate-both and candidate-complete scored below the candidate.",
        chart, table(("System", "First-result hits", "Top-five hits", "Mean IoU"), rows))


def question_types():
    data = load("results/report/by-query-type.json")["by_type"]
    names = [t for t in ("spoken", "visual", "temporal", "mixed") if t in data]
    top = max(data[t]["baseline"]["rows"] for t in names)
    chart = bars([(f"{t} ({data[t]['baseline']['rows']} questions)",
                   [(data[t][s]["raw_hits"], str(data[t][s]["raw_hits"])) for s in ("baseline", "candidate")])
                  for t in names], top, series=("Baseline", "Candidate"))
    rows = [(t, data[t]["baseline"]["rows"], data[t]["baseline"]["raw_hits"], data[t]["candidate"]["raw_hits"])
            for t in names]
    return section("Hits by labeled question type",
                   "Same 24 answerable dev questions. Counts this small do not rank question types.",
                   chart, table(("Type", "Questions", "Baseline hits", "Candidate hits"), rows))


def abstention():
    options = load("results/o7-abstention/dev-options.json")["options"]
    names = {"0_single_threshold": "One public threshold", "1_per_source": "Separate speech and frame thresholds",
             "2_never_abstain": "Never abstain"}
    rows = [(system, names[key], f"{v['accepted_hits']}/{v['positives']}",
             f"{v['false_answers']}/{v['negatives']}", f"{v['false_abstentions']}/{v['positives']}")
            for system, table_ in options.items() for key, v in table_.items()]
    return section("Abstention options on development questions",
                   "No option both keeps the correct answers and rejects the unanswerable questions.",
                   table(("System", "Rule", "Correct answers kept", "False answers", "False abstentions"), rows))


def public_benchmarks(text):
    _, visual = report_table(text, "4.1")
    chart = bars([(row[0], [(percent(row[1]), row[1])]) for row in visual], 100)
    first = section("Charades-STA development: visual retrieval",
                    "70 queries, first-result hits at IoU 0.5. The 8 s width was chosen on this same set. "
                    "Not comparable with published full-test results.",
                    chart, table(("System", "Hits", "95% interval"), visual))
    head, speech = report_table(text, "4.2")
    chart = bars([(row[0], [(percent(row[1]), row[1]), (percent(row[2]), row[2])]) for row in speech],
                 100, series=("Dev, 191 questions", "Human-speech test, 171"))
    second = section("NMSQA: speech retrieval",
                     "First-result hits. The extractor row is a diagnostic and is not part of the team-video systems.",
                     chart, table(head, speech))
    return first + second


def ranking_and_types():
    data = load("results/report/extra-metrics.json")
    sets = [("Dev", data["dev"]["systems"]), ("Held-out", data["held_out"]["systems"])]
    rows = []
    for name, systems in sets:
        for system, summary in systems.items():
            v = summary["all_answerable"]
            error = v["start_time_error_s"]
            rows.append((name, system, f"{v['hits_at_1']}/{v['answerable']}", f"{v['hits_at_5']}/{v['answerable']}",
                         f"{v['mrr_at_5']:.3f}", f"{error['median']} s ({error['overlapping_first_results']})"))
    first = section("Ranking and timestamps",
                    "IoU 0.5 or more counts for recall and MRR. Start-time error is the median over first results "
                    "that overlap a labeled interval (count in brackets). Computed after the held-out run.",
                    table(("Questions", "System", "Recall@1", "Recall@5", "MRR@5", "Start-time error"), rows))
    (system, summary), = data["held_out"]["systems"].items()
    rows = [(kind, v["answerable"], ", ".join(f"{route} {n}" for route, n in v["routes"].items()),
             v["hits_at_1"], v["hits_at_5"]) for kind, v in summary["by_type"].items() if v["answerable"]]
    second = section("Held-out by labeled question type",
                     f"Frozen {system}, answerable questions only. Counts this small do not rank question types.",
                     table(("Type", "Questions", "Routed to", "Recall@1", "Recall@5"), rows))
    return first + second


def captions():
    data = load("results/o6-caption-compare/summary.json")["summary"]
    rows = [(arm, v["windows"], v["truncated"], f"{v['seconds_per_window']:.2f}", f"{v['ocr_recall_mean']:.3f}")
            for arm, v in sorted(data.items())]
    return section("Caption settings",
                   "Three dev videos on a Modal T4. No setting passed every condition, so A (current) was kept. "
                   "Text recall is an automatic overlap with OCR output, not a human rating.",
                   table(("Setting", "Windows", "Cut off", "Seconds per window", "Text recall"), rows))


def heldout():
    title = "Held-out evaluation: six videos, 36 questions"
    if not (ROOT / HELDOUT).exists():
        return section(title, "No result is recorded.")
    data = load(HELDOUT)
    rows = []
    for key, name in (("primary_never_abstain", "Primary: never abstain"),
                      ("secondary_at_frozen_threshold", "Secondary: frozen threshold")):
        v = data[key]
        # The counts line names this field differently in its two blocks.
        kept = v["accepted_correct_hits"] if "accepted_correct_hits" in v else v["accepted_hits"]
        rows.append((name, f"{v['raw_hits']}/{v['positives']}", f"{kept}/{v['positives']}",
                     f"{v['false_answers']}/{v['negatives']}", f"{v['false_abstentions']}/{v['positives']}"))
    return section(title, "Frozen baseline, scored once. Aggregate counts only.",
                   table(("Rule", "First-result hits", "Correct answers kept", "False answers",
                          "False abstentions"), rows))


STYLE = """
:root{--surface:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--grid:#e4e3df;--s1:#2a78d6;--s2:#eb6834}
@media (prefers-color-scheme:dark){:root{--surface:#1a1a19;--ink:#f0efec;--ink2:#c3c2b7;--grid:#383835;--s1:#3987e5;--s2:#d95926}}
body{margin:0 auto;max-width:880px;padding:24px 16px;background:var(--surface);color:var(--ink);font:15px/1.5 system-ui,sans-serif}
h1{font-size:24px;margin:0 0 4px}h2{font-size:18px;margin:36px 0 4px}.note{color:var(--ink2);margin:0 0 12px}
.row{display:grid;grid-template-columns:minmax(120px,34%) 1fr;gap:12px;align-items:center;margin:8px 0}
.bar{display:grid;grid-template-columns:1fr 9.5em;gap:8px;align-items:center;min-height:18px;margin:2px 0}
.track{border-left:1px solid var(--ink2)}.fill{height:14px;border-radius:0 4px 4px 0}
.s1{background:var(--s1)}.s2{background:var(--s2)}.value{font-variant-numeric:tabular-nums;font-size:13px}
.legend{display:flex;gap:18px;font-size:13px}.legend i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13px;margin-top:12px}
th,td{text-align:left;padding:5px 8px;border-bottom:1px solid var(--grid);font-variant-numeric:tabular-nums}th{color:var(--ink2)}
#tip{position:fixed;display:none;pointer-events:none;background:var(--ink);color:var(--surface);padding:4px 8px;border-radius:4px;font-size:12px;max-width:320px}
"""

SCRIPT = """
const tip=document.getElementById('tip');
document.addEventListener('mousemove',e=>{const bar=e.target.closest('[data-tip]');
if(!bar){tip.style.display='none';return}tip.textContent=bar.dataset.tip;tip.style.display='block';
tip.style.left=Math.min(e.clientX+12,innerWidth-tip.offsetWidth-8)+'px';tip.style.top=(e.clientY+14)+'px'});
"""


def main():
    text = (ROOT / "report/draft.md").read_text(encoding="utf-8-sig")
    body = "".join([heldout(), ranking_and_types(), team_dev(), question_types(), abstention(), public_benchmarks(text), captions()])
    page = ("<!doctype html><html lang=en><head><meta charset=utf-8>"
            "<meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>Video Investigator results</title><style>{STYLE}</style></head><body>"
            "<h1>Video Investigator results</h1>"
            "<p class=note>Built from saved result files by experiments/dashboard/build_dashboard.py. "
            "Methods and limits are in report/draft.md.</p>"
            f"{body}<div id=tip></div><script>{SCRIPT}</script></body></html>")
    OUTPUT.write_text(page, encoding="utf-8")
    print(f"Wrote {OUTPUT.relative_to(ROOT).as_posix()} ({len(page)} characters)")


if __name__ == "__main__":
    main()
