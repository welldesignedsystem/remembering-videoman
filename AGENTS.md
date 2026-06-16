# AGENTS.md

## Project state

Very early skeleton — only `main.py` (stub) and `README.md` (architecture plan) exist. **No backend/ or frontend/ directories, no tests, no CI.** The README describes the full target app but nothing past Phase 0 is built.

## Key facts

- **Python 3.12** (`.python-version`), managed via `uv` (0.11.7 available)
- Dependencies in `pyproject.toml` are empty — add before coding
- `.venv/` already exists, `__pycache__/` and `*.pyc` are gitignored
- No lint, typecheck, or test config present yet (no `ruff`, `mypy`, `pytest` in deps)
- Single git commit (`932bd07` — initial commit)

## Available commands

```bash
uv run main.py          # run the stub
uv add <package>        # add a dependency
uv sync                 # sync from pyproject.toml
```

## Architecture plan

`README.md` is the canonical design doc. It specifies:

- **Backend**: FastAPI + boto3 (Bedrock Claude Haiku) + Pillow, in `backend/`
- **Frontend**: React + Vite + Zustand + Canvas API, in `frontend/`
- **Storage**: S3, no DB initially
- **7 phases** of incremental builds

Treat README as the source of truth for planned structure, API endpoints, and design decisions.
