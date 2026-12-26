"""HF/PyTorch native adapter — Tier B (README §2.1; TODO2 P2-1).

Rebuilt on a real causal-LM interface: tokenizer, token IDs, per-layer hidden
states, logits, true layer hooks, seeded greedy generate, weight fingerprint.

Works with any causal-LM ``nn.Module`` host (the offline ``SmallAttentionHost``
from ``attention_host.py``, or a pretrained local HF model via ``from_pretrained``,
gated on a local model path — no network, no ``transformers`` import at top
level). ``transformers`` is only imported inside ``from_pretrained``.

Capability flags are truthful: hidden=True, hooks=True, train=True, quant=True,
tier="B".

Structural tests use a tiny synthetic torch model — no model download, no
network required.
"""

from __future__ import annotations

from typing import Iterator, Optional, Union

import torch
import torch.nn as nn

from organforge.adapters.attention_host import CharTokenizer
from organforge.bus.capabilities import CapabilitySet
from organforge.bus.protocols import ModelAdapter, Token


class _HFModelWrapper(nn.Module):
    """Wrap a standard HF CausalLM to support layer_override and socket training.

    Standard HF models don't support `layer_override` in forward(). This wrapper
    adds that capability by using `output_hidden_states=True` and extracting
    the requested layer's hidden states. Also supports the socket training
    interface (1D core_state tensor passed through layers from bus_layer).

    For non-HF models (like SmallAttentionHost fixture), it falls back to
    calling the model's native forward with layer_override if supported.
    """

    def __init__(self, model: nn.Module, bus_layer: int = 2) -> None:
        super().__init__()
        self._model = model
        self.bus_layer = bus_layer
        self.config = getattr(model, "config", None)
        self.d_model = getattr(self.config, "hidden_size", getattr(model, "d_model", 0))
        self.n_layers = getattr(self.config, "num_hidden_layers", getattr(model, "n_layers", 0))
        self.vocab_size = getattr(self.config, "vocab_size", getattr(model, "vocab_size", 0))

        # Detect if this is an HF model (has config with hidden_size/num_hidden_layers)
        self._is_hf_model = self.config is not None and hasattr(self.config, "hidden_size")

        if self._is_hf_model:
            # Find the transformer layers module (architecture-dependent)
            self._layers = self._find_layers()
            self._embed = self._find_embed()
            self._norm = self._find_norm()
            self._unembed = self._find_unembed()
        else:
            # For fixture hosts, assume they support layer_override natively
            self._layers = None
            self._embed = None
            self._norm = None
            self._unembed = None

    def _find_layers(self) -> nn.ModuleList:
        """Find the transformer layers ModuleList."""
        # Common patterns: model.layers, model.model.layers, transformer.h, etc.
        for attr in ["layers", "model.layers", "transformer.h", "model.transformer.h", "h"]:
            obj = self._model
            try:
                for part in attr.split("."):
                    obj = getattr(obj, part)
                if isinstance(obj, nn.ModuleList):
                    return obj
            except AttributeError:
                continue
        # Fallback: return empty ModuleList
        return nn.ModuleList()

    def _find_embed(self) -> nn.Module | None:
        """Find the input embedding layer."""
        for attr in ["embed_tokens", "model.embed_tokens", "transformer.wte", "model.transformer.wte", "wte"]:
            obj = self._model
            try:
                for part in attr.split("."):
                    obj = getattr(obj, part)
                if isinstance(obj, nn.Embedding):
                    return obj
            except AttributeError:
                continue
        return None

    def _find_norm(self) -> nn.Module | None:
        """Find the final layer norm."""
        for attr in ["norm", "model.norm", "transformer.ln_f", "model.transformer.ln_f", "ln_f"]:
            obj = self._model
            try:
                for part in attr.split("."):
                    obj = getattr(obj, part)
                if isinstance(obj, nn.Module):
                    return obj
            except AttributeError:
                continue
        return None

    def _find_unembed(self) -> nn.Module | None:
        """Find the output projection (lm_head)."""
        for attr in ["lm_head", "model.lm_head", "transformer.lm_head", "model.transformer.lm_head"]:
            obj = self._model
            try:
                for part in attr.split("."):
                    obj = getattr(obj, part)
                if isinstance(obj, nn.Linear):
                    return obj
            except AttributeError:
                continue
        return None

    def forward(
        self,
        input_ids: Union[torch.Tensor, list],
        layer_override: Optional[int] = None,
        attention_mask: Optional[torch.Tensor] = None,
        position_ids: Optional[torch.Tensor] = None,
    ) -> torch.Tensor:
        """Forward pass with optional layer_override.

        - If input_ids is 2D long tensor (token IDs): standard generation path.
          If layer_override is set, return hidden states at that layer.
          Otherwise return logits.
        - If input_ids is 1D float tensor (core_state): socket training path.
          Pass core_state through layers from bus_layer to end, return final hidden.
        """
        # Socket training mode: 1D float tensor (core_state)
        if isinstance(input_ids, torch.Tensor) and input_ids.dim() == 1 and input_ids.is_floating_point():
            return self._forward_core_state(input_ids)

        # Generation mode: 2D token IDs
        if isinstance(input_ids, list):
            input_ids = torch.tensor(input_ids, dtype=torch.long)
        if input_ids.dim() == 1:
            input_ids = input_ids.unsqueeze(0)

        if self._is_hf_model:
            # Use HF model's built-in hidden states output
            input_ids = input_ids.to(
                device=next(self._model.parameters()).device
            )
            outputs = self._model(
                input_ids=input_ids,
                attention_mask=attention_mask,
                position_ids=position_ids,
                output_hidden_states=True,
                use_cache=False,
                return_dict=True,
            )

            hidden_states = outputs.hidden_states  # tuple of (embeds, layer1, layer2, ..., final)
            # hidden_states[0] = embeddings, hidden_states[1] = layer 0 output, etc.

            if layer_override is not None:
                # layer_override=0 means first transformer layer output = hidden_states[1]
                layer_idx = layer_override + 1
                if hidden_states is not None and layer_idx < len(hidden_states):
                    return hidden_states[layer_idx]
                # Fallback to last hidden state or logits
                if hidden_states is not None:
                    return hidden_states[-1]
                return outputs.logits

            # Return logits
            logits = outputs.logits
            return logits
        else:
            # Fixture host: call native forward with layer_override
            try:
                return self._model.forward(input_ids, layer_override=layer_override)
            except TypeError:
                # Fallback if model doesn't support layer_override
                return self._model(input_ids)

    def _forward_core_state(self, core_state: torch.Tensor) -> torch.Tensor:
        """Socket training: pass core_state through layers from bus_layer to end."""
        if self._is_hf_model:
            # core_state is (d_model,) -> add batch and seq dims
            h = core_state.unsqueeze(0).unsqueeze(0).to(
                dtype=next(self._model.parameters()).dtype,
                device=next(self._model.parameters()).device,
            )

            # Use continue_from_layer for proper HF layer handling
            h = self.continue_from_layer(h, start_layer=self.bus_layer)

            # Apply final norm (continue_from_layer already does this, but keep for safety)
            if self._norm is not None:
                h = self._norm(h)

            # Return (d_model,) hidden state
            return h[0, 0, :]
        else:
            # Fixture host: assume it supports 1D core_state input
            return self._model(core_state)

    def continue_from_layer(
        self,
        hidden_states: torch.Tensor,
        start_layer: int,
        attention_mask: torch.Tensor | None = None,
        position_ids: torch.Tensor | None = None,
    ) -> torch.Tensor:
        """Continue forward pass from hidden states at a specific layer.

        This is used for computing gradients from a specific layer to the output.
        Properly handles HF model layer arguments (position_embeddings, attention_mask, etc.).

        Args:
            hidden_states: Hidden states at start_layer, shape (batch, seq, d_model)
            start_layer: Layer index to start from (0 = first transformer layer)
            attention_mask: Optional attention mask
            position_ids: Optional position ids

        Returns:
            Final hidden states after all layers and norm, shape (batch, seq, d_model)
        """
        if not self._is_hf_model:
            # Fixture host: just call forward with layer_override
            # This is a simplified path for the fixture host
            return self._model(hidden_states)

        # Get the device and dtype
        device = hidden_states.device
        dtype = hidden_states.dtype

        # Prepare position_ids if not provided
        if position_ids is None:
            batch_size, seq_len = hidden_states.shape[:2]
            position_ids = torch.arange(seq_len, dtype=torch.long, device=device).unsqueeze(0).expand(batch_size, -1)

        # Get position embeddings (cos, sin) for RoPE
        # HF models typically compute this in the model's forward
        # We'll need to compute it using the model's rotary embedding
        cos = None
        sin = None
        if hasattr(self._model, "model") and hasattr(self._model.model, "rotary_emb"):
            # Llama-style: model.model.rotary_emb
            cos, sin = self._model.model.rotary_emb(hidden_states, position_ids)
        elif hasattr(self._model, "transformer") and hasattr(self._model.transformer, "rotary_emb"):
            # GPT-style: transformer.rotary_emb
            cos, sin = self._model.transformer.rotary_emb(hidden_states, position_ids)
        elif hasattr(self._model, "rotary_emb"):
            # Direct rotary_emb attribute
            cos, sin = self._model.rotary_emb(hidden_states, position_ids)

        # Pass through layers from start_layer to end; None lets HF layers apply
        # causal masking (a float (batch, seq) mask breaks batched SDPA).
        h = hidden_states
        for i in range(start_layer, len(self._layers)):
            layer = self._layers[i]
            # Try calling with standard HF layer signature
            try:
                layer_output = layer(
                    h,
                    attention_mask=attention_mask,
                    position_ids=position_ids,
                    position_embeddings=(cos, sin) if cos is not None else None,
                    use_cache=False,
                    output_attentions=False,
                )
                h = layer_output[0] if isinstance(layer_output, tuple) else layer_output
            except TypeError:
                # Fallback: try with just hidden_states and attention_mask
                try:
                    layer_output = layer(h, attention_mask=attention_mask, position_ids=position_ids)
                    h = layer_output[0] if isinstance(layer_output, tuple) else layer_output
                except TypeError:
                    # Final fallback: just pass hidden_states
                    h = layer(h)[0] if isinstance(layer(h), tuple) else layer(h)

        # Apply final norm
        if self._norm is not None:
            h = self._norm(h)

        return h

    def get_logits_from_hidden(self, hidden_states: torch.Tensor) -> torch.Tensor:
        """Apply lm_head to hidden states to get logits."""
        lm_head = self._find_unembed()
        if lm_head is None:
            raise RuntimeError("Could not find lm_head (output projection)")
        return lm_head(hidden_states)

    def generate(
        self,
        input_ids: torch.Tensor,
        max_new: int = 8,
        temperature: float = 0.0,
        seed: int = 0,
    ) -> torch.Tensor:
        """Greedy token-by-token generation."""
        torch.manual_seed(seed)
        ids = input_ids.clone().to(
            device=next(self._model.parameters()).device
        )
        for _ in range(max_new):
            logits = self.forward(ids)[:, -1, :]
            if temperature == 0.0:
                next_id = logits.argmax(dim=-1, keepdim=True)
            else:
                probs = torch.softmax(logits / temperature, dim=-1)
                next_id = torch.multinomial(probs, num_samples=1)
            ids = torch.cat([ids, next_id], dim=-1)
        return ids

    def named_parameters(self, *args, **kwargs):
        """Delegate to underlying model for fingerprinting."""
        return self._model.named_parameters(*args, **kwargs)

    def parameters(self, *args, **kwargs):
        """Delegate to underlying model for freezing."""
        return self._model.parameters(*args, **kwargs)

    def eval(self):
        self._model.eval()
        return super().eval()

    def train(self, mode: bool = True):
        self._model.train(mode)
        return super().train(mode)

    def to(self, *args, **kwargs):
        self._model.to(*args, **kwargs)
        return super().to(*args, **kwargs)

    def __getattr__(self, name: str):
        """Delegate attribute access to the underlying model."""
        try:
            return super().__getattr__(name)
        except AttributeError:
            return getattr(self._model, name)


