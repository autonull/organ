# TODO12.md — OrganForge v12: Promoted Extensions, External Breadth, Composition, and Horizon

**Plan revision:** v12.1 (consolidated, outcome-first; continues TODO11 sealed state)
**Prepared:** 2026-12-27
**Status:** **DRAFT / PLANNED** — no v12 probe is pre-registered or executed.
Each probe must add its own pre-registration, artifact ID, expected-verdict row,
and sealed evidence before any claim.
**Continues:** `README.md`, `TODO1.md`–`TODO11.md`
**Sealed baseline:** TODO11 close (`7b652bd`, TODO10 reconciliation `9971791`,
draft `1d2cb5f`) — 7 TODO11 probes (`t9_38`–`t9_44`) PASS, 292 sealed artifacts,
707 passing tests (89 skipped), TODO9/TODO10/TODO11 gates PASS, `organforge
prove` PASS, and offline verification PASS.
**Scope:** `organforge/` + `tools/`. Cached hosts ≤1.5B, RTX 3080 10 GB, CPU
fallback. **No host weight mutation; no history reinit; no prose-only claims;
no threshold loosening on sealed runs. Energy budget ≤15 min GPU per probe.**
**Authority:** `TODO11.md` remains the sealed ledger through `t9_44`. TODO12
reserves **`t9_45+`**. Never reuse sealed `t9_14`–`t9_44`. No sealed verdict
from TODO1–TODO11 is re-litigated or changed.

---

## 0. v12 target result and success metrics

**Central v12 result:** on modest hardware, one portable manifest/runtime uses a
single **promotion-and-admission contract** to safely extend certified
capability, proves the hybrid program on broader public tool/agent panels,
promotes simultaneous composition and calibrated abstention only when controls
prove lift, supports bounded horizon memory/retrieval with auditable provenance,
and keeps wild grounding honest. Every result remains offline-verifiable with
0 wrong certified answers and separated exact/statistical evidence.

| Metric class | Required gate / reporting |
|---|---|
| Admission / promotion governance | Human preregistration; independent oracle or control matrix; differential/dual/fuzz or statistical gates; digest-bound `candidate → promoted/rejected/revoked` ledger; proposals never self-admit; tamper/replay rejected |
| Exact certified capability | 1.000 accuracy on covered exact items; 0 wrong certified; derivation replay + dual agreement; accepted extension replayable and digest-bound; publish coverage/abstention |
| External public panel | Offline-frozen BFCL/τ-bench-style panel with split hashes; controls where applicable; report exact-certified and statistical success separately; HOLD allowed with exact metric/boundary if data/controls unavailable |
| Statistical skill / promotion | `organ − max(base, sham) ≥ effect_floor`, exact McNemar `p < alpha`, `net_corrected > 0`, `null == base`, `sham ≤ base + 0.05`; base-right preservation; false-fire/route-steal separate; statistical outputs never certified |
| Composition / abstention | Promotion only after dedicated control matrix; failed promotion preserves one-active/default behavior; dev-only threshold calibration; test split untouched until preregistration |
| Horizon memory / retrieval | 0 trusted memory writes without verified bound receipt; poisoning/replay/rollback/expiry/revocation rejected; trace roots verify offline; bounded resources; retrieval never acts as certifier |
| Wild grounding | Explicit preregistered floor fixed before run; 0 wrong certified; wild outputs never certified without exact verifier acceptance; HOLD/FAIL is valid |
| Modest-hardware cost / reproducibility | Wall time, trainable params and % host, tokens, latency/cache impact, energy (`joules=null` unless measured); CPU/GPU split; reproduce bundle + one-command demo |

The README §20 non-claims remain binding: no consciousness, AGI,
general-intelligence, unrestricted-skill, fabricated-energy, or unsealed claim.

---

## 1. Reconsolidation and prioritization decisions

