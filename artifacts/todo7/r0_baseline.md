# TODO7 R0 — Baseline lock

- **Date:** 2026-12-25
- **Git revision:** `d97610efe45c8b26d4cdb687bacddcb264827ed6`
- **`organforge prove --json`:** overall PASS (all 7 checks PASS, run_id `4b523c21fc1d5ba9`)
- **`python tools/verify_artifacts.py`:** 70 bundles checked, 0 failed
- **`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`:** 566 passed, 89 skipped (77.00 s)
- **Host configs from HF cache `config.json`:**
  - `Qwen2.5-0.5B-Instruct`: 24 layers, hidden_size 896 → bus layer 18
  - `SmolLM2-135M-Instruct`: 30 layers, hidden_size 576 → bus layer 28
- **Results board:** `RESULTS.md` seeded with TODO5/6 sealed numbers and verify commands.
