# TODO9 baseline integrity gate

- Revision: `f88d0f87780163918b7d394998efab4bde0b1153` (plan, parent `e340faf` / `todo8-close`)
- Date: 2026-12-26
- `organforge prove --json`: overall PASS, 7 checks
- `python tools/verify_artifacts.py`: 205 checked, 0 failed
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`: 587 passed, 89 skipped
- `python -m organforge.experiments.defect_check`: PASSED (7 checks)
- GPU: NVIDIA GeForce RTX 3080, 10240 MiB, 9886 MiB free; PyTorch 2.16.0 CUDA available
- Cached hosts: SmolLM2-135M-Instruct, SmolLM2-360M, SmolLM2-135M,
  Qwen2.5-0.5B-Instruct, Qwen2.5-1.5B / -Instruct; cached datasets:
  ag_news, trec, dbpedia_14, sst2, bbh, gsm8k
