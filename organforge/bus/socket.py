"""Socket — per-organ delta producer (README §3.2, §7.2; TODO M2-1).

A socket sits at a router slot and produces the delta `alpha * socket(core_state)`
injected into the host hidden state at the bus hook. Key invariants:

- **Zero-init no-op (I4):** an untrained socket's delta is the zero vector, so
  injecting it leaves the host output bit-identical.
- **Prefill-only default (I5):** delta is applied at routed prefill; decode
  positions inject 0 (except a clocked track, deferred).
- `alpha = 0 ⇒ base`: no injection.

Zero third-party dependencies: states are plain numeric sequences.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Socket:
    """Zero-initialized socket producing `alpha * socket(core_state)` deltas.

    `delta_buffer` is zero-initialized until training populates it. While
    zero, `apply()` returns the input unchanged — the untrained socket is a
    bit-identical no-op (I4).
    """

    slot_id: int
    rank: int = 8
    width: int = 64
    delta_buffer: tuple[float, ...] = field(default_factory=tuple)
    trained: bool = False

    def __post_init__(self) -> None:
        if not self.delta_buffer:
            # Zero-init: buffer of length `width`.
            object.__setattr__(self, "delta_buffer", tuple(0.0 for _ in range(self.width)))
        if len(self.delta_buffer) != self.width:
            raise ValueError(
                f"Socket {self.slot_id}: delta_buffer length {len(self.delta_buffer)} "
                f"!= width {self.width}"
            )

    @property
    def is_zero(self) -> bool:
        return all(v == 0.0 for v in self.delta_buffer)

    def compute_delta(self, core_state: tuple[float, ...]) -> tuple[float, ...]:
        """Project core_state into the socket delta.

        Before training (`trained == False`) the delta is the zero buffer,
        regardless of input — zero-init no-op (I4). After training this is a
        low-rank projection of core_state.
        """
        if not self.trained or self.is_zero:
            return self.delta_buffer
        # Low-rank projection: width x rank x d_model (abstracted as a fixed
        # mixing of core_state entries). Kept deterministic.
        delta = list(self.delta_buffer)
        n = min(len(core_state), self.width)
        for i in range(n):
            delta[i] += core_state[i] * 0.01  # deterministic small projection
        return tuple(delta)

    def apply(self, hidden_state: tuple[float, ...], alpha: float) -> tuple[float, ...]:
        """Return hidden_state + alpha * delta.

        Zero-init socket or alpha == 0 returns hidden_state unchanged (base).
        """
        if alpha == 0.0 or self.is_zero or not self.trained:
            return hidden_state
        delta = self.compute_delta(hidden_state)
        n = min(len(hidden_state), len(delta))
        return tuple(
            hidden_state[i] + alpha * delta[i] if i < n else hidden_state[i]
            for i in range(len(hidden_state))
        )


@dataclass
class Organ:
    """An organ mounted at a router slot: core + socket.

    `route(hidden_state)` returns the socket delta for the given core state.
    `fire()` is meaningful only when `active_slot == self.slot` (router owns
    the active-slot check). ``prototype`` is the hidden-state prototype used
    by Law-18 routing to score this slot against h_last.
    """

    slot_id: int
    socket: Socket
    core_id: str = ""
    prototype: tuple[float, ...] = field(default_factory=tuple)

    def delta(self, core_state: tuple[float, ...]) -> tuple[float, ...]:
        return self.socket.compute_delta(core_state)

    def is_trained(self) -> bool:
        return self.socket.trained
