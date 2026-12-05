#!/bin/zsh
# Builds the two v1 downloads from a git tag, outside iCloud Drive:
#   ~/Developer/Builds/Manic-Miner/dist/Manic-Miner-v<version>-Python-macOS-arm64.zip  (Manic Miner.app, PyInstaller)
#   ~/Developer/Builds/Manic-Miner/dist/Manic-Miner-v<version>-Rust-macOS-arm64.zip    (Manic Miner (Rust).app)
#   ~/Developer/Builds/Manic-Miner/dist/SHA256SUMS-v<version>.txt
# Usage: packaging/package_v1.sh 1.0 [tag]   (tag defaults to v<version>)
# Needs the repo's .venv (pygame-ce, numpy, PyInstaller) and Rust with the crates already fetched.
# MANIC_MINER_BUILD_DIR=<dir> to build somewhere else.
set -euo pipefail

cd "$(dirname "$0")/.."
ROOT="$PWD"
VERSION="${1:?usage: package_v1.sh VERSION [TAG]}"
TAG="${2:-v$VERSION}"
PY="Manic-Miner-v${VERSION}-Python-macOS-arm64"
RS="Manic-Miner-v${VERSION}-Rust-macOS-arm64"
BUILD_DIR="${MANIC_MINER_BUILD_DIR:-$HOME/Developer/Builds/Manic-Miner}"
DIST="$BUILD_DIR/dist"

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
SRC="$WORK/src"
mkdir -p "$SRC"
git archive --format=tar "$TAG" | tar -x -C "$SRC"

sign() {
    xattr -cr "$1"
    codesign --force --deep -s - "$1"
    codesign --verify --deep --strict "$1"
}

# --- Python: a standalone Manic Miner.app made by PyInstaller --------------------
mkdir -p "$WORK/$PY"
PYINSTALLER_CONFIG_DIR="$BUILD_DIR/pyinstaller-cfg" "$ROOT/.venv/bin/python" -m PyInstaller \
    --noconfirm --windowed --onedir --log-level WARN \
    --name "Manic Miner" \
    --icon "$SRC/Python/assets/manic_miner.icns" \
    --add-data "$SRC/Python/assets:assets" \
    --paths "$SRC/Python" \
    --distpath "$WORK/pyi-dist" --workpath "$BUILD_DIR/pyi-work" --specpath "$BUILD_DIR/pyi-work" \
    "$SRC/Python/main.py"
PYAPP="$WORK/$PY/Manic Miner.app"
ditto "$WORK/pyi-dist/Manic Miner.app" "$PYAPP"
rm -rf "$PYAPP/Contents/Resources/assets/sprites_hires_archive" "$PYAPP/Contents/Frameworks/assets/sprites_hires_archive"
plutil -replace CFBundleShortVersionString -string "$VERSION" "$PYAPP/Contents/Info.plist"
plutil -replace CFBundleVersion -string "$VERSION" "$PYAPP/Contents/Info.plist"
sign "$PYAPP"

# --- Rust: Manic Miner (Rust).app, with the sprites in its Resources --------------
(cd "$SRC/Rust" && CARGO_TARGET_DIR="$BUILD_DIR/rust-target" cargo build --release --offline --quiet)
RSAPP="$WORK/$RS/Manic Miner (Rust).app"
mkdir -p "$RSAPP/Contents/MacOS" "$RSAPP/Contents/Resources"
cp "$BUILD_DIR/rust-target/release/manic_miner" "$RSAPP/Contents/MacOS/"
cp "$SRC/Python/assets/manic_miner.icns" "$RSAPP/Contents/Resources/"
cp -R "$SRC/Python/assets" "$RSAPP/Contents/Resources/assets"
rm -rf "$RSAPP/Contents/Resources/assets/sprites_hires_archive"
sed -n '/<?xml/,/<\/plist>/p' "$SRC/Rust/build_app.sh" \
    | sed "s#<string>0.6.0</string>#<string>${VERSION}</string>#" > "$RSAPP/Contents/Info.plist"
sign "$RSAPP"

# --- Zip --------------------------------------------------------------------------
mkdir -p "$DIST"
rm -f "$DIST/$PY.zip" "$DIST/$RS.zip" "$DIST/SHA256SUMS-v${VERSION}.txt"
(cd "$WORK" && ditto -c -k --norsrc --noextattr --keepParent "$PY" "$DIST/$PY.zip")
(cd "$WORK" && ditto -c -k --norsrc --noextattr --keepParent "$RS" "$DIST/$RS.zip")
(cd "$DIST" && shasum -a 256 "$PY.zip" "$RS.zip" > "SHA256SUMS-v${VERSION}.txt")
ls -l "$DIST"
cat "$DIST/SHA256SUMS-v${VERSION}.txt"