v12 keeps the previous draft's capability coverage but reduces duplicated
harnesses and adds a final integration close. One reusable **promotion
contract** (`capability/promotion.py`, planned) covers both declarative
spec admission and statistical/composition/abstention promotion: preregistration
digest, independent oracle/control evidence, gate verdicts, digest binding, and
explicit rejected/revoked states. One public-panel scoreboard harness serves the
breadth panel, abstention promotion, composition promotion, and final close.

| Previous draft item | Consolidated v12 probe |
|---|---|
| W20 gsm8k declarative admission | **T9_45** `t9_45_verifier_authority_admission` — generalized admission contract + gsm8k declarative verifier candidate |
| W21 public breadth panel + W23 abstention promotion | **T9_46** `t9_46_public_panel_abstention` — one offline public panel + calibrated restraint evaluation |
| W22 composition promotion | **T9_47** `t9_47_composition_promotion` — reuses the same panel/control harness and promotion contract |
| W24 horizon memory/retrieval | **T9_48** `t9_48_horizon_memory_retrieval` — reuses actions/memory, anchors, DAG, receipt verification |
| W25 wild grounding admission | **T9_49** `t9_49_wild_grounding_floor` — explicit-floor probe; HOLD/FAIL valid |
| New final integration | **T9_50** `t9_50_v12_close` — cross-surface scorecard, cost envelope, reproduce bundle, `run_v12_demo.py` |

**Priority order:** T9_45 (CPU-fast contract unlock) → T9_46 (highest external
validity) → T9_47 (promotion) → T9_48 (horizon trust) → T9_49 (research floor)
→ T9_50 (close). T9_46/T9_47 may share implementation work after T9_45; T9_50
requires all prior probes PASS or explicit HOLD.

**Shared components (no duplicated loops):**
- One promotion/admission path: `capability/promotion.py` + existing
  `grounding/self_extension.py`.
- One certifier/runtime path: `grounding/cpr.py` + `capability/runtime.py`.
- One scoreboard/control harness: reuse `tools/run_hybrid_program_scoreboard.py`,
  `tools/t11_data.py`, sealed split hashing, and TODO8 public skills; do not fork
  a second control matrix.
- One receipt/Merkle/trust/action stack: `evidence/*`, `capability/signing.py`,
  `capability/anchors.py`, `capability/actions.py`.
- One gate/report layer: `tools/verify_todo12.py` calls TODO9/TODO10/TODO11
  gates; `tools/make_t12_reports.py` reuses existing report helpers.

---

## 2. Progress and remaining-work map

**Current v12 progress:** drafting only. No wave is implemented or sealed.

| Wave / probe | Status | Sealed evidence | Intended result |
|---|---|---|---|
| W20 `t9_45_verifier_authority_admission` | PLANNED | — | Reusable digest-bound admission/promotion contract; `gsm8k_arith` declarative verifier candidate admitted only through oracle/differential/dual/fuzz/preregistration gates |
| W21 `t9_46_public_panel_abstention` | PLANNED | — | Offline BFCL/τ-bench-style public panel plus learned abstention/error-probe promotion with separated evidence |
| W22 `t9_47_composition_promotion` | PLANNED | — | Dedicated simultaneous multi-skill composition promotion over a gated pair, with full control matrix |
| W23 `t9_48_horizon_memory_retrieval` | PLANNED | — | Bounded horizon memory/retrieval with provenance, revocation, expiry, trace roots, and poisoning rejection |
| W24 `t9_49_wild_grounding_floor` | PLANNED | — | Wild-grounding admission probe with pre-fixed floor; HOLD/FAIL acceptable |
| W25 `t9_50_v12_close` | PLANNED | — | One manifest/runtime across v12 surfaces; real external reasoner close; reproduce bundle, cost envelope, final scorecard, one-command demo |

**Explicitly deferred beyond v12 (no silent loss):** unattended autonomy,
full new model-backend implementations (vLLM/Ollama/cloud/Mamba), dashboard
polish, external release README refresh, and additional cores beyond `t9_45`.
These stay gated/deferred until their dependencies and preregistrations exist.

---

## 3. Disposition of older tracks and candidate intake

