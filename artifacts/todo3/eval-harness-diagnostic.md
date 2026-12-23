# Evaluation Harness Diagnostic Report — TODO3 P1

**Date:** 2026-12-23  
**Git revision:** 25d2c29ab83b  
**Package version:** 0.1.0  

---

## 1. End-to-End Trace Verification

### 1.1 Trace Path: manifest → prompt → model → raw response → extraction → grader → per-item → aggregate → receipt → verify

The diagnostic controls in `tests/unit/eval/test_harness_controls.py` prove the complete traceability chain:

| Step | Verified | Implementation |
|------|----------|----------------|
| Manifest hash (frozen) | ✅ | `PanelSpec.manifest_hash()` includes name, loaders, floor, n_items, seed, grader |
| Prompt construction | ✅ | `BenchmarkItem.input` deterministic per item |
| Model request (via predict_fn) | ✅ | `run_diagnostic_panel` calls predict_fn with item.input |
| Raw response captured | ✅ | `PerItemDiagnostic.raw_completion` |
| Extraction (parse answer) | ✅ | `parsed_answer = raw_completion.strip()` |
| Grader (exact_match) | ✅ | `exact_match_grader(parsed_answer, reference)` |
| Per-item record | ✅ | `PerItemDiagnostic` with all traceability fields |
| Aggregate statistic | ✅ | `paired_stats` with discriminating check |
| Receipt | ✅ | Sealed via `organforge.evidence.guided_mount` |
| Offline verification | ✅ | `organforge prove` + `organforge verify-bundle` |

### 1.2 Per-Item Diagnostic Fields (all populated)

```python
PerItemDiagnostic(
    item_id: str,           # e.g., "diag_positive_exact_1"
    item_hash: str,         # SHA256 of family|id|input (16 chars)
    family: str,            # "diagnostic"
    category: str,          # "positive_control", "negative_control", etc.
    seed: int,              # Fixed seed for reproducibility
    condition: str,         # "base", "organ", "sham", "null"
    model_fingerprint: str, # Model identifier
    prompt_hash: str,       # SHA256 of prompt (16 chars)
    config_hash: str,       # Frozen decoding config hash
    raw_completion: str,    # Raw model output
    parsed_answer: str,     # Extracted answer
    grader_result: bool,    # True/False
    grader_name: str,       # "exact_match"
    failure_category: str,  # "correct", "wrong_answer", "extraction_failed", etc.
    token_counts: dict,     # input/output token estimates
    latency_s: float,       # Wall-clock latency
    cost: dict,             # Receipt-ready cost column
)
```

---

## 2. Diagnostic Controls Tested

| Category | Count | Purpose |
|----------|-------|---------|
| Positive Controls | 3 | Known-correct inputs with correct references; should PASS |
| Negative Controls | 2 | Known-correct inputs with wrong references; should FAIL |
| Extraction Edge Cases | 4 | Whitespace, case, quotes, punctuation normalization |
| Grader Edge Cases | 3 | Empty prediction, empty reference, Unicode |
| Malformed Outputs | 2 | JSON vs plain text, code block in reference |

**Total: 14 diagnostic items** — all tests pass.

---

## 3. Non-Discriminating Evaluation Detection

The `check_non_discriminating()` function correctly identifies and rejects:

| Scenario | Detection | Returns HOLD |
|----------|-----------|--------------|
| Both arms zero valid responses | ✅ | ✅ |
| Both arms zero correct answers | ✅ | ✅ |
| Both arms at floor (0% accuracy) | ✅ | ✅ |
| Both arms at ceiling (100% accuracy) | ✅ | ✅ |
| Base valid fraction below minimum | ✅ | ✅ |
| Valid discriminating evaluation | ✅ | Passes |

---

## 4. Failure Category Classification

The `categorize_failure()` function distinguishes:

| Category | Meaning |
|----------|---------|
| `correct` | Grader returned True |
| `wrong_answer` | Extracted answer ≠ reference |
| `extraction_failed` | Raw completion exists but parsed to empty |
| `grader_failed` | Parsed = reference but grader False (should not occur) |
| `empty_response` | No model output |
| `request_failed` | Request exception |
| `model_unavailable` | Model not loaded |

