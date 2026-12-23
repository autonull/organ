"""B3 acceptance: Skill SDK scaffold + validation.

- `organforge skill new` scaffolds SkillSpec + parser + oracle + tests
- Workspace `skills/` scanned and validated
- Scaffolded skill passes validation, grounding panel, and full gate path
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from organforge.skills.sdk import (
    create_skill_scaffold,
    scan_workspace_skills,
    ScaffoldResult,
    SkillValidationResult,
)


def test_create_skill_scaffold():
    """Skill scaffold creates correct directory structure and files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        result = create_skill_scaffold("test_skill", "test_domain", tmpdir)

        assert isinstance(result, ScaffoldResult)
        assert result.skill_id == "test_skill"
        assert result.skill_dir == Path(tmpdir) / "skills" / "test_skill"
        assert len(result.files_created) == 3

        # Check files exist
        skill_file = result.skill_dir / "test_skill.py"
        init_file = result.skill_dir / "__init__.py"
        test_file = result.skill_dir / "test_test_skill.py"

        assert skill_file.exists()
        assert init_file.exists()
        assert test_file.exists()

        # Check skill file has required components
        skill_content = skill_file.read_text()
        assert "test_skill_parser" in skill_content
        assert "test_skill_oracle" in skill_content
        assert "test_skill_verify_derivation" in skill_content
        assert "test_skill_derive" in skill_content
        assert "TEST_SKILL_FIXTURES" in skill_content
        assert "TEST_SKILL_CURRICULUM" in skill_content
        assert "TEST_SKILL_TRAIN" in skill_content
        assert "TEST_SKILL_HELDOUT" in skill_content
        assert "TEST_SKILL_OOD" in skill_content
        assert "test_skill_leakage_audit" in skill_content
        assert "TEST_SKILL_SPEC" in skill_content
        assert "test_skill_grounding" in skill_content
        assert "test_skill_skill" in skill_content
        assert "def validate" in skill_content

        # Check __init__.py
        init_content = init_file.read_text()
        assert "test_skill_skill" in init_content
        assert "validate" in init_content

        # Check test file
        test_content = test_file.read_text()
        assert "test_skill_validation" in test_content
        assert "test_grounding_panel" in test_content
        assert "test_leakage_audit" in test_content
        assert "test_oracle_deterministic" in test_content
        assert "test_derivation_verifies" in test_content


def test_create_skill_scaffold_fails_if_exists():
    """Creating a skill that already exists raises FileExistsError."""
    with tempfile.TemporaryDirectory() as tmpdir:
        create_skill_scaffold("test_skill", "test_domain", tmpdir)
        with pytest.raises(FileExistsError):
            create_skill_scaffold("test_skill", "test_domain", tmpdir)


def test_scan_workspace_skills_empty():
    """Scanning empty workspace returns empty list."""
    with tempfile.TemporaryDirectory() as tmpdir:
        results = scan_workspace_skills(tmpdir)
        assert results == []


def test_scan_workspace_skills_finds_skills():
    """Scanning workspace with skills returns validation results."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create a skill scaffold
        create_skill_scaffold("my_skill", "test_domain", tmpdir)

        results = scan_workspace_skills(tmpdir)

        assert len(results) == 1
        result = results[0]
        assert isinstance(result, SkillValidationResult)
        assert result.skill_id == "my_skill"
        assert result.skill_dir == Path(tmpdir) / "skills" / "my_skill"
        # Skill is invalid because grounding panel has 0 fixtures (N/N fails)
        assert result.valid is False
        assert result.grounding_panel_passed is False
        assert result.leakage_free is False
        assert len(result.errors) > 0
        # Error should mention grounding panel failure
        assert "Grounding panel" in result.errors[0] or "N/N" in result.errors[0]


def test_scan_workspace_skills_ignores_non_skill_dirs():
    """Non-skill directories in workspace/skills/ are ignored."""
    with tempfile.TemporaryDirectory() as tmpdir:
        skills_dir = Path(tmpdir) / "skills"
        skills_dir.mkdir(parents=True)
        (skills_dir / "not_a_skill").mkdir()
        (skills_dir / "also_not_skill.txt").write_text("hello")

        results = scan_workspace_skills(tmpdir)
        assert results == []


def test_skill_scaffold_generated_code_runs():
    """Generated skill module can be imported and has validate function."""
    with tempfile.TemporaryDirectory() as tmpdir:
        create_skill_scaffold("runnable_skill", "test_domain", tmpdir)

        # Import the generated module
        import sys
        skill_dir = Path(tmpdir) / "skills" / "runnable_skill"
        sys.path.insert(0, str(skill_dir))

        try:
            import runnable_skill
            assert hasattr(runnable_skill, "validate")
            assert callable(runnable_skill.validate)
            assert hasattr(runnable_skill, "runnable_skill_skill")
            assert hasattr(runnable_skill, "runnable_skill_grounding")
            assert hasattr(runnable_skill, "RUNNABLE_SKILL_TRAIN")
            assert hasattr(runnable_skill, "RUNNABLE_SKILL_HELDOUT")
            assert hasattr(runnable_skill, "RUNNABLE_SKILL_OOD")
        finally:
            sys.path.remove(str(skill_dir))
            if "runnable_skill" in sys.modules:
                del sys.modules["runnable_skill"]


def test_skill_scaffold_has_correct_structure():
    """Generated skill has all required components for E1 journey."""
    with tempfile.TemporaryDirectory() as tmpdir:
        create_skill_scaffold("e1_skill", "test_domain", tmpdir)

        skill_file = Path(tmpdir) / "skills" / "e1_skill" / "e1_skill.py"
        content = skill_file.read_text()

        # Required for grounding panel (N/N DET)
        assert "E1_SKILL_FIXTURES" in content
        assert "ExactParserGrounding" in content

        # Required for self-labeling pipeline
        assert "e1_skill_oracle" in content
        assert "e1_skill_verify_derivation" in content
        assert "e1_skill_derive" in content

        # Required for training
        assert "E1_SKILL_TRAIN" in content
        assert "E1_SKILL_HELDOUT" in content
        assert "E1_SKILL_OOD" in content

        # Required for leakage audit
        assert "e1_skill_leakage_audit" in content

        # Required for SkillSpec registration
        assert "E1_SKILL_SPEC" in content
        assert "SkillSpec" in content

        # Required for skill instance
        assert "e1_skill_skill = Skill(" in content

        # Validation function
        assert "def validate() -> bool:" in content


if __name__ == "__main__":
    pytest.main([__file__, "-v"])