| Candidate / older track | v12 disposition |
|---|---|
| `gsm8k_arith` declarative self-extension | **W20 / t9_45** under reusable verifier-authority admission contract; verifier-model only, not a from-scratch word-problem solver claim |
| Broader BFCL / τ-bench expansion | **W21 / t9_46** offline-cached public panel; HOLD allowed if panel data or controls are unavailable |
| Learned abstention / error-probe gate | **W21 / t9_46** same panel + dev-only calibration; sealed TODO6–TODO8 evidence unchanged |
| Simultaneous multi-skill composition | **W22 / t9_47** dedicated promotion; prior TODO8 pair may be reused only with new preregistration |
| Longer-horizon memory/retrieval | **W23 / t9_48** bounded policy/provenance extension of `capability/actions.py` memory |
| Wild grounding | **W24 / t9_49** explicit-floor probe; prior wild-floor HOLD remains until replaced by new evidence |
| Integration close / demo | **W25 / t9_50** final scorecard, cost envelope, reproduce bundle, one-command demo |
| Unattended autonomy / S10-G1 | **Deferred**; GUIDED remains default |
| Genesis from-scratch training | **Not a capability route**; stays disabled/educational |
| New model backends (vLLM/Ollama/cloud/Mamba) | **Deferred**; reuse thin adapter/tool schema contracts in `capability/adapters.py` when admitted |
| Auto-tuner/profiler/PulseFlow/sweeps | **Optional/experimental**; no tuning claims |
| OS sandbox / escape fuzzing | **Continuous fuzz harness** reused in T9_45, T9_48, and all new action/memory paths |
| Dashboard polish | **Deferred**; CLI/SDK/HTTP/CLI/tool schemas already ship |
| External release README refresh | **Pre-release task** from TODO10 §9 item 4; not a sealed probe |

---

## 4. Hard invariants (never relaxed)

- **Soundness:** 0 wrong certified exact answers; every accepted exact answer
  has a replay-verified derivation; dual disagreement/error abstains.
- **Evidence split:** exact certified answers use `exact_certified` /
  `per_answer`; learned skills use `statistical_skill` / `statistical_only`.
  Statistical outputs are never counted or serialized as certified.
- **Reversibility:** `BaseMut=0`, host grads all `None`, bit-identical revert,
  at most one active skill/core/pipeline per request unless T9_47 promotion passes.
- **Trust:** 100% tamper/replay/swap/revocation rejection; offline verification
  works without DB/network; cache/anchoring are optional accelerators.
- **Evidence discipline:** dev-only calibration; confirmation/OOD/test splits
  untouched until preregistration; each probe has a written gate/kill rule/
  budget/artifact ID and one expected-verdict row before execution.
- **Admission authority:** model/agent proposals are never self-admitted; human
  preregistration, independent oracle, differential/dual agreement, fuzz, and
  digest binding are required for any new declarative spec or core.
- **One certifier path:** promotion/admission/metadata never becomes a second
  certifier; only `CoreRuntime`/existing certifiers certify exact answers.
- **Budget:** one run per preregistered probe; ≤15 min GPU total, prefer CPU or
  <10 min GPU; failed kill rule publishes the exact metric and stops.
- **Non-claims:** no consciousness, AGI, general-intelligence, unrestricted
  skill, fabricated energy, or unsealed claim.

---

## 5. Architecture and reuse rules

