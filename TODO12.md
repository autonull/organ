# TODO12.md — OrganForge v12: Admitted Extensions, Composition, Breadth, and Horizon

**Plan revision:** v12.0 (draft; outcome-first; continues TODO11 sealed state)
**Prepared:** 2026-12-27
**Status:** **DRAFT / PLANNED** — no v12 probe is pre-registered or executed.
Each probe must add its own pre-registration, artifact ID, expected-verdict row,
and sealed evidence before any claim.
**Continues:** `README.md`, `TODO1.md`–`TODO11.md`
**Sealed baseline:** TODO11 close (`7b652bd` / `9971791`) — 7 TODO11 probes
(`t9_38`–`t9_44`) PASS, 292 sealed artifacts, 707 passing tests (89 skipped),
TODO9/TODO10/TODO11 gates PASS, `organforge prove` PASS, and offline
verification PASS. TODO10 W15–W18 is reconciled as completed under TODO11.
**Scope:** `organforge/` + `tools/`. Cached hosts ≤1.5B, RTX 3080 10 GB, CPU
fallback. **No host weight mutation; no history reinit; no prose-only claims;
no threshold loosening on sealed runs. Energy budget ≤15 min GPU per probe.**
**Authority:** `TODO11.md` remains the sealed ledger through `t9_44`. TODO12
reserves **`t9_45+`**. Never reuse sealed `t9_14`–`t9_44`. No sealed verdict
from TODO1–TODO11 is re-litigated or changed.

---

## 0. Why v12 exists

TODO11 closed the hybrid certified capability program: learned skills, exact
cores, pipelines, cache, adapters, anchors, actions, and memory now share one
manifest/runtime/evidence contract with separate `exact_certified` and
`statistical_skill` reporting. The remaining work is not a rewrite of that
spine. It is to use the existing contracts on harder questions:

1. **Admitted extension:** can a model-proposed declarative artifact be admitted
   safely for `gsm8k_arith` without self-admission or weakened certification?
2. **External breadth:** does the hybrid contract hold on broader public
   tool/agent panels (BFCL/τ-bench-style) without mislabeling statistics?
3. **Composition:** can simultaneous multi-skill composition be promoted only
   after controls prove a real effect over single-arm routing?
4. **Calibrated restraint:** can learned abstention/error-probe promotion
   improve coverage economics without false certified or false-fire claims?
5. **Horizon:** can memory/retrieval work over longer traces while preserving
   provenance, revocation, expiry, and offline verification?
6. **Grounding boundary:** does wild grounding stay an honest HOLD/FAIL unless a
   new preregistered floor passes?

Every probe must follow the TODO11 evidence split and definition of done.
**HOLD remains a valid result**; failed kill rules publish the exact metric and
boundary instead of loosening a gate.

---

## 1. Progress and remaining-work map

**Current v12 progress:** drafting only. No wave is implemented or sealed.

| Wave / probe | Status | Sealed evidence | Intended result |
|---|---|---|---|
| W20 `t9_45_gsm8k_declarative_admission` | PLANNED | — | Declarative `gsm8k_arith` candidate admitted only through oracle/differential/dual/fuzz/preregistration gates |
| W21 `t9_46_benchmark_breadth_panel` | PLANNED | — | Broader BFCL/τ-bench-style panel with separate exact-certified and statistical-skill reporting and controls |
| W22 `t9_47_composition_promotion` | PLANNED | — | Dedicated simultaneous multi-skill composition promotion over a gated pair, with full control matrix |
| W23 `t9_48_abstention_error_probe` | PLANNED | — | Learned abstention/error-probe promotion with dev-only calibration and held-out evaluation |
| W24 `t9_49_horizon_memory_retrieval` | PLANNED | — | Bounded longer-horizon memory/retrieval with provenance, revocation, expiry, trace roots, and poisoning rejection |
| W25 `t9_50_wild_grounding_admission` | PLANNED | — | Wild-grounding admission probe with explicit floor; HOLD/FAIL is acceptable and expected without evidence |

**Explicitly deferred beyond v12 (no silent loss):** unattended autonomy,
full new model-backend implementations (vLLM/Ollama/cloud/Mamba), dashboard
polish, external release README refresh, and any core beyond `t9_45`. These
stay gated/deferred until their dependencies and preregistrations exist.

---

## 2. Disposition of older tracks and candidate intake

