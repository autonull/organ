"""TODO10 W4 R4: safe declarative core DSL and manifest binding."""
from __future__ import annotations

import copy

import pytest

from organforge.capability.control_program import (
    ControlProgramManifest,
    new_control_program,
)
from organforge.grounding.cpr import core_spec_digest
from organforge.grounding.declarative_core import (
    declarative_certify,
    declarative_spec_digest,
    execute_declarative_core,
    unit_convert_declarative_spec,
    validate_declarative_spec,
)
from organforge.grounding.exact_cores_extra import (
    SOLVERS,
    certify as certify_extra,
)


def test_declarative_unit_convert_matches_incumbent():
    spec = unit_convert_declarative_spec()
    validation = validate_declarative_spec(spec)
    assert validation["valid"] is True
    assert validation["safe"] is True
    assert validation["no_eval_exec_import"] is True
    prompts = [
        "unit_convert value=100 from=m to=cm",
        "unit_convert value=32 from=f to=c",
        "unit_convert value=273.15 from=k to=f",
        "unit_convert value=1 from=kg to=lb",
        "unit_convert value=abc from=m to=cm",
        "unit_convert value=1 from=m to=kg",
        "unit_convert value=1 from=m to=c",
        "unit_convert from=m to=cm",
    ]
    for prompt in prompts:
        assert execute_declarative_core(spec, prompt) == SOLVERS[
            "unit_convert"
        ](prompt)
    prompt = "unit_convert value=100 from=m to=cm"
    derivation = SOLVERS["unit_convert"](prompt)["derivation"]
    expected = SOLVERS["unit_convert"](prompt)["answer"]
    assert declarative_certify(spec, prompt, derivation, expected) == certify_extra(
        "unit_convert", prompt, derivation, expected
    )
    bad = derivation.replace("answer: 10000", "answer: 10001")
    assert declarative_certify(spec, prompt, bad, expected)["certified"] is False


def test_declarative_spec_rejects_malicious_operations():
    spec = unit_convert_declarative_spec()
    malicious = copy.deepcopy(spec)
    malicious["program"][0]["op"] = "exec"
    result = validate_declarative_spec(malicious)
    assert result["valid"] is False
    assert any("unknown_statement_op" in e for e in result["errors"])
    with pytest.raises(ValueError):
        execute_declarative_core(malicious, "unit_convert value=1 from=m to=cm")

    eval_spec = copy.deepcopy(spec)
    eval_spec["program"][1]["body"][0]["expr"] = ["eval", ["literal", "1+1"]]
    assert validate_declarative_spec(eval_spec)["valid"] is False
    traversal = copy.deepcopy(spec)
    traversal["program"][2]["then"][2]["template"] = "{0.__class__}"
    assert validate_declarative_spec(traversal)["valid"] is False


def test_manifest_binds_declarative_spec_without_changing_legacy_digests():
    spec = unit_convert_declarative_spec()
    spec_sha = declarative_spec_digest(spec)
    cores = [
        "z8_ledger", "z4_kv_arith", "ast_boolean", "bbh_boolean",
        "gsm8k_arith", "unit_convert", "date_arith", "json_query",
        "py_ast_eval", "regex_extract", "sql_query", "cidr_arith",
    ]
    legacy = new_control_program(
        program_id="legacy", core_refs=cores, prereg_sha256="0" * 64,
    )
    assert "declarative_cores" not in legacy.portable_core()
    declared = new_control_program(
        program_id="declared", core_refs=cores, prereg_sha256="0" * 64,
        declarative_cores={
            "unit_convert": {"spec": spec, "spec_sha256": spec_sha}
        },
    )
    assert declared.verify_integrity()["ok"] is True
    assert declared.program_digest() != legacy.program_digest()
    loaded = ControlProgramManifest.from_dict(declared.to_dict())
    assert loaded.declarative_cores["unit_convert"]["spec_sha256"] == spec_sha
    bad = ControlProgramManifest.from_dict({
        **declared.to_dict(),
        "declarative_cores": {
            "unit_convert": {"spec": spec, "spec_sha256": "0" * 64}
        },
    })
    assert bad.verify_integrity()["checks"]["declarative_cores"] is False
    assert core_spec_digest("unit_convert") == (
        "25f57ddba45d5cd88752215a7a0ba58282aa4cf44d0a408efd66202623b25d5c"
    )
