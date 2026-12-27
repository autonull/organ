"""TODO10 W4 R4: safe declarative core DSL and manifest binding."""
from __future__ import annotations

import copy
from pathlib import Path

import pytest

from organforge.capability.control_program import (
    ControlProgramManifest,
    new_control_program,
)
from organforge.evidence.receipts import ReceiptError
from organforge.evidence.verify import verify_standalone_receipt
from organforge.grounding.cpr import CORE_SPECS, certify_core, core_spec_digest
from organforge.grounding.declarative_core import (
    ast_boolean_declarative_spec,
    bbh_boolean_declarative_spec,
    calendar_arith_declarative_spec,
    cidr_arith_declarative_spec,
    date_arith_declarative_spec,
    declarative_certify,
    declarative_spec_digest,
    execute_declarative_core,
    json_query_declarative_spec,
    py_ast_eval_declarative_spec,
    regex_extract_declarative_spec,
    sql_query_declarative_spec,
    unit_convert_declarative_spec,
    validate_declarative_spec,
)
from organforge.grounding.dual_core import dual_answer
from organforge.grounding.exact_core_solver import solve_boolean_expression
from organforge.grounding.exact_cores_extra import (
    SOLVERS,
    certify as certify_extra,
)
from organforge.grounding.exact_ops_cores import (
    SOLVERS as OPS_SOLVERS,
    certify as certify_ops,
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
    assert core_spec_digest("date_arith") == (
        "03e4ef343c408a6fc6c2156e27e602af8e51f10e88907158157bce7a23e3a9d4"
    )
    assert core_spec_digest("json_query") == (
        "bc7c2d77ace477691c2ace4d3456e521f8e48a247397542dccc0cfc34af56d77"
    )
    assert core_spec_digest("regex_extract") == (
        "e409e93dfb4917f1f0ebf7aa55e0ba14e7a77ee196af51f22a7a2c54e607d708"
    )
    assert core_spec_digest("py_ast_eval") == (
        "3e2b793c7d996d359d096b9d63677512d31d0c705cd0c61ff5a9233fa3d85bb1"
    )
    assert core_spec_digest("cidr_arith") == (
        "74f2cf7a78d368e21221c24e19765999b26946f071e9d56edbd3edbcff0f738c"
    )


def test_declarative_date_arith_matches_incumbent_and_dual_path():
    spec = date_arith_declarative_spec()
    validation = validate_declarative_spec(spec)
    assert validation["valid"] is True
    assert validation["safe"] is True
    assert validation["no_eval_exec_import"] is True
    prompts = [
        "date_arith start=2024-02-28 op=add_days value=3",
        "date_arith start=2024-02-29 op=sub_days value=1",
        "date_arith start=2024-01-01 op=days_between end=2024-03-01",
        "date_arith start=2024-03-01 op=days_between end=2024-01-01",
        "date_arith start=bad op=add_days value=1",
        "date_arith start=2024-01-01 op=add_days value=abc",
        "date_arith start=2024-01-01 op=unknown value=1",
        "date_arith start=2024-01-01 op=add_days",
        "date_arith start=2024-01-01 op=days_between",
    ]
    for prompt in prompts:
        incumbent = SOLVERS["date_arith"](prompt)
        declarative = execute_declarative_core(spec, prompt)
        assert declarative == incumbent
        if incumbent["solved"]:
            dual = dual_answer("date_arith", prompt)
            assert dual["solved"] is True
            assert dual["answer"] == incumbent["answer"]
    prompt = "date_arith start=2024-02-28 op=add_days value=3"
    derivation = SOLVERS["date_arith"](prompt)["derivation"]
    expected = SOLVERS["date_arith"](prompt)["answer"]
    assert declarative_certify(spec, prompt, derivation, expected) == certify_extra(
        "date_arith", prompt, derivation, expected
    )
    bad = derivation.replace("result: 2024-03-02", "result: 2024-03-03")
    assert declarative_certify(spec, prompt, bad, expected)["certified"] is False


def test_declarative_date_rejects_malicious_spec_and_binds_manifest():
    spec = date_arith_declarative_spec()
    for expr in (
        ["parse_date"],
        ["date_add", ["literal", "2024-01-01"]],
        ["date_diff", ["literal", "2024-01-01"]],
        ["eval", ["literal", "1+1"]],
    ):
        bad = copy.deepcopy(spec)
        bad["program"][1]["body"][0]["expr"] = expr
        assert validate_declarative_spec(bad)["valid"] is False
    bad_template = copy.deepcopy(spec)
    bad_template["program"][1]["body"][3]["template"] = "{0.__class__}"
    assert validate_declarative_spec(bad_template)["valid"] is False
    spec_sha = declarative_spec_digest(spec)
    cores = [
        "z8_ledger", "z4_kv_arith", "ast_boolean", "bbh_boolean",
        "gsm8k_arith", "unit_convert", "date_arith", "json_query",
        "py_ast_eval", "regex_extract", "sql_query", "cidr_arith",
    ]
    declared = new_control_program(
        program_id="date-declared", core_refs=cores, prereg_sha256="0" * 64,
        declarative_cores={
            "date_arith": {"spec": spec, "spec_sha256": spec_sha}
        },
    )
    assert declared.verify_integrity()["ok"] is True
    tampered = ControlProgramManifest.from_dict({
        **declared.to_dict(),
        "declarative_cores": {
            "date_arith": {"spec": spec, "spec_sha256": "0" * 64}
        },
    })
    assert tampered.verify_integrity()["checks"]["declarative_cores"] is False


def test_declarative_json_query_matches_incumbent_and_dual_path():
    spec = json_query_declarative_spec()
    validation = validate_declarative_spec(spec)
    assert validation["valid"] is True
    assert validation["safe"] is True
    assert validation["no_eval_exec_import"] is True
    prompts = [
        'json_query path=alpha.beta.0\njson: {"alpha": {"beta": [1, {"gamma": 2}]}}',
        'json_query path=alpha.beta.1.gamma\njson: {"alpha": {"beta": [1, {"gamma": 2}]}}',
        'json_query path=\njson: {"b": 1, "a": 2}',
        'json_query path=a\njson: {"a": null}',
        'json_query path=a\njson: {"a": [1, 2]}',
        'json_query path=a.5\njson: {"a": [1, 2]}',
        'json_query path=a\njson: invalid',
        'json_query path=a',
        '  json_query path=a  \n  json: {"a": 2}  ',
        'json_query path=a\njson: {"a": 1.5}',
    ]
    for prompt in prompts:
        incumbent = SOLVERS["json_query"](prompt)
        declarative = execute_declarative_core(spec, prompt)
        assert declarative == incumbent
        line = prompt.splitlines()[0].strip()
        if incumbent["solved"] and "path=" in line:
            tail = line.split("path=", 1)[1].strip()
            path = tail.split()[0] if tail else ""
            if path:
                dual = dual_answer("json_query", prompt)
                assert dual["solved"] is True
                assert dual["answer"] == incumbent["answer"]
    prompt = 'json_query path=alpha.beta.0\njson: {"alpha": {"beta": [7]}}'
    derivation = SOLVERS["json_query"](prompt)["derivation"]
    expected = SOLVERS["json_query"](prompt)["answer"]
    assert declarative_certify(spec, prompt, derivation, expected) == certify_extra(
        "json_query", prompt, derivation, expected
    )
    bad = derivation.replace("value: 7", "value: 8")
    assert declarative_certify(spec, prompt, bad, expected)["certified"] is False


def test_declarative_json_rejects_malicious_spec_and_binds_manifest():
    spec = json_query_declarative_spec()
    for expr in (
        ["parse_json"],
        ["json_path", ["literal", "x"]],
        ["json_dumps", ["literal", "x"], ["literal", "y"]],
        ["get_or", ["literal", "x"], "k"],
        ["eval", ["literal", "1+1"]],
    ):
        bad = copy.deepcopy(spec)
        bad["program"][2]["expr"] = expr
        assert validate_declarative_spec(bad)["valid"] is False
    bad_prefix = copy.deepcopy(spec)
    bad_prefix["program"][1]["prefix"] = ""
    assert validate_declarative_spec(bad_prefix)["valid"] is False
    bad_template = copy.deepcopy(spec)
    bad_template["program"][6]["derivation_template"] = "{0.__class__}"
    assert validate_declarative_spec(bad_template)["valid"] is False
    spec_sha = declarative_spec_digest(spec)
    cores = [
        "z8_ledger", "z4_kv_arith", "ast_boolean", "bbh_boolean",
        "gsm8k_arith", "unit_convert", "date_arith", "json_query",
        "py_ast_eval", "regex_extract", "sql_query", "cidr_arith",
    ]
    declared = new_control_program(
        program_id="json-declared", core_refs=cores, prereg_sha256="0" * 64,
        declarative_cores={
            "json_query": {"spec": spec, "spec_sha256": spec_sha}
        },
    )
    assert declared.verify_integrity()["ok"] is True
    tampered = ControlProgramManifest.from_dict({
        **declared.to_dict(),
        "declarative_cores": {
            "json_query": {"spec": spec, "spec_sha256": "0" * 64}
        },
    })
    assert tampered.verify_integrity()["checks"]["declarative_cores"] is False


def test_declarative_regex_extract_matches_incumbent_and_dual_path():
    spec = regex_extract_declarative_spec()
    validation = validate_declarative_spec(spec)
    assert validation["valid"] is True
    assert validation["safe"] is True
    assert validation["no_eval_exec_import"] is True
    prompts = [
        "regex_extract pattern=integer text=v=-42 and n=7",
        "regex_extract pattern=iso_date text=on 2024-02-29 and 2020-01-01",
        "regex_extract pattern=hex_color text=color #aBc123 and #000000",
        "regex_extract pattern=email text=a.b@example.org, x@y.io",
        "regex_extract pattern=word text=alpha beta gamma",
        "regex_extract pattern=word text=abc 123",
        "regex_extract pattern=integer text=  12 34  ",
        "regex_extract pattern=integer",
        "regex_extract pattern=unknown text=123",
        "regex_extract text=123",
        "regex_extract pattern=integer text=1;2;3",
        "regex_extract pattern=email text=bad@ x@y.z",
    ]
    for prompt in prompts:
        incumbent = SOLVERS["regex_extract"](prompt)
        declarative = execute_declarative_core(spec, prompt)
        assert declarative == incumbent
        if incumbent["solved"]:
            dual = dual_answer("regex_extract", prompt)
            assert dual["solved"] is True
            assert dual["answer"] == incumbent["answer"]
    prompt = "regex_extract pattern=word text=alpha beta"
    derivation = SOLVERS["regex_extract"](prompt)["derivation"]
    expected = SOLVERS["regex_extract"](prompt)["answer"]
    assert declarative_certify(spec, prompt, derivation, expected) == certify_extra(
        "regex_extract", prompt, derivation, expected
    )
    bad = derivation.replace("matches: alpha,beta", "matches: alpha")
    assert declarative_certify(spec, prompt, bad, expected)["certified"] is False


def test_declarative_regex_rejects_malicious_spec_and_binds_manifest():
    spec = regex_extract_declarative_spec()
    for expr in (
        ["first_line", ["literal", "x"]],
        ["after", ["literal", "x"]],
        ["regex_findall", ["literal", "x"]],
        ["join", ["literal", ","]],
        ["eval", ["literal", "1+1"]],
    ):
        bad = copy.deepcopy(spec)
        bad["program"][3]["expr"] = expr
        assert validate_declarative_spec(bad)["valid"] is False
    bad_template = copy.deepcopy(spec)
    bad_template["program"][6]["derivation_template"] = "{0.__class__}"
    assert validate_declarative_spec(bad_template)["valid"] is False
    spec_sha = declarative_spec_digest(spec)
    cores = [
        "z8_ledger", "z4_kv_arith", "ast_boolean", "bbh_boolean",
        "gsm8k_arith", "unit_convert", "date_arith", "json_query",
        "py_ast_eval", "regex_extract", "sql_query", "cidr_arith",
    ]
    declared = new_control_program(
        program_id="regex-declared", core_refs=cores, prereg_sha256="0" * 64,
        declarative_cores={
            "regex_extract": {"spec": spec, "spec_sha256": spec_sha}
        },
    )
    assert declared.verify_integrity()["ok"] is True
    tampered = ControlProgramManifest.from_dict({
        **declared.to_dict(),
        "declarative_cores": {
            "regex_extract": {"spec": spec, "spec_sha256": "0" * 64}
        },
    })
    assert tampered.verify_integrity()["checks"]["declarative_cores"] is False


def test_declarative_py_ast_eval_matches_incumbent_and_dual_path():
    spec = py_ast_eval_declarative_spec()
    validation = validate_declarative_spec(spec)
    assert validation["valid"] is True
    assert validation["safe"] is True
    assert validation["no_eval_exec_import"] is True
    prompts = [
        "py_ast_eval expr=1+2",
        "py_ast_eval expr=(3 + 4) * 5",
        "py_ast_eval expr=10 / 4",
        "py_ast_eval expr=10 // 4",
        "py_ast_eval expr=10 % 4",
        "py_ast_eval expr=-2 ** 2",
        "py_ast_eval expr=2 ** -1",
        "py_ast_eval expr=2 ** 3 ** 2",
        "py_ast_eval expr=2 ** 10",
        "py_ast_eval expr=1 / 0",
        "py_ast_eval expr=abc",
        "py_ast_eval expr=1+",
        "py_ast_eval expr=1 2",
        "py_ast_eval expr=__import__('os')",
        "py_ast_eval expr=1e3 + 2.5e-1",
    ]
    for prompt in prompts:
        incumbent = SOLVERS["py_ast_eval"](prompt)
        declarative = execute_declarative_core(spec, prompt)
        assert declarative == incumbent
        if incumbent["solved"] and "e" not in prompt.lower():
            dual = dual_answer("py_ast_eval", prompt)
            assert dual["solved"] is True
            assert dual["answer"] == incumbent["answer"]
    prompt = "py_ast_eval expr=(3 + 4) * 5"
    derivation = SOLVERS["py_ast_eval"](prompt)["derivation"]
    expected = SOLVERS["py_ast_eval"](prompt)["answer"]
    assert declarative_certify(spec, prompt, derivation, expected) == certify_extra(
        "py_ast_eval", prompt, derivation, expected
    )
    bad = derivation.replace("answer: 35", "answer: 36")
    assert declarative_certify(spec, prompt, bad, expected)["certified"] is False


def test_declarative_ast_rejects_malicious_spec_and_binds_manifest():
    spec = py_ast_eval_declarative_spec()
    for expr in (
        ["safe_arith"],
        ["safe_arith", ["literal", "1"], ["literal", "2"]],
        ["strip", ["after", ["first_line"]]],
        ["eval", ["literal", "1+1"]],
    ):
        bad = copy.deepcopy(spec)
        bad["program"][2]["body"][0]["expr"] = expr
        assert validate_declarative_spec(bad)["valid"] is False
    bad_template = copy.deepcopy(spec)
    bad_template["program"][6]["derivation_template"] = "{0.__class__}"
    assert validate_declarative_spec(bad_template)["valid"] is False
    spec_sha = declarative_spec_digest(spec)
    cores = [
        "z8_ledger", "z4_kv_arith", "ast_boolean", "bbh_boolean",
        "gsm8k_arith", "unit_convert", "date_arith", "json_query",
        "py_ast_eval", "regex_extract", "sql_query", "cidr_arith",
    ]
    declared = new_control_program(
        program_id="ast-declared", core_refs=cores, prereg_sha256="0" * 64,
        declarative_cores={
            "py_ast_eval": {"spec": spec, "spec_sha256": spec_sha}
        },
    )
    assert declared.verify_integrity()["ok"] is True
    tampered = ControlProgramManifest.from_dict({
        **declared.to_dict(),
        "declarative_cores": {
            "py_ast_eval": {"spec": spec, "spec_sha256": "0" * 64}
        },
    })
    assert tampered.verify_integrity()["checks"]["declarative_cores"] is False


def test_declarative_cidr_arith_matches_incumbent_and_dual_path():
    spec = cidr_arith_declarative_spec()
    validation = validate_declarative_spec(spec)
    assert validation["valid"] is True
    assert validation["safe"] is True
    assert validation["no_eval_exec_import"] is True
    prompts = [
        "cidr_arith op=network cidr=192.168.1.10/24",
        "cidr_arith op=broadcast cidr=192.168.1.10/24",
        "cidr_arith op=prefix cidr=192.168.1.10/24",
        "cidr_arith op=num_addresses cidr=192.168.1.10/24",
        "cidr_arith op=network cidr=2001:db8::1/64",
        "cidr_arith op=contains cidr=192.168.1.0/24 ip=192.168.1.5",
        "cidr_arith op=contains cidr=192.168.1.0/24 ip=10.0.0.1",
        "cidr_arith op=overlaps a=192.168.1.0/24 b=192.168.1.128/25",
        "cidr_arith op=ip_to_int ip=1.2.3.4",
        "cidr_arith op=ip_to_int ip=2001:db8::1",
        "cidr_arith op=int_to_ip version=4 value=16909060",
        "cidr_arith op=int_to_ip value=16909060",
        "cidr_arith op=int_to_ip version=6 value=1",
        "cidr_arith op=ip_version ip=2001:db8::1",
        "cidr_arith op=prefix z=1 cidr=10.0.0.0/8 a=2",
        "cidr_arith op=network",
        "cidr_arith op=network cidr=bad",
        "cidr_arith op=unknown cidr=1.2.3.4/24",
        "cidr_arith cidr=1.2.3.4/24",
        "cidr_arith op=int_to_ip version=5 value=1",
    ]
    for prompt in prompts:
        incumbent = OPS_SOLVERS["cidr_arith"](prompt)
        declarative = execute_declarative_core(spec, prompt)
        assert declarative == incumbent
        if incumbent["solved"]:
            dual = dual_answer("cidr_arith", prompt)
            assert dual["solved"] is True
            assert dual["answer"] == incumbent["answer"]
    prompt = "cidr_arith op=prefix z=1 cidr=10.0.0.0/8 a=2"
    derivation = OPS_SOLVERS["cidr_arith"](prompt)["derivation"]
    expected = OPS_SOLVERS["cidr_arith"](prompt)["answer"]
    assert declarative_certify(spec, prompt, derivation, expected) == certify_ops(
        "cidr_arith", prompt, derivation, expected
    )
    bad = derivation.replace("result: 8", "result: 9")
    assert declarative_certify(spec, prompt, bad, expected)["certified"] is False


def test_declarative_cidr_rejects_malicious_spec_and_binds_manifest():
    spec = cidr_arith_declarative_spec()
    for expr in (
        ["ip_network_info", ["literal", "x"]],
        ["ip_contains", ["literal", "x"]],
        ["ip_to_int"],
        ["sorted_kv_text", ["literal", {}]],
        ["eval", ["literal", "1+1"]],
    ):
        bad = copy.deepcopy(spec)
        bad["program"][1]["body"][0]["expr"] = expr
        assert validate_declarative_spec(bad)["valid"] is False
    bad_template = copy.deepcopy(spec)
    bad_template["program"][1]["body"][3]["derivation_template"] = "{0.__class__}"
    assert validate_declarative_spec(bad_template)["valid"] is False
    spec_sha = declarative_spec_digest(spec)
    cores = [
        "z8_ledger", "z4_kv_arith", "ast_boolean", "bbh_boolean",
        "gsm8k_arith", "unit_convert", "date_arith", "json_query",
        "py_ast_eval", "regex_extract", "sql_query", "cidr_arith",
    ]
    declared = new_control_program(
        program_id="cidr-declared", core_refs=cores, prereg_sha256="0" * 64,
        declarative_cores={
            "cidr_arith": {"spec": spec, "spec_sha256": spec_sha}
        },
    )
    assert declared.verify_integrity()["ok"] is True
    tampered = ControlProgramManifest.from_dict({
        **declared.to_dict(),
        "declarative_cores": {
            "cidr_arith": {"spec": spec, "spec_sha256": "0" * 64}
        },
    })
    assert tampered.verify_integrity()["checks"]["declarative_cores"] is False


def test_declarative_cidr_frozen_receipts_verify_offline():
    root = Path(__file__).resolve().parents[3]
    receipts = root / "artifacts/todo9/t9_31_declarative_cidr_expansion/receipts"
    valid = sorted((receipts / "valid").glob("*.json"))
    mutated = sorted((receipts / "mutated").glob("*.json"))
    assert len(valid) == 2
    assert len(mutated) == 7
    for path in valid:
        assert verify_standalone_receipt(path)["verified"] is True
    for path in mutated:
        with pytest.raises(ReceiptError):
            verify_standalone_receipt(path)


def test_declarative_sql_query_matches_incumbent_and_dual_path():
    spec = sql_query_declarative_spec()
    validation = validate_declarative_spec(spec)
    assert validation["valid"] is True
    assert validation["safe"] is True
    assert validation["no_eval_exec_import"] is True
    rows = '[{"id":1,"dept":"eng","score":90},{"id":2,"dept":"ops","score":70}]'
    prompts = [
        f"sql_query table=t\nrows: {rows}\nquery: SELECT id FROM t ORDER BY id ASC",
        f"sql_query table=t\nrows: {rows}\nquery: SELECT dept, COUNT(*) AS n FROM t GROUP BY dept ORDER BY dept ASC",
        f"sql_query table=t\nrows: {rows}\nquery: SELECT id, score FROM t WHERE score >= 80 ORDER BY score DESC",
        f"sql_query table=t\nrows: {rows}\nquery: SELECT SUM(score) AS total FROM t",
        "",
        "sql_query table=t",
        "sql_query table=t\nrows: notjson\nquery: SELECT id FROM t",
        "sql_query table=t\nrows: []\nquery: SELECT id FROM t",
        "sql_query table=t\nrows: [{\"1a\":1}]\nquery: SELECT * FROM t",
        f"sql_query table=t\nrows: {rows}\nquery: DROP TABLE t",
        f"sql_query table=t\nrows: {rows}\nquery: SELECT id FROM t; DROP TABLE t",
        f"sql_query table=t\nrows: {rows}\nquery: SELECT missing FROM t",
    ]
    for prompt in prompts:
        incumbent = OPS_SOLVERS["sql_query"](prompt)
        declarative = execute_declarative_core(spec, prompt)
        assert declarative == incumbent
        if incumbent["solved"]:
            dual = dual_answer("sql_query", prompt)
            assert dual["solved"] is True
            assert dual["answer"] == incumbent["answer"]
    prompt = f"sql_query table=t\nrows: {rows}\nquery: SELECT id FROM t ORDER BY id ASC"
    derivation = OPS_SOLVERS["sql_query"](prompt)["derivation"]
    expected = OPS_SOLVERS["sql_query"](prompt)["answer"]
    assert declarative_certify(spec, prompt, derivation, expected) == certify_ops(
        "sql_query", prompt, derivation, expected
    )
    bad = derivation.replace("answer: [[1],[2]]", "answer: [[9]]")
    assert declarative_certify(spec, prompt, bad, expected)["certified"] is False


def test_declarative_sql_rejects_malicious_spec_and_binds_manifest():
    spec = sql_query_declarative_spec()
    for expr in (
        ["sql_exec", ["literal", "t"], ["literal", "[]"], ["literal", "x"],
         ["literal", "extra"]],
        ["sql_exec", ["literal", "t"]],
        ["eval", ["literal", "1+1"]],
    ):
        bad = copy.deepcopy(spec)
        bad["program"][3]["body"][1]["expr"] = expr
        assert validate_declarative_spec(bad)["valid"] is False
    bad_template = copy.deepcopy(spec)
    bad_template["program"][3]["body"][4]["derivation_template"] = "{0.__class__}"
    assert validate_declarative_spec(bad_template)["valid"] is False
    bad_input = copy.deepcopy(spec)
    bad_input["input"]["empty_line_ok"] = "yes"
    assert validate_declarative_spec(bad_input)["valid"] is False
    spec_sha = declarative_spec_digest(spec)
    cores = [
        "z8_ledger", "z4_kv_arith", "ast_boolean", "bbh_boolean",
        "gsm8k_arith", "unit_convert", "date_arith", "json_query",
        "py_ast_eval", "regex_extract", "sql_query", "cidr_arith",
    ]
    declared = new_control_program(
        program_id="sql-declared", core_refs=cores, prereg_sha256="0" * 64,
        declarative_cores={
            "sql_query": {"spec": spec, "spec_sha256": spec_sha}
        },
    )
    assert declared.verify_integrity()["ok"] is True
    tampered = ControlProgramManifest.from_dict({
        **declared.to_dict(),
        "declarative_cores": {
            "sql_query": {"spec": spec, "spec_sha256": "0" * 64}
        },
    })
    assert tampered.verify_integrity()["checks"]["declarative_cores"] is False


def test_declarative_boolean_cores_match_incumbent_and_dual_path():
    import re

    def py_solve(core_id, prompt):
        if core_id == "ast_boolean":
            line = next(
                (ln.strip() for ln in prompt.splitlines()
                 if re.search(r"\b(True|False)\b", ln)
                 and re.search(r"\b(and|or|not)\b", ln)
                 and not ln.strip().lower().startswith("end with")),
                "",
            )
            res = solve_boolean_expression(f"Evaluate:\n{line}")
        else:
            res = solve_boolean_expression(prompt)
        if res["solved"]:
            return {
                "solved": True, "answer": res["answer"],
                "derivation": res["derivation"],
            }
        return {"solved": False, "reason": res["reason"]}

    specs = {
        "ast_boolean": ast_boolean_declarative_spec(),
        "bbh_boolean": bbh_boolean_declarative_spec(),
    }
    for spec in specs.values():
        validation = validate_declarative_spec(spec)
        assert validation["valid"] is True
        assert validation["safe"] is True
        assert validation["no_eval_exec_import"] is True
    ast_prompts = [
        "Evaluate the boolean expression step by step.\nTrue and False\n"
        "End with 'answer: True' or 'answer: False'.",
        "Evaluate the boolean expression step by step.\n"
        "not (True or False) and not False\n"
        "End with 'answer: True' or 'answer: False'.",
        "Evaluate the boolean expression step by step.\n"
        "not not not False or True\n"
        "End with 'answer: True' or 'answer: False'.",
        "Evaluate the boolean expression step by step.\nTrue and\n"
        "End with 'answer: True' or 'answer: False'.",
        "",
    ]
    bbh_prompts = [
        "True and False is",
        "False or not False or not not True is",
        "not (True or False) and True is",
        "True and is",
        "__import__('os') and True is",
        "",
    ]
    for core_id, prompts in (
        ("ast_boolean", ast_prompts), ("bbh_boolean", bbh_prompts)
    ):
        spec = specs[core_id]
        for prompt in prompts:
            incumbent = py_solve(core_id, prompt)
            declarative = execute_declarative_core(spec, prompt)
            assert declarative == incumbent
            if incumbent["solved"]:
                dual = dual_answer(core_id, prompt)
                assert dual["solved"] is True
                assert dual["answer"] == incumbent["answer"]
    prompt = "False or not False or not not True is"
    incumbent = py_solve("bbh_boolean", prompt)
    derivation = incumbent["derivation"]
    expected = incumbent["answer"]
    dec_cert = declarative_certify(
        specs["bbh_boolean"], prompt, derivation, expected
    )
    py_cert = certify_core("bbh_boolean", prompt, derivation, expected)
    assert dec_cert["certified"] is True
    assert py_cert["certified"] is True
    bad = derivation.replace("answer: True", "answer: False")
    assert declarative_certify(
        specs["bbh_boolean"], prompt, bad, expected
    )["certified"] is False
    assert certify_core("bbh_boolean", prompt, bad, expected)["certified"] is False
    invalid = derivation.replace(
        "expr: False or not False or not not True", "expr: True and"
    )
    assert declarative_certify(
        specs["bbh_boolean"], prompt, invalid, expected
    )["certified"] is False
    assert certify_core(
        "bbh_boolean", prompt, invalid, expected
    )["certified"] is False
    ast_prompt = ast_prompts[1]
    ast_incumbent = py_solve("ast_boolean", ast_prompt)
    assert declarative_certify(
        specs["ast_boolean"], ast_prompt,
        ast_incumbent["derivation"], ast_incumbent["answer"],
    )["certified"] is True
    assert certify_core(
        "ast_boolean", ast_prompt,
        ast_incumbent["derivation"], ast_incumbent["answer"],
    )["certified"] is True


def test_declarative_boolean_rejects_malicious_spec_and_binds_manifest():
    ast_spec = ast_boolean_declarative_spec()
    bbh_spec = bbh_boolean_declarative_spec()
    for spec in (ast_spec, bbh_spec):
        for expr in (
            ["safe_bool"],
            ["safe_bool", ["literal", "True"], ["literal", "False"]],
            ["eval", ["literal", "1+1"]],
        ):
            bad = copy.deepcopy(spec)
            bad["program"][4]["expr"] = expr
            assert validate_declarative_spec(bad)["valid"] is False
        bad_pattern = copy.deepcopy(spec)
        bad_pattern["program"][1]["patterns"] = ["("]
        assert validate_declarative_spec(bad_pattern)["valid"] is False
        bad_direction = copy.deepcopy(spec)
        bad_direction["program"][1]["direction"] = "middle"
        assert validate_declarative_spec(bad_direction)["valid"] is False
        bad_excludes = copy.deepcopy(spec)
        bad_excludes["program"][1]["exclude_prefixes"] = "answer"
        assert validate_declarative_spec(bad_excludes)["valid"] is False
        bad_template = copy.deepcopy(spec)
        bad_template["program"][7]["derivation_template"] = "{0.__class__}"
        assert validate_declarative_spec(bad_template)["valid"] is False
    ast_sha = declarative_spec_digest(ast_spec)
    bbh_sha = declarative_spec_digest(bbh_spec)
    cores = [
        "z8_ledger", "z4_kv_arith", "ast_boolean", "bbh_boolean",
        "gsm8k_arith", "unit_convert", "date_arith", "json_query",
        "py_ast_eval", "regex_extract", "sql_query", "cidr_arith",
    ]
    declared = new_control_program(
        program_id="boolean-declared", core_refs=cores,
        prereg_sha256="0" * 64,
        declarative_cores={
            "ast_boolean": {"spec": ast_spec, "spec_sha256": ast_sha},
            "bbh_boolean": {"spec": bbh_spec, "spec_sha256": bbh_sha},
        },
    )
    assert declared.verify_integrity()["ok"] is True
    tampered = ControlProgramManifest.from_dict({
        **declared.to_dict(),
        "declarative_cores": {
            "ast_boolean": {"spec": ast_spec, "spec_sha256": "0" * 64},
            "bbh_boolean": {"spec": bbh_spec, "spec_sha256": bbh_sha},
        },
    })
    assert tampered.verify_integrity()["checks"]["declarative_cores"] is False
    swapped = ControlProgramManifest.from_dict({
        **declared.to_dict(),
        "declarative_cores": {
            "ast_boolean": {"spec": bbh_spec, "spec_sha256": bbh_sha},
            "bbh_boolean": {"spec": bbh_spec, "spec_sha256": bbh_sha},
        },
    })
    assert swapped.verify_integrity()["checks"]["declarative_cores"] is False


def test_declarative_boolean_frozen_receipts_verify_offline():
    root = Path(__file__).resolve().parents[3]
    receipts = root / "artifacts/todo9/t9_34_declarative_boolean_expansion/receipts"
    valid = sorted((receipts / "valid").glob("*.json"))
    mutated = sorted((receipts / "mutated").glob("*.json"))
    assert len(valid) == 4
    assert len(mutated) == 14
    for path in valid:
        assert verify_standalone_receipt(path)["verified"] is True
    for path in mutated:
        with pytest.raises(ReceiptError):
            verify_standalone_receipt(path)


def test_declarative_calendar_core_matches_oracle_and_dual_path():
    from organforge.grounding.exact_calendar_core import certify, solve

    spec = calendar_arith_declarative_spec()
    validation = validate_declarative_spec(spec)
    assert validation["valid"] is True
    assert validation["safe"] is True
    assert validation["no_eval_exec_import"] is True
    prompts = [
        "calendar_arith op=weekday date=2026-12-26",
        "calendar_arith op=weekday date=2024-02-29",
        "calendar_arith op=month_days year=2024 month=2",
        "calendar_arith op=month_days year=1900 month=2",
        "calendar_arith op=add_business_days start=2026-12-24 days=3",
        "calendar_arith op=add_business_days start=2026-12-26 days=-1",
        "calendar_arith op=add_business_days start=2026-12-26 days=0",
        "calendar_arith op=next_weekday date=2026-12-26 weekday=Monday",
        "calendar_arith op=next_weekday date=2026-12-21 weekday=Monday",
        "calendar_arith op=nth_weekday year=2026 month=12 weekday=Monday n=3",
        "calendar_arith op=month_shift date=2026-01-31 months=1",
        "calendar_arith op=month_shift date=2024-02-29 months=12",
        "calendar_arith op=month_shift date=2026-03-31 months=-1",
        "calendar_arith op=recurrence start=2026-01-31 rule=monthly count=3",
        "calendar_arith op=recurrence start=2026-12-26 rule=weekly interval=2 count=3",
        "calendar_arith op=recurrence start=2026-02-28 rule=yearly count=2",
        "calendar_arith op=weekday date=bad",
        "calendar_arith op=month_days year=2026 month=13",
        "calendar_arith op=nth_weekday year=2026 month=12 weekday=Monday n=6",
        "calendar_arith op=month_shift date=2026-01-31 months=99999999",
        "calendar_arith op=recurrence start=2026-01-01 rule=hourly count=3",
        "calendar_arith op=unknown date=2026-01-01",
        "",
    ]
    for prompt in prompts:
        incumbent = solve(prompt)
        declarative = execute_declarative_core(spec, prompt)
        assert declarative == incumbent
        if incumbent["solved"]:
            dual = dual_answer("calendar_arith", prompt)
            assert dual["solved"] is True
            assert dual["answer"] == incumbent["answer"]
            assert certify(prompt, incumbent["derivation"],
                           incumbent["answer"])["certified"] is True
            assert declarative_certify(
                spec, prompt, incumbent["derivation"],
                incumbent["answer"],
            )["certified"] is True
    prompt = "calendar_arith op=recurrence start=2026-01-31 rule=monthly count=3"
    derivation = solve(prompt)["derivation"]
    expected = solve(prompt)["answer"]
    bad = derivation.replace("answer: ", "answer: X")
    assert declarative_certify(spec, prompt, bad, expected)["certified"] is False
    assert certify(prompt, bad, expected)["certified"] is False
    bad2 = derivation.replace("result: ", "result: X")
    assert declarative_certify(spec, prompt, bad2, expected)["certified"] is False


def test_declarative_calendar_rejects_malicious_spec_and_binds_manifest():
    spec = calendar_arith_declarative_spec()
    for expr in (
        ["date_weekday"],
        ["month_shift", ["literal", "x"]],
        ["nth_weekday", ["literal", "x"]],
        ["date_recurrence"],
        ["eval", ["literal", "1+1"]],
    ):
        bad = copy.deepcopy(spec)
        bad["program"][1]["body"][0]["expr"] = expr
        assert validate_declarative_spec(bad)["valid"] is False
    bad_template = copy.deepcopy(spec)
    bad_template["program"][1]["body"][3]["derivation_template"] = "{0.__class__}"
    assert validate_declarative_spec(bad_template)["valid"] is False
    spec_sha = declarative_spec_digest(spec)
    cores = list(CORE_SPECS)
    declared = new_control_program(
        program_id="calendar-declared", core_refs=cores,
        prereg_sha256="0" * 64,
        declarative_cores={
            "calendar_arith": {"spec": spec, "spec_sha256": spec_sha}
        },
    )
    assert declared.verify_integrity()["ok"] is True
    tampered = ControlProgramManifest.from_dict({
        **declared.to_dict(),
        "declarative_cores": {
            "calendar_arith": {"spec": spec, "spec_sha256": "0" * 64}
        },
    })
    assert tampered.verify_integrity()["checks"]["declarative_cores"] is False


def test_declarative_calendar_frozen_receipts_verify_offline():
    root = Path(__file__).resolve().parents[3]
    receipts = root / "artifacts/todo9/t9_35_declarative_calendar_core/receipts"
    valid = sorted((receipts / "valid").glob("*.json"))
    mutated = sorted((receipts / "mutated").glob("*.json"))
    assert len(valid) == 4
    assert len(mutated) == 14
    for path in valid:
        assert verify_standalone_receipt(path)["verified"] is True
    for path in mutated:
        with pytest.raises(ReceiptError):
            verify_standalone_receipt(path)


def test_declarative_sql_frozen_receipts_verify_offline():
    root = Path(__file__).resolve().parents[3]
    receipts = root / "artifacts/todo9/t9_32_declarative_sql_expansion/receipts"
    valid = sorted((receipts / "valid").glob("*.json"))
    mutated = sorted((receipts / "mutated").glob("*.json"))
    assert len(valid) == 2
    assert len(mutated) == 7
    for path in valid:
        assert verify_standalone_receipt(path)["verified"] is True
    for path in mutated:
        with pytest.raises(ReceiptError):
            verify_standalone_receipt(path)
