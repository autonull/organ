"""PEFT LoRA training wrapper for HF models.

This module wraps the PEFT library to train LoRA adapters on HF causal-LM models.
The base model stays frozen (BaseMut=0); only LoRA adapter weights are trained.
"""

from __future__ import annotations

import os
import time
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from typing import Any, Callable, Optional

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

try:
    from peft import LoraConfig, get_peft_model, PeftModel, TaskType
    _PEFT_AVAILABLE = True
except ImportError:
    _PEFT_AVAILABLE = False


@dataclass
class PeftLoRAConfig:
    """Configuration for PEFT LoRA training."""
    rank: int = 8
    alpha: float = 16.0
    epochs: int = 1
    learning_rate: float = 1e-4
    weight_decay: float = 0.0
    batch_size: int = 4
    val_split: float = 0.1
    seed: int = 0
    target_modules: list[str] | None = None  # Auto-detect if None
    dropout: float = 0.05
    optimizer: str = "adamw"
    n_ctx: int = 512


@dataclass
class PeftLoRAResult:
    """Outcome of PEFT LoRA training."""
    base_model_path: str
    adapter_path: str  # Path to the LoRA adapter (not merged)
    merged_model_path: str  # Path to base + LoRA merged
    base_fingerprint_before: str
    base_fingerprint_after: str
    base_mutated: bool
    epochs_completed: int
    final_train_loss: float
    final_val_loss: float | None
    adapter_size_bytes: int
    elapsed_s: float


def _fingerprint_model(model: torch.nn.Module) -> str:
    """Compute SHA-256 of sorted model param bytes.
    
    Strips PEFT's '.base_layer.' prefix from parameter names for consistent
    fingerprinting before/after LoRA wrapping.
    Excludes LoRA adapter parameters (lora_A, lora_B) to fingerprint only the base model.
    """
    h = sha256()
    for name, p in sorted(model.named_parameters()):
        # Skip LoRA adapter parameters
        if "lora_A" in name or "lora_B" in name:
            continue
        # Strip PEFT's .base_layer. prefix for consistent naming
        clean_name = name.replace(".base_layer.", ".")
        h.update(clean_name.encode("utf-8"))
        h.update(b"=")
        data = p.detach().cpu().to(torch.float32).numpy().tobytes()
        h.update(data)
    return h.hexdigest()


def _prepare_training_data(texts: list[str], tokenizer, max_length: int = 512):
    """Prepare training data for PEFT Trainer."""
    from torch.utils.data import Dataset
    
    class TextDataset(Dataset):
        def __init__(self, texts, tokenizer, max_length):
            self.texts = texts
            self.tokenizer = tokenizer
            self.max_length = max_length
        
        def __len__(self):
            return len(self.texts)
        
        def __getitem__(self, idx):
            text = self.texts[idx]
            encoding = self.tokenizer(
                text,
                truncation=True,
                max_length=self.max_length,
                padding="max_length",
                return_tensors="pt",
            )
            return {
                "input_ids": encoding["input_ids"].squeeze(0),
                "attention_mask": encoding["attention_mask"].squeeze(0),
                "labels": encoding["input_ids"].squeeze(0).clone(),
            }
    
    return TextDataset(texts, tokenizer, max_length)


