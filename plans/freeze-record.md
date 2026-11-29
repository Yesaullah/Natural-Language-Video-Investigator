# Freeze record (readable copy)

Written 2026-11-29T00:40:32+05:00 by an AI run in an interactive session. The record of authority is [`index/overnight/freeze/freeze-2026-11-29.json`](../index/overnight/freeze/freeze-2026-11-29.json), which stays on this laptop. Check it with:

```powershell
.\index\pilot-venv\Scripts\python.exe -B -m scripts.freeze_record --check index/overnight/freeze/freeze-2026-11-29.json
```

## Choice

- Held-out system: **baseline**. The frozen release rule keeps the baseline when a gate fails, and the completeness gate failed (complete answers 14 baseline, 11 candidate).
- Primary result: **never abstain**.
- Secondary result: **frozen public-calibration threshold**, 0.9908270025851997, accepted when confidence is at least the threshold.
- Match rule: rank-one result, IoU at least 0.5.
- Demo default (development only): `candidate`.

## Model revisions

| Use | Revision |
|---|---|
| text_embed | `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` |
| whisper | `0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf` |
| siglip | `dd658faac399427308559e2c3ac1e99cbe43845d` |
| caption (captions) | `ebb281ec70b05090aa6165b016eac8ec08e71b17` |
| text_embed (captions) | `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3` |

## Hashes

| File | SHA-256 |
|---|---|
| `app/catalog.json` | `2429a1efad0732823acdc9d4e1cafa04b6b8ce55f6f9341df73dc9b4197c4762` |
| `data/tl/manifest.json` | `783da7f15fabd4880b66598632608a828d65b252a1383f42712b4bc2332c571f` |
| `index/charades-sta-dev/config-0e837fb426ee865b.json` | `a7f93ea7d0b3a210b26429f8235b82e6ed4fd27bd8896129e29e34795ce560ec` |
| `index/public-calibration/ytcommentqa/calibration-check.json` | `34616bc88326b8f68720e093a43ddc6abfee53fb041d910471137cabfff7b139` |
| `index/public-calibration/ytcommentqa/calibration.json` | `25a7a8b092027e6e1decf78670d5504ed001403f543e14689183eae813629b4e` |
| `index/public-calibration/ytcommentqa/verified-review.csv` | `1babf3133f38d2fa2f9b8e1cbf301082dac3956366d5e2196aaa6dd62711b1c6` |
| `index/team-final-dev/protocol.json` | `984c525144c1ec1ef0e5b79ff555056708e267082944f71cc30e70f6e5a3b46c` |
| `run_demo.ps1` | `37525984ca05b489c35eaaf2e53b13455e620404933c9f14770c0b5cc9390139` |

Code files hashed: 83 under `vi/`, `scripts/` and `app/`. Dev index directories hashed: 28. Full list in the record.

## Git

HEAD when written: `e60e7add8bce49381d400a5a712514e1ff0d3d46`. 28 code files were not committed, so the HEAD commit alone does not contain the frozen code.

The maintainer committed the code on 2026-11-29 at 09:34 PKT as `9f52422` (not pushed at the 09:37 check). All 83 hashed code files, `app/catalog.json`, `data/tl/manifest.json` and `run_demo.ps1` are in that commit with the frozen text. Byte for byte, 64 match the record, 18 differ only because every line ending differs, and 4 (`scripts/team_final_inputs.py`, `vi/search/dense.py`, `vi/search/lexical.py`, `vi/search/release.py`) were frozen with mixed line endings. The working files match the record. A fresh checkout may fail the hash check on line endings alone, so run the held-out evaluation from the current working files.

## Pending

- Held-out label hash (custodian)
- Held-out input hash (built after the freeze)
- Independent verification of the held-out labels (the custodian's statement is in [EXPERIMENTS.md](../EXPERIMENTS.md); sound-on viewing is still to be confirmed)
