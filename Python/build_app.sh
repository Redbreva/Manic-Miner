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
  --add-data "$ROOT_DIR/Python/assets:assets" \
  --paths "$ROOT_DIR/Python" \
  --distpath "$ROOT_DIR" \
  --workpath /tmp/manic_miner_build \
  --specpath /tmp/manic_miner_build \
  "$ROOT_DIR/Python/main.py"

rm -rf "$ROOT_DIR/Manic Miner"
rm -rf "$ROOT_DIR/Manic Miner.app/Contents/Resources/assets/sprites_hires_archive"
rm -rf "$ROOT_DIR/Manic Miner.app/Contents/Frameworks/assets/sprites_hires_archive"
plutil -replace CFBundleShortVersionString -string "0.6.0" "$ROOT_DIR/Manic Miner.app/Contents/Info.plist" 2>/dev/null || true
plutil -replace CFBundleVersion -string "0.6.0" "$ROOT_DIR/Manic Miner.app/Contents/Info.plist" 2>/dev/null || true
xattr -cr "$ROOT_DIR/Manic Miner.app" 2>/dev/null || true
codesign --force --deep --sign - "$ROOT_DIR/Manic Miner.app" 2>/dev/null || true
echo "Built: $ROOT_DIR/Manic Miner.app"
