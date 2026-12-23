#!/usr/bin/env sh
# One-click installer for OrganForge (README §19, §21; TODO M7-3).
#
# Creates a venv, installs organforge from this tree, smoke-tests the CLI,
# and seals + verifies the README §19 finish-line artifact with
# `organforge verify` (offline, CPU, stdlib only).
#
# Usage: sh install/organforge-install.sh [venv_dir]
set -eu

REPO_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
VENV_DIR="${1:-$REPO_DIR/.venv}"

command -v python3 >/dev/null 2>&1 || {
  echo "error: python3 is required" >&2
  exit 1
}

echo "[organforge-install] creating venv at $VENV_DIR"
python3 -m venv "$VENV_DIR"

# shellcheck disable=SC1091
. "$VENV_DIR/bin/activate"

cd "$REPO_DIR"
echo "[organforge-install] installing organforge"
pip install --upgrade pip >/dev/null 2>&1 || true
pip install "$REPO_DIR"

echo "[organforge-install] smoke test: organforge --help"
organforge --help >/dev/null

echo "[organforge-install] sealing + verifying finish-line artifact"
python tools/seal_finish_line.py --out /tmp/opencode-of-finish-line.db
organforge verify /tmp/opencode-of-finish-line.db

echo "[organforge-install] done: $VENV_DIR/bin/organforge verify seals"
