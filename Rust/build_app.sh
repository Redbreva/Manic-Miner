#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
RUST_DIR="$ROOT_DIR/Rust"
APP_NAME="Manic Miner (Rust).app"
APP_DIR="$ROOT_DIR/$APP_NAME"

cd "$RUST_DIR"
cargo build --release

rm -rf "$APP_DIR"
mkdir -p "$APP_DIR/Contents/MacOS" "$APP_DIR/Contents/Resources"

cp "$RUST_DIR/target/release/manic_miner" "$APP_DIR/Contents/MacOS/manic_miner"
cp "$ROOT_DIR/Python/assets/manic_miner.icns" "$APP_DIR/Contents/Resources/manic_miner.icns"
cp -R "$ROOT_DIR/Python/assets" "$APP_DIR/Contents/Resources/assets"
rm -rf "$APP_DIR/Contents/Resources/assets/sprites_hires_archive"

cat > "$APP_DIR/Contents/Info.plist" << 'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDisplayName</key>
    <string>Manic Miner (Rust)</string>
    <key>CFBundleExecutable</key>
    <string>manic_miner</string>
    <key>CFBundleIconFile</key>
    <string>manic_miner.icns</string>
    <key>CFBundleIdentifier</key>
    <string>uk.co.redbreva.manicminer.rust</string>
    <key>CFBundleInfoDictionaryVersion</key>
    <string>6.0</string>
    <key>CFBundleName</key>
    <string>Manic Miner (Rust)</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>0.6.0</string>
    <key>NSHighResolutionCapable</key>
    <true/>
</dict>
</plist>
EOF

xattr -cr "$APP_DIR" 2>/dev/null || true
codesign --force --deep --sign - "$APP_DIR" 2>/dev/null || true
echo "Built: $APP_DIR"
