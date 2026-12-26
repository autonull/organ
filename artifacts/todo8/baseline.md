# TODO8 baseline integrity gate

- Git revision at start: `1bfaeaa` (TODO8 v8 plan; parent `cf083aa` TODO7 close).
- `organforge prove --json`: PASS (7/7 checks).
- `python tools/verify_artifacts.py`: checked 110, failed 0.
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`: 579 passed, 89 skipped.
- `python -m organforge.experiments.defect_check`: DEFECT CHECK PASSED.

Post-§2 consolidation gate (after unified slice builder, deterministic B init,
service delegation, full conditions presets, matched-LoRA arm, gate hardening):
- `organforge prove --json`: PASS.
- `python tools/verify_artifacts.py`: checked 121, failed 0 (11 new dev receipts).
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`: 579 passed, 89 skipped.
- `python -m organforge.experiments.defect_check`: DEFECT CHECK PASSED.