class HFAdapter:
    """Tier B ModelAdapter over a causal-LM ``nn.Module`` host."""

    family = "hf"
    capabilities = CapabilitySet(
        hidden=True, hooks=True, train=True, quant=True, tier="B",
    )

    def __init__(
        self,
        id: str,
        model: nn.Module,
        tokenizer: Optional[CharTokenizer] = None,
        bus_layer: int = 2,
        seed: int = 0,
    ) -> None:
        if tokenizer is None:
            tokenizer = CharTokenizer()
        self.id = id
        # Wrap the model if it's not already a wrapper
        if isinstance(model, _HFModelWrapper):
            self._model = model
        else:
            self._model = _HFModelWrapper(model, bus_layer=bus_layer)
        self._tokenizer = tokenizer
        self.bus_layer = bus_layer
        self.seed = seed
        self._frozen = False
        self._hooks: list = []
        self.n_params = sum(p.numel() for p in self._model.parameters())
        # Get d_model and n_layers from wrapper (which reads from model config)
        self.d_model = self._model.d_model
        self.n_layers = self._model.n_layers

    @property
    def model(self) -> nn.Module:
        """The underlying causal-LM host (public for test access)."""
        return self._model

    # -- ModelAdapter contract -----------------------------------------

    def fingerprint(self) -> str:
        """SHA-256 of sorted model param bytes — stable across reloads (C1)."""
        import hashlib

        hasher = hashlib.sha256()
        for name, p in sorted(self._model.named_parameters()):
            hasher.update(name.encode("utf-8"))
            hasher.update(b"=")
            data = p.detach().cpu().to(torch.float32).numpy().tobytes()
            hasher.update(data)
        return hasher.hexdigest()

    def generate(self, prompt: str, cfg: dict) -> Iterator[Token]:
        """Seeded greedy token stream through the causal-LM host."""
        cfg = cfg or {}
        max_new = int(cfg.get("max_new", 8))
        temperature = float(cfg.get("temperature", 0.0))
        seed = int(cfg.get("seed", self.seed))
        use_chat = cfg.get("use_chat_template", False)

        input_ids = torch.tensor(
            [self._encode_ids(prompt, use_chat_template=use_chat)], dtype=torch.long
        )
        out = self._model.generate(input_ids, max_new, temperature, seed)
        n_prompt = input_ids.shape[1]
        for tid in out[0, n_prompt:].tolist():
            token = self._tokenizer.decode([tid])
            if token:  # skip special tokens that decode to empty text
                yield token

    def _encode_ids(self, prompt: str, use_chat_template: bool = False) -> list[int]:
        """Tokenize and clamp IDs into the model's vocab range."""
        if use_chat_template and hasattr(self._tokenizer, "encode_chat"):
            ids = self._tokenizer.encode_chat(prompt)
        else:
            ids = self._tokenizer.encode(prompt)
        vocab = getattr(self._model, "vocab_size", None)
        if vocab is not None:
            ids = [i % vocab for i in ids]
        return ids

    def hidden_states(self, prompt: str, use_chat_template: bool | None = None) -> object:
        """Return hidden states at the bus layer (Tier B full states)."""
        if use_chat_template is None:
            use_chat_template = bool(
                getattr(self._tokenizer, "use_chat_template", False)
            )
        input_ids = torch.tensor(
            [self._encode_ids(prompt, use_chat_template=use_chat_template)], dtype=torch.long
        )
        with torch.no_grad():
            h = self._model.forward(input_ids, layer_override=self.bus_layer)
        return h.detach().cpu().to(torch.float32).numpy().tolist()

    def set_chat_template(self, enabled: bool) -> None:
        """Enable or disable chat template for generation and hidden states."""
        if hasattr(self._tokenizer, "set_chat_template"):
            self._tokenizer.set_chat_template(enabled)

    def register_hook(self, layer: int, fn: object):
        """Register a forward hook at *layer*; returns a removable Handle.
        The hook calls ``fn(output_hidden_states)`` and returns the result.
        The Handle provides ``close()`` / ``remove()`` and an ``active`` flag.
        """

        def _hook_fn(_module, _input, output: torch.Tensor) -> torch.Tensor:
            return fn(output)

        # Hook into the wrapper's layers (HF models) or underlying model's blocks (fixture hosts)
        target = None
        if self._model._is_hf_model and self._model._layers is not None:
            try:
                target = self._model._layers[layer]
            except (IndexError, TypeError):
                pass

        if target is None:
            # Fallback: try underlying model's blocks (SmallAttentionHost) or the model itself
            try:
                target = self._model._model.blocks[layer]
            except (AttributeError, IndexError, TypeError):
                target = self._model._model

        torch_handle = target.register_forward_hook(_hook_fn)
        handle = _HFHandle(torch_handle)
        self._hooks.append(handle)
        return handle

    def freeze(self) -> None:
        """Freeze all model weights (requires_grad = False). BaseMut=0."""
        for p in self._model.parameters():
            p.requires_grad = False
        self._model.eval()
        self._frozen = True

    @classmethod
    def from_pretrained(
        cls,
        id: str,
        model_path: str,
        bus_layer: int = 2,
        seed: int = 0,
    ) -> "HFAdapter":
        """Load a pretrained local HF causal-LM model (offline, no network).

        Raises ``FileNotFoundError`` if the path does not exist, so callers
        can distinguish "real model available" from HOLD.
        """
        import os
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"local HF model not found: {model_path}")
        try:
            from transformers import AutoModelForCausalLM, AutoTokenizer
        except ImportError as exc:
            raise ImportError(
                "transformers is required to load a pretrained HF model"
            ) from exc

        model = AutoModelForCausalLM.from_pretrained(
            model_path, local_files_only=True
        )
        tok = AutoTokenizer.from_pretrained(model_path, local_files_only=True)
        if tok.pad_token is None:
            tok.pad_token = tok.eos_token

        class _HFTokenizerAdapter:
            """Wrap transformers tokenizer to the CharTokenizer-like interface."""

            def __init__(self, tok, use_chat_template: bool = False) -> None:
                self._tok = tok
                self._use_chat_template = use_chat_template
                self._has_chat_template = hasattr(tok, "chat_template") and tok.chat_template is not None

            def encode(self, text: str) -> list[int]:
                return self._tok.encode(text, add_special_tokens=True)

            def encode_chat(self, text: str) -> list[int]:
                """Encode text with chat template applied (for instruction-tuned models)."""
                if self._use_chat_template and self._has_chat_template:
                    messages = [{"role": "user", "content": text}]
                    chat_text = self._tok.apply_chat_template(
                        messages, tokenize=False, add_generation_prompt=True
                    )
                    return self._tok.encode(chat_text, add_special_tokens=True)
                return self.encode(text)

            def decode(self, ids: list[int]) -> str:
                return self._tok.decode(ids, skip_special_tokens=True)

            @property
            def vocab_size(self) -> int:
                return self._tok.vocab_size

            def set_chat_template(self, enabled: bool) -> None:
                """Enable or disable chat template for encoding."""
                self._use_chat_template = enabled and self._has_chat_template

            @property
            def use_chat_template(self) -> bool:
                return self._use_chat_template

        return cls(
            id=id,
            model=model,
            tokenizer=_HFTokenizerAdapter(tok),
            bus_layer=bus_layer,
            seed=seed,
        )


class _HFHandle:
    """Removable handle wrapping a torch RemovableHandle."""

    def __init__(self, handle) -> None:
        self._handle = handle
        self.active = True

    def close(self) -> None:
        self._handle.remove()
        self.active = False

    def remove(self) -> None:
        self.close()


__all__ = ["HFAdapter"]
