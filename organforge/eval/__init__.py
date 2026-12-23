"""Eval harness (README §13; TODO deferred after G7).

Benchmark loaders (BBH, GSM8K, HumanEval, CRUXEval plus optional BFCL and
τ-bench), graders (exact-match, execution-based pass@1), a pre-run leakage
audit (item-hash + entity-name overlap = 0), and a pre-registered eval panel
with a frozen manifest hash and receipt-ready `cost` column.

Optional loaders are gated behind `experimental.eval.*` flags:
  - `experimental.eval.bfcl`   — BFCL function-calling benchmark
  - `experimental.eval.tau_bench` — τ-bench benchmark

No model download, no network, no GPU — all loaders use deterministic
synthetic local fixtures.
"""

from __future__ import annotations

from organforge.eval.bbh import BBHLoader
from organforge.eval.crux_eval import CRUXEvalLoader
from organforge.eval.gsm8k import GSM8KLoader
from organforge.eval.human_eval import HumanEvalLoader
from organforge.eval.loader import (
    BenchmarkItem,
    BenchmarkLoader,
    LeakageAudit,
    LoaderRegistry,
    PanelResult,
    default_loader_registry,
)
from organforge.eval.panel import EvalPanel, EvalPanelResult, PanelSpec
from organforge.eval.graders import (
    exact_match_grader,
    execution_grader,
    normalize_answer,
    pass_at_1,
)

__all__ = [
    "BenchmarkItem",
    "BenchmarkLoader",
    "LeakageAudit",
    "LoaderRegistry",
    "PanelResult",
    "default_loader_registry",
    "EvalPanel",
    "EvalPanelResult",
    "PanelSpec",
    "BBHLoader",
    "CRUXEvalLoader",
    "GSM8KLoader",
    "HumanEvalLoader",
    "exact_match_grader",
    "execution_grader",
    "normalize_answer",
    "pass_at_1",
]
