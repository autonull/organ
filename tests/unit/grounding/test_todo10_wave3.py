"""TODO10 W3: distractor placement and measured-energy integration helpers."""
from __future__ import annotations

from tools.run_measured_energy import integrate_power_samples
from tools.t11_data import (
    NOISE_CALIBRATION_TEMPLATES,
    NOISE_HELDOUT_TEMPLATES,
    apply_distractor,
    noisy_items,
)


def test_distractor_respects_first_line_cores():
    template = NOISE_HELDOUT_TEMPLATES[0]
    first_line_prompt = "unit_convert value=100 from=m to=cm"
    noisy, effective = apply_distractor(
        first_line_prompt, "unit_convert", template, "before"
    )
    assert effective == "after"
    assert noisy.splitlines()[0] == first_line_prompt
    assert template["text"] in noisy

    general_prompt = "A and B or not C is"
    noisy_before, effective_before = apply_distractor(
        general_prompt, "bbh_boolean", template, "before"
    )
    assert effective_before == "before"
    assert noisy_before.startswith(template["text"])


def test_noisy_items_cycles_templates_and_placements():
    items = [
        {"prompt": f"py_ast_eval expr={i} + 1", "core": "py_ast_eval"}
        for i in range(6)
    ]
    out = noisy_items(items, NOISE_CALIBRATION_TEMPLATES)
    assert len(out) == len(items)
    assert {row["noise_template"] for row in out} == {
        t["id"] for t in NOISE_CALIBRATION_TEMPLATES
    }
    assert {row["noise_placement"] for row in out} == {"before", "after", "both"}
    assert all(row["prompt"] != original["prompt"]
               for row, original in zip(out, items))


def test_power_integration_is_measured_only():
    result = integrate_power_samples([(0.0, 100.0), (1.0, 100.0), (2.0, 200.0)], 0.05)
    assert result["reliable"] is True
    assert abs(result["energy_j"] - 250.0) < 1e-6
    one = integrate_power_samples([(0.0, 100.0)], 0.05)
    assert one["reliable"] is False
    assert one["joules"] is None
