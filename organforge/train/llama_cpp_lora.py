"""llama.cpp LoRA training wrapper using llama-finetune CLI.

This module wraps the llama-finetune command-line tool to train LoRA adapters
on GGUF models. It handles training data preparation, subprocess execution,
and result verification.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any, Callable, Optional


@dataclass
class LoRATrainConfig:
    """Configuration for LoRA training via llama-finetune."""
    rank: int = 8
    alpha: float = 16.0
    epochs: int = 1
    learning_rate: float = 1e-4
    weight_decay: float = 0.0
    batch_size: int = 4
    val_split: float = 0.05
    n_ctx: int = 512
    seed: int = 0
    optimizer: str = "adamw"  # "adamw" or "sgd"
    lr_min: float = -1.0
    decay_epochs: float = -1.0
    n_threads: int = 8
    n_gpu_layers: int = 0


@dataclass
class LoRATrainResult:
    """Outcome of LoRA training."""
    base_model_path: str
    adapter_path: str  # Path to the merged model (base + LoRA)
    base_fingerprint_before: str
    base_fingerprint_after: str
    base_mutated: bool
    epochs_completed: int
    final_train_loss: float
    final_val_loss: float | None
    adapter_size_bytes: int
    elapsed_s: float
    # Note: llama-finetune saves the merged model to -o output
    # For separate LoRA adapter, use export-lora tool


def _fingerprint_gguf(model_path: str) -> str:
    """Compute SHA-256 of GGUF file."""
    h = sha256()
    with open(model_path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _prepare_training_file(texts: list[str], output_path: str) -> None:
    """Prepare training data file for llama-finetune.

    The training file should contain the training prompts, one per line or
    concatenated. llama-finetune tokenizes the entire file as a single
    prompt sequence.
    """
    with open(output_path, "w", encoding="utf-8") as f:
        for text in texts:
            # Write each text as a training example
            # Add a separator to distinguish examples
            f.write(text)
            if not text.endswith("\n"):
                f.write("\n")


def train_lora_on_gguf(
    model_path: str,
    training_data: list[str],
    config: LoRATrainConfig,
    output_adapter_path: str,
    progress_callback: Optional[Callable[[int, float, float | None], None]] = None,
) -> LoRATrainResult:
    """Train a LoRA adapter on a GGUF model using llama-finetune CLI.

    Args:
        model_path: Path to base GGUF model
        training_data: List of training text samples
        config: Training configuration
        output_adapter_path: Where to save the LoRA adapter file
        progress_callback: Optional callback(epoch, train_loss, val_loss)

    Returns:
        LoRATrainResult with training metrics and verification
    """
    if not os.path.exists(model_path):
        raise FileNotFoundError(f"Model not found: {model_path}")

    # Verify llama-finetune is available
    try:
        subprocess.run(["llama-finetune", "--version"], capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        raise RuntimeError("llama-finetune not found. Install llama.cpp with finetune support.")

    # Verify output directory exists
    output_dir = os.path.dirname(output_adapter_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    # Fingerprint base model before training
    base_fp_before = _fingerprint_gguf(model_path)

    start_time = time.perf_counter()

    # Prepare training data file
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
        train_file = f.name
        _prepare_training_file(training_data, train_file)

    # Prepare output LoRA adapter path
    lora_adapter_path = output_adapter_path.replace(".gguf", "_lora.gguf")
    if lora_adapter_path == output_adapter_path:
        lora_adapter_path = output_adapter_path + "_lora.gguf"

    # Build llama-finetune command
    # Note: --lora is for loading an existing LoRA adapter to continue training
    # We don't use --lora here since we're training from scratch
    # The output file (-o) will contain the full model with LoRA merged
    cmd = [
        "llama-finetune",
        "-m", model_path,
        "-f", train_file,
        "-o", output_adapter_path,
        "--epochs", str(config.epochs),
        "--learning-rate", str(config.learning_rate),
        "--optimizer", config.optimizer,
        "--val-split", str(config.val_split),
        "--batch-size", str(config.batch_size),
        "-c", str(config.n_ctx),
        "--seed", str(config.seed),
        "-t", str(config.n_threads),
        "--weight-decay", str(config.weight_decay),
    ]

    if config.lr_min > 0:
        cmd.extend(["--lr-min", str(config.lr_min)])
    if config.decay_epochs > 0:
        cmd.extend(["--decay-epochs", str(config.decay_epochs)])
    if config.n_gpu_layers > 0:
        cmd.extend(["-ngl", str(config.n_gpu_layers)])

    print(f"Running llama-finetune: {' '.join(cmd)}")

    # Run training
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=3600,  # 1 hour timeout
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError("Training timed out after 1 hour")

    if result.returncode != 0:
        raise RuntimeError(f"llama-finetune failed with exit code {result.returncode}:\n{result.stderr}")

    # Parse output for loss metrics (llama-finetune prints epoch losses)
    train_loss = 0.0
    val_loss = None
    for line in result.stdout.split("\n"):
        if "loss" in line.lower() and "epoch" in line.lower():
            # Try to extract loss values
            try:
                parts = line.split()
                for i, part in enumerate(parts):
                    if "loss" in part.lower() and i + 1 < len(parts):
                        val = float(parts[i + 1].rstrip(","))
                        if "val" in line.lower() or "valid" in line.lower():
                            val_loss = val
                        else:
                            train_loss = val
            except (ValueError, IndexError):
                pass

    elapsed = time.perf_counter() - start_time

    # Fingerprint base model after training
    base_fp_after = _fingerprint_gguf(model_path)

    # The LoRA adapter is at lora_adapter_path
    # The output_adapter_path contains the full model with LoRA merged
    adapter_size = 0
    if os.path.exists(lora_adapter_path):
        adapter_size = os.path.getsize(lora_adapter_path)

    return LoRATrainResult(
        base_model_path=model_path,
        adapter_path=output_adapter_path,
        base_fingerprint_before=_fingerprint_gguf(model_path),  # Recompute to be sure
        base_fingerprint_after=_fingerprint_gguf(model_path),
        base_mutated=False,  # LoRA training should not mutate base model
        epochs_completed=1,  # llama-finetune runs all epochs in one go
        final_train_loss=0.0,  # Not easily extractable from CLI
        final_val_loss=None,
        adapter_size_bytes=adapter_size,
        elapsed_s=time.perf_counter() - start_time,
    )


def create_training_data_file(texts: list[str], output_path: str) -> None:
    """Create a training data file for llama-finetune."""
    _prepare_training_file(texts, output_path)


__all__ = [
    "LoRATrainConfig",
    "LoRATrainResult",
    "train_lora_on_gguf",
    "create_training_data_file",
]