| Layer | Reuse / extend | v12 rule |
|---|---|---|
| Promotion/admission | new `capability/promotion.py` + `grounding/self_extension.py` | One digest-bound candidate/promoted/rejected/revoked ledger; prereg/oracle/control digests bound; no self-admission; tamper/replay rejected; exact certifier stays separate |
| Manifest/runtime | `capability/control_program.py`, `capability/runtime.py` | Additive optional fields only; if `promotions` is added it is omitted when empty so legacy v9/v10/v11 digests stay byte-compatible |
| Self-extension | `grounding/declarative_core.py`, `capability/reasoner.py` | Model proposes spec candidates; verifier admits only after oracle/differential/dual/fuzz/prereg gates |
| Scoreboards/panels | existing `run_hybrid_program_scoreboard.py`, `t11_data.py`, split hashing, TODO8 skills | Reuse control matrix `base/organ/sham/null/prompt_only/matched_lora`; publish exact vs statistical separately; no OOD/test tuning |
| Composition | `capability/runtime.py`, `capability/program.py`, existing v9/v10 compatibility paths | Promotion is explicit and bounded; failed promotion preserves one-active behavior |
| Abstention | `experiments/abstention.py`, error-probe harness, TODO8 skill gates | Thresholds calibrated on dev only; test split frozen; report coverage, abstention precision, false-fire economics |
| Memory/retrieval | `capability/actions.py` (`ProvenanceMemory`), `evidence/merkle.py`, `capability/anchors.py`, sandbox/tools | Retrieval never becomes a certifier; trusted memory requires bound receipt; bounded horizon/resources |
| Wild grounding | `sensory_socket`, `host_extract`, `grounding/exact_parser` | Experimental route remains separate; no certified claim from wild extraction without accepted verifier |
| Adapters | `capability/adapters.py`, `capability/runtime.py` capability cards | New surfaces are thin; no adapter-invented statuses; reuse envelope/tool schemas |
| Close/reproduce | existing reproduce bundle, `run_v11_demo.py` patterns, gates | One final scorecard and one-command demo; no manual metrics |

**Extension points enabled after v12:** new cores/specs via the promotion
contract; new skills/panels via the public-panel harness; new model backends
via thin adapters; new memory policies via `ProvenanceMemory`/anchor adapters;
new tool transports via capability-card adapters; no schema fork required.

---

## 6. Roadmap: Waves 20–25 (probes `t9_45`–`t9_50`)

Wave order is dependency order. Each probe ends in sealed `run.db` + report +
preregistration + integration tests + expected-verdict row + README/plan update
in the same commit.

| Wave / priority | Probe & artifact | Capability result | Dependencies | Gate (hard) / kill rule | Budget |
|---|---|---|---|---|---|
| **W20 (P0)** Verifier-authority admission | **T9_45** `t9_45_verifier_authority_admission` | Reusable digest-bound promotion/admission contract tested on a declarative `gsm8k_arith` gold-solution verifier candidate; model proposes, verifier admits; no raw word-problem solver claim | T9_40 self-extension, T9_37 verifier loop, `gsm8k_arith` incumbent | Human preregistration; independent oracle + differential/dual agreement; grammar/resource fuzz rejects malicious specs; model proposal rejected unless all gates pass; accepted spec digest-bound/replayable; tampered promotion/replay rejected; existing digests/manifests unchanged; kill on bypass, wrong acceptance, or changed digest | CPU-only, <5 min |
| **W21 (P0)** Public panel + restraint | **T9_46** `t9_46_public_panel_abstention` | Offline-cached BFCL-style tool/JSON panel and τ-bench-style multi-turn tool panel under manifest/adapter/runtime; calibrated learned abstention/error-probe promotion on same harness | T9_41 adapters, T9_38 scoreboard harness, T9_45 promotion contract, cached public data only | Frozen split hashes/licenses/offline data; controls where applicable; 0 wrong certified; statistical never certified; dev-only threshold calibration; report coverage, abstention precision, false-fire/error interception; HOLD with exact metric/boundary if data/controls unavailable; kill on split leak, mislabel, or status drift | CPU + ≤10 min GPU |
| **W22 (P1)** Composition promotion | **T9_47** `t9_47_composition_promotion` | Dedicated simultaneous multi-skill composition promotion using the same panel/control harness and promotion contract; default remains one-active unless promotion passes | T9_46 panel harness, T9_45 promotion contract, TODO8 sealed composition pair | Pre-registered controls; effect floor and exact McNemar p < alpha; `net_corrected > 0`; base-right preservation; 0 wrong certified; false-fire/route-steal separate; legacy single-arm behavior unchanged; kill on host mutation, unverifiable receipt, or control failure without published HOLD | CPU + ≤15 min GPU |
| **W23 (P1/P2)** Horizon memory/retrieval | **T9_48** `t9_48_horizon_memory_retrieval` | Bounded longer-horizon memory/retrieval with provenance, expiry, revocation, idempotency, trace roots, and poisoning/rollback rejection; retrieval is advisory, never a certifier | T9_43 actions/memory, T9_42 anchors, T9_41 DAG | 0 trusted memory writes without verified bound receipt; poisoning/replay/rollback/expiry/revocation rejected; trace proofs verify offline; bounded retrieval resources; kill on unauthorized trust or unverifiable trace | CPU-only, <5 min |
| **W24 (P2)** Wild grounding floor | **T9_49** `t9_49_wild_grounding_floor` | Preregistered wild-grounding probe with explicit floor fixed before run; accept only if evidence clears floor, otherwise publish HOLD/FAIL | Existing wild-grounding path, exact parser/certified cores | Floor fixed before run; 0 wrong certified; no wild output counted certified without exact verifier acceptance; published coverage/false-fire economics; kill on verifier bypass, unsupported claim, or floor mismatch | CPU-only + ≤5 min GPU |
| **W25 (P1/P2)** v12 close | **T9_50** `t9_50_v12_close` | One manifest/runtime across admitted extension, external panel/abstention, composition (if promoted), horizon memory/retrieval, and wild-grounding status; real external reasoner close; reproduce bundle + cost envelope + final scorecard + `run_v12_demo.py` | T9_45–T9_49, real external host runner | External reasoner improves downstream task success over its own baseline with 0 wrong certified; all prior probes PASS or explicit HOLD; prior artifacts verify offline; cost reported or `null`; one-command demo reproduces; kill on any wrong certified, unverifiable artifact, or unreproducible headline | CPU + ≤10 min GPU |

