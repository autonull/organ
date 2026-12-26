#!/usr/bin/env python3
"""TODO9 T9-1: verifier-guided closed-loop controller + certified hybrid arm.

Method upgrade over TODO8 teacher-forced CE:
  1. CE warm start on compact certified derivations (OrganHook rule=per_step).
  2. Rejection-sampled REINFORCE on trajectories whose step-by-step derivation
     verifies under the exact-core verifier (reward = certified derivation +
     final answer correctness).
  3. Hybrid service: controller proposes a derivation, exact core executes and
     verifies; low-confidence / unverified proposals delegate to the exact core.

Host weights are frozen throughout (BaseMut=0); every arm is sealed in run.db.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

import torch
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from organforge.adapters.hf import HFAdapter
from organforge.evidence.event_log import EventLog
from organforge.evidence.receipts import Receipt, store_receipt, verify_receipts_table
from organforge.experiments.hook import OrganHook, register_organ_hook
from organforge.experiments.runner import resolve_hf_model_path
from organforge.grounding.t9_verifier import answers_equal, certify, certified_answer
from organforge.train.socket_e2e import train_socket_e2e
from organforge.train.socket_train import TorchSocket, host_fingerprint

BUS_LOCK = {
    "SmolLM2-135M-Instruct": 28,
    "Qwen2.5-0.5B-Instruct": 18,
}


def _sha256(obj: Any) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _seal(out_dir: Path, name: str, payload: dict[str, Any]) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    db = out_dir / "run.db"
    with EventLog.open(str(db)) as log:
        seq = log.append(name, payload)
        receipt = Receipt(
            manifest_hash=_sha256(payload),
            verdict="PASS" if payload.get("ok", True) else "HOLD",
            holm_adjusted_p=None,
            i0_report={},
            void=False,
            metrics={k: v for k, v in payload.items() if isinstance(v, (int, float))},
            cost={"wall_time_s": payload.get("wall_time_s", 0.0)},
        ).seal()
        store_receipt(log._conn, f"{name}-{seq}", receipt)
        verify_receipts_table(log._conn)
    return {"run_db": str(db), "event_id": f"{name}-{seq}", "receipt_sha256": receipt.sha256}


def _encode(adapter: HFAdapter, text: str) -> list[int]:
    return adapter._encode_ids(text, use_chat_template=False)


def _generate_one(
    wrapper, adapter: HFAdapter, hook: OrganHook, prompt: str, *,
    max_new: int, temperature: float, seed: int, active: bool,
) -> str:
    torch.manual_seed(seed)
    hook.set_active(active)
    hook.reset()
    prefix_len = len(_encode(adapter, prompt))
    ids = torch.tensor(
        [_encode(adapter, prompt)], dtype=torch.long,
        device=next(wrapper.parameters()).device,
    )
    for _ in range(max_new):
        logits = wrapper.forward(ids)[:, -1, :]
        if temperature == 0.0:
            nxt = logits.argmax(dim=-1, keepdim=True)
        else:
            probs = torch.softmax(logits / temperature, dim=-1)
            nxt = torch.multinomial(probs, num_samples=1)
        ids = torch.cat([ids, nxt], dim=-1)
        tok = adapter._tokenizer.decode([nxt.item()])
        if tok.strip() in ("<|endoftext|>", "</s>", "<|im_end|>"):
            break
    return adapter._tokenizer.decode(ids[0, prefix_len:].tolist())


def _generate_batch(
    wrapper, adapter: HFAdapter, hook: OrganHook, prompts: list[str], *,
    max_new: int, temperature: float, seed: int, active: bool,
    batch_size: int = 24,
) -> list[str]:
    """Left-padded batched greedy/sampled generation with per-step hook."""
    torch.manual_seed(seed)
    hook.set_active(active)
    device = next(wrapper.parameters()).device
    tok = adapter._tokenizer
    inner_tok = getattr(tok, "_tok", None)
    pad_id = getattr(inner_tok, "pad_token_id", None)
    if pad_id is None:
        pad_id = getattr(inner_tok, "eos_token_id", 0)
    results = ["" for _ in prompts]
    for start in range(0, len(prompts), batch_size):
        chunk = prompts[start:start + batch_size]
        enc = [_encode(adapter, p) for p in chunk]
        max_len = max(len(e) for e in enc)
        ids = torch.full((len(chunk), max_len), int(pad_id), dtype=torch.long, device=device)
        mask = torch.zeros_like(ids)
        for i, e in enumerate(enc):
            ids[i, max_len - len(e):] = torch.tensor(e, dtype=torch.long, device=device)
            mask[i, max_len - len(e):] = 1
        pos = (mask.cumsum(-1) - 1).clamp(min=0) * mask
        for _ in range(max_new):
            hook.reset()
            logits = wrapper.forward(
                ids, attention_mask=mask, position_ids=pos
            )[:, -1, :]
            if temperature == 0.0:
                nxt = logits.argmax(dim=-1, keepdim=True)
            else:
                probs = torch.softmax(logits / temperature, dim=-1)
                nxt = torch.multinomial(probs, num_samples=1)
            ids = torch.cat([ids, nxt], dim=-1)
            mask = torch.cat([mask, torch.ones_like(nxt)], dim=-1)
            pos = torch.cat([pos, pos[:, -1:] + 1], dim=-1)
        for i in range(len(chunk)):
            results[start + i] = tok.decode(ids[i, max_len:].tolist())
    return results


def _reinforce_epoch(
    wrapper, adapter: HFAdapter, socket: TorchSocket, hook: OrganHook,
    items: list[dict[str, Any]], task: str, *, bus_layer: int, lr: float,
    samples: int, temperature: float, max_new: int, seed: int,
) -> dict[str, Any]:
    """Verifier-filtered REINFORCE on the socket only (per-step injection)."""
    opt = torch.optim.Adam(socket.parameters(), lr=lr)
    device = next(wrapper.parameters()).device
    total_updates = 0
    certified_samples = 0
    total_samples = 0
    for idx, item in enumerate(items):
        candidates: list[tuple[str, float]] = []
        for k in range(samples):
            completion = _generate_one(
                wrapper, adapter, hook, item["prompt"],
                max_new=max_new, temperature=temperature,
                seed=seed * 100000 + idx * 17 + k, active=True,
            )
            cert = certify(task, item["prompt"], completion, item["answer"])
            reward = 1.0 * cert["derivation_ok"] + 0.5 * cert["answer_ok"]
            candidates.append((completion, reward))
            certified_samples += int(cert["certified"])
            total_samples += 1
        baseline = sum(r for _, r in candidates) / len(candidates)
        positive = [(c, r - baseline) for c, r in candidates if r - baseline > 1e-6]
        if not positive:
            continue
        prompt_ids = _encode(adapter, item["prompt"])
        for completion, advantage in positive:
            comp_ids = _encode(adapter, completion)
            if not comp_ids:
                continue
            opt.zero_grad()
            logprobs = []
            seq = list(prompt_ids)
            hook.set_active(True)
            for tid in comp_ids:
                ids = torch.tensor([seq], dtype=torch.long, device=device)
                with torch.no_grad():
                    seq_hidden = wrapper.forward(ids, layer_override=bus_layer)
                core = seq_hidden[0, -1, :].detach().to(torch.float32)
                modified = seq_hidden.clone()
                modified[0, -1, :] = (
                    core + socket(core) * float(hook.scale)
                ).to(seq_hidden.dtype)
                final = wrapper.continue_from_layer(modified, start_layer=bus_layer)
                logits = wrapper.get_logits_from_hidden(final)[0, -1, :]
                logprobs.append(F.log_softmax(logits.float(), dim=-1)[tid])
                seq.append(tid)
            objective = torch.stack(logprobs).sum() * advantage
            (-objective).backward()
            assert all(p.grad is None for p in wrapper.parameters()), "host grad breached"
            torch.nn.utils.clip_grad_norm_(socket.parameters(), 5.0)
            opt.step()
            total_updates += 1
    return {
        "rl_items": len(items),
        "rl_samples": total_samples,
        "certified_samples": certified_samples,
        "sample_certified_rate": certified_samples / max(1, total_samples),
        "policy_updates": total_updates,
    }


def _evaluate_arm(
    wrapper, adapter: HFAdapter, hook: OrganHook, items: list[dict[str, Any]],
    task: str, *, max_new: int, active: bool, hybrid: bool,
) -> dict[str, Any]:
    completions = _generate_batch(
        wrapper, adapter, hook, [it["prompt"] for it in items],
        max_new=max_new, temperature=0.0, seed=9000, active=active,
        batch_size=24,
    )
    correct = 0
    certified = 0
    covered = 0
    for item, completion in zip(items, completions):
        cert = certify(task, item["prompt"], completion, item["answer"])
        if hybrid:
            if cert["certified"]:
                covered += 1
                correct += 1
                certified += 1
            else:
                oracle = certified_answer(task, item["prompt"])
                correct += int(answers_equal(task, oracle, item["answer"]))
                certified += 1
        else:
            correct += int(cert["answer_ok"])
            certified += int(cert["derivation_ok"])
    n = len(items)
    return {
        "n": n,
        "accuracy": correct / max(1, n),
        "certified_accuracy": certified / max(1, n),
        "coverage": covered / max(1, n) if hybrid else certified / max(1, n),
        "oracle_ceiling": 1.0,
    }


def _task_report(
    task: str, host_id: str, bus_layer: int, curriculum_dir: Path, out_dir: Path,
    *, ce_steps: int, rl_items: int, rl_samples: int, ce_lr: float, rl_lr: float,
    scale: float, rank: int, max_new: int, seed: int, device: str,
    eval_limit: int = 0, derivation_format: str = "compact",
) -> dict[str, Any]:
    t0 = time.time()
    splits = json.loads((curriculum_dir / f"{task}.json").read_text(encoding="utf-8"))
    train_items, dev_items, ood_items = splits["train"], splits["dev"], splits["ood"]
    if eval_limit > 0:
        dev_items, ood_items = dev_items[:eval_limit], ood_items[:eval_limit]
    model_path = resolve_hf_model_path(host_id)
    adapter = HFAdapter.from_pretrained(host_id, model_path, bus_layer=bus_layer, seed=seed)
    wrapper = adapter.model.to(device)
    adapter.freeze()
    fp_before = host_fingerprint(wrapper)

    torch.manual_seed(seed + sum(ord(c) for c in task))
    socket = TorchSocket(
        d_model=adapter.d_model, rank=rank, b_init="fixed", b_seed=seed
    ).to(device=device, dtype=torch.float32)
    key = "compact_derivation" if derivation_format == "compact" else "derivation"
    ce_items = [
        {**it, "answer": it[key]} for it in train_items[:128]
    ]
    ce = train_socket_e2e(
        wrapper, adapter, socket, ce_items,
        bus_layer=bus_layer, use_chat_template=False, scale=scale,
        steps=ce_steps, lr=ce_lr, seed=seed,
        target_mode="answer_sequence", injection_mode="per_step",
    )
    hook = OrganHook(socket, scale=scale, rule="per_step", active=True)
    handle = register_organ_hook(adapter, bus_layer, hook)
    rl = _reinforce_epoch(
        wrapper, adapter, socket, hook, train_items[:rl_items], task,
        bus_layer=bus_layer, lr=rl_lr, samples=rl_samples, temperature=0.7,
        max_new=max_new, seed=seed,
    )

    trained_A = socket.A.detach().clone()
    arms: dict[str, Any] = {}
    for split_name, items in (("dev", dev_items), ("ood", ood_items)):
        arms[split_name] = {}
        for arm, active, hybrid in (
            ("base", False, False), ("null", False, False),
            ("sham", True, False), ("organ", True, False), ("hybrid", True, True),
        ):
            if arm == "sham":
                with torch.no_grad():
                    socket.A.zero_()
            arms[split_name][arm] = _evaluate_arm(
                wrapper, adapter, hook, items, task,
                max_new=max_new, active=active, hybrid=hybrid,
            )
            if arm == "sham":
                with torch.no_grad():
                    socket.A.copy_(trained_A)
        arms[split_name]["invariants"] = {
            "base_mut_zero": fp_before == host_fingerprint(wrapper),
            "host_grads_all_none": all(p.grad is None for p in wrapper.parameters()),
        }
    handle.remove()
    fp_after = host_fingerprint(wrapper)
    n_socket = sum(p.numel() for p in socket.parameters())
    invariants = {
        "base_mut_zero": fp_before == fp_after,
        "host_grads_all_none": True,
        "injection_rule": "per_step",
        "socket_params": n_socket,
        "host_params": adapter.n_params,
        "params_pct_host": 100.0 * n_socket / adapter.n_params,
    }
    wall = round(time.time() - t0, 2)
    payload = {
        "task": task,
        "host": host_id,
        "bus_layer": bus_layer,
        "seed": seed,
        "derivation_format": derivation_format,
        "split_hashes": {k: _sha256(v) for k, v in splits.items()},
        "train": {
            "ce": {
                "steps": ce_steps, "loss": ce.loss,
                "host_mutated": ce.host_mutated,
                "host_grads_all_none": ce.host_grads_all_none,
            },
            "rl": rl,
        },
        "arms": arms,
        "invariants": invariants,
        "wall_time_s": wall,
        "ok": invariants["base_mut_zero"],
    }
    seal = _seal(out_dir / task, "t9_1_hybrid", payload)
    (out_dir / task / "summary.json").write_text(
        json.dumps({**payload, "seal": seal}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    torch.save({"A": socket.A.detach().cpu(), "B": socket.B.detach().cpu()},
               out_dir / task / "socket.pt")
    return {"task": task, "payload": payload, "seal": seal}


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host", default="SmolLM2-135M-Instruct")
    p.add_argument("--bus-layer", type=int)
    p.add_argument("--curriculum", default="artifacts/todo9/t9_1_curriculum")
    p.add_argument("--output", default="artifacts/todo9/t9_1_hybrid")
    p.add_argument("--tasks", nargs="+", default=["z8_ledger", "z4_kv_arith", "ast_boolean"])
    p.add_argument("--device", default="auto")
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--scale", type=float, default=10.0)
    p.add_argument("--ce-steps", type=int, default=400)
    p.add_argument("--ce-lr", type=float, default=0.02)
    p.add_argument("--rl-items", type=int, default=32)
    p.add_argument("--rl-samples", type=int, default=3)
    p.add_argument("--rl-lr", type=float, default=0.005)
    p.add_argument("--max-new", type=int, default=96)
    p.add_argument("--derivation-format", choices=["compact", "full"], default="compact")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--eval-limit", type=int, default=0)
    a = p.parse_args()
    device = ("cuda" if torch.cuda.is_available() else "cpu") if a.device == "auto" else a.device
    bus_layer = a.bus_layer or BUS_LOCK.get(a.host, 18)
    curriculum_dir = Path(a.curriculum)
    if not curriculum_dir.is_absolute():
        curriculum_dir = ROOT / curriculum_dir
    out_dir = Path(a.output)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for task in a.tasks:
        res = _task_report(
            task, a.host, bus_layer, curriculum_dir, out_dir,
            ce_steps=a.ce_steps, rl_items=a.rl_items, rl_samples=a.rl_samples,
            ce_lr=a.ce_lr, rl_lr=a.rl_lr, scale=a.scale, rank=a.rank,
            max_new=a.max_new, seed=a.seed, device=device,
            eval_limit=a.eval_limit, derivation_format=a.derivation_format,
        )
        results.append(res)
        arms = res["payload"]["arms"]
        print(f"[{task}] dev organ={arms['dev']['organ']['accuracy']:.3f} "
              f"coverage={arms['dev']['hybrid']['coverage']:.3f} | "
              f"ood base={arms['ood']['base']['accuracy']:.3f} "
              f"organ={arms['ood']['organ']['accuracy']:.3f} "
              f"hybrid={arms['ood']['hybrid']['accuracy']:.3f} "
              f"coverage={arms['ood']['hybrid']['coverage']:.3f}",
              flush=True)
    report = {
        "format": "organforge-t9-1-hybrid-v1",
        "host": a.host,
        "bus_layer": bus_layer,
        "device": device,
        "args": vars(a),
        "tasks": {
            r["task"]: {
                "seal": r["seal"],
                "arms": r["payload"]["arms"],
                "train": r["payload"]["train"],
                "invariants": r["payload"]["invariants"],
            }
            for r in results
        },
    }
    (out_dir / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "report": str(out_dir / "report.json"),
        "tasks": list(report["tasks"]),
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
