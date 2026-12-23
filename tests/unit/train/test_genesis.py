"""Genesis from-scratch tests (README §7.6, §20; deferred after G7).

Genesis is research/educational only, not a capability route, gated behind
`experimental.genesis` (default false). Pure stdlib, no model/GPU/network.
"""

from __future__ import annotations

from organforge.experimental import (
    all_defaults_disabled,
    is_enabled,
    reset_defaults,
    set_enabled,
)
from organforge.train.genesis import (
    GENESIS_BANNER,
    GenesisConfig,
    GenesisResult,
    genesis_available,
    genesis_banner,
    genesis_train,
)


def test_genesis_banner_states_research_educational():
    """The banner must clearly state Genesis is research/educational, not a
    capability route."""
    banner = genesis_banner()
    assert "research/educational" in banner.lower()
    assert "not a route" in banner.lower()
    assert "competitive capability" in banner.lower()
    assert "experimental.genesis" in banner


def test_genesis_banner_is_constant():
    assert genesis_banner() == GENESIS_BANNER
    assert genesis_banner() == genesis_banner()


def test_genesis_unavailable_by_default():
    reset_defaults()
    assert is_enabled("experimental.genesis") is False
    assert genesis_available() is False


def test_genesis_train_raises_when_disabled():
    reset_defaults()
    try:
        config = GenesisConfig(d=256, L=6, heads=8)
        try:
            genesis_train(config, steps=10)
        except RuntimeError:
            pass
        else:
            raise AssertionError("genesis_train should raise when disabled")
    finally:
        reset_defaults()


def test_genesis_train_works_when_enabled():
    reset_defaults()
    set_enabled("experimental.genesis", True)
    try:
        config = GenesisConfig(d=256, L=6, heads=8)
        result = genesis_train(config, steps=10)
        assert isinstance(result, GenesisResult)
        assert result.config == config
        assert result.steps == 10
        assert "research/educational" in result.note.lower()
    finally:
        reset_defaults()


def test_genesis_config_defaults():
    config = GenesisConfig()
    assert config.d == 256
    assert config.L == 6
    assert config.heads == 8
    assert config.spectral_packing is False
    assert config.matched_d_sqrt_l is False
    assert config.vocab_size == 1000
    assert config.max_seq_len == 128


def test_genesis_train_negative_steps_raises():
    reset_defaults()
    set_enabled("experimental.genesis", True)
    try:
        config = GenesisConfig()
        try:
            genesis_train(config, steps=-1)
        except ValueError:
            pass
        else:
            raise AssertionError("negative steps should raise ValueError")
    finally:
        reset_defaults()


def test_genesis_flag_defaults_false():
    assert all_defaults_disabled()
    assert is_enabled("experimental.genesis") is False


def test_genesis_available_defaults_false():
    reset_defaults()
    assert genesis_available() is False
