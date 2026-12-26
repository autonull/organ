# TODO10 W2 T1 — Multi-host agreement precision: PASS
Sealed evidence: `artifacts/todo9/t9_20_multi_host_agreement/run.db`
(receipt `3260482eea2111c6afca546ce2c9ecc559cd771de44dee7da2f58d50c59f2a45`), `workspace/db.sqlite`,
`control_program_manifest.json`, `per_item.jsonl`, `hosts/`.
Source manifest: `artifacts/todo9/t9_5_cpr/control_program_manifest.json` (`program_digest=3afaa0de466dff3e45a18baa35b641aa154d2f336014b9ed43fef162fa293e6f`),
mounted unchanged on 3 frozen hosts with fresh rank-8 sockets
trained on 32 dev-only labels per host.
A certified answer is served through `serve_certified` only when all
3 hosts unanimously select the same exact core; disagreement
and insufficient hosts map to `QUIET_HOST` and certify nothing.
| metric | value |
|---|---|
| hosts / min hosts for unanimity | 3 / 2 |
| core items | 200 |
| agreement rate (core items) | 0.99 (198/200) |
| disagreements / unanimous abstentions | 2 / 0 |
| consensus coverage | 0.99 (198/200) |
| wrong certified answers | 0 |
| consensus false fires on neutral (N=200) | 0 |
| consensus mixed false fires (N=200) | 0 |
| device / total wall time | cuda / 82.118 s |
| host training+eval wall time | 77.711 s |
| wall s per certified consensus answer | 0.414737 |
## Per-host raw metrics
| host | wall s | verified coverage | selector accuracy | false fires (neutral) | BaseMut=0 | revert |
|---|---|---|---|---|---|---|
| Qwen2.5-0.5B-Instruct | 27.942 | 0.995 (199/200) | 0.995 | 0 | True | True |
| SmolLM2-135M-Instruct | 24.523 | 0.995 (199/200) | 0.995 | 0 | True | True |
| SmolLM2-360M | 25.246 | 1.000 (200/200) | 1.000 | 0 | True | True |
## Policy checks
- Synthetic disagreement: `host_disagreement`
  → `QUIET_HOST`.
- Synthetic insufficient hosts: `insufficient_hosts`
  → `QUIET_HOST`.
- Synthetic unanimous core: `unanimous_core`
  → `z8_ledger`.
Invariants: 
| field | value |
|---|---|
| all_certified_offline_verified | True |
| all_disagreement_rows_abstained | True |
| base_mut_zero | True |
| bit_identical_revert | True |
| calibration_budget_le_256_per_host | True |
| consensus_receipts_sealed | True |
| disagreement_abstains | True |
| n_hosts_verified | True |
| same_manifest_digest | True |
| workspace_db_offline_verify | True |
| zero_wrong_certified_answers | True |