| Candidate / older track | v12 disposition |
|---|---|
| `gsm8k_arith` declarative self-extension | **W20 / t9_45** under TODO11 T9_40 admission contract; verifier-model only, not a from-scratch word-problem solver claim |
| Broader BFCL / τ-bench expansion | **W21 / t9_46** offline-cached public panels; HOLD allowed if panel data or controls are unavailable |
| Simultaneous multi-skill composition | **W22 / t9_47** dedicated promotion; prior TODO8 PASS pair may be reused only with new preregistration |
| Learned abstention / error-probe gate | **W23 / t9_48** promotion on new skills; sealed TODO6–TODO8 evidence stays unchanged |
| Longer-horizon memory/retrieval | **W24 / t9_49** bounded policy/provenance extension of `capability/actions.py` memory |
| Wild grounding | **W25 / t9_50** explicit-floor admission probe; prior wild-floor HOLD remains until replaced by new evidence |
| Unattended autonomy / S10-G1 | **Deferred**; GUIDED remains default |
| Genesis from-scratch training | **Not a capability route**; stays disabled/educational |
| New model backends (vLLM/Ollama/cloud/Mamba) | **Deferred**; reuse thin adapter/tool schema contracts in `capability/adapters.py` when admitted |
| Auto-tuner/profiler/PulseFlow/sweeps | **Optional/experimental**; no tuning claims |
| OS sandbox / escape fuzzing | **Continuous fuzz harness** reused in W24 and all new action/memory paths |
| Dashboard polish | **Deferred**; CLI/SDK/HTTP/CLI/tool schemas already ship |
| External release README refresh | **Pre-release task** from TODO10 §9 item 4; not a sealed probe |

---

## 3. Hard invariants (never relaxed)

- **Soundness:** 0 wrong certified exact answers; every accepted exact answer
  has a replay-verified derivation; dual disagreement/error abstains.
- **Evidence split:** exact certified answers use `exact_certified` /
  `per_answer`; learned skills use `statistical_skill` / `statistical_only`.
  Statistical outputs are never counted or serialized as certified.
- **Reversibility:** `BaseMut=0`, host grads all `None`, bit-identical revert,
  at most one active skill/core/pipeline per request unless W22 promotion passes.
- **Trust:** 100% tamper/replay/swap/revocation rejection; offline verification
  works without DB/network; cache/anchoring are optional accelerators.
- **Evidence discipline:** dev-only calibration; confirmation/OOD/test splits
  untouched until preregistration; each probe has a written gate/kill rule/
  budget/artifact ID and one expected-verdict row before execution.
- **Admission authority:** model/agent proposals are never self-admitted; human
  preregistration, independent oracle, differential/dual agreement, fuzz, and
  digest binding are required for any new declarative spec or core.
- **Budget:** one run per preregistered probe; ≤15 min GPU total, prefer CPU or
  <10 min GPU; failed kill rule publishes the exact metric and stops.
- **Non-claims:** no consciousness, AGI, general-intelligence, unrestricted
  skill, fabricated energy, or unsealed claim.

---

## 4. Architecture and reuse rules

Reuse the sealed v11 spine; do not fork certifiers, receipts, or statuses.

| Layer | Reuse / extend | v12 rule |
|---|---|---|
| Manifest/runtime | `capability/control_program.py`, `capability/runtime.py` | Additive optional fields only; legacy v9/v10/v11 digests stay byte-compatible |
| Self-extension/admission | `grounding/self_extension.py`, `grounding/declarative_core.py`, `capability/reasoner.py` | One verifier-authority path; candidates cannot enter manifests without all gates |
| Scoreboards/panels | `tools/t11_data.py`, existing split hashing, TODO8 public skills, `tools/run_hybrid_program_scoreboard.py` | Reuse control matrix `base/organ/sham/null/prompt_only/matched_lora`; publish exact vs statistical separately |
| Composition | `capability/runtime.py`, `capability/program.py`, existing v9/v10 compatibility paths | Composition promotion is explicit and bounded; failed promotion reverts to one-active behavior |
| Abstention | `experiments/abstention.py`, error-probe harness, TODO8 skill gates | Thresholds calibrated on dev only; test split frozen; report coverage, abstention precision, false-fire economics |
| Memory/retrieval | `capability/actions.py` (`ProvenanceMemory`), `evidence/merkle.py`, existing sandbox/tools | Retrieval never becomes a certifier; memory entries require bound receipts for trusted use |
| Wild grounding | `sensory_socket`, `host_extract`, `grounding/exact_parser` | Experimental route remains separate; no certified claim from wild extraction without accepted verifier |
| Adapters | `capability/adapters.py`, `capability/runtime.py` capability cards | New surfaces are thin; no adapter-invented statuses |
| Gate/report | `tools/verify_todo12.py`, `tools/make_t12_reports.py`, existing TODO9/TODO10/TODO11 gates | One expected-verdict map; call all prior gates; no sealed verdict changes |

---

## 5. Roadmap: Waves 20–25 (probes `t9_45`–`t9_50`)

Wave order is dependency order. Each probe ends in sealed `run.db` + report +
preregistration + integration tests + expected-verdict row + README/plan update
in the same commit.

| Wave / priority | Probe & artifact | Capability result | Dependencies | Gate (hard) / kill rule | Budget |
|---|---|---|---|---|---|
| **W20 (P0)** Admitted declarative `gsm8k_arith` | **T9_45** `t9_45_gsm8k_declarative_admission` | Candidate declarative verifier spec for `gsm8k_arith` gold worked-solution checking, admitted only via verifier authority; no claim of raw word-problem solving | T9_40 admission contract, T9_37 verifier loop, existing `gsm8k_arith` incumbent | Human preregistration present; independent oracle + differential/dual agreement; grammar/resource fuzz rejects malicious specs; model proposal rejected unless all gates pass; accepted spec digest-bound/replayable; 0 solver/dual/certifier mismatches; existing digests/manifests unchanged | CPU-only, <5 min |
| **W21 (P0)** Public breadth panel | **T9_46** `t9_46_benchmark_breadth_panel` | Offline-cached BFCL-style tool-call/JSON-function panel and τ-bench-style multi-turn tool panel under the same manifest/adapter/runtime contract; separate exact and statistical reporting | T9_41 adapters, T9_38 scoreboard harness, cached public data only | Datasets and split hashes frozen offline; controls `base/organ/sham/null/prompt_only/matched_lora` where applicable; 0 wrong certified; statistical never labeled certified; 0 split leakage; HOLD allowed with exact metric/boundary if data or controls unavailable | CPU + ≤10 min GPU |
| **W22 (P1)** Composition promotion | **T9_47** `t9_47_composition_promotion` | Dedicated simultaneous multi-skill composition promotion: one manifest may route two learned/exact arms only with passing promotion evidence; default remains at most one active | W21 panel harness, TODO8 sealed composition pair, T9_38 controls | Pre-registered controls; effect floor and exact McNemar p < alpha; `net_corrected > 0`; base-right preservation; 0 wrong certified; false-fire/route-steal separate; legacy single-arm behavior unchanged; kill on host mutation or unverifiable receipt | CPU + ≤15 min GPU |
| **W23 (P1)** Abstention/error-probe promotion | **T9_48** `t9_48_abstention_error_probe` | Learned abstention/error-probe promotion on new skills with dev-only calibration and held-out evaluation; report coverage, abstention precision, false-fire/error interception economics | TODO8 skill evidence, W21 panel, existing `experiments/abstention.py` | Test/confirmation split untouched until preregistration; no wrong certified; no route stealing from certified exact items; thresholds frozen before test; kill on split leak, status drift, or false certified | CPU + ≤5 min GPU |
| **W24 (P1/P2)** Horizon memory/retrieval | **T9_49** `t9_49_horizon_memory_retrieval` | Bounded longer-horizon memory/retrieval with provenance, expiry, revocation, idempotency, trace roots, and poisoning/rollback rejection; retrieval is advisory, never a certifier | T9_43 actions/memory, T9_42 anchors, T9_41 DAG | 0 trusted memory writes without verified bound receipt; poisoning/replay/rollback/expiry/revocation rejected; trace proofs verify offline; bounded retrieval resources; kill on unauthorized trust or unverifiable trace | CPU-only, <5 min |
| **W25 (P2)** Wild grounding admission | **T9_50** `t9_50_wild_grounding_admission` | Preregistered wild-grounding probe with explicit floor and boundary; accept only if evidence clears floor, otherwise publish HOLD/FAIL | Existing wild-grounding experimental path, exact parser/certified cores | Floor fixed before run; 0 wrong certified; no wild output counted certified without exact verifier acceptance; published coverage/false-fire economics; kill on verifier bypass or unsupported claim | CPU-only + ≤5 min GPU |

### 5.1 Pre-registration notes

**W20:** write `preregistration.md` before any run: candidate spec schema,
independent oracle, differential corpus, dual-path rule, resource limits, fuzz
corpus, digest binding, artifact ID, and expected verdict. The model may
propose but must not admit. `gsm8k_arith` incumbent behavior/digest stays
unchanged.

