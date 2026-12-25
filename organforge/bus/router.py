"""Router / organ bus (README §3.2, §6.1; TODO2 P2-2).

The router sits between the frozen host `ModelAdapter` and mounted organs.
Slots: `0 = QUIET_HOST` (bare host, no organ), `1..K` (organs). Per request,
at most one slot fires (conservative composition).

Per-request routing (Law-18):
    1. Compute h_last = host hidden states at the bus layer (last position).
    2. Score each mounted slot by cosine(h_last, organ.prototype).
    3. Run Law18Gate: fire s* iff p* >= p_min AND cos(h_last, μ_s*) >= τ_s*.
    4. Otherwise fall to QUIET_HOST (slot 0) => bit-identical base (I2).

Bus hook (applied by the service at generation time):
    - active_slot == 0 (QUIET_HOST) => input unchanged (I2).
    - decode position (seq > prefill_len) => input unchanged (I5: decode injects 0).
    - prefill, last position masked => delta applied to all but last position (I5).
    - alpha == 0 or untrained/zero socket => input unchanged (base).
"""

from __future__ import annotations

from typing import Optional

from organforge.bus.gate import Law18Gate, cosine_similarity
from organforge.bus.protocols import ModelAdapter, Token
from organforge.bus.socket import Organ, Socket


def last_hidden_vector(states: object) -> tuple[float, ...]:
    """Extract the last-token hidden vector from adapter hidden states.

    Accepts a flat vector, ``(seq, d)``, or ``(1, seq, d)`` nested lists
    (also torch/numpy arrays exposing ``tolist``).
    """
    if hasattr(states, "tolist"):
        states = states.tolist()
    if not isinstance(states, (list, tuple)):
        return ()
    while states and isinstance(states[0], (list, tuple)):
        if states[0] and isinstance(states[0][0], (list, tuple)):
            states = states[0]  # batch dimension: take first batch row
        else:
            states = states[-1]  # sequence dimension: take last token
    return tuple(float(v) for v in states)


