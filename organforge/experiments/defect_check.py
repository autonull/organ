"""Minimal defect-check command (TODO4 F0/F3).

Fails loudly on hook, seed, determinism, invariant, or receipt errors.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from organforge.experiments.runner import (
    ExperimentConfig,
    SeedConfig,
    resolve_hf_model_path,
    run_experiment,
)


def fixture_defect_checks() -> dict[str, bool]:
    """Fast deterministic checks on the fixture host."""
    from organforge.adapters.attention_host import SmallAttentionHost
    from organforge.experiments.hook import OrganHook
    from organforge.train.socket_train import TorchSocket
    import torch

    net = SmallAttentionHost(d_model=16, n_layers=2, n_heads=2, d_ff=32, seed=1)
    sock = TorchSocket(16, rank=2)
    with torch.no_grad():
        sock.A.fill_(1.0)
    hook = OrganHook(sock, scale=1.0)
    handle = net.blocks[1].register_forward_hook(hook)
    x = torch.tensor([[1, 2, 3]])
    with torch.no_grad():
        for _ in range(2):
            hook.reset()
            net(x)
            net(torch.cat([x, torch.tensor([[4]])], dim=1))
    handle.remove()
    hook_ok = hook.stats.requests == 2 and hook.stats.injections == 2

    def socket_for(seed: int):
        torch.manual_seed(seed)
        return TorchSocket(8, rank=2)

    s0, s1 = socket_for(0), socket_for(1)
    s0b = socket_for(0)
    seed_ok = torch.equal(s0.B, s0b.B) and not torch.equal(s0.B, s1.B)
    return {"fixture_hook_per_item": hook_ok, "fixture_socket_seed": seed_ok}


def defect_check(config: ExperimentConfig) -> int:
    checks = fixture_defect_checks()
    with tempfile.TemporaryDirectory() as tmp:
        first = run_experiment(config, Path(tmp) / "run1")
        second = run_experiment(config, Path(tmp) / "run2")
    det1 = [
        {k: v for k, v in rec.items() if k not in ("latency_s", "cost")}
        for rec in first["records"]
    ]
    det2 = [
        {k: v for k, v in rec.items() if k not in ("latency_s", "cost")}
        for rec in second["records"]
    ]
    checks["deterministic_repeat"] = det1 == det2
    checks["invariants"] = bool(first["summary"]["invariants_ok"])
    checks["repeated_invariants"] = bool(second["summary"]["invariants_ok"])
    checks["receipt_created_and_verified"] = bool(
        first["summary"].get("receipt_verified")
        and second["summary"].get("receipt_verified")
    )
    passed = all(checks.values())
    print(json.dumps({"checks": checks, "passed": passed}, indent=2))
    if not passed:
        print("DEFECT CHECK FAILED", file=sys.stderr)
        return 1
    print("DEFECT CHECK PASSED")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="OrganForge minimal defect check")
    p.add_argument("--model-id", default="SmolLM2-135M-Instruct")
    p.add_argument("--model-path", default="")
    p.add_argument("--skill-id", default="hf_arithmetic_instruct")
    p.add_argument("--bus-layer", type=int, default=28)
    p.add_argument("--train-steps", type=int, default=2)
    p.add_argument("--max-train-items", type=int, default=2)
    p.add_argument("--max-eval-items", type=int, default=2)
    p.add_argument("--max-new", type=int, default=8)
    p.add_argument("--use-chat-template", action="store_true", default=True)
    p.add_argument("--seed", type=int, default=0)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    model_path = args.model_path or resolve_hf_model_path(args.model_id)
    cfg = ExperimentConfig(
        model_id=args.model_id,
        model_path=model_path,
        skill_id=args.skill_id,
        bus_layer=args.bus_layer,
        train_steps=args.train_steps,
        max_train_items=args.max_train_items,
        max_eval_items=args.max_eval_items,
        max_new=args.max_new,
        use_chat_template=args.use_chat_template,
        seeds=SeedConfig(
            model_init_seed=args.seed,
            socket_init_seed=args.seed,
            dataset_order_seed=args.seed,
            generation_seed=args.seed,
            sham_seed=args.seed + 1,
        ),
        conditions=("base", "organ"),
        purpose="defect_check",
    )
    return defect_check(cfg)


if __name__ == "__main__":
    raise SystemExit(main())
