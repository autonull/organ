# T9_40 pre-registration — declarative completeness + self-extension

- Targets: express z4_kv_arith and z8_ledger with bounded loop/reduction
  primitives; preserve all existing spec/manifest digests.
- Admission: model/agent may propose specs (including gsm8k_arith) but
  human pre-registration + independent oracle + differential/dual/fuzz
  gates are required before manifest entry; no self-admission.
- Gate: 0 solver/dual/certifier mismatches; bounds enforced; fuzzed/
  malicious specs rejected; golden corpus extended; digest-bound replay.
