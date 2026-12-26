# TODO8 T3 — Multi-task classification pre-registration

Written before touching SST-2 `full_validation`, TREC/DBpedia confirmation
splits, or multi-organ evaluation.

## Frozen target and splits
- SST-2: `hf_public_sst2_instruct`, `full_validation` = all 872 labeled official
  validation rows (superset of dev/confirmation/fresh_ood; the HF `test` split
  of 1,821 has label -1 and is unusable for scoring). TODO8's "1,823 labeled"
  is corrected to 872 labeled validation rows.
- Extra single-token slices: `hf_public_trec_instruct` (6 classes A..F) and
  `hf_public_dbpedia_instruct` (14 classes A..N), 128-item confirmation split,
  loaded through the unified `hf_public.py` loader; no new parser code per task.
- All core splits maintain id + normalized content overlap = 0
  (`organforge/skills/public_data/manifest.json`).

## Frozen method
- `ce_e2e`, rank 8, `b_init=fixed`, 512 train items, 300 steps, lr 0.02,
  scale 10.0, prefill_only, chat template, completion-only parse, max_new 2,
  `--conditions full` (primary controls + prompt-only/matched-LoRA secondary).
- Host: SmolLM2-135M-Instruct, bus layer 28, `--device auto`.
- Error-probe gate for SST-2: `LinearErrorProbe` trained on dev hidden states;
  threshold selected on dev only (`tools/select_error_probes.py`), with
  `min_wrong_recall=0.50`. No tuning on full_validation.
- Multi-organ mount: AG News + SST-2 `ce_e2e` organs on one frozen host,
  Law18Gate (`prototype`, `p_min`, `tau`) thresholds selected on dev cosine
  similarity only, `InterferencePanel` admission, at-most-one-slot invariant,
  bit-identical revert.

## Gate and stop rules
- TODO7 Rule 3 + TODO8 sham-collapse + prereg hash on confirmation-purpose
  runs; exploratory full-validation numbers published with exact McNemar p.
- Stop rule: no dev signal on SST-2 or interference panel rejects the second
  mount -> publish the number and boundary, keep the single-organ AG News
  capability shipped.
