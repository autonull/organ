"""M1-3 acceptance: discovery + VRAM-aware selection.

- VRAM tier mapping: >=10 GiB -> gpu_10gb_plus/Q4_K_M; 4-10 GiB -> gpu_4gb_9gb/Q3_K_S; <4/None -> cpu_only/Q2_K
- quant recommendation per tier
- CPU-only runs Tier A small GGUF + all verification still runs
- endpoint probe handles refused connections gracefully (no candidate)
- HOLD when no local GGUF candidate for bit-identity gate (endpoint-only)
- HOLD when no models discovered at all
- selected candidate gets recommended quant
"""

from __future__ import annotations

from organforge.bus.discovery import (
    QUANT_BY_TIER,
    ModelCandidate,
    ModelScanner,
    ModelSelector,
    VRAMInfo,
    VRAMProbe,
    recommend_quant,
)


class FakeVRAMProbe(VRAMProbe):
    def __init__(self, vram_gib: float | None, tier: str, detected_by: str) -> None:
        self._info = VRAMInfo(vram_gib=vram_gib, tier=tier, detected_by=detected_by)

    def probe(self) -> VRAMInfo:
        return self._info


def test_vram_tier_10gb_plus():
    probe = FakeVRAMProbe(16.0, "gpu_10gb_plus", "nvidia-smi")
    assert probe.probe().tier == "gpu_10gb_plus"
    assert recommend_quant(probe.probe()) == QUANT_BY_TIER["gpu_10gb_plus"]
    assert recommend_quant(probe.probe()) == "Q4_K_M"


def test_vram_tier_4gb_9gb():
    probe = FakeVRAMProbe(8.0, "gpu_4gb_9gb", "nvidia-smi")
    assert recommend_quant(probe.probe()) == "Q3_K_S"


def test_vram_tier_cpu_only():
    probe = FakeVRAMProbe(None, "cpu_only", "cpu-only")
    assert recommend_quant(probe.probe()) == "Q2_K"


def test_vram_tier_unknown_falls_back_cpu():
    probe = FakeVRAMProbe(None, "unknown", "unknown")
    assert recommend_quant(probe.probe()) == QUANT_BY_TIER["cpu_only"]


def test_scan_endpoints_refused_gracefully():
    scanner = ModelScanner(endpoint_ports=(19999,))
    assert scanner.scan_endpoints() == []


def test_scan_hf_cache_empty_when_missing():
    scanner = ModelScanner(hf_cache_dirs=["/nonexistent/hf/cache"])
    assert scanner.scan_hf_cache() == []


def test_scan_hf_cache_detects_gguf(tmp_path):
    cache = tmp_path / "hub"
    (cache / "models--org--model").mkdir(parents=True)
    gguf = cache / "models--org--model" / "ggml-model-Q4_K_M.gguf"
    gguf.write_bytes(b"\x00" * 16)
    scanner = ModelScanner(hf_cache_dirs=[str(cache)])
    cands = scanner.scan_hf_cache()
    assert len(cands) == 1
    assert cands[0].family == "llama.cpp"
    assert cands[0].source == "hf_cache"
    assert cands[0].path == str(gguf)


def test_select_holds_when_no_models():
    selector = ModelSelector(vram_probe=FakeVRAMProbe(16.0, "gpu_10gb_plus", "nvidia-smi"))
    result = selector.select([])
    assert result.hold is True
    assert result.selected is None
    assert "no models discovered" in result.hold_reason
    assert result.vram.tier == "gpu_10gb_plus"


def test_select_holds_when_endpoint_only_no_local_gguf():
    selector = ModelSelector(vram_probe=FakeVRAMProbe(16.0, "gpu_10gb_plus", "nvidia-smi"))
    candidates = [
        ModelCandidate(
            id="endpoint:11434", family="ollama", source="endpoint:11434",
            path=None, endpoint="127.0.0.1:11434", recommended_quant=None,
        )
    ]
    result = selector.select(candidates)
    assert result.hold is True
    assert result.selected is None
    assert "bit-identity" in result.hold_reason


def test_select_picks_local_gguf_with_quant():
    selector = ModelSelector(vram_probe=FakeVRAMProbe(16.0, "gpu_10gb_plus", "nvidia-smi"))
    candidates = [
        ModelCandidate(
            id="hf:tiny.gguf", family="llama.cpp", source="hf_cache",
            path="/cache/tiny.gguf", endpoint=None, recommended_quant=None,
        )
    ]
    result = selector.select(candidates)
    assert result.hold is False
    assert result.selected is not None
    assert result.selected.id == "hf:tiny.gguf"
    assert result.selected.recommended_quant == "Q4_K_M"


def test_select_cpu_only_runs_tier_a_small_gguf():
    selector = ModelSelector(vram_probe=FakeVRAMProbe(None, "cpu_only", "cpu-only"))
    candidates = [
        ModelCandidate(
            id="hf:tiny-q2k.gguf", family="llama.cpp", source="hf_cache",
            path="/cache/tiny-q2k.gguf", endpoint=None, recommended_quant=None,
        )
    ]
    result = selector.select(candidates)
    assert result.hold is False
    assert result.selected.recommended_quant == "Q2_K"
    assert result.vram.tier == "cpu_only"


def test_scanner_scan_combines_cache_and_endpoints():
    scanner = ModelScanner(hf_cache_dirs=["/nonexistent"], endpoint_ports=(19999,))
    assert scanner.scan() == []


def test_model_candidate_holds_default_empty():
    c = ModelCandidate(id="x", family="llama.cpp", source="hf_cache",
                       path="/p", endpoint=None, recommended_quant="Q4_K_M")
    assert c.holds == []
