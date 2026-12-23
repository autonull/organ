"""Protocol definitions (README §1.3; TODO M0-3).

Pure `typing.Protocol` contracts — no runtime imports of torch, llama-cpp,
CORTEX or SeNARS. Concrete adapters (llama.cpp M1, HF M3) and concrete cores
(M4) implement these structurally; nothing imports the implementations.
"""

from __future__ import annotations

from typing import Iterator, Protocol, runtime_checkable
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    # Tensor is backend-native (torch.Tensor / llama.cpp tensor); organforge
    # never constructs or inspects it at runtime. Kept as a type alias only.
    Tensor = object
    Handle = object
    CoreInput = object
    State = object
    Answer = object
    Trace = object
    Token = str
else:
    Tensor = object
    Handle = object
    CoreInput = object
    State = object
    Answer = object
    Trace = object
    Token = str


@runtime_checkable
class ModelAdapter(Protocol):
    """Read-only model backend contract. fingerprint is SHA-256 of sorted
    param bytes; generate streams tokens; hidden_states returns pooled state
    (llama.cpp) or full states (HF); register_hook returns Handle or None;
    freeze makes host weights read-only (no-op for Tier A hosts)."""

    id: str
    family: str
    n_params: int
    d_model: int
    n_layers: int
    capabilities: object  # CapabilitySet (imported lazily to avoid cycles)

    def fingerprint(self) -> str: ...
    def generate(self, prompt: str, cfg: dict) -> Iterator[Token]: ...
    def hidden_states(self, prompt: str) -> Tensor | None: ...
    def register_hook(self, layer: int, fn: object) -> Handle | None: ...
    def freeze(self) -> None: ...


@runtime_checkable
class Core(Protocol):
    """Deterministic core contract. spec_hash is frozen at admission; any
    change re-opens admission. run/answer/derivation are pure over inputs."""

    spec_hash: str
    admission: object  # CoreAdmission

    def run(self, ci: CoreInput) -> State: ...
    def answer(self, s: State) -> Answer: ...
    def derivation(self, s: State) -> Trace: ...


__all__ = ["ModelAdapter", "Core", "Tensor", "Handle", "CoreInput",
           "State", "Answer", "Trace", "Token"]
