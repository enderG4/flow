#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
VENV="${VENV:-$ROOT/.venv}"
PYINSTALLER="$VENV/bin/pyinstaller"
PIP="$VENV/bin/pip"

if [ ! -x "$VENV/bin/python" ]; then
  echo "Create the venv first: python3 -m venv --system-site-packages .venv" >&2
  exit 1
fi
if [ ! -d "$ROOT/.tessdata" ]; then
  echo "Missing .tessdata (download eng.traineddata into .tessdata/)" >&2
  exit 1
fi

"$PIP" install --upgrade pyinstaller

rm -rf build/pyinstaller build/appdir
"$PYINSTALLER" --noconfirm --clean \
  --distpath build/pyinstaller \
  --workpath build/pyinstaller-work \
  packaging/flow.spec

APPDIR="$ROOT/build/flow.AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/flow" "$APPDIR/usr/share/icons/hicolor/scalable/apps"
cp "$ROOT/build/pyinstaller/flow" "$APPDIR/usr/bin/flow"
chmod +x "$APPDIR/usr/bin/flow"
cp -r "$ROOT/.tessdata" "$APPDIR/usr/share/flow/.tessdata"
cp packaging/AppRun "$APPDIR/AppRun"
chmod +x "$APPDIR/AppRun"
cp packaging/flow.desktop "$APPDIR/flow.desktop"
cp packaging/flow.svg "$APPDIR/flow.svg"
cp packaging/flow.svg "$APPDIR/usr/share/icons/hicolor/scalable/apps/flow.svg"
ln -sf flow.svg "$APPDIR/.DirIcon"

TOOL="$ROOT/build/appimagetool-x86_64.AppImage"
if [ ! -x "$TOOL" ]; then
  curl -L -o "$TOOL" \
    "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"
  chmod +x "$TOOL"
fi

OUT="$ROOT/build/flow-x86_64.AppImage"
ARCH=x86_64 "$TOOL" --appimage-extract-and-run "$APPDIR" "$OUT" 2>/dev/null \
  || ARCH=x86_64 "$TOOL" "$APPDIR" "$OUT"
echo "Built $OUT"
