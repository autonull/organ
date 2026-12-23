"""llama.cpp server adapter — Tier A inference via HTTP (README §2.1; TODO M1-1).

Backend contract: connects to a running `llama-server` process via OpenAI-compatible
HTTP API, streams tokens, exposes pooled embeddings only (hooks and training
unsupported — Tier A), and never claims KL=0 (degraded-perception flag truthfully set).
"""

from __future__ import annotations

from hashlib import sha256
from typing import Iterator, Optional

import httpx

from organforge.bus.capabilities import CapabilitySet
from organforge.bus.protocols import ModelAdapter, Token


def _extract_answer_from_response(response: dict) -> str:
    """Extract answer from chat completion response.
    
    Handles Qwen3-style models where reasoning is in reasoning_content
    and final answer is in content. Falls back to reasoning_content
    if content is empty. Also handles markdown code blocks in content.
    """
    choices = response.get("choices", [])
    if not choices:
        return ""
    msg = choices[0].get("message", {})
    # Try content first
    content = msg.get("content", "") or ""
    if content.strip():
        # Extract from markdown code block if present
        content = _extract_from_markdown(content)
        return content.strip()
    # Fall back to reasoning_content for thinking models
    reasoning = msg.get("reasoning_content", "") or ""
    if reasoning.strip():
        # Try to extract the final answer from reasoning
        # Look for "Final Output:", "Response:", "Answer:", or last meaningful line
        for marker in ["Final Output:", "Response:", "Answer:", "Final Answer:"]:
            idx = reasoning.rfind(marker)
            if idx != -1:
                return reasoning[idx + len(marker):].strip()
        # Fall back to last non-empty line
        lines = [ln.strip() for ln in reasoning.splitlines() if ln.strip()]
        return lines[-1] if lines else ""
    return ""


def _extract_from_markdown(text: str) -> str:
    """Extract content from markdown code blocks.
    
    If text contains ```...```, return the content of the first code block.
    Otherwise return the original text.
    """
    # Look for ```language\ncontent\n``` or ```\ncontent\n```
    import re
    # Match ``` optionally followed by language, then content, then ```
    pattern = r'```(?:\w+)?\n(.*?)\n```'
    match = re.search(pattern, text, re.DOTALL)
    if match:
        return match.group(1).strip()
    # Also check for inline code `...`
    pattern2 = r'`([^`]+)`'
    match2 = re.search(pattern2, text)
    if match2:
        return match2.group(1).strip()
    return text


class LlamaServerUnavailable(RuntimeError):
    """Raised when llama-server is unreachable or model not loaded."""


class LlamaServerAdapter:
    """Tier A llama.cpp server backend.

    Capability flags are truthful:
      hooks=False   -> register_hook returns None (no hook bus)
      train=False   -> freeze() is a no-op (host already frozen)
      tier="A"
      degraded_perception=True  -> pooled embeddings only; UI never claims KL=0
    """

    family = "llama.cpp"
    capabilities = CapabilitySet(
        hidden=True, hooks=False, train=False, quant=True, tier="A",
    )
    degraded_perception = True  # pooled embeddings degrade perception

    def __init__(
        self,
        id: str,
        base_url: str = "http://localhost:8080",
        timeout: float = 120.0,
        verbose: bool = False,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.verbose = verbose
        self.id = id
        self._client: Optional[httpx.Client] = None
        self._model_info: dict = {}
        self._file_sha256 = ""
        self._frozen = False
        self._verify_connection()

    def _verify_connection(self) -> None:
        """Verify server is reachable and model is loaded."""
        try:
            self._client = httpx.Client(timeout=self.timeout)
            resp = self._client.get(f"{self.base_url}/health")
            resp.raise_for_status()
            # Get model info from /v1/models
            models_resp = self._client.get(f"{self.base_url}/v1/models")
            models_resp.raise_for_status()
            models = models_resp.json().get("data", [])
            if not models:
                raise LlamaServerUnavailable("No models loaded on llama-server")
            self._model_info = models[0]
            # Extract model metadata from server response (in meta field)
            meta = self._model_info.get("meta", {})
            self.n_params = meta.get("n_params", 0)
            self.d_model = meta.get("n_embd", 0)
            # n_layers not always provided; try to infer or use -1
            self.n_layers = meta.get("n_layers", meta.get("n_layer", -1))
        except httpx.RequestError as exc:
            raise LlamaServerUnavailable(
                f"Cannot connect to llama-server at {self.base_url}: {exc}"
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise LlamaServerUnavailable(
                f"llama-server error: {exc.response.status_code} {exc.response.text}"
            ) from exc

    def close(self) -> None:
        """Close the HTTP client."""
        if self._client:
            self._client.close()
            self._client = None

    # -- ModelAdapter contract -------------------------------------------

    def fingerprint(self) -> str:
        """Fingerprint from model info (stable across reloads of same model)."""
        # Use model ID + object type as stable identifier
        payload = f"{self._model_info.get('id', 'unknown')}|{self._model_info.get('object', 'model')}"
        return sha256(payload.encode("utf-8")).hexdigest()

    def generate(self, prompt: str, cfg: dict) -> Iterator[Token]:
        """Generate from llama-server via /v1/chat/completions (non-streaming).
        
        Uses chat format for models like Qwen3 that need it. Returns the final
        answer content (not reasoning) as a single token.
        
        Config options:
          - max_new: max tokens (default 1000 for thinking models)
          - temperature: sampling temperature (default 0.0)
          - system_prompt: optional system prompt override
        """
        max_new = int((cfg or {}).get("max_new", 1000))  # Need more tokens for thinking models
        temperature = float((cfg or {}).get("temperature", 0.0))
        system_prompt = (cfg or {}).get("system_prompt")
        
        if self._client is None:
            self._verify_connection()
        
        # Default system prompt for answer-only tasks
        default_system = "You are a helpful assistant. Output ONLY the final answer as a single number or word. No explanation, no reasoning, no formatting, no equations. Just the answer."
        
        # Use chat format for models like Qwen3 that need it
        messages = [
            {"role": "system", "content": system_prompt or default_system},
            {"role": "user", "content": prompt},
        ]
        
        resp = self._client.post(
            f"{self.base_url}/v1/chat/completions",
            json={
                "model": self._model_info["id"],
                "messages": messages,
                "max_tokens": max_new,
                "temperature": temperature,
                "stream": False,
            },
            timeout=self.timeout,
        )
        resp.raise_for_status()
        response = resp.json()
        answer = _extract_answer_from_response(response)
        if answer:
            yield answer

    def hidden_states(self, prompt: str) -> object | None:
        """Pooled embeddings only (Tier A degrades perception).
        Returns None when the backend cannot provide embeddings.
        """
        try:
            if self._client is None:
                self._verify_connection()
            resp = self._client.post(
                f"{self.base_url}/v1/embeddings",
                json={"model": self._model_info["id"], "input": prompt},
                timeout=self.timeout,
            )
            resp.raise_for_status()
            emb = resp.json().get("data", [{}])[0].get("embedding")
            if emb is None:
                return None
            vec = list(emb)
            n = len(vec)
            return [sum(vec) / n] if n else None
        except Exception:
            return None

    def register_hook(self, layer: int, fn: object) -> None:
        """No hooks on Tier A (llama.cpp host is frozen, no hook bus)."""
        return None

    def freeze(self) -> None:
        """No-op — host weights are already read-only (Tier A)."""
        self._frozen = True

    def __del__(self):
        self.close()


__all__ = [
    "LlamaServerAdapter",
    "LlamaServerUnavailable",
]