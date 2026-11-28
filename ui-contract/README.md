# ui-contract

HTTP contract between the demo UI and the FastAPI backend. `app/dto_models.py` (pydantic) is the single source of truth; `openapi.json` and `mock/*.json` follow from it, so the UI can be built before the backend exists and the backend later conforms.

## Regenerate and check (from the repository root)

```
index\pilot-venv\Scripts\python.exe ui-contract/build_contract.py
index\pilot-venv\Scripts\python.exe ui-contract/validate_mocks.py
```

The first writes `openapi.json` (deterministic). The second validates every mock against its model and checks that every `$ref` in `openapi.json` resolves.

## Rules

- Everything in `mock/` is 100% synthetic (invented videos, transcripts, captions, timestamps). The mocks and `openapi.json` may be shared with Lovable. Nothing else in this repository may be.
- Never copy a real transcript, caption, question, filename or path into a mock or schema example. `tests/test_demo_contract.py` guards against path leakage.
- Real data comes only from the running API. The UI must not embed it.
