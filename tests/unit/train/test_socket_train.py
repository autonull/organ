"""M4-4 acceptance: socket training on frozen host with grad isolation.

- host fingerprint before == after training (BaseMut=0, I1)
- host grads all None after freeze (I3)
- socket grad != 0 on routed prefill (I3)
- zero-init (untrained) socket => bit-identical no-op (I4)
- train_socket returns TrainResult
"""

from __future__ import annotations

import torch

from organforge.train.socket_train import (
    TorchSocket,
    host_fingerprint,
    train_socket,
    zero_init_socket_is_noop,
)


def _host(d_model: int = 4) -> torch.nn.Module:
    return torch.nn.Linear(d_model, d_model)


def _dataset(d_model: int = 4, n: int = 4) -> list[tuple[torch.Tensor, torch.Tensor]]:
    torch.manual_seed(1)
    return [
        (torch.randn(d_model), torch.randn(d_model)) for _ in range(n)
    ]


def test_host_fingerprint_unchanged_after_training():
    """I1 / BaseMut=0: host fingerprint before == after training.

    train_socket fingerprints the host after converting it to bf16 (its final
    frozen state), so compare the result's before/after — equality proves the
    host weights were not mutated by training.
    """
    host = _host()
    socket = TorchSocket(d_model=4)
    ds = _dataset()
    result = train_socket(host, socket, ds, steps=3, seed=5)
    assert result.host_mutated is False
    assert result.host_fingerprint_before == result.host_fingerprint_after
    assert len(result.host_fingerprint_before) == 64


def test_host_grads_all_none():
    """I3: after freeze, all host params have grad None."""
    host = _host()
    socket = TorchSocket(d_model=4)
    ds = _dataset()
    train_socket(host, socket, ds, steps=2, seed=5)
    assert result_host_grads_none(host) is True


def result_host_grads_none(host: torch.nn.Module) -> bool:
    return all(p.grad is None for p in host.parameters())


def test_socket_grad_nonzero():
    """I3: socket grad != 0 after training on routed prefill."""
    host = _host()
    socket = TorchSocket(d_model=4)
    ds = _dataset()
    result = train_socket(host, socket, ds, steps=3, seed=5)
    assert result.socket_grad_nonzero is True


def test_zero_init_socket_is_noop():
    """I4: untrained (zero-init) socket produces zero delta."""
    socket = TorchSocket(d_model=4)
    assert socket.is_zero is True
    core_state = torch.randn(4)
    assert zero_init_socket_is_noop(socket, core_state) is True


def test_train_result_fields():
    host = _host()
    socket = TorchSocket(d_model=4)
    ds = _dataset()
    result = train_socket(host, socket, ds, steps=2, seed=7)
    assert isinstance(result.host_fingerprint_before, str)
    assert isinstance(result.host_fingerprint_after, str)
    assert len(result.host_fingerprint_before) == 64
    assert isinstance(result.host_mutated, bool)
    assert isinstance(result.host_grads_all_none, bool)
    assert isinstance(result.socket_grad_nonzero, bool)
    assert result.steps == 2
    assert isinstance(result.loss, float)


def test_sample_weights_are_accepted_and_validated():
    host = _host()
    socket = TorchSocket(d_model=4)
    ds = _dataset()
    result = train_socket(
        host, socket, ds, steps=2, seed=5,
        sample_weights=[1.0, 1.0, 0.1, 0.1],
    )
    assert result.host_mutated is False
    assert result.socket_grad_nonzero is True
    try:
        train_socket(host, TorchSocket(d_model=4), ds, steps=1,
                     sample_weights=[1.0])
    except ValueError:
        pass
    else:
        raise AssertionError("mismatched sample_weights must be rejected")


def test_item_mode_matches_interface():
    host = _host()
    socket = TorchSocket(d_model=4)
    ds = _dataset()
    result = train_socket(host, socket, ds, steps=2, seed=5, mode="item")
    assert result.host_mutated is False
    assert result.socket_grad_nonzero is True
    assert result.steps == 2
