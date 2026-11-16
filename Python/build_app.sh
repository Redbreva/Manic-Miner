#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

PYINSTALLER_CONFIG_DIR="${PYINSTALLER_CONFIG_DIR:-/tmp/pyinstaller_cfg}" \
  .venv/bin/pyinstaller \
  --noconfirm \
  --windowed \
  --onedir \
  --name "Manic Miner" \
  --icon "$ROOT_DIR/Python/assets/manic_miner.icns" \
  --add-data "$ROOT_DIR/Python/assets/manic_miner.png:assets" \
  --paths "$ROOT_DIR/Python" \
  --distpath "$ROOT_DIR" \
  --workpath /tmp/manic_miner_build \
  --specpath /tmp/manic_miner_build \
  "$ROOT_DIR/Python/main.py"

rm -rf "$ROOT_DIR/Manic Miner"
xattr -cr "$ROOT_DIR/Manic Miner.app"
codesign --force --deep --sign - "$ROOT_DIR/Manic Miner.app"
echo "Built: $ROOT_DIR/Manic Miner.app"