**W21:** freeze panel source files, licenses/split hashes, task counts, and
adapters before execution. Publish separate exact-certified and statistical
metrics; do not tune prompts or selectors on test/OOD items. If a public panel
cannot be cached offline, record HOLD with exact missing boundary.

**W22–W23:** preregister controls, effect floor, alpha, seed count, threshold
calibration split, and test split hashes. Composition is promoted only by its
own evidence; one negative result keeps the default one-active behavior.
**W24–W25:** preregister memory horizon/bounds, policy scope, poisoning corpus,
and wild-grounding floor before runs. HOLD/FAIL is valid and must name the
exact metric and boundary.

---

## 6. Evidence vocabulary and reporting

Use TODO3 statuses (`IMPLEMENTED`, `TESTED_FIXTURE`, `ADAPTER_SMOKE`,
`VALIDATED_REAL`, `PUBLISHED_PASS`, `HOLD`, `FAIL`, `DEFERRED`) plus TODO11
fields: `evidence_level`, `certification_scope`, `control_matrix`,
`host_fingerprint`, `split_sha256`, `manifest_sha256`, `prereg_sha256`,
`receipt_sha256`, and `cost` (wall time, trainable params, host %, tokens,
joules `null` unless measured).

Every report publishes exact-certified and statistical-skill numbers
separately. HOLDs name the exact metric and boundary. No sealed verdict from
TODO1–TODO11 changes.

---

## 7. Canonical commands and integrity gate

```bash
# Existing sealed gate baseline (before start, after every probe, at close)
organforge prove --json
python tools/verify_artifacts.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q
python -m organforge.experiments.defect_check
python tools/verify_todo9.py
python tools/verify_todo10.py
python tools/verify_todo11.py

# v12 gate (to be created with the first sealed v12 probe)
python tools/verify_todo12.py
```

Planned v12 runners and reports (names reserved; create only with each probe):
`tools/run_gsm8k_declarative_admission.py`,
`tools/run_benchmark_breadth_panel.py`,
`tools/run_composition_promotion.py`,
`tools/run_abstention_error_probe.py`,
`tools/run_horizon_memory_retrieval.py`,
`tools/run_wild_grounding_admission.py`, `tools/make_t12_reports.py`.

`tools/verify_todo12.py` must verify all v12 sealed artifacts and call the
TODO9/TODO10/TODO11 gates. Every new probe adds one expected-verdict row.
Reserve `t9_45+` for TODO12; never reuse sealed `t9_14`–`t9_44`.

---

## 8. Definition of done, close criteria, and future improvements

**Per-probe definition of done:**
1. Pre-registered gate/kill rule/budget/artifact ID written before execution.
2. Sealed `run.db` with offline `organforge verify` PASS.
3. Report generated from sealed JSON; expected-verdict row added.
4. Integration tests cover new contracts and legacy compatibility.
5. Plan §7/§8 + README updated in the same commit for user-facing changes.
6. TODO9/TODO10/TODO11 gates, `prove`, `verify_artifacts.py`, pytest, and
   `defect_check` all PASS; no sealed verdict changed.
7. Honest boundaries and non-claims published.

**v12 close succeeds when:**
- All probes are PASS or explicitly HOLD with published metric/boundary; no
  sealed TODO9–TODO11 artifact changes.
- `t9_45` demonstrates verifier-authority admission without self-admission.
- `t9_46` publishes a reproducible offline panel with separated evidence.
- Any composition/abstention promotion has a passing control matrix; failed
  promotion preserves the prior one-active/default behavior.
- Memory/retrieval trust and wild-grounding boundaries are explicit and
  offline-verifiable.

**Future improvements beyond v12 (not claimed now):** unattended autonomy,
full new model backends, dashboard polish, external release README refresh,
and additional exact/declarative cores through the same admission contract.

---

## 9. First actions for the next session (not yet authorized to run)

1. Choose whether W20 is the first probe; if not, reorder explicitly in this
   plan before writing any pre-registration.
2. Write the exact `t9_45` pre-registration (candidate spec schema, oracle,
   corpus, fuzz, digest binding, kill rule, budget) before any run.
3. Implement CPU-only `tools/run_gsm8k_declarative_admission.py` + verifier
   authority admission tests; do not touch sealed `gsm8k_arith` behavior/digest.
4. Seal `artifacts/todo9/t9_45_gsm8k_declarative_admission/`, generate Markdown
   report, add `tools/verify_todo12.py`, and update this plan + README in the
   same commit.
5. Run the full gate baseline again after sealing; use `t9_45+` only through
   preregistered probes. HOLD is valid.
