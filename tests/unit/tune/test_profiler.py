"""Auto-tuner profiler tests (README §11; deferred after G7).

No GPU required: default suppliers return None (nvidia-smi absent) and the
profiler still emits a complete cost dict. Fake VRAM/power suppliers are
injected to exercise the GPU code paths deterministically.
"""

from __future__ import annotations

from organforge.tune.profiler import ProfileResult, Profiler


def _fake_suppliers(vram_mib: float, power_w: float):
    def vram() -> float:
        return vram_mib

    def power() -> float:
        return power_w

    return vram, power


def test_profile_result_to_cost_dict_keys():
    r = ProfileResult(
        latency_s=0.5, tokens_per_s=40.0, peak_vram_mib=2048.0,
        joules_per_correct_answer=0.02, train_wall_time_s=None,
        trainable_params=None, inference_tokens_per_answer=200,
        gpu_available=True, notes={"k": "v"},
    )
    d = r.to_cost_dict()
    assert set(d) == {
        "latency_s", "tokens_per_s", "peak_vram_mib",
        "joules_per_correct_answer", "train_wall_time_s",
        "trainable_params", "inference_tokens_per_answer",
        "gpu_available", "notes",
    }
    assert d["gpu_available"] is True
    assert d["notes"] == {"k": "v"}


def test_profile_inference_cpu_only_no_gpu():
    """No GPU (injected None suppliers) => gpu_available False, GPU fields
    None. Deterministic regardless of host hardware."""
    profiler = Profiler(vram_supplier=lambda: None,
                        power_supplier=lambda: None)
    calls = []

    def run():
        calls.append(1)
        return None

    result = profiler.profile_inference(run, tokens=100, answers=2,
                                        correct_answers=2)
    assert result.latency_s >= 0
    assert result.tokens_per_s is not None and result.tokens_per_s > 0
    assert result.inference_tokens_per_answer == 50  # 100/2
    assert result.gpu_available is False
    assert result.peak_vram_mib is None
    assert result.joules_per_correct_answer is None
    assert result.train_wall_time_s is None
    assert result.trainable_params is None


def test_profile_inference_tokens_per_s():
    profiler = Profiler()
    n = [0]

    def run():
        n[0] += 1
        # burn a tiny, deterministic amount of time
        for _ in range(1000):
            pass

    result = profiler.profile_inference(run, tokens=1000, answers=10)
    assert result.tokens_per_s is not None
    assert result.tokens_per_s > 0
    assert result.inference_tokens_per_answer == 100


def test_profile_inference_gpu_joules_with_suppliers():
    vram, power = _fake_suppliers(4096.0, 150.0)
    profiler = Profiler(vram_supplier=vram, power_supplier=power)

    def run():
        pass

    result = profiler.profile_inference(
        run, tokens=200, answers=4, correct_answers=2,
    )
    assert result.gpu_available is True
    assert result.peak_vram_mib == 4096.0
    # joules = mean_power(150) * elapsed; / correct_answers(2)
    assert result.joules_per_correct_answer is not None
    assert result.joules_per_correct_answer > 0
    # joules = 150 * elapsed => joules/2 = 75 * elapsed
    expected = 150.0 * result.latency_s / 2.0
    assert abs(result.joules_per_correct_answer - expected) < 1e-9


def test_profile_inference_no_correct_answers_no_joules():
    vram, power = _fake_suppliers(1024.0, 100.0)
    profiler = Profiler(vram_supplier=vram, power_supplier=power)

    def run():
        pass

    result = profiler.profile_inference(run, tokens=10, answers=1,
                                        correct_answers=0)
    assert result.joules_per_correct_answer is None


def test_profile_train_measures_wall_time_and_params():
    """CPU-only path: gpu_available False, GPU fields None."""
    profiler = Profiler(vram_supplier=lambda: None,
                        power_supplier=lambda: None)

    def run():
        for _ in range(5000):
            pass

    result = profiler.profile_train(run, trainable_params=1_234_567)
    assert result.train_wall_time_s is not None and result.train_wall_time_s > 0
    assert result.trainable_params == 1_234_567
    assert result.gpu_available is False
    assert result.tokens_per_s is None


def test_profile_train_gpu_vram_with_suppliers():
    vram, power = _fake_suppliers(8192.0, 200.0)
    profiler = Profiler(vram_supplier=vram, power_supplier=power)

    def run():
        pass

    result = profiler.profile_train(run, trainable_params=0)
    assert result.gpu_available is True
    assert result.peak_vram_mib == 8192.0
    assert result.trainable_params == 0


def test_profiler_supplier_failure_does_not_crash():
    def bad_vram():
        raise RuntimeError("nvidia-smi gone")

    def bad_power():
        raise RuntimeError("nvidia-smi gone")

    profiler = Profiler(vram_supplier=bad_vram, power_supplier=bad_power)

    def run():
        pass

    result = profiler.profile_inference(run, tokens=1, answers=1)
    assert result.gpu_available is False
    assert result.latency_s >= 0
