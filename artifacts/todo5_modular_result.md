# OrganForge compositional skill demo — two organs, one frozen host

Demonstrates the product-level loop: one frozen host, two independently trained
skills, both mounted at once, conservative routing (at most one fires per
request), and bit-identical revert after unmounting.

Model: `SmolLM2-135M-Instruct`, bus layer 28, rank-8 sockets, seed 0.
Skills on the same 64 semantic train words:
- `Task ALPHA.`: animal -> A, object -> B (prefill-only scale 1000)
- `Task BETA.`: animal -> B, object -> A (reverse mapping)

Evaluation: mixed set of 16 held-out words per task (32 requests).

| Condition | Accuracy | Notes |
|---|---|---|
| Base (no organ) | 12.5% | 2 / 16 ALPHA + 3 / 16 BETA |
| Both mounted, routed | 56.25% | ALPHA 56.25% (+50 pp, p=0.0078); BETA 56.25% (+37.5 pp, p=0.146) |
| After unmount (revert) | bit-identical to base | all raw completions/parsed/grader identical |

Invariants (all true):
- BaseMut=0 and host fingerprint unchanged after both trainings
- gradient isolation for both sockets
- zero-init no-op for both sockets
- at most one injection per request: 32 total (16 ALPHA + 16 BETA), each hook
  8 skipped calls per item
- bit-identical revert after removing both hooks
- sealed receipt verified offline (`organforge verify`)

Artifacts: `artifacts/todo5/modular_demo/` (manifest, per-item JSONL,
summary, run.db). Wall time 220.5 s.
