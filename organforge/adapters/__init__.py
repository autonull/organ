"""Model adapters (README §2).

ModelAdapter implementations (llama.cpp Tier A first, HF Tier B second)
plus the C1–C5 conformance runner. Pure-typing stubs until M1/M3.
"""

from organforge.adapters.attention_host import (
    AttentionHostAdapter,
    CharTokenizer,
    SmallAttentionHost,
)
from organforge.adapters.hf import HFAdapter
from organforge.adapters.llama_cpp import LlamaCppAdapter, LlamaCppUnavailable
from organforge.adapters.llama_server import LlamaServerAdapter, LlamaServerUnavailable

__all__ = [
    "AttentionHostAdapter",
    "CharTokenizer",
    "HFAdapter",
    "LlamaCppAdapter",
    "LlamaCppUnavailable",
    "LlamaServerAdapter",
    "LlamaServerUnavailable",
    "SmallAttentionHost",
]
