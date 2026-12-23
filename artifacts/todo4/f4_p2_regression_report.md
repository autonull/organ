# TODO4 F4 — Original P2 configuration regression check

Run through the canonical runner (`organforge.experiments.runner`) with:
- Model: `SmolLM2-135M-Instruct`
- Skill: `hf_arithmetic_instruct`
- bus_layer=28, train_steps=50, lr=0.01, rank=8, max_new=32, chat template on
- Train delta scale=2.0, inference delta scale=10.0 (original settings, no tuning)
- Seeds: model_init=0, socket_init=0, dataset_order=0, generation=0
- Conditions: base, organ (original P2 comparison)

## Raw result
| Condition | Accuracy |
|---|---|
| Base | 75.00% (6/8) |
| Organ | 75.00% (6/8) |
| Lift | +0.00 pp |

Old artifact claimed base 75% / organ 87.5% (+12.5 pp). The old lift does not
survive the fixed harness and is recorded as a harness artifact.

## Invariants
- BaseMut=0: true
- Gradient isolation: true
- Zero-init no-op: true
- Injection count: 8 requests / 8 injections / 248 decode calls skipped (true)
- Receipt: sealed and verified offline, `d341976cd196af817a110f816abb9d0038cc2a0b8c25fa3d56154172a81a36fc`

Artifacts: `artifacts/todo4/f4_p2_regression/` (manifest, per-item records, summary, run.db).
Wall time: 143.9 s. Verdict: HOLD (regression check, no capability claim).
