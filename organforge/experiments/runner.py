"""Canonical real-model experiment runner (TODO4 F1-F3).

One runner, one manifest, one receipt format. Implements the shared hook,
explicit seed roles, deterministic dataset ordering, per-item diagnostic
records, invariant checks, and sealed receipt export/verification.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import sqlite3
import time
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any

import torch
import torch.nn.functional as F

from organforge.adapters.hf import HFAdapter
from organforge.bus.schemas import Receipt, canonical
from organforge.eval.panel import PerItemDiagnostic, categorize_failure
from organforge.evidence.event_log import EventLog
from organforge.evidence.receipts import store_receipt
from organforge.evidence.stats import paired_binary_stats
from organforge.evidence.verify import verify_bundle
from organforge.experiments.abstention import (
    LinearErrorProbe,
    extract_last_hidden_features,
)
from organforge.experiments.hook import OrganHook, register_organ_hook
from organforge.train.socket_train import (
    TorchSocket,
    host_fingerprint,
    train_socket,
    zero_init_socket_is_noop,
)


@dataclass(frozen=True)
class SeedConfig:
    model_init_seed: int = 0
    socket_init_seed: int = 0
    dataset_order_seed: int = 0
    generation_seed: int = 0
    sham_seed: int = 0

    def to_dict(self) -> dict[str, int]:
        return asdict(self)


@dataclass(frozen=True)
class ExperimentConfig:
    model_id: str
    model_path: str
    skill_id: str
    bus_layer: int = 28
    train_steps: int = 10
    lr: float = 0.01
    rank: int = 8
    seeds: SeedConfig = field(default_factory=SeedConfig)
    max_new: int = 32
    use_chat_template: bool = False
    train_delta_scale: float = 2.0
    inference_delta_scale: float = 10.0
    injection_rule: str = "prefill_only"
    max_train_items: int | None = None
    max_eval_items: int | None = None
    conditions: tuple[str, ...] = ("base", "organ")
    purpose: str = "exploratory"
    effect_floor: float = 0.0
    eval_split: str = "heldout"
    target_mode: str = "prefill"
    parse_completion_only: bool = False
    mcnemar_alpha: float | None = None
    trainer: str = "batched"
    train_filter: str = "all"
    gate_margin: float | None = None
    right_zero_weight: float = 0.0
    error_probe_path: str | None = None
    error_probe_threshold: float | None = None
    device: str = "cpu"
    b_init: str = "random"
    prereg_path: str | None = None
    eval_batch_size: int = 1
    replicate_from: str | None = None
    answer_final_weight: float = 1.0

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["conditions"] = list(self.conditions)
        return d


def resolve_hf_model_path(model_id: str) -> str:
    """Resolve a local HF cache snapshot without network access."""
    if os.path.exists(model_id):
        return model_id
    hub = os.environ.get("HF_HOME")
    cache = Path(hub) / "hub" if hub else Path.home() / ".cache" / "huggingface" / "hub"
    key = model_id.replace("/", "--")
    folder = cache / ("models--" + key)
    if not folder.exists() and cache.exists():
        suffix = "--" + key.split("--")[-1]
        matches = [p for p in cache.glob("models--*") if p.name.endswith(suffix)]
        if len(matches) == 1:
            folder = matches[0]
    ref = folder / "refs" / "main"
    snapshots = folder / "snapshots"
    if ref.exists():
        candidate = snapshots / ref.read_text().strip()
        if (candidate / "config.json").exists():
            return str(candidate)
    if snapshots.exists():
        for candidate in sorted(snapshots.iterdir(), reverse=True):
            if (candidate / "config.json").exists():
                return str(candidate)
    raise FileNotFoundError(f"HF model {model_id!r} not found in cache {cache}")


def get_skill(skill_id: str):
    from organforge.skills.hf_instruct import get_hf_instruct_skill
    from organforge.skills.hf_completion import get_hf_skill as get_hf_completion_skill
    from organforge.skills.hf_skills import get_hf_skill as get_hf_arithmetic_skill
    from organforge.skills.hf_simple import get_hf_simple_skill
    from organforge.skills.hf_natural_completion import get_hf_natural_skill
    from organforge.skills.hf_next_word import get_hf_next_word_skill
    from organforge.skills.hf_completion_chat import get_hf_completion_chat_skill
    from organforge.skills.hf_next_word_chat import get_hf_next_word_chat_skill
    from organforge.skills.hf_repeat_chat import get_hf_repeat_chat_skill
    from organforge.skills.hf_public import get_hf_public_skill
    from organforge.skills.hf_parity_length import get_hf_parity_length_skill
    from organforge.skills.hf_exact_core import get_hf_exact_core_skill
    from organforge.skills.hf_bbh_rationale import get_hf_bbh_rationale_skill
    from organforge.skills.hf_gsm8k_rationale import get_hf_gsm8k_rationale_skill

    for getter in (
        get_hf_gsm8k_rationale_skill,
        get_hf_bbh_rationale_skill,
        get_hf_exact_core_skill,
        get_hf_parity_length_skill,
        get_hf_public_skill,
        get_hf_instruct_skill,
        get_hf_completion_skill,
        get_hf_arithmetic_skill,
        get_hf_simple_skill,
        get_hf_natural_skill,
        get_hf_next_word_skill,
        get_hf_completion_chat_skill,
        get_hf_next_word_chat_skill,
        get_hf_repeat_chat_skill,
    ):
        skill = getter(skill_id)
        if skill is not None:
            return skill
    raise ValueError(f"Skill not found: {skill_id}")


def _item_hash(skill_id: str, item: dict[str, Any]) -> str:
    material = f"{skill_id}|{item['id']}|{item['prompt']}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def ordered_items(items: list[dict[str, Any]], seed: int) -> list[dict[str, Any]]:
    """Explicit deterministic dataset order: sort by id, then seeded shuffle."""
    ordered = sorted(items, key=lambda it: str(it["id"]))
    random.Random(seed).shuffle(ordered)
    return ordered


def prompt_answer_margin(
    adapter: HFAdapter,
    prompt: str,
    use_chat_template: bool = False,
) -> float:
    """Top-1 minus top-2 logit margin at the first answer position."""
    ids = adapter._encode_ids(prompt, use_chat_template=use_chat_template)
    wrapper = adapter.model
    wrapper.eval()
    with torch.no_grad():
        logits = wrapper.forward(
            torch.tensor([ids], dtype=torch.long)
        )
    last = logits[0, -1, :].to(torch.float32)
    top2 = torch.topk(last, 2).values
    return float((top2[0] - top2[1]).item())


def _prefill_target_from_hidden(
    wrapper: Any,
    adapter: HFAdapter,
    prompt_hidden: torch.Tensor,
    answer: str,
    bus_layer: int,
) -> torch.Tensor:
    answer_ids = adapter._encode_ids(answer, use_chat_template=False)
    if not answer_ids:
        raise ValueError(f"Empty answer: {answer!r}")
    hidden = prompt_hidden.detach().requires_grad_(True)
    final_hidden = wrapper.continue_from_layer(hidden, start_layer=bus_layer)
    logits = wrapper.get_logits_from_hidden(final_hidden)[0, -1, :]
    loss = F.cross_entropy(logits.unsqueeze(0), torch.tensor([answer_ids[0]]))
    grad = torch.autograd.grad(loss, hidden)[0]
    return (-grad[0, -1, :]).detach().clone()


def compute_cross_entropy_target_delta(
    wrapper: Any,
    adapter: HFAdapter,
    prompt: str,
    answer: str,
    bus_layer: int,
    use_chat_template: bool = False,
) -> torch.Tensor:
    """Task-loss target: negative CE gradient at the bus layer."""
    prompt_ids = adapter._encode_ids(prompt, use_chat_template=use_chat_template)
    wrapper.eval()
    with torch.no_grad():
        hidden = wrapper.forward(
            torch.tensor([prompt_ids], dtype=torch.long), layer_override=bus_layer
        )
    return _prefill_target_from_hidden(wrapper, adapter, hidden, answer, bus_layer)


def compute_multi_position_target_deltas(
    wrapper: Any,
    adapter: HFAdapter,
    prompt: str,
    answer: str,
    bus_layer: int,
    use_chat_template: bool = False,
) -> tuple[torch.Tensor, torch.Tensor]:
    """Teacher-forced answer-position targets: (core_states, target_deltas)."""
    prompt_ids = adapter._encode_ids(prompt, use_chat_template=use_chat_template)
    answer_ids = adapter._encode_ids(answer, use_chat_template=False)
    if not answer_ids:
        raise ValueError(f"Empty answer: {answer!r}")
    input_ids = prompt_ids + answer_ids
    n_prompt = len(prompt_ids)
    positions = list(range(n_prompt - 1, n_prompt + len(answer_ids) - 1))

    wrapper.eval()
    with torch.no_grad():
        hidden = wrapper.forward(
            torch.tensor([input_ids], dtype=torch.long), layer_override=bus_layer
        )
    core_states = hidden[0, positions, :].detach().to(torch.float32).clone()
    hidden = hidden.detach().requires_grad_(True)
    final_hidden = wrapper.continue_from_layer(hidden, start_layer=bus_layer)
    logits = wrapper.get_logits_from_hidden(final_hidden)[0]
    pos_tensor = torch.tensor(positions, dtype=torch.long)
    target_ids = torch.tensor(
        [input_ids[p + 1] for p in positions], dtype=torch.long
    )
    loss = F.cross_entropy(logits[pos_tensor], target_ids)
    grad = torch.autograd.grad(loss, hidden)[0]
    target_deltas = (-grad[0, positions, :]).detach().to(torch.float32).clone()
    return core_states, target_deltas


def build_training_dataset(
    wrapper: Any,
    adapter: HFAdapter,
    skill: Any,
    bus_layer: int,
    use_chat_template: bool,
    delta_scale: float,
    order_seed: int,
    max_items: int | None = None,
    target_mode: str = "prefill",
) -> tuple[list[tuple[torch.Tensor, torch.Tensor]], list[str]]:
    if target_mode not in ("prefill", "multi_position"):
        raise ValueError(f"Unknown target_mode: {target_mode!r}")
    items = ordered_items(list(skill.train_items), order_seed)
    if max_items is not None:
        items = items[:max_items]
    dataset = []
    ids = []
    for item in items:
        prompt, answer = item["prompt"], item["answer"]
        wrapper.eval()
        if target_mode == "prefill":
            ids_in = adapter._encode_ids(prompt, use_chat_template=use_chat_template)
            with torch.no_grad():
                hidden = wrapper.forward(
                    torch.tensor([ids_in], dtype=torch.long), layer_override=bus_layer
                )
            core_state = hidden[0, len(ids_in) - 1, :].to(torch.float32)
            target = _prefill_target_from_hidden(
                wrapper, adapter, hidden, answer, bus_layer
            ) * delta_scale
            dataset.append((core_state, target))
        else:
            cores, targets = compute_multi_position_target_deltas(
                wrapper, adapter, prompt, answer, bus_layer, use_chat_template
            )
            for core, target in zip(cores, targets):
                dataset.append((core, target * delta_scale))
        ids.append(str(item["id"]))
    return dataset, ids


def build_zero_target_dataset(
    wrapper: Any,
    adapter: HFAdapter,
    items: list[dict[str, Any]],
    bus_layer: int,
    use_chat_template: bool,
) -> tuple[list[tuple[torch.Tensor, torch.Tensor]], list[str]]:
    """Core states with zero delta targets (preserve base-right items)."""
    dataset: list[tuple[torch.Tensor, torch.Tensor]] = []
    ids: list[str] = []
    wrapper.eval()
    for item in items:
        ids_in = adapter._encode_ids(
            item["prompt"], use_chat_template=use_chat_template
        )
        with torch.no_grad():
            hidden = wrapper.forward(
                torch.tensor([ids_in], dtype=torch.long),
                layer_override=bus_layer,
            )
        core = hidden[0, len(ids_in) - 1, :].to(torch.float32)
        dataset.append((core, torch.zeros_like(core)))
        ids.append(str(item["id"]))
    return dataset, ids


def make_sham_socket(trained: TorchSocket, seed: int, b_init: str = "random") -> TorchSocket:
    """Random non-zero socket matched to the trained delta magnitude."""
    sham = TorchSocket(trained.d_model, trained.rank, b_init=b_init)
    state = torch.random.get_rng_state()
    try:
        torch.manual_seed(seed)
        with torch.no_grad():
            sham.B.copy_(torch.randn_like(sham.B) * 0.01)
            rms = float(trained.A.float().pow(2).mean().sqrt().item())
            rom = torch.randn_like(sham.A)
            actual = float(rom.pow(2).mean().sqrt().item())
            sham.A.copy_(rom * (rms / actual if actual > 0 else 0.0))
    finally:
        torch.random.set_rng_state(state)
    return sham


def expand_conditions(conditions: tuple[str, ...] | list[str]) -> list[str]:
    """Expand `--conditions` presets into canonical condition names."""
    out: list[str] = []
    valid = {
        "base", "organ", "sham", "null", "prompt_only", "matched_lora",
        "controls", "full",
    }
    for c in conditions:
        if c not in valid:
            raise ValueError(f"Unknown condition or preset: {c!r}")
        if c == "controls":
            out.extend(["base", "organ", "sham", "null"])
        elif c == "full":
            out.extend(["base", "organ", "sham", "null", "prompt_only", "matched_lora"])
        elif c not in out:
            out.append(c)
    return out


def _condition_socket(
    condition: str, trained: TorchSocket, config: ExperimentConfig, zero_socket: TorchSocket
) -> TorchSocket | None:
    if condition == "base":
        return None
    if condition == "organ":
        return trained
    if condition == "sham":
        return make_sham_socket(trained, config.seeds.sham_seed, config.b_init)
    if condition == "null":
        return zero_socket
    if condition in ("prompt_only", "matched_lora"):
        return None
    raise ValueError(f"Unknown condition: {condition}")


def evaluate_condition(
    adapter: HFAdapter,
    skill: Any,
    items: list[dict[str, Any]],
    config: ExperimentConfig,
    condition: str,
    socket: TorchSocket | None,
    model_fingerprint: str,
    config_hash: str,
) -> tuple[list[PerItemDiagnostic], float, dict[str, Any]]:
    margin_by_item: dict[str, float] = {}
    probe_score_by_item: dict[str, float] = {}
    if socket is not None and config.error_probe_path is not None:
        if config.error_probe_threshold is None:
            raise ValueError("error_probe_threshold required with error_probe_path")
        probe_payload = json.loads(
            Path(config.error_probe_path).read_text()
        )
        probe = LinearErrorProbe.from_dict(probe_payload)
        features = extract_last_hidden_features(
            adapter, [item["prompt"] for item in items],
            config.use_chat_template, config.bus_layer,
        )
        scores = probe.score(features).tolist()
        for item, score in zip(items, scores):
            probe_score_by_item[str(item["id"])] = float(score)
    elif socket is not None and config.gate_margin is not None:
        for item in items:
            margin_by_item[str(item["id"])] = prompt_answer_margin(
                adapter, item["prompt"], config.use_chat_template
            )
    hook = None
    handle = None
    if socket is not None:
        hook = OrganHook(
            socket, scale=config.inference_delta_scale, rule=config.injection_rule
        )
        handle = register_organ_hook(adapter, config.bus_layer, hook)
    records: list[PerItemDiagnostic] = []
    correct = 0
    eligible_requests = 0
    try:
        for item in items:
            should_fire = True
            if socket is not None and config.error_probe_path is not None:
                score = probe_score_by_item[str(item["id"])]
                should_fire = score >= float(config.error_probe_threshold)
            elif socket is not None and config.gate_margin is not None:
                margin = margin_by_item[str(item["id"])]
                should_fire = margin < config.gate_margin
            if should_fire:
                eligible_requests += 1
            if hook is not None:
                hook.set_active(should_fire)
                hook.reset()
            prompt = item["prompt"]
            start = time.perf_counter()
            tokens = list(
                adapter.generate(
                    prompt,
                    {
                        "max_new": config.max_new,
                        "temperature": 0.0,
                        "seed": config.seeds.generation_seed,
                        "use_chat_template": config.use_chat_template,
                    },
                )
            )
            latency = time.perf_counter() - start
            raw_completion = "".join(tokens)
            parse_text = raw_completion if config.parse_completion_only else prompt + raw_completion
            parsed = skill.grounding.parse(parse_text)
            parsed_answer = parsed.fields.get("answer", "") if parsed else ""
            expected = str(item.get("final_answer", item["answer"]))
            ok = parsed_answer.strip().lower() == expected.strip().lower()
            if ok:
                correct += 1
            tokens_in = len(adapter._encode_ids(prompt, use_chat_template=config.use_chat_template))
            records.append(
                PerItemDiagnostic(
                    item_id=str(item["id"]),
                    item_hash=_item_hash(skill.id, item)[:16],
                    family=skill.id,
                    category=item.get("category", skill.id),
                    seed=config.seeds.generation_seed,
                    condition=condition,
                    model_fingerprint=model_fingerprint,
                    prompt_hash=hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:16],
                    config_hash=config_hash,
                    raw_completion=raw_completion,
                    parsed_answer=parsed_answer,
                    grader_result=ok,
                    grader_name="exact_match",
                    failure_category=categorize_failure(
                        raw_completion, parsed_answer, ok, expected
                    ),
                    token_counts={"input": tokens_in, "output": len(tokens)},
                    latency_s=latency,
                    cost={"latency_s": latency},
                )
            )
    finally:
        if handle is not None:
            handle.remove()
    stats = asdict(hook.stats) if hook is not None else {"requests": 0, "forward_calls": 0, "injections": 0, "skipped_calls": 0}
    stats["eligible_requests"] = eligible_requests
    accuracy = correct / len(items) if items else 0.0
    return records, accuracy, stats


def manifest_hash(manifest: dict[str, Any]) -> str:
    return hashlib.sha256(canonical(manifest).encode("utf-8")).hexdigest()


def _verdict(config: ExperimentConfig, summary: dict[str, Any], invariants_ok: bool) -> str:
    if not invariants_ok:
        return "FAIL"
    if config.purpose == "defect_check":
        return "PASS"
    if config.purpose == "confirmation":
        if config.prereg_path and not summary.get("preregistration", {}).get("sha256"):
            return "FAIL"
        acc = summary.get("accuracy", {})
        base = acc.get("base", 0.0)
        organ = acc.get("organ", 0.0)
        sham = acc.get("sham", base)
        null = acc.get("null", base)
        lift_ok = organ - max(base, sham) >= config.effect_floor
        sham_collapse_ok = sham <= base + 0.05
        null_ok = abs(null - base) <= 1e-9
        stats_ok = True
        if config.mcnemar_alpha is not None:
            organ_stats = summary.get("paired_stats", {}).get("organ")
            stats_ok = bool(
                organ_stats
                and organ_stats.get("mcnemar_exact_p", 1.0) < config.mcnemar_alpha
                and organ_stats.get("net_corrected_items", 0) > 0
            )
        if lift_ok and stats_ok and sham_collapse_ok and null_ok:
            return "PASS"
        return "HOLD"
    return "HOLD"


def _split_items_for(skill: Any, eval_split: str) -> list[dict[str, Any]]:
    if eval_split == "heldout":
        return list(skill.heldout_items)
    if eval_split == "ood":
        return list(getattr(skill, "ood_items", []))
    if eval_split == "confirmation":
        return list(getattr(skill, "confirmation_items", getattr(skill, "ood_items", [])))
    if eval_split == "fresh_ood":
        return list(getattr(skill, "fresh_ood_items", getattr(skill, "ood_items", [])))
    if eval_split == "full_test":
        return list(getattr(skill, "full_test_items", []))
    if eval_split == "full_validation":
        return list(getattr(skill, "full_validation_items", []))
    raise ValueError(f"Unknown eval_split: {eval_split!r}")


def _prompt_only_eval_items(
    skill: Any, eval_items: list[dict[str, Any]], eval_split: str
) -> tuple[Any, list[dict[str, Any]]]:
    few_id = skill.id.replace("_instruct", "_fewshot_instruct")
    few = get_skill(few_id) if few_id != skill.id else None
    if few is None:
        raise ValueError(f"No prompt-only few-shot variant for skill {skill.id!r}")
    few_items = _split_items_for(few, eval_split)
    prompt_by_id = {str(it["id"]): it["prompt"] for it in few_items}
    mapped = [
        {**it, "prompt": prompt_by_id[str(it["id"])]}
        for it in eval_items
        if str(it["id"]) in prompt_by_id
    ]
    return few, mapped


def _load_replicated(
    replicate_from: str, config: ExperimentConfig,
    eval_items: list[dict[str, Any]],
) -> dict[str, Any]:
    """Load deterministic non-sham conditions from a verified seed-0 receipt.

    Valid only with `b_init="fixed"` and identical item hashes; sham is always
    evaluated freshly with this seed's `sham_seed`.
    """
    ref = Path(replicate_from)
    ref_manifest = json.loads((ref / "manifest.json").read_text())
    if config.b_init != "fixed":
        raise ValueError("replicate_from requires b_init='fixed'")
    expected = {str(it["id"]): _item_hash(config.skill_id, it) for it in eval_items}
    ref_items = {str(it["id"]): it["hash"] for it in ref_manifest.get("items", [])}
    if ref_items != expected:
        raise ValueError("replicate_from item inventory mismatch")
    by_id: dict[str, dict[str, PerItemDiagnostic]] = {}
    with (ref / "per_item.jsonl").open() as fh:
        for line in fh:
            rec = json.loads(line)
            by_id.setdefault(rec["condition"], {})[str(rec["item_id"])] = (
                PerItemDiagnostic(**rec)
            )
    ref_summary = json.loads((ref / "summary.json").read_text())
    ordered_ids = [str(it["id"]) for it in eval_items]
    by_condition: dict[str, list[PerItemDiagnostic]] = {}
    for cond, mapping in by_id.items():
        if set(mapping) != set(ordered_ids):
            raise ValueError(f"replicate_from condition {cond} item set mismatch")
        by_condition[cond] = [
            replace(mapping[iid], seed=config.seeds.generation_seed)
            for iid in ordered_ids
        ]
    return {
        "records_by_condition": by_condition,
        "accuracy": ref_summary["accuracy"],
        "injection": ref_summary["injection"],
        "matched_lora": ref_summary.get("matched_lora"),
        "invariants": ref_summary.get("invariants", {}),
    }


def run_experiment(
    config: ExperimentConfig,
    output_dir: str | Path | None = None,
    socket_out: str | Path | None = None,
) -> dict[str, Any]:
    """Run a canonical experiment and optionally write manifest/records/receipt."""
    started = time.perf_counter()
    config = replace(config, conditions=tuple(expand_conditions(config.conditions)))
    model_path = resolve_hf_model_path(config.model_path)
    # Role 1: model init seed, applied before model construction/load.
    torch.manual_seed(config.seeds.model_init_seed)
    adapter = HFAdapter.from_pretrained(
        id=config.model_id,
        model_path=model_path,
        bus_layer=config.bus_layer,
        seed=config.seeds.model_init_seed,
    )
    if config.use_chat_template:
        adapter.set_chat_template(True)
    adapter.freeze()
    if config.device != "cpu":
        adapter.model.to(config.device)
    wrapper = adapter.model
    model_fp = adapter.fingerprint()

    skill = get_skill(config.skill_id)
    split_items = _split_items_for(skill, config.eval_split)
    if config.eval_split == "full_test" and not split_items:
        raise ValueError(f"Skill {skill.id!r} has no full_test_items")
    eval_items = ordered_items(split_items, config.seeds.dataset_order_seed)
    if config.max_eval_items is not None:
        eval_items = eval_items[: config.max_eval_items]

    if config.train_filter not in ("all", "base_wrong"):
        raise ValueError(f"Unknown train_filter: {config.train_filter!r}")
    training_skill = skill
    effective_max_train = config.max_train_items
    n_train_candidates = len(skill.train_items)
    if config.train_filter == "base_wrong":
        pool = ordered_items(list(skill.train_items), config.seeds.dataset_order_seed)
        if config.max_train_items is not None:
            pool = pool[: config.max_train_items]
        n_train_candidates = len(pool)
        wrong_items = []
        right_items = []
        for item in pool:
            tokens = list(adapter.generate(item["prompt"], {
                "max_new": config.max_new,
                "temperature": 0.0,
                "seed": config.seeds.generation_seed,
                "use_chat_template": config.use_chat_template,
            }))
            raw = "".join(tokens)
            parse_text = raw if config.parse_completion_only else (
                item["prompt"] + raw
            )
            parsed = skill.grounding.parse(parse_text)
            parsed_answer = parsed.fields.get("answer", "") if parsed else ""
            if parsed_answer.strip().lower() != str(
                item.get("final_answer", item["answer"])
            ).strip().lower():
                wrong_items.append(item)
            else:
                right_items.append(item)
        training_skill = replace(skill, train_items=wrong_items)
        effective_max_train = None

    if config.trainer == "ce_e2e":
        from organforge.train.socket_e2e import train_socket_e2e

        e2e_items = ordered_items(
            list(training_skill.train_items), config.seeds.dataset_order_seed
        )
        if effective_max_train is not None:
            e2e_items = e2e_items[:effective_max_train]
        if not e2e_items:
            raise RuntimeError("Empty training dataset")
        train_ids = [str(it["id"]) for it in e2e_items]
        dataset = []
        sample_core = torch.zeros(adapter.d_model, dtype=torch.float32)
    else:
        dataset, train_ids = build_training_dataset(
            wrapper,
            adapter,
            training_skill,
            config.bus_layer,
            config.use_chat_template,
            config.train_delta_scale,
            config.seeds.dataset_order_seed,
            effective_max_train,
            target_mode=config.target_mode,
        )
        sample_weights = None
        if config.train_filter == "base_wrong" and config.right_zero_weight > 0.0:
            zero_rows, zero_ids = build_zero_target_dataset(
                wrapper, adapter, right_items, config.bus_layer,
                config.use_chat_template,
            )
            if zero_rows:
                sample_weights = (
                    [1.0] * len(dataset)
                    + [float(config.right_zero_weight)] * len(zero_rows)
                )
                dataset = dataset + zero_rows
                train_ids = train_ids + zero_ids
        if not dataset:
            raise RuntimeError("Empty training dataset")
        sample_core = dataset[0][0].detach().cpu()

    # Role 2: socket init seed, applied before TorchSocket construction.
    torch.manual_seed(config.seeds.socket_init_seed)
    socket = TorchSocket(
        d_model=adapter.d_model, rank=config.rank, b_init=config.b_init
    )
    zero_socket = TorchSocket(
        d_model=adapter.d_model, rank=config.rank, b_init=config.b_init
    )
    zero_noop = zero_init_socket_is_noop(zero_socket, sample_core)

    if config.trainer == "ce_e2e":
        train_result = train_socket_e2e(
            wrapper=wrapper,
            adapter=adapter,
            socket=socket,
            items=e2e_items,
            bus_layer=config.bus_layer,
            use_chat_template=config.use_chat_template,
            scale=config.inference_delta_scale,
            steps=config.train_steps,
            lr=config.lr,
            seed=config.seeds.socket_init_seed,
            target_mode=(
                "answer_sequence" if config.target_mode == "answer_sequence"
                else "first_token"
            ),
            answer_final_weight=config.answer_final_weight,
            injection_mode=(
                "per_step" if config.injection_rule == "per_step" else "prefill"
            ),
        )
    else:
        train_result = train_socket(
            host=wrapper,
            socket=socket,
            dataset=dataset,
            steps=config.train_steps,
            lr=config.lr,
            seed=config.seeds.socket_init_seed,
            mode=config.trainer,
            sample_weights=sample_weights if config.trainer != "ce_e2e" else None,
        )
    socket = socket.to(next(wrapper.parameters()).device)
    socket_artifact: dict[str, Any] | None = None
    if socket_out is not None:
        out_path = Path(socket_out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        torch.save(socket.state_dict(), out_path)
        socket_artifact = {
            "path": str(out_path),
            "sha256": hashlib.sha256(out_path.read_bytes()).hexdigest(),
        }
    if config.device != "cpu" and torch.cuda.is_available():
        torch.cuda.empty_cache()
    host_mutated = host_fingerprint(wrapper) != train_result.host_fingerprint_before
    invariants = {
        "base_mut_zero": bool(
            train_result.host_fingerprint_before == train_result.host_fingerprint_after
            and not train_result.host_mutated
            and not host_mutated
            and adapter.fingerprint() == model_fp
        ),
        "gradient_isolation": bool(
            train_result.host_grads_all_none and train_result.socket_grad_nonzero
        ),
        "zero_init_noop": bool(zero_noop),
    }

    cfg_hash = hashlib.sha256(canonical(config.to_dict()).encode("utf-8")).hexdigest()[:16]
    prereg_info = None
    if config.prereg_path is not None:
        prereg_path = Path(config.prereg_path)
        prereg_info = {
            "path": str(prereg_path),
            "sha256": hashlib.sha256(prereg_path.read_bytes()).hexdigest(),
        }
    error_probe_info = None
    if config.error_probe_path is not None:
        probe_path = Path(config.error_probe_path)
        error_probe_info = {
            "path": str(probe_path),
            "sha256": hashlib.sha256(probe_path.read_bytes()).hexdigest(),
            "threshold": config.error_probe_threshold,
        }
    manifest = {
        "format": "organforge-experiment-v1",
        "purpose": config.purpose,
        "trainer": config.trainer,
        "model_id": config.model_id,
        "model_path": model_path,
        "model_fingerprint": model_fp,
        "skill_id": skill.id,
        "answer_format": (skill.spec.to_dict().get("target") or {}),
        "eval_split": config.eval_split,
        "config": config.to_dict(),
        "error_probe": error_probe_info,
        "preregistration": prereg_info,
        "target_mode": config.target_mode,
        "seed_roles": config.seeds.to_dict(),
        "injection_rule": config.injection_rule,
        "items": [
            {"id": str(it["id"]), "hash": _item_hash(skill.id, it)}
            for it in eval_items
        ],
        "train_item_ids": train_ids,
    }
    if socket_artifact is not None:
        manifest["socket_artifact"] = socket_artifact
    m_hash = manifest_hash(manifest)

    records: list[dict[str, Any]] = []
    records_by_condition: dict[str, list[PerItemDiagnostic]] = {}
    accuracy: dict[str, float] = {}
    injection: dict[str, Any] = {}
    replicated = (
        _load_replicated(config.replicate_from, config, eval_items)
        if config.replicate_from else None
    )
    matched_lora_info = replicated["matched_lora"] if replicated else None
    for condition in config.conditions:
        if config.device != "cpu" and torch.cuda.is_available():
            torch.cuda.empty_cache()
        cond_socket = _condition_socket(condition, socket, config, zero_socket)
        if (replicated is not None and condition != "sham"
                and condition in replicated["records_by_condition"]):
            cond_records = replicated["records_by_condition"][condition]
            cond_acc = replicated["accuracy"][condition]
            stats = replicated["injection"][condition]
        else:
            if cond_socket is not None:
                cond_socket = cond_socket.to(next(wrapper.parameters()).device)
            cond_records, cond_acc, stats = evaluate_condition(
                adapter, skill, eval_items, config, condition, cond_socket,
                model_fp, cfg_hash,
            )
        records.extend(r.to_dict() for r in cond_records)
        records_by_condition[condition] = cond_records
        accuracy[condition] = cond_acc
        gated = (
            config.gate_margin is not None
            or config.error_probe_path is not None
        )
        if cond_socket is None:
            expected = 0
        elif config.injection_rule == "per_step":
            expected = stats["forward_calls"]
        elif gated:
            expected = stats.get("eligible_requests", len(eval_items))
        else:
            expected = len(eval_items)
        if cond_socket is None:
            ok = stats["injections"] == 0 and stats["requests"] == 0
        elif config.injection_rule == "per_step":
            ok = (
                stats["injections"] == expected
                and stats["requests"] == len(eval_items)
            )
        elif gated:
            ok = (
                stats["injections"] == expected
                and stats["requests"] == len(eval_items)
            )
        else:
            ok = (
                stats["injections"] == expected
                and stats["requests"] == expected
            )
        injection[condition] = {
            **stats,
            "expected_injections": expected,
            "ok": ok,
        }
        if os.environ.get("ORGANFORGE_MEM_TRACE") == "1" and torch.cuda.is_available():
            print(
                f"[mem] {condition}: allocated={torch.cuda.memory_allocated()/1e9:.2f}GB "
                f"max={torch.cuda.max_memory_allocated()/1e9:.2f}GB",
                flush=True,
            )

    zero_stats = {
        "requests": 0, "forward_calls": 0, "injections": 0,
        "skipped_calls": 0, "eligible_requests": 0, "expected_injections": 0,
        "ok": True,
    }
    if ("prompt_only" in config.conditions
            and not (replicated and "prompt_only" in replicated["records_by_condition"])):
        few_skill, few_items = _prompt_only_eval_items(skill, eval_items, config.eval_split)
        if len(few_items) != len(eval_items):
            raise RuntimeError("Prompt-only split size mismatch")
        cond_records, cond_acc, _ = evaluate_condition(
            adapter, few_skill, few_items, config, "prompt_only", None,
            model_fp, cfg_hash,
        )
        records.extend(r.to_dict() for r in cond_records)
        records_by_condition["prompt_only"] = cond_records
        accuracy["prompt_only"] = cond_acc
        injection["prompt_only"] = dict(zero_stats)
    if ("matched_lora" in config.conditions
            and not (replicated and "matched_lora" in replicated["records_by_condition"])):
        from organforge.train.matched_lora import apply_lora, train_matched_lora

        if config.device != "cpu" and torch.cuda.is_available():
            torch.cuda.empty_cache()
        inner = getattr(wrapper, "_model", wrapper)
        _, restore = apply_lora(inner, config.rank, config.seeds.socket_init_seed)
        try:
            lora_lr = config.lr * 0.1
            lora_items = ordered_items(
                list(training_skill.train_items), config.seeds.dataset_order_seed
            )
            if effective_max_train is not None:
                lora_items = lora_items[:effective_max_train]
            lora_result = train_matched_lora(
                wrapper=wrapper,
                adapter=adapter,
                items=lora_items,
                bus_layer=config.bus_layer,
                use_chat_template=config.use_chat_template,
                steps=config.train_steps,
                lr=lora_lr,
                rank=config.rank,
                seed=config.seeds.socket_init_seed,
                target_mode=(
                    "answer_sequence" if config.target_mode == "answer_sequence"
                    else "first_token"
                ),
                answer_final_weight=config.answer_final_weight,
            )
            cond_records, cond_acc, _ = evaluate_condition(
                adapter, skill, eval_items, config, "matched_lora", None,
                model_fp, cfg_hash,
            )
            records.extend(r.to_dict() for r in cond_records)
            records_by_condition["matched_lora"] = cond_records
            accuracy["matched_lora"] = cond_acc
        finally:
            restore()
        matched_lora_info = {
            "rank": config.rank,
            "alpha": lora_result.lora_alpha,
            "lr": lora_lr,
            "steps": lora_result.train.steps,
            "loss": lora_result.train.loss,
            "trainable_params": lora_result.trainable_params,
            "host_params": lora_result.host_params,
            "target_modules": lora_result.target_modules,
            "base_mutated": lora_result.train.host_mutated,
            "host_grads_all_none": lora_result.train.host_grads_all_none,
            "lora_grad_nonzero": lora_result.train.socket_grad_nonzero,
        }
        invariants["matched_lora_base_mut_zero"] = not lora_result.train.host_mutated
        invariants["matched_lora_gradient_isolation"] = bool(
            lora_result.train.host_grads_all_none
            and lora_result.train.socket_grad_nonzero
        )
        injection["matched_lora"] = dict(zero_stats)
    if replicated and "matched_lora" in replicated["records_by_condition"]:
        injection["matched_lora"] = dict(replicated["injection"]["matched_lora"])
        for key in ("matched_lora_base_mut_zero", "matched_lora_gradient_isolation"):
            if key in replicated["invariants"]:
                invariants[key] = replicated["invariants"][key]

    invariants["injection_count"] = all(v["ok"] for v in injection.values())
    invariants_ok = all(bool(v) for v in invariants.values())

    determinism = {}
    for seed_name, seed_value in config.seeds.to_dict().items():
        determinism[seed_name] = seed_value

    paired_stats: dict[str, Any] = {}
    if "base" in records_by_condition:
        base_map = {r.item_id: r.grader_result for r in records_by_condition["base"]}
        for condition in config.conditions:
            if condition == "base":
                continue
            cond_map = {r.item_id: r.grader_result for r in records_by_condition[condition]}
            keys = [k for k in base_map if k in cond_map]
            paired_stats[condition] = paired_binary_stats(
                [base_map[k] for k in keys],
                [cond_map[k] for k in keys],
                alpha=config.mcnemar_alpha if config.mcnemar_alpha is not None else 0.05,
            )

    subset_accuracy: dict[str, dict[str, float]] = {}
    if "base" in records_by_condition:
        base_records = records_by_condition["base"]
        wrong_ids = [r.item_id for r in base_records if not r.grader_result]
        right_ids = [r.item_id for r in base_records if r.grader_result]
        for condition in config.conditions:
            cond_map = {
                r.item_id: r.grader_result
                for r in records_by_condition[condition]
            }
            subset_accuracy[condition] = {
                "base_wrong_subset": (
                    sum(cond_map.get(k, False) for k in wrong_ids) / len(wrong_ids)
                    if wrong_ids else 0.0
                ),
                "base_right_subset": (
                    sum(cond_map.get(k, False) for k in right_ids) / len(right_ids)
                    if right_ids else 0.0
                ),
                "base_wrong_n": len(wrong_ids),
                "base_right_n": len(right_ids),
            }

    summary = {
        "manifest_hash": m_hash,
        "purpose": config.purpose,
        "trainer": config.trainer,
        "train_filter": config.train_filter,
        "gate_margin": config.gate_margin,
        "error_probe": error_probe_info,
        "preregistration": prereg_info,
        "matched_lora": matched_lora_info,
        "model_id": config.model_id,
        "skill_id": skill.id,
        "conditions": list(config.conditions),
        "accuracy": accuracy,
        "lift": {
            c: accuracy[c] - accuracy.get("base", 0.0)
            for c in config.conditions
            if c != "base"
        },
        "eval_split": config.eval_split,
        "n_eval_items": len(eval_items),
        "n_train_items": len(train_ids),
        "n_train_candidates": n_train_candidates,
        "subset_accuracy": subset_accuracy,
        "paired_stats": paired_stats,
        "train_result": {
            "host_mutated": train_result.host_mutated,
            "host_grads_all_none": train_result.host_grads_all_none,
            "socket_grad_nonzero": train_result.socket_grad_nonzero,
            "steps": train_result.steps,
            "loss": train_result.loss,
        },
        "injection": injection,
        "invariants": invariants,
        "invariants_ok": invariants_ok,
        "seeds": determinism,
        "wall_time_s": time.perf_counter() - started,
    }
    verdict = _verdict(config, summary, invariants_ok)
    summary["verdict"] = verdict

    output_path = Path(output_dir) if output_dir is not None else None
    receipt_dict = None
    if output_path is not None:
        output_path.mkdir(parents=True, exist_ok=True)
        (output_path / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
        with (output_path / "per_item.jsonl").open("w") as fh:
            for rec in records:
                fh.write(json.dumps(rec, sort_keys=True) + "\n")
        db_path = output_path / "run.db"
        with EventLog.open(str(db_path), recover=True) as log:
            event_seq = log.append(
                "experiment",
                {
                    "manifest_hash": m_hash,
                    "verdict": verdict,
                    "accuracy": accuracy,
                    "purpose": config.purpose,
                },
            )
        event_id = f"experiment-{event_seq}"
        receipt = Receipt(
            manifest_hash=m_hash,
            verdict=verdict,
            holm_adjusted_p=None,
            i0_report=invariants,
            void=False,
            metrics={
                "accuracy": accuracy,
                "lift": summary["lift"],
                "n_eval_items": summary["n_eval_items"],
                "n_train_items": summary["n_train_items"],
            },
            cost={
                "wall_time_s": summary["wall_time_s"],
                "train_steps": config.train_steps,
            },
            event_id=event_id,
        ).seal()
        conn = sqlite3.connect(str(db_path))
        try:
            store_receipt(conn, event_id, receipt)
        finally:
            conn.close()
        verify_bundle(str(db_path))
        summary["receipt_sha256"] = receipt.sha256
        summary["receipt_event_id"] = event_id
        summary["receipt_verified"] = True
        receipt_dict = receipt.to_dict()
        (output_path / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True))
    return {
        "manifest": manifest,
        "manifest_hash": m_hash,
        "records": records,
        "summary": summary,
        "receipt": receipt_dict,
    }