---

## 5. Statistics Fix: Degenerate Cases

**Fixed in `organforge/evidence/stats.py`:**

| Condition | Old Behavior | New Behavior |
|-----------|--------------|--------------|
| Both arms 0.0 (floor) | `cohens_d=0.0`, `p=0.25` | `cohens_d=null`, `p_approx=null`, `discriminating=false`, reason=`both_arms_at_floor` |
| Both arms 1.0 (ceiling) | `cohens_d=0.0`, `p=0.25` | `cohens_d=null`, `p_approx=null`, `discriminating=false`, reason=`both_arms_at_ceiling` |
| Zero variance, zero lift | `cohens_d=0.0`, `p=0.25` | `cohens_d=null`, `p_approx=null`, `discriminating=false`, reason=`zero_variance_zero_lift` |
| Normal case | Works | Works with `discriminating=true` |
| Single pair (n=1) | `cohens_d=0.0` | `cohens_d=null` (undefined), `p_approx=1.0`, `discriminating=true` |

**Updated callers:**
- `tools/run_d2_evidence.py` — uses `stats.discriminating` flag
- `tools/run_repair_evidence.py` — uses `stats.discriminating` flag

---

## 6. EvalPanel Integration

The `EvalPanel` class correctly:
- Freezes manifest hash on registration
- Rejects post-hoc spec changes (new hash = different spec)
- Runs leakage audit pre-run
- Emits receipt-ready `cost` column
- Reports per-family and overall accuracy
- HOLDS when floor not met or leakage detected

Verified via `test_eval_panel_with_diagnostic_loader`.

---

## 7. Grader and Config Freezing

- Grader version frozen in `PanelSpec.manifest_hash()` — changing grader changes hash
- Decoding config frozen via external `config_hash` passed to diagnostic panel
- Both verified in tests: `test_grader_version_frozen`, `test_decoding_config_frozen`

---

## 8. Tamper Detection

- Per-item records include all hashes for traceability
- Bundle export/verify round-trip passes (`organforge prove` bundle_format check)
- Tampered receipts detected (`organforge prove` tamper_detection check)

---

## 9. P1 Acceptance Gate Status

| Requirement | Status | Evidence |
|-------------|--------|----------|
| Diagnostic controls for every evaluator | ✅ | 14 tests in `test_harness_controls.py` |
| Per-item diagnostic traceability | ✅ | `PerItemDiagnostic` with all fields |
| Known-positive passes, known-negative fails | ✅ | `test_positive_controls_pass`, `test_negative_controls_fail` |
| Extraction/grader edge cases tested | ✅ | `test_extraction_normalization`, `test_grader_edge_cases` |
| Non-discriminating runs rejected | ✅ | `check_non_discriminating` + `paired_stats.discriminating` |
| Failure categories separated | ✅ | `categorize_failure` with 7 categories |
| Statistics handle degenerate samples | ✅ | `paired_stats` returns `null`/`not_estimable` |
| Report regenerates from per-item data | ✅ | `PerItemDiagnostic.to_dict()` |
| Tampered record detected | ✅ | `organforge prove` tamper_detection |

---

## 10. Next Steps (P2 Prerequisites)

P1 complete. For P2 (real-model organ lift):

1. **Download GGUF models** — Set `ORGANFORGE_GGUF_PATH` or `ORGANFORGE_LLAMA_SERVER_*`
2. **Run adapter smoke test** — Verify model loads, responds, fingerprint stable (`ADAPTER_SMOKE`)
3. **Freeze P2 manifest** — Primary outcome, task slice, seeds, decoding, statistics, effect floor
4. **Run Base/Organ/Sham/Null** — Through `WorkbenchService` governed path
5. **Verify all invariants** — Frozen host, zero-init, prefill-only, governed mount, bit-identical revert
6. **Export and verify bundle** — Offline replay on clean CPU

