# Natural-Language Video Investigator

Ask a question about a video and get ranked moments to play back, with the transcript, caption or
frame evidence behind each one. Course project for AI3007.

Search runs on the laptop CPU over three indexes built in advance: speech (faster-whisper with
Qwen3 embeddings and BM25), frames (SigLIP2) and captions (Qwen3-VL captions with Qwen3
embeddings). A FastAPI server serves a React page.

## Where to read

| What | File |
|---|---|
| Report | [report/draft.md](report/draft.md) |
| Demo script | [report/demo-script.md](report/demo-script.md) |
| Project plan | [video_investigator_plan.md](video_investigator_plan.md) |
| Experiment history, including failed attempts | [EXPERIMENTS.md](EXPERIMENTS.md) |
| Frozen system and held-out rules | [plans/freeze-record.md](plans/freeze-record.md) |
| Saved development results | [results/](results/) |
| Results page (open in a browser) | [report/dashboard.html](report/dashboard.html) |

## What a fresh clone can and cannot do

The repository holds code, tests, question manifests and result files. It does **not** hold videos,
indexes, model weights or the built page: `index/`, `app/media/`, `app/uploads/` and `ui/dist/` are
ignored by Git. Running the demo therefore needs those folders from the machine that built them, or
rebuilding them (see below). The steps in this file have been used on one Windows 11 laptop. A setup
on a second, clean machine has not been tested.

## Requirements

- Windows 11 and Windows PowerShell (`run_demo.ps1`); CPU only for search
- Python 3.13.13
- Node.js 24 and npm 11, only to build the page
- FFmpeg and ffprobe on `PATH`
- About 8 GB of RAM. Run one model-loading process at a time

## Setup

Create the environment where the scripts expect it:

```powershell
python -m venv index\pilot-venv
```

```powershell
.\index\pilot-venv\Scripts\python.exe -m pip install -r requirements-lock.txt
```

`requirements-lock.txt` lists the exact versions of the laptop environment. GPU indexing on Modal used
separate images defined in the Modal scripts.
`requirements-cpu.txt` is the older minimal list from the first milestone and does not cover the demo.

Build the page:

```powershell
Set-Location ui; npm ci; $env:VITE_USE_MOCK = 'false'; npx --no-install vite build; node scripts/make-static.mjs dist; Set-Location ..
```

## Data needed to run the demo

| Path | Content | How it was made |
|---|---|---|
| `index/pilot-model-cache/` | Pinned model weights; the demo runs offline | Downloaded from Hugging Face at the revisions in the [freeze record](plans/freeze-record.md) |
| `index/team-media/` | Original videos | Sources and licences are in [data/tl/manifest.json](data/tl/manifest.json) |
| `index/team-final-dev/`, `index/team-dev-visual/` | Indexes for six development videos | `scripts/team_final_inputs.py`, `scripts/team_dev_visual.py`, `scripts/modal_charades_captions.py` |
| `index/demo-extra/` | Indexes for four more videos | `scripts/demo_extra_index.py`, `scripts/demo_extra_modal.py` |
| `app/catalog.json`, `app/fits.json` | Video list and score scaling (tracked) | `app/build_catalog.py` |
| `app/media/` | H.264 playback copies | `app/make_proxies.py`, which also records their hashes in the catalog |

`app/catalog.json` records the SHA-256 of each video and playback copy, and a file that does not match
is rejected. The index builders read frozen inventories under `index/`; they reproduce this project's
runs and are not a one-command installer for new data.

## Run the demo

From the project folder:

```powershell
.\run_demo.ps1
```

Wait for `READY`, then open <http://127.0.0.1:8000>. The default search variant is `candidate`.
Video upload is off by default. `-LocalUpload` indexes an uploaded clip on the laptop (slow);
`-AllowModal` indexes it on a Modal GPU, which needs a configured Modal account and costs money.
Upload results are not evaluated.

## Tests

```powershell
.\index\pilot-venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider
```

Some tests read local files under `index/` and `app/media/`. Interface tests, from `ui/`:

```powershell
npm test
```

## Evaluation

Results and their limits are in the [report](report/draft.md). The six held-out videos were scored
once, on 29 November, by the label custodian's procedure:
[experiments/heldout/run_heldout.py](experiments/heldout/run_heldout.py). The frozen baseline's
first result matched 0 of 24 answerable questions. Held-out questions and labels are not in this
repository. Rebuild the results page after any result changes:

```powershell
.\index\pilot-venv\Scripts\python.exe -B experiments/dashboard/build_dashboard.py
```

Code under `vi/`, `scripts/` and `app/` is covered by the freeze record. Check it with:

```powershell
.\index\pilot-venv\Scripts\python.exe -B -m scripts.freeze_record --check index/overnight/freeze/freeze-2026-11-29.json
```
