#!/usr/bin/env bash
set -euo pipefail

APP_NAME="TickNeo"
APP_VERSION="2.3.0"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJ_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$PROJ_DIR"

ARCH="$(uname -m)"
if [[ "$ARCH" == "arm64" ]]; then
  ARCH_LABEL="AppleSilicon"
else
  ARCH_LABEL="Intel"
fi

echo "=== Building $APP_NAME v$APP_VERSION for macOS ($ARCH_LABEL / $ARCH) ==="

# 1. Generate macOS .icns icon from icon-512.png
echo "[1/4] Generating macOS .icns icon..."
mkdir -p assets
ICONSET="/tmp/${APP_NAME}.iconset"
rm -rf "$ICONSET"
mkdir -p "$ICONSET"
SRC_IMG="icon-512.png"
if [[ ! -f "$SRC_IMG" ]]; then
  SRC_IMG="web_pwa/icon-512.png"
fi
sips -s format png "$SRC_IMG" --out "/tmp/${APP_NAME}_base.png" >/dev/null
for sz in 16 32 64 128 256 512; do
  sips -z $sz $sz "/tmp/${APP_NAME}_base.png" --out "$ICONSET/icon_${sz}x${sz}.png" >/dev/null
  sz2=$((sz * 2))
  sips -z $sz2 $sz2 "/tmp/${APP_NAME}_base.png" --out "$ICONSET/icon_${sz}x${sz}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "assets/${APP_NAME}.icns"
rm -rf "$ICONSET" "/tmp/${APP_NAME}_base.png"

# 2. Setup Python venv & install dependencies
echo "[2/4] Preparing Python environment..."
PYTHON_BIN="${PYTHON_BIN:-python3}"
"$PYTHON_BIN" -m venv .venv_mac
source .venv_mac/bin/activate
pip install --upgrade pip >/dev/null
pip install -r requirements-macos.txt

# 3. Build TickNeo.app via PyInstaller
echo "[3/4] Building ${APP_NAME}.app via PyInstaller..."
rm -rf build_mac dist_mac "${APP_NAME}.spec"
pyinstaller --noconfirm --clean --onedir --windowed \
  --name "$APP_NAME" \
  --icon "assets/${APP_NAME}.icns" \
  --osx-bundle-identifier "com.neoc.tickneo" \
  --distpath "dist_mac" \
  --workpath "build_mac" \
  --add-data "app/static:app/static" \
  --collect-all "webview" \
  --hidden-import "uvicorn.logging" \
  --hidden-import "uvicorn.loops" \
  --hidden-import "uvicorn.loops.auto" \
  --hidden-import "uvicorn.protocols" \
  --hidden-import "uvicorn.protocols.http" \
  --hidden-import "uvicorn.protocols.http.auto" \
  --hidden-import "uvicorn.protocols.websockets" \
  --hidden-import "uvicorn.protocols.websockets.auto" \
  --hidden-import "uvicorn.lifespan" \
  --hidden-import "uvicorn.lifespan.on" \
  --hidden-import "PIL" \
  --hidden-import "PIL.Image" \
  --hidden-import "PIL.ImageDraw" \
  --hidden-import "PIL.ImageFont" \
  --hidden-import "PIL.ImageTk" \
  "app/main.py"

# 4. Package drag-and-drop .dmg installer
echo "[4/4] Creating .dmg installer..."
mkdir -p release
DMG_STAGE="/tmp/${APP_NAME}_dmg_stage"
rm -rf "$DMG_STAGE"
mkdir -p "$DMG_STAGE"
cp -R "dist_mac/${APP_NAME}.app" "$DMG_STAGE/"
ln -s /Applications "$DMG_STAGE/Applications"

DMG_OUT="release/${APP_NAME}_v${APP_VERSION}_macOS_${ARCH_LABEL}.dmg"
rm -f "$DMG_OUT"
hdiutil create \
  -volname "${APP_NAME} v${APP_VERSION}" \
  -srcfolder "$DMG_STAGE" \
  -ov -format UDZO \
  "$DMG_OUT"

rm -rf "$DMG_STAGE" build_mac dist_mac "${APP_NAME}.spec"

echo "=== DONE! ==="
ls -lh "$DMG_OUT"
shasum -a 256 "$DMG_OUT"