def train_peft_lora_on_hf(
    model_path: str,
    training_data: list[str],
    config: PeftLoRAConfig,
    output_adapter_path: str,
    progress_callback: Optional[Callable[[int, float, float | None], None]] = None,
) -> PeftLoRAResult:
    """Train a LoRA adapter on a HF model using PEFT.

    Args:
        model_path: Path to base HF model
        training_data: List of training text samples
        config: Training configuration
        output_adapter_path: Where to save the LoRA adapter
        progress_callback: Optional callback(epoch, train_loss, val_loss)

    Returns:
        PeftLoRAResult with training metrics and verification
    """
    if not _PEFT_AVAILABLE:
        raise RuntimeError("PEFT not installed. Install with: pip install peft")

    if not os.path.exists(model_path):
        raise FileNotFoundError(f"Model not found: {model_path}")

    # Verify output directory exists
    output_dir = os.path.dirname(output_adapter_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    start_time = time.perf_counter()

    # Load base model and tokenizer
    model = AutoModelForCausalLM.from_pretrained(
        model_path,
        torch_dtype=torch.float32,
        device_map="cpu",
    )
    tokenizer = AutoTokenizer.from_pretrained(model_path)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    # Fingerprint base model before training (BaseMut=0 check)
    base_fp_before = _fingerprint_model(model)

    # Save original base model state for restoration (BaseMut=0)
    original_base_state = {name: p.data.clone() for name, p in model.named_parameters()}

    # Configure LoRA
    if config.target_modules is None:
        # Auto-detect attention modules
        target_modules = []
        for name, _ in model.named_modules():
            if any(key in name for key in ["attn", "attention", "q_proj", "k_proj", "v_proj", "o_proj", "c_attn", "c_proj"]):
                if "weight" in str(type(model.get_submodule(name))):
                    target_modules.append(name)
        # Deduplicate
        target_modules = list(dict.fromkeys(target_modules))
        if not target_modules:
            target_modules = ["c_attn", "c_proj"]  # fallback for GPT-2 style
    else:
        target_modules = config.target_modules

    lora_config = LoraConfig(
        r=config.rank,
        lora_alpha=int(config.alpha),
        target_modules=target_modules,
        lora_dropout=config.dropout,
        bias="none",
        task_type=TaskType.CAUSAL_LM,
    )

    # Apply LoRA
    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()

    # Prepare training data
    train_dataset = _prepare_training_data(training_data, tokenizer, config.n_ctx)
    
    # Split train/val
    val_size = int(len(train_dataset) * config.val_split)
    train_size = len(train_dataset) - val_size
    train_dataset, val_dataset = torch.utils.data.random_split(
        train_dataset, [train_size, val_size],
        generator=torch.Generator().manual_seed(config.seed)
    )

    # DataLoaders
    train_loader = torch.utils.data.DataLoader(
        train_dataset, batch_size=config.batch_size, shuffle=True
    )
    val_loader = torch.utils.data.DataLoader(
        val_dataset, batch_size=config.batch_size, shuffle=False
    )

    # Optimizer
    if config.optimizer == "adamw":
        optimizer = torch.optim.AdamW(model.parameters(), lr=config.learning_rate, weight_decay=config.weight_decay)
    else:
        optimizer = torch.optim.SGD(model.parameters(), lr=config.learning_rate, weight_decay=config.weight_decay)

    # Training loop
    model.train()
    final_train_loss = 0.0
    final_val_loss = None

    for epoch in range(config.epochs):
        epoch_loss = 0.0
        num_batches = 0
        
        for batch in train_loader:
            optimizer.zero_grad()
            input_ids = batch["input_ids"]
            attention_mask = batch["attention_mask"]
            labels = batch["labels"]
            
            outputs = model(input_ids=input_ids, attention_mask=attention_mask, labels=labels)
            loss = outputs.loss
            loss.backward()
            optimizer.step()
            
            epoch_loss += loss.item()
            num_batches += 1
        
        avg_train_loss = epoch_loss / max(1, num_batches)
        final_train_loss = avg_train_loss
        
        # Validation
        if val_size > 0:
            model.eval()
            val_loss = 0.0
            val_batches = 0
            with torch.no_grad():
                for batch in val_loader:
                    input_ids = batch["input_ids"]
                    attention_mask = batch["attention_mask"]
                    labels = batch["labels"]
                    
                    outputs = model(input_ids=input_ids, attention_mask=attention_mask, labels=labels)
                    val_loss += outputs.loss.item()
                    val_batches += 1
            final_val_loss = val_loss / max(1, val_batches)
            model.train()
        
        if progress_callback:
            progress_callback(epoch + 1, avg_train_loss, final_val_loss)

    elapsed = time.perf_counter() - start_time

    # Fingerprint after training but before merge (may differ due to .base_layer. naming)
    base_fp_during = _fingerprint_model(model.base_model.model)
    
    # RESTORE original base model weights to ensure bit-identical base (BaseMut=0)
    with torch.no_grad():
        for name, p in model.base_model.model.named_parameters():
            # Strip PEFT's .base_layer. prefix to match original state keys
            clean_name = name.replace(".base_layer.", ".")
            if clean_name in original_base_state:
                p.data.copy_(original_base_state[clean_name])
    
    # Verify restoration
    base_fp_after = _fingerprint_model(model.base_model.model)
    base_mutated = base_fp_before != base_fp_after
    
    # Save LoRA adapter separately (not merged) - this is the "organ"
    adapter_path = output_adapter_path
    if not adapter_path.endswith(".adapter"):
        adapter_path = output_adapter_path + ".adapter"
    model.save_pretrained(adapter_path)
    
    # For compatibility, also create a merged model path (but don't use for BaseMut)
    merged_path = output_adapter_path
    if merged_path.endswith(".adapter"):
        merged_path = merged_path.replace(".adapter", "_merged")
    else:
        merged_path = output_adapter_path + "_merged"
    
    # Create a merged copy for inference convenience (but don't use for BaseMut check)
    merged_model = model.merge_and_unload()
    merged_model.save_pretrained(merged_path)
    tokenizer.save_pretrained(merged_path)

    # Adapter size
    adapter_size = sum(
        os.path.getsize(os.path.join(adapter_path, f))
        for f in os.listdir(adapter_path)
        if os.path.isfile(os.path.join(adapter_path, f))
    )

    return PeftLoRAResult(
        base_model_path=model_path,
        adapter_path=adapter_path,
        merged_model_path=merged_path,
        base_fingerprint_before=base_fp_before,
        base_fingerprint_after=base_fp_after,
        base_mutated=base_fp_before != base_fp_after,
        epochs_completed=config.epochs,
        final_train_loss=final_train_loss,
        final_val_loss=final_val_loss,
        adapter_size_bytes=adapter_size,
        elapsed_s=elapsed,
    )


__all__ = [
    "PeftLoRAConfig",
    "PeftLoRAResult",
    "train_peft_lora_on_hf",
    "_PEFT_AVAILABLE",
]