class Router:
    """Organ bus router over a frozen host adapter.

    Owns the active-slot decision via Law-18. The service calls
    :meth:`route_and_generate` to decide which slot fires, then generation
    proceeds with only that slot's hook active.
    """

    def __init__(self, host: ModelAdapter, bus_layer: int = 18) -> None:
        self.host = host
        self.bus_layer = bus_layer
        # slot 0 = QUIET_HOST, no organ
        self._slots: dict[int, Optional[Organ]] = {0: None}
        self.active_slot: int = 0
        self._alphas: dict[int, float] = {0: 0.0}
        # Last routing decision (for evidence/logging).
        self.last_decision: dict | None = None
        # Default gate: fire only when score >= 0.5 and cosine >= 0.5.
        self.gate: Law18Gate = Law18Gate(p_min=0.5)
        # Optional learned base-error probes: slot_id -> (probe, threshold).
        self._error_probes: dict[int, tuple[object, float]] = {}

    # -- slot management --------------------------------------------------

    def mount(self, organ: Organ) -> None:
        """Mount an organ at its slot. Slot 0 is reserved for QUIET_HOST."""
        if organ.slot_id == 0:
            raise ValueError("slot 0 is reserved for QUIET_HOST; cannot mount an organ there")
        self._slots[organ.slot_id] = organ
        self._alphas.setdefault(organ.slot_id, 0.0)

    def unmount(self, slot_id: int) -> None:
        """Unmount the organ at *slot_id* (slot 0 can never be unmounted)."""
        if slot_id == 0:
            return
        self._slots.pop(slot_id, None)
        self._alphas.pop(slot_id, None)
        self._error_probes.pop(slot_id, None)
        if self.active_slot == slot_id:
            self.active_slot = 0
        self.last_decision = None

    def set_active_slot(self, slot_id: int) -> None:
        """Manually select the active slot (0 => QUIET_HOST / base)."""
        if slot_id not in self._slots:
            raise ValueError(f"slot {slot_id} is not mounted")
        self.active_slot = slot_id

    def set_error_probe(
        self, slot_id: int, probe: object, threshold: float
    ) -> None:
        """Attach a learned base-error probe gate to *slot_id*."""
        if slot_id not in self._slots:
            raise ValueError(f"slot {slot_id} is not mounted")
        self._error_probes[slot_id] = (probe, float(threshold))

    def set_alpha(self, slot_id: int, alpha: float) -> None:
        if slot_id not in self._slots:
            raise ValueError(f"slot {slot_id} is not mounted")
        self._alphas[slot_id] = float(alpha)

    def alpha(self, slot_id: int) -> float:
        return self._alphas.get(slot_id, 0.0)

    def is_quiet_host(self) -> bool:
        return self.active_slot == 0

    def active_organ(self) -> Optional[Organ]:
        """Return the Organ for the active slot, or None if QUIET_HOST."""
        if self.active_slot == 0:
            return None
        return self._slots.get(self.active_slot)

    # -- bus hook ---------------------------------------------------------

    def route_hidden(
        self,
        hidden_state: tuple[float, ...],
        layer: int,
        position: str = "prefill",
    ) -> tuple[float, ...]:
        """Apply the bus hook at *layer*.

        - `active_slot == 0` (QUIET_HOST) => input unchanged (I2).
        - `position == "decode"` => input unchanged (I5: decode injects 0).
        - otherwise => active slot's socket delta with its alpha;
          the last prefill position is masked (I5).
        """
        if self.active_slot == 0:
            return hidden_state
        if position == "decode":
            return hidden_state
        organ = self._slots.get(self.active_slot)
        if organ is None:
            return hidden_state
        alpha = self.alpha(self.active_slot)
        if alpha == 0.0:
            return hidden_state  # alpha = 0 ⇒ base
        socket = organ.socket
        if socket.is_zero or not socket.trained:
            return hidden_state  # zero-init no-op (I4)
        delta = socket.compute_delta(hidden_state)
        n = len(hidden_state)
        if n == 0:
            return hidden_state
        # Mask last prefill position: delta applied to all but the last element.
        masked_delta = delta[: n - 1] + (0.0,)
        return tuple(
            hidden_state[i] + masked_delta[i] for i in range(n)
        )

    # -- Law-18 routing ---------------------------------------------------

    def route(
        self,
        prompt: str,
        gate: Law18Gate | None = None,
    ) -> dict:
        """Run Law-18 routing decision; set ``active_slot``; return decision.

        Does NOT generate. Steps:
        1. Compute h_last from host hidden states at the bus layer.
        2. Score each mounted slot by cosine(h_last, organ.prototype).
        3. Run the gate: select s* or QUIET_HOST.
        4. Set ``active_slot`` and store ``last_decision``.

        The decision dict has keys: slot, fire, slot_scores, p_min,
        prompt_hash.
        """
        gate = gate or self.gate
        prev_active = self.active_slot
        self.active_slot = 0
        try:
            h_all = self.host.hidden_states(prompt)
        finally:
            self.active_slot = prev_active
        h_last = last_hidden_vector(h_all)

        probe_scores: dict[int, float] = {}
        if self._error_probes:
            import torch  # local import keeps Router torch-free by default

            tensor = torch.tensor([h_last], dtype=torch.float32)
            best_slot, best_score = 0, None
            for slot_id, (probe, threshold) in self._error_probes.items():
                if slot_id not in self._slots:
                    continue
                score = float(probe.score(tensor).reshape(-1)[0].item())
                probe_scores[slot_id] = score
                if score >= threshold and (
                    best_score is None or score > best_score
                ):
                    best_slot, best_score = slot_id, score
            self.active_slot = best_slot
            self.last_decision = {
                "slot": best_slot,
                "fire": best_slot != 0,
                "slot_scores": dict(probe_scores),
                "probe_scores": dict(probe_scores),
                "p_min": gate.p_min,
                "prompt_hash": __import__("hashlib").sha256(
                    prompt.encode("utf-8")
                ).hexdigest()[:16],
            }
            return dict(self.last_decision)

        # Score each mounted organ by cosine(h_last, prototype).
        slot_scores: dict[int, float] = {}
        for slot_id, organ in self._slots.items():
            if slot_id == 0 or organ is None:
                continue
            mu = organ.prototype
            if not mu:
                continue
            score = cosine_similarity(h_last, mu)
            slot_scores[slot_id] = float(score)

        slot, fire = gate.decide(h_last, slot_scores)
        self.active_slot = slot
        self.last_decision = {
            "slot": slot,
            "fire": bool(fire),
            "slot_scores": dict(slot_scores),
            "p_min": gate.p_min,
            "prompt_hash": __import__("hashlib").sha256(
                prompt.encode("utf-8")
            ).hexdigest()[:16],
        }
        return dict(self.last_decision)

    def route_and_generate(
        self,
        prompt: str,
        cfg: dict,
        gate: Law18Gate | None = None,
    ) -> tuple[tuple[Token, ...], dict]:
        """Run Law-18 routing, then generate with the selected slot active.

        Returns ``(tokens, decision)``.
        """
        self.route(prompt, gate)
        tokens = tuple(self.host.generate(prompt, cfg))
        return tokens, self.last_decision

    # -- inference delegation --------------------------------------------

    def generate(self, prompt: str, cfg: dict) -> tuple[Token, ...]:
        """Generate tokens through the frozen host.

        Delegates to the host; the bus hook (registered by the service)
        applies the active slot's delta at prefill only. At slot 0
        (QUIET_HOST) this is bit-identical to the bare host (I2).
        """
        return tuple(self.host.generate(prompt, cfg))

    def hidden_states(self, prompt: str) -> object:
        return self.host.hidden_states(prompt)

    def fingerprint(self) -> str:
        return self.host.fingerprint()


__all__ = ["Router", "last_hidden_vector"]
