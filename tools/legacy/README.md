# Legacy experiment scripts (historical, non-canonical)

These scripts are kept only for historical provenance. They contain the
defective hook/seed implementations documented in `TODO4.md` and must not be
used for new results. Use the canonical runner instead:

```bash
python -m organforge.experiments.defect_check
python tools/run_experiment.py --help
```

TODO8 §2 archive (after T2 replaced their function by `tools/run_experiment.py`
and `tools/run_service_impact.py`): `explore_*.py`, `run_gated_service_demo.py`,
`probe_public_e2e.py`. Sealed artifacts from those scripts remain intact and
verify offline.
