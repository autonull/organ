"""M0-3 acceptance: ModelAdapter + Core protocols import cleanly, are
runtime_checkable Protocols, and stub adapters conform (C3 capability
truthfulness). No runtime import of CORTEX/SeNARS."""

from __future__ import annotations

import subprocess
import sys

import organforge.bus.capabilities as C
import organforge.bus.protocols as P
from organforge.adapters.stub import DeterministicStubAdapter


def test_protocols_are_protocols():
    """ModelAdapter and Core are typing.Protocols (structural contracts)."""
    from typing import Protocol

    assert issubclass(P.ModelAdapter, Protocol)
    assert issubclass(P.Core, Protocol)


def test_protocol_imports_zero_training_deps():
    """Protocols pull no torch / llama-cpp / CORTEX / SeNARS at runtime.

    Runs in a subprocess so prior tests importing torch don't pollute the check.
    """
    completed = subprocess.run(
        [sys.executable, "-c",
         "from organforge.bus.protocols import ModelAdapter, Core; "
         "from organforge.bus.capabilities import CapabilitySet, CAPABILITY_MATRIX; "
         "import sys; "
         "forbidden = ('torch','llama_cpp','cortex','senars','transformers'); "
         "assert not any(f in sys.modules for f in forbidden), "
         "f'{[f for f in forbidden if f in sys.modules]} imported at protocol import time'"],
        capture_output=True, text=True,
    )
    assert completed.returncode == 0, completed.stderr


def test_capability_matrix_truthful():
    """CapabilitySet encodes hidden/hooks/train/quant/tier per README §2.1."""
    llama = C.CAPABILITY_MATRIX["llama.cpp"]
    assert llama.tier == "A"
    assert llama.hooks is False
    assert llama.train is False
    assert llama.hidden is True  # pooled embeddings count as hidden
    assert llama.quant is True

    hf = C.CAPABILITY_MATRIX["hf"]
    assert hf.tier == "B"
    assert hf.hidden and hf.hooks and hf.train and hf.quant

    cloud = C.CAPABILITY_MATRIX["cloud_byok"]
    assert cloud.tier == "A"
    assert cloud.hidden is False and cloud.hooks is False and cloud.train is False


def test_stub_adapter_conforms_to_model_adapter():
    """DeterministicStubAdapter satisfies the ModelAdapter protocol."""
    stub = DeterministicStubAdapter(id="stub-conformance")
    assert isinstance(stub, P.ModelAdapter)
    assert stub.id == "stub-conformance"
    assert stub.family == "stub"
    assert stub.n_params == 1_000_000
    assert stub.d_model == 512
    assert stub.n_layers == 12
    assert isinstance(stub.capabilities, C.CapabilitySet)


def test_stub_capability_flags_truthful():
    """Stub declares Tier B with hooks+train (its register_hook/freeze work)."""
    stub = DeterministicStubAdapter()
    cap = stub.capabilities
    assert cap.tier == "B"
    assert cap.hidden and cap.hooks and cap.train and cap.quant


def test_core_protocol_is_structural():
    """Core is a Protocol; a minimal object with the right members conforms."""

    class MinimalCore:
        spec_hash = "abc"
        admission = None

        def run(self, ci): ...
        def answer(self, s): ...
        def derivation(self, s): ...

    core = MinimalCore()
    assert isinstance(core, P.Core)
