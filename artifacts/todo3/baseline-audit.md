# Baseline Audit Report — TODO3 P0

**Date:** 2026-12-23  
**Git revision:** 126dc51f3cdab55e42848a2f2531cb0699ced916  
**Git branch:** main  
**Package version:** 0.1.0  
**Python version:** 3.14.10  
**OS:** Linux  

---

## 1. Environment & Dependencies

| Component | Version | Source |
|-----------|---------|--------|
| organforge | 0.1.0 | local editable (not installed) |
| Python | 3.14.0 | system |
| llama-cpp-python | 0.3.12 | pip (optional extra) |
| fastapi | 0.115.0 | pip (optional extra) |
| uvicorn | 0.34.0 | pip (optional extra) |
| torch | not installed | N/A |
| transformers | not installed | N/A |
| pytest | 9.2.0 | pip |

**Extras available:** `llama`, `server` (installed in venv for testing)

---

## 2. Offline Verification Commands

### 2.1 `organforge prove --verbose`

**Result:** PASS (run_id: 6669ebdadca2f694)

| Check | Status | Details |
|-------|--------|---------|
| unit_tests | PASS | Fast import check; full suite runs in CI |
| finish_line_bundle | PASS | tests/fixtures/finish_line.db verifies |
| finish_line_manifest | PASS | Manifest p15-repair-evidence-v1 valid |
| no_real_claims | PASS | 8 receipts checked; no real claims on fixtures |
| tamper_detection | PASS | Tampered bundle correctly rejected |
| bundle_offline_verify | PASS | Database verify method |
| bundle_format | PASS | Export/verify round-trip: 8 files, SHA256 f71c21e8487098fa5bc9fb6d38f1ae3196e91f2810386651c6a6013a898dd30a |

### 2.2 `organforge verify-bundle tests/fixtures/finish_line.db`

**Result:** FAIL — "File is not a zip file"

**Note:** The `verify-bundle` CLI expects a `.zip` archive exported by `export-bundle`, not the raw SQLite database. The database is verified via `organforge prove` which calls the internal verification functions.

### 2.3 `organforge demo --no-gguf --json`

**Result:** Exit code 1 (HOLD on GGUF phase)

| Phase | Status | Bundle | Verified |
|-------|--------|--------|----------|
| offline_host_evaluation | REAL | demo_output/offline_demo_bundle.zip | verified |
| gguf_evaluation | HOLD | (skipped) | N/A |

Offline bundle verified successfully with 8 files, all sections `verified` or `skipped_with_reason`.

---

## 3. Test Suite Summary

```
543 passed, 88 skipped, 1 warning in ~104s
```

### 3.1 Skipped Tests Analysis

| Test Category | Count | Prerequisite | Relevant to P2–P5 |
|---------------|-------|--------------|-------------------|
| Cloud BYOK integration | ~5 | `ORGANFORCE_INTEGRATION=1`, cloud endpoint | No (deferred adapter) |
| llama.cpp integration | ~5 | `ORGANFORGE_INTEGRATION=1`, GGUF path | **Yes** (Tier-A real model) |
| Mamba/SSM integration | ~5 | `ORGANFORCE_INTEGRATION=1`, Mamba model | No (deferred adapter) |
| Ollama integration | ~5 | `ORGANFORCE_INTEGRATION=1`, Ollama server | No (deferred adapter) |
| vLLM integration | ~5 | `ORGANFORCE_INTEGRATION=1`, vLLM + model | No (deferred adapter) |
| Bundle verify (no model) | 1 | Model path for replay | N/A (model replay optional) |
| D1 integration (GGUF) | ~10 | GGUF configured | **Yes** (Tier-A real model) |
| D2 evidence (server mode) | ~10 | llama-server + GGUFs | **Yes** (Tier-A real model) |

**Total skipped integration tests relevant to real-model validation: ~25-35 tests**

---

## 4. Artifact Inventory (from EVIDENCE.md)

| Artifact | Path | Status | Verified |
|----------|------|--------|----------|
| Finish-line bundle (P1-5) | tests/fixtures/finish_line.db | Present | ✅ (prove) |
| P1-5 manifest | tests/fixtures/p15_manifest.json | Present | ✅ (prove) |
| D2 manifest | tests/fixtures/d2_manifest.json | Present | ✅ |
| D2 evidence (server mode) | artifacts/d2_punch_above_weight.db | Present | ✅ |
| Demo offline bundle | demo_output/offline_demo_bundle.zip | Generated | ✅ (verify-bundle) |

**All referenced artifacts are present and verify correctly.**

---

## 5. Evidence Tier Reconciliation

| Path | Claimed in Docs | Actual Evidence Tier | Notes |
|------|-----------------|---------------------|-------|
| Tier-A GGUF inference | "Real Tier-A result" | `HOLD` | No GGUF models available; D2 run used server mode but models unavailable |
| Tier-B fixture host organ | "Real organ growth" | `TESTED_FIXTURE` | SmallAttentionHost + CharTokenizer; zero-init sockets |
| Dual-family portability | "Qwen + Llama" | `TESTED_FIXTURE` + `HOLD` | Llama run skipped with HOLD in subprocess |
| D2 punch-above-weight | "Honest HOLD verdict" | `HOLD` | Both arms 0.0 pass@1; leakage false positive; effect=0.0 |
| Promotion protocols | "16 tests pass" | `TESTED_FIXTURE` | All experimental flags disabled; no promotion artifacts sealed |
| Morning report / PulseFlow | "Live receipts" | `TESTED_FIXTURE` | Runs on fixture data |

**Key finding:** All real-model (Tier-A) evidence is `HOLD` due to missing GGUF models. All `VALIDATED_REAL` claims in documentation are aspirational, not currently supported by artifacts.

---

## 6. D2 Statistics Audit

