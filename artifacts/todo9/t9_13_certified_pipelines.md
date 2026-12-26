# TODO10 N5 — Multi-step certified pipelines: PASS

Sealed evidence: `artifacts/todo9/t9_13_certified_pipelines/run.db`
(receipt `e1d00dc5b5435db7865e164e3b51aff1d2fa87f377015f37e82d6200ef05b18b`), `receipts/*.json`, `per_chain.jsonl`.

`organforge capability pipeline` executes an ordered chain of exact cores,
substituting each certified answer into `{prev}` of the next step, and
exports one chained derivation certificate verifiable offline via
`organforge verify <pipeline.json>`.

| metric | value |
|---|---|
| certified chains | 30 (10 per chain type) |
| chain types | convert_then_eval, json_then_convert, extract_then_date |
| all two-step, certified, offline-verified | True / True / True |
| tamper detection | 
| field | value |
|---|---|
| program_digest | True |
| receipt_sha256 | True |
| step_answer_change | True |
| step_core_spec_hash | True |
| step_derivation_swap | True | |
| program_digest | `3fb17420ba82c500c488e2ff72ebc6834d1781a7f24237d85eeadfa00db6e76a` |
