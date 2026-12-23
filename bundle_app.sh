#!/bin/zsh
# Builds "Manic Miner.app" (Swift) outside iCloud Drive, in
#   ~/Developer/Builds/Manic-Miner/Manic Miner.app   (MANIC_MINER_BUILD_DIR=<dir> to change it)
# with SwiftPM's build folder beside it. Nothing is built in the repo: iCloud
# tags files with extended attributes that codesign refuses, and it makes
# conflict copies ("Manic Miner 2.app") when a build replaces files it is syncing.
set -euo pipefail

cd "$(dirname "$0")"
BUILD_DIR="${MANIC_MINER_BUILD_DIR:-$HOME/Developer/Builds/Manic-Miner}"
mkdir -p "$BUILD_DIR"

BUILD_FLAGS=(${=SWIFT_BUILD_FLAGS:-} --scratch-path "$BUILD_DIR/.build")
swift build -c release "${BUILD_FLAGS[@]}"

BIN_DIR="$(swift build -c release --show-bin-path "${BUILD_FLAGS[@]}")"
BIN_PATH="$BIN_DIR/ManicMinerApp"

if [[ ! -x "$BIN_PATH" ]]; then
    echo "Release binary not found at $BIN_PATH" >&2
    exit 1
fi

APP_NAME="Manic Miner.app"
VERSION="2.2.0"
BUILD_NUM="3"

WORK="$(mktemp -d)"
APP="$WORK/$APP_NAME"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"

cp "$BIN_PATH" "$APP/Contents/MacOS/ManicMinerApp"
chmod +x "$APP/Contents/MacOS/ManicMinerApp"

# The icon is the v1.0 one (assets/AppIcon.icns); the game data and art go in Resources.
cp "Original_Source/ManicMiner.bin" "$APP/Contents/Resources/ManicMiner.bin"
mkdir -p "$APP/Contents/Resources/assets"
ditto --norsrc --noextattr assets/sprites_hires "$APP/Contents/Resources/assets/sprites_hires"
ditto --norsrc --noextattr assets/sprites_lores "$APP/Contents/Resources/assets/sprites_lores"
cp "assets/AppIcon.icns" "$APP/Contents/Resources/AppIcon.icns"

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleExecutable</key>
    <string>ManicMinerApp</string>
    <key>CFBundleIconFile</key>
    <string>AppIcon</string>
    <key>CFBundleIdentifier</key>
    <string>uk.co.redbreva.manicminer</string>
    <key>CFBundleDisplayName</key>
    <string>Manic Miner</string>
    <key>CFBundleName</key>
    <string>Manic Miner</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>${VERSION}</string>
    <key>CFBundleVersion</key>
    <string>${BUILD_NUM}</string>
    <key>LSMinimumSystemVersion</key>
    <string>14.0</string>
    <key>LSApplicationCategoryType</key>
    <string>public.app-category.arcade-games</string>
    <key>NSHighResolutionCapable</key>
    <true/>
    <key>NSHumanReadableCopyright</key>
    <string>Guide Miner Willy through 20 subterranean caverns before the air runs out in Matthew Smith's 1983 classic.</string>
</dict>
</plist>
PLIST

printf 'APPL????' > "$APP/Contents/PkgInfo"
xattr -cr "$APP"
codesign --force --deep -s - "$APP"
codesign --verify --deep --strict "$APP"

rm -rf "$BUILD_DIR/$APP_NAME"
ditto --norsrc --noextattr "$APP" "$BUILD_DIR/$APP_NAME"
rm -rf "$WORK"

echo "Built $BUILD_DIR/$APP_NAME"
