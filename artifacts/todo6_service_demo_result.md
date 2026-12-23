# OrganForge service-level mount/router/revert demo

Candidate D from `TODO6.md`: run the canonical socket + router loop through the
product surface (`WorkbenchService`), not a standalone runner.

## Implementation
- `WorkbenchService.train` now accepts a canonical skill (skill object or
  registry id): builds CE-gradient targets, trains a frozen-host socket, checks
  zero-init no-op, and computes a last-token hidden-state prototype.
- `WorkbenchService.mount_organ` accepts per-organ sockets and prototypes,
  installs Law-18 cosine thresholds, and keeps legacy always-fire mounts.
- Router extracts the last-token hidden vector from `(batch, seq, d)` states and
  computes routing states with QUIET_HOST active.
- Service hook uses canonical prefill-only last-position injection and handles
  tuple layer outputs (HF transformers).
- HF adapter hidden states honor the tokenizer chat-template setting; service
  `infer` accepts `HFAdapter` Tier-B hosts.
- `tools/run_service_demo.py` drives train -> mount two organs -> mixed routing
  -> revert -> `organforge verify`.
- Regression test: `tests/integration/bus/test_service_composition.py`.

## Smoke result (SmolLM2-135M-Instruct, CPU)
Command: `python tools/run_service_demo.py --train-items 8 --eval-items 4
--train-steps 10 --max-new 2 --output artifacts/todo6/service_demo`

- Base accuracy: 25.0% (4 held-out/task, 8 mixed requests)
- Routed accuracy: 50.0% (+25 pp)
- Correct task routed: 8/8 requests; exactly one organ slot fires per request
- Slots: Task ALPHA. -> 1, Task BETA. -> 2
- Revert: bit-identical to base
- Invariants: BaseMut=0, gradient isolation, zero-init no-op, at-most-one fire,
  bit-identical revert — all true
- Sealed bundle verified by `organforge verify: OK`
- Wall time: 68.5 s

Artifacts: `artifacts/todo6/service_demo/` (manifest, per-item JSONL, summary,
sealed workspace `db.sqlite`).
