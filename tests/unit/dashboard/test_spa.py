"""M6-5 acceptance: SPA bundles all 5 workspaces + morning report."""

from __future__ import annotations

from pathlib import Path

SPA = Path(__file__).resolve().parents[3] / "organforge" / "dashboard" / "spa" / "index.html"


def test_spa_exists():
    assert SPA.is_file(), f"SPA not found at {SPA}"


def test_spa_has_five_workspaces():
    html = SPA.read_text(encoding="utf-8")
    for ws in ("Models", "Skills / Train", "Infer / Chat", "Evidence / Verify",
               "System / PulseFlow"):
        assert ws in html, f"workspace {ws!r} missing from SPA"


def test_spa_has_morning_report():
    html = SPA.read_text(encoding="utf-8")
    assert "Morning report" in html or "morning_report" in html


def test_spa_has_one_click_verify():
    html = SPA.read_text(encoding="utf-8")
    assert "verify" in html.lower()
    assert "One-click verify" in html