### 6.1 Pre-registration notes

**W20:** write `preregistration.md` before any run: promotion ledger schema,
candidate spec schema, independent oracle, differential corpus, dual-path rule,
resource limits, fuzz corpus, digest binding, artifact ID, and expected verdict.
The model may propose but must not admit. `gsm8k_arith` incumbent behavior/digest
stays unchanged.

**W21:** freeze panel source files, licenses/split hashes, task counts, adapter
definitions, threshold calibration split, and controls before execution.
Publish separate exact-certified and statistical metrics; do not tune prompts
or selectors on test/OOD items. If a public panel cannot be cached offline,
record HOLD with the exact missing boundary.

**W22–W23:** preregister controls, effect floor, alpha, seed count, threshold
calibration split, test split hashes, memory horizon/bounds, policy scope, and
poisoning corpus. Composition is promoted only by its own evidence; one
negative result keeps the default one-active behavior.

**W24–W25:** fix the wild-grounding floor before runs; preregister close panel,
cost fields, and reproduce-bundle contents. HOLD/FAIL is valid and must name the
exact metric and boundary. Close cannot upgrade a prior HOLD to PASS.

---

## 7. Evidence vocabulary and reporting

Use TODO3 statuses (`IMPLEMENTED`, `TESTED_FIXTURE`, `ADAPTER_SMOKE`,
`VALIDATED_REAL`, `PUBLISHED_PASS`, `HOLD`, `FAIL`, `DEFERRED`) plus TODO11
fields: `evidence_level`, `certification_scope`, `control_matrix`,
`host_fingerprint`, `split_sha256`, `manifest_sha256`, `prereg_sha256`,
`receipt_sha256`, and `cost` (wall time, trainable params, host %, tokens,
joules `null` unless measured). Promotion/admission evidence also reports
`promotion_id`, `candidate_sha256`, `prereg_sha256`, gate verdicts, and
`promoted|rejected|revoked` status.

Every report publishes exact-certified and statistical-skill numbers
separately. HOLDs name the exact metric and boundary. No sealed verdict from
TODO1–TODO11 changes.

---

## 8. Canonical commands and integrity gate

```bash
# Existing sealed gate baseline (before start, after every probe, at close)
organforge prove --json
python tools/verify_artifacts.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q
python -m organforge.experiments.defect_check
python tools/verify_todo9.py
python tools/verify_todo10.py
python tools/verify_todo11.py

# Sealed v12 runners (run once after each pre-registration)
python tools/run_verifier_authority_admission.py --output artifacts/todo9/t9_45_verifier_authority_admission
python tools/run_public_panel_abstention.py --output artifacts/todo9/t9_46_public_panel_abstention
python tools/run_composition_promotion.py --output artifacts/todo9/t9_47_composition_promotion
python tools/run_horizon_memory_retrieval.py --output artifacts/todo9/t9_48_horizon_memory_retrieval
python tools/run_wild_grounding_floor.py --output artifacts/todo9/t9_49_wild_grounding_floor
python tools/run_v12_close.py --output artifacts/todo9/t9_50_v12_close
python tools/make_t12_reports.py
python tools/run_v12_demo.py
python tools/verify_todo12.py
```

`tools/verify_todo12.py` must verify all v12 sealed artifacts and call the
TODO9/TODO10/TODO11 gates. Every new probe adds one expected-verdict row.
Reserve `t9_45+` for TODO12; never reuse sealed `t9_14`–`t9_44`.

---

## 9. Definition of done, close criteria, and future improvements

**Per-probe definition of done:**
1. Pre-registered gate/kill rule/budget/artifact ID written before execution.
2. Sealed `run.db` with offline `organforge verify` PASS.
3. Report generated from sealed JSON; expected-verdict row added.
4. Integration tests cover new contracts and legacy compatibility.
5. Plan §8/§9 + README updated in the same commit for user-facing changes.
6. TODO9/TODO10/TODO11/TODO12 gates, `prove`, `verify_artifacts.py`, pytest, and
   `defect_check` all PASS; no sealed verdict changed.
7. Honest boundaries and non-claims published.

**v12 close (`T9_50`) succeeds when:**
- The promotion/admission contract works for both exact declarative admission
  and statistical/composition promotion, with tamper/replay rejection.
- A reproducible offline public panel reports separate exact-certified and
  statistical-skill results and calibrated abstention economics.
- Any composition promotion has a passing control matrix; failed promotion
  preserves one-active/default behavior.
- Horizon memory/retrieval is bounded, provenance/revocation/expiry enforced,
  and trace proofs verify offline.
- Wild grounding has PASS/FAIL/HOLD with exact metric and boundary.
- All prior TODO9–TODO11 artifacts remain valid; real external reasoner close
  improves over its own baseline with 0 wrong certified; one-command demo and
  cost envelope reproduce offline.

**Future improvements enabled after v12 (not claimed now):** additional
exact/declarative cores and skills via the promotion contract; more public
benchmark panels; additional model backends via thin adapters; dashboard
polish; guided/autonomous skill induction; longer-horizon memory/retrieval;
and external release documentation refresh.

---

## 10. First actions for the next session (not yet authorized to run)

1. Confirm T9_45 as the first probe; if not, reorder explicitly in this plan
   before writing any pre-registration.
2. Write the exact `t9_45` pre-registration (promotion ledger schema, candidate
   spec schema, oracle, corpus, fuzz, digest binding, kill rule, budget) before
   any run.
3. Implement CPU-only `capability/promotion.py` + tests and
   `tools/run_verifier_authority_admission.py`; do not touch sealed
   `gsm8k_arith` behavior/digest or legacy manifests.
4. Seal `artifacts/todo9/t9_45_verifier_authority_admission/`, generate Markdown
   report, add `tools/verify_todo12.py`, and update this plan + README in the
   same commit.
5. Then reuse the promotion contract and public-panel harness for T9_46/T9_47,
   followed by T9_48/T9_49 and T9_50 close. Run the full gate baseline after
   every probe; HOLD is valid.
