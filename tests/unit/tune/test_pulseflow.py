"""PulseFlow tests (README §11; deferred after G7).

No GPU required: VRAM reads None on this host. Redline logic is tested with
injected values, so behavior is deterministic regardless of hardware.
"""

from __future__ import annotations

from organforge.tune.pulseflow import (
    DEFAULT_PROCESS_REDLINE,
    DEFAULT_RAM_REDLINE_MIB,
    DEFAULT_VRAM_REDLINE_MIB,
    FP32_CANARY_TOLERANCE,
    MAX_DWELL_S,
    PulseFlow,
    PulseState,
)


def test_pulse_state_fields():
    st = PulseState(ram_mib=1024.0, vram_mib=2048.0,
                    competing_processes=50, tdr_redline=False,
                    fp32_canary_ok=True, gpu_available=True)
    assert st.ram_mib == 1024.0
    assert st.vram_mib == 2048.0
    assert st.competing_processes == 50
    assert st.tdr_redline is False
    assert st.fp32_canary_ok is True
    assert st.gpu_available is True


def test_fp32_canary_passes():
    pf = PulseFlow()
    assert pf.fp32_canary() is True


def test_agent_brief_shape():
    pf = PulseFlow(vram_supplier=lambda: None)
    brief = pf.agent_brief()
    assert set(brief) == {
        "mode", "ram_mib", "vram_mib", "competing_processes",
        "tdr_redline", "fp32_canary_ok", "gpu_available",
        "max_dwell_s", "generated_at",
    }
    assert brief["mode"] == "GUIDED"
    assert brief["max_dwell_s"] == MAX_DWELL_S
    assert isinstance(brief["generated_at"], str)
    assert brief["fp32_canary_ok"] is True
    # No GPU injected.
    assert brief["gpu_available"] is False
    assert brief["vram_mib"] is None


def test_agent_brief_gpu_available_when_vram_present():
    pf = PulseFlow(vram_supplier=lambda: 4096.0)
    brief = pf.agent_brief()
    assert brief["gpu_available"] is True
    assert brief["vram_mib"] == 4096.0


def test_dwell_is_bounded():
    pf = PulseFlow(max_dwell_s=0.01)
    # A large requested dwell must be clamped to max_dwell_s.
    used = pf.dwell(100.0)
    assert used <= pf.max_dwell_s
    assert used > 0
    # A small dwell is used as-is.
    used2 = pf.dwell(0.001)
    assert used2 == 0.001


def test_tdr_redline_ram_above_threshold():
    pf = PulseFlow(ram_redline_mib=100.0, vram_redline_mib=1e9,
                   process_redline=1e9)
    assert pf.tdr_redlines(ram_mib=500.0) is True
    assert pf.tdr_redlines(ram_mib=50.0) is False


def test_tdr_redline_vram_above_threshold():
    pf = PulseFlow(ram_redline_mib=1e9, vram_redline_mib=100.0,
                   process_redline=1e9)
    assert pf.tdr_redlines(vram_mib=500.0) is True
    assert pf.tdr_redlines(vram_mib=50.0) is False


def test_tdr_redline_processes_above_threshold():
    pf = PulseFlow(ram_redline_mib=1e9, vram_redline_mib=1e9,
                   process_redline=10)
    assert pf.tdr_redlines(processes=100) is True
    assert pf.tdr_redlines(processes=5) is False


def test_tdr_redline_none_below_all():
    pf = PulseFlow()
    assert pf.tdr_redlines(ram_mib=10.0, vram_mib=10.0,
                           processes=1) is False


def test_state_includes_redline_and_canary():
    pf = PulseFlow()
    st = pf.state()
    assert isinstance(st, PulseState)
    assert st.fp32_canary_ok is True
    assert isinstance(st.tdr_redline, bool)
    assert isinstance(st.gpu_available, bool)


def test_defaults_are_pre_registered_constants():
    assert DEFAULT_RAM_REDLINE_MIB == 6144.0
    assert DEFAULT_VRAM_REDLINE_MIB == 8192.0
    assert DEFAULT_PROCESS_REDLINE == 400
    assert MAX_DWELL_S == 2.0
    assert FP32_CANARY_TOLERANCE == 1e-5