### 6.1 Current D2 Result (artifacts/d2_punch_above_weight.db)

| Metric | Value | Issue |
|--------|-------|-------|
| Slice size | 36 items × 3 seeds = 108 (reported as 36) | **Manifest says 96 items × 3 seeds = 288** |
| Seeds | [7, 42, 123] | Matches manifest |
| Primary effect (Cohen's d) | 0.0 | Both arms score 0.0 |
| Primary p | 0.0 | Degenerate; no informative pairs |
| Primary met | True | Effect 0.0 ≥ floor 0.0 (technically met) |
| Effect floor | 0.0 | Pre-registered |
| Verdict | HOLD | "reference found in a prompt (leakage)" |
| Leakage detected | True | **False positive** — references are ground-truth answers |
| GGUF configured | True | But models unavailable; server mode fallback? |

### 6.2 Statistical Problems

1. **Both arms at floor (0.0 pass@1):** No discriminating information. The paired comparison is between two zeros. Cohen's d = 0/0 (undefined), reported as 0.0. p = 0.0 is meaningless.

2. **Leakage detection false positive:** The check flags any reference string (≥4 chars) from one item appearing in another's prompt. For code benchmarks, ground-truth answers (e.g., "14", "3", "5\n4\n3\n2\n1") are short and may appear as substrings. The `<4 char skip` helps but "132" (3 chars) in GSM8K would be skipped; longer outputs like "5\n4\n3\n2\n1" (9 chars) trigger false positives.

3. **Slice size mismatch:** Manifest declares 96 items (32+32+32) × 3 seeds = 288 evaluations. Database has 36 per-item records (12 items × 3 seeds). The manifest size is not achieved.

4. **No valid responses:** All 36 per-item records show `correct: 0.0` for both small (repair+tool) and large (raw). The models produced no extractable answers within the token budget.

5. **Termination reason:** All small_repair_tool attempts end with `"termination_reason": "max_iterations"` (4 attempts). The repair loop exhausts iterations without producing a parseable answer.

### 6.3 Recommendations

- **Reclassify leakage detection:** Distinguish "reference in own item's prompt" (expected) from "reference from item A in item B's prompt" (cross-item leakage). Current implementation flags both.
- **Fix effect size for degenerate samples:** When both arms have zero variance and zero mean, report `null` / `not_estimable` with HOLD reason `non_discriminating_evaluation`, not p=0.0 / d=0.0.
- **Regenerate manifest:** If the evaluation slice is smaller than 96 items, create a new manifest version with actual item hashes.
- **Increase token budget / fix extraction:** Models produced no valid answers. Likely cause: system prompts too restrictive, token budget too low, or markdown extraction failing for thinking models.

---

## 7. Capability Matrix Summary

See `artifacts/todo3/capability-matrix.json` for full matrix.

| Path | Backend | Evidence Tier | Required Dependency | Current Status | Artifact/Receipt | HOLD Reason |
|------|---------|---------------|---------------------|----------------|------------------|-------------|
| Tier-A inference (GGUF) | llama.cpp | `HOLD` | GGUF model files | No models downloaded | — | ORGANFORGE_GGUF_PATH not set |
| Tier-A inference (server) | llama-server | `HOLD` | llama-server + GGUF | Server starts, no models | — | Models unavailable |
| Tier-B inference (fixture) | SmallAttentionHost | `TESTED_FIXTURE` | None | Working | finish_line.db | N/A |
| Organ mount (Tier-B) | SmallAttentionHost | `TESTED_FIXTURE` | None | Working | finish_line.db | N/A |
| Training (Tier-B) | SmallAttentionHost | `TESTED_FIXTURE` | None | Working | finish_line.db | N/A |
| Crucible evaluation | Any | `TESTED_FIXTURE` | None | Working | guided_mount tests | N/A |
| Bundle export/verify | stdlib | `TESTED_FIXTURE` | None | Working | demo bundle | N/A |
| Promotion protocols | N/A | `TESTED_FIXTURE` | None | Flags disabled | — | No promotion artifacts |
| Sandbox | OS isolation | `HOLD` | bubblewrap/nsjail | Not available | — | Sandbox not implemented (P1-1) |
| D2 punch-above-weight | llama-server | `HOLD` | GGUF models | Both arms 0.0 | d2_punch_above_weight.db | Non-discriminating; leakage false positive |

---

## 8. Blocking Issues for P1/P2

1. **No GGUF models available** — Required for any Tier-A real-model validation
2. **D2 evaluator non-discriminating** — Must fix extraction/token budget before P2
3. **Leakage detection false positives** — Must fix before confirmatory runs
4. **Slice size mismatch** — Manifest must match actual evaluation items
5. **Sandbox unavailable** — Required for code-execution claims (HumanEval, GSM8K-tool)

---

## 9. CI/Reproducibility

- `organforge prove` passes on clean checkout (run_id: 6669ebdadca2f694, git: 126dc51f3cda)
- All offline bundle verification works (export/verify round-trip verified)
- Test suite: 543 passed, 88 skipped, 1 warning in ~104s
- No GPU required for current test coverage
- Model-enabled integration tests require `ORGANFORGE_INTEGRATION=1` and external dependencies

---

**Audit Conclusion:** The repository baseline is reproducible for fixture-based evidence. All Tier-A real-model paths are `HOLD` due to missing GGUF models and a non-discriminating evaluator. P0 audit complete. Ready for P1 (evaluation harness diagnostic controls) once GGUF models are available or fixture diagnostics are expanded.

**Next step:** Execute P1 — prove evaluation harness can measure something real. This requires either:
- Downloading GGUF models and running adapter smoke tests, OR
- Extending fixture-host diagnostics to prove the extraction/grading pipeline works end-to-end on known-positive/known-negative controls