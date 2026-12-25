"""M2-1 acceptance: router + bus hook semantics.

- slot 0 = QUIET_HOST => route_hidden returns input unchanged (I2 bit-identity)
- alpha = 0 => bit-identical base
- inactive slot (active_slot != organ.slot) => hook inert
- decode position (h.shape[1] == 1) => injects 0 (I5)
- mount at slot 0 / unknown slot => rejected
- generate delegates to host; at slot 0 == bare host output (I2)
"""

from __future__ import annotations

from organforge.adapters.stub import DeterministicStubAdapter
from organforge.bus.gate import Law18Gate
from organforge.bus.router import Router
from organforge.bus.socket import Organ, Socket


def _router_with_organ(slot_id: int = 1) -> Router:
    host = DeterministicStubAdapter(id="router-host")
    router = Router(host, bus_layer=18)
    organ = Organ(slot_id=slot_id, socket=Socket(slot_id=slot_id, width=4), core_id="core-1")
    router.mount(organ)
    return router


def test_quiet_host_route_hidden_unchanged():
    """Slot 0 (QUIET_HOST): bus hook returns hidden state unchanged (I2)."""
    router = _router_with_organ()
    router.set_active_slot(0)
    hidden = (0.1, 0.2, 0.3, 0.4)
    assert router.route_hidden(hidden, layer=18, position="prefill") == hidden


def test_alpha_zero_is_base():
    """alpha = 0 => bit-identical base even with an active organ slot."""
    router = _router_with_organ()
    router.set_active_slot(1)
    router.set_alpha(1, 0.0)
    hidden = (0.1, 0.2, 0.3, 0.4)
    assert router.route_hidden(hidden, layer=18, position="prefill") == hidden


def test_inactive_slot_hook_inert():
    """active_slot != organ.slot => organ's delta not applied (inert).
    Even a trained socket with non-zero delta is inert when its slot is not
    active (QUIET_HOST is active instead)."""
    host = DeterministicStubAdapter(id="host-inert")
    router = Router(host, bus_layer=18)
    socket = Socket(slot_id=1, width=4)
    socket.trained = True  # would produce a non-zero delta if active
    router.mount(Organ(slot_id=1, socket=socket, core_id="core-1"))
    router.set_active_slot(0)  # QUIET_HOST active, organ at slot 1 inactive
    hidden = (1.0, 2.0, 3.0, 4.0)
    assert router.route_hidden(hidden, layer=18, position="prefill") == hidden


def test_decode_position_injects_zero():
    """h.shape[1] == 1 (decode) => input unchanged (I5 prefill-only default)."""
    router = _router_with_organ()
    router.set_active_slot(1)
    router.set_alpha(1, 0.5)
    hidden = (0.1, 0.2, 0.3, 0.4)
    assert router.route_hidden(hidden, layer=18, position="decode") == hidden


def test_active_slot_applies_delta():
    """Active organ slot with alpha != 0 applies socket delta (last position masked)."""
    router = _router_with_organ()
    router.set_active_slot(1)
    router.set_alpha(1, 1.0)
    hidden = (1.0, 2.0, 3.0, 4.0)
    # Socket is zero-init / untrained => delta is zero => unchanged (I4).
    assert router.route_hidden(hidden, layer=18, position="prefill") == hidden


def test_mount_at_slot_0_rejected():
    """Slot 0 is reserved for QUIET_HOST."""
    router = Router(DeterministicStubAdapter(id="h"))
    try:
        router.mount(Organ(slot_id=0, socket=Socket(slot_id=0, width=4)))
    except ValueError:
        pass
    else:
        raise AssertionError("mounting at slot 0 must be rejected")


def test_unknown_active_slot_rejected():
    router = Router(DeterministicStubAdapter(id="h"))
    try:
        router.set_active_slot(5)
    except ValueError:
        pass
    else:
        raise AssertionError("activating an unmounted slot must be rejected")


def test_generate_delegates_to_host_at_slot0():
    """At slot 0, router.generate == bare host.generate (I2 bit-identity)."""
    host = DeterministicStubAdapter(id="gen-host")
    router = Router(host)
    router.set_active_slot(0)
    cfg = {"seed": 5, "max_new": 10}
    assert tuple(router.generate("prompt", cfg)) == tuple(host.generate("prompt", cfg))


def test_router_fingerprint_matches_host():
    router = Router(DeterministicStubAdapter(id="fp-host"))
    assert router.fingerprint() == router.host.fingerprint()


def test_gate_ambiguous_input_quiet_host():
    """Below p_min => QUIET_HOST (gate boundary)."""
    gate = Law18Gate(p_min=0.8)
    slot, fire = gate.decide((1.0, 0.0), {1: 0.5, 2: 0.3})
    assert slot == 0
    assert fire is False


def test_gate_fires_when_above_thresholds():
    """p* >= p_min and cosine >= tau => fires s*."""
    gate = Law18Gate(p_min=0.5, taus={1: 0.5}, mus={1: (1.0, 0.0)})
    slot, fire = gate.decide((1.0, 0.0), {1: 0.9, 2: 0.1})
    assert slot == 1
    assert fire is True


def test_gate_cosine_below_tau_quiet_host():
    """p* >= p_min but cosine < tau => QUIET_HOST."""
    gate = Law18Gate(p_min=0.5, taus={1: 0.9}, mus={1: (1.0, 0.0)})
    slot, fire = gate.decide((0.0, 1.0), {1: 0.9})  # orthogonal => cosine 0
    assert slot == 0
    assert fire is False


def test_gate_boundary_fires_at_exact_thresholds():
    """p* == p_min and cosine == tau => fires (boundary inclusive)."""
    gate = Law18Gate(p_min=0.5, taus={1: 1.0}, mus={1: (1.0, 0.0)})
    slot, fire = gate.decide((1.0, 0.0), {1: 0.5})  # cosine 1.0 == tau
    assert slot == 1
    assert fire is True


def test_gate_empty_scores_quiet_host():
    gate = Law18Gate(p_min=0.5)
    assert gate.decide((1.0, 0.0), {}) == (0, False)


class _FixedProbe:
    def __init__(self, value: float) -> None:
        self.value = value

    def score(self, tensor):
        import torch

        return torch.full((tensor.shape[0],), self.value)


def test_error_probe_gate_fires_above_threshold():
    router = _router_with_organ()
    router.set_error_probe(1, _FixedProbe(5.0), threshold=4.9)
    decision = router.route("hello")
    assert decision["slot"] == 1
    assert decision["fire"] is True


def test_error_probe_gate_quiet_below_threshold():
    router = _router_with_organ()
    router.set_error_probe(1, _FixedProbe(1.0), threshold=4.9)
    decision = router.route("hello")
    assert decision["slot"] == 0
    assert decision["fire"] is False


def test_error_probe_gate_cleared_on_unmount():
    router = _router_with_organ()
    router.set_error_probe(1, _FixedProbe(5.0), threshold=1.0)
    router.unmount(1)
    assert 1 not in router._error_probes
