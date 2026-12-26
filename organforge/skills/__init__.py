"""Builtin certified skills + Skill SDK (TODO2 P3-1, B3).

Re-exports the builtin skill registry: three certified skills with
SkillSpec, ExactParserGrounding, independent oracle, stdlib derivation
verifier, curriculum levels, train / held-out / OOD splits, and a leakage
audit. Pure stdlib — no model, no network at import.

Skill SDK: `organforge skill new|validate|list` for third-party skills.
"""

from organforge.skills.builtin import (  # noqa: F401
    BUILTIN_SKILLS,
    Skill,
    get_skill,
    list_skills,
    ledger_skill,
    kv_arith_skill,
    tool_args_skill,
)
from organforge.skills.hf_exact_core import (  # noqa: F401
    EXACT_CORE_SKILLS,
    get_hf_exact_core_skill,
)
from organforge.skills.sdk import (  # noqa: F401
    create_skill_scaffold,
    scan_workspace_skills,
    ScaffoldResult,
    SkillValidationResult,
)

__all__ = [
    "Skill",
    "BUILTIN_SKILLS",
    "get_skill",
    "list_skills",
    "EXACT_CORE_SKILLS",
    "get_hf_exact_core_skill",
    "ledger_skill",
    "kv_arith_skill",
    "tool_args_skill",
    "create_skill_scaffold",
    "scan_workspace_skills",
    "ScaffoldResult",
    "SkillValidationResult",
]
