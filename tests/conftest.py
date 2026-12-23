"""Skip integration tests unless ORGANFORGE_INTEGRATION is set."""

import pytest


def pytest_addoption(parser):
    parser.addoption(
        "--integration",
        action="store_true",
        default=False,
        help="run integration tests (requires real models/GPU/network)",
    )


def pytest_collection_modifyitems(config, items):
    if config.getoption("--integration"):
        return
    skip_integration = pytest.mark.skip(
        reason="integration test (use --integration to run; requires real GGUF + llama-cpp-python)"
    )
    for item in items:
        if "integration" in item.keywords:
            item.add_marker(skip_integration)
