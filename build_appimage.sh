#!/usr/bin/env bash
# Genera release/Ploy-x86_64.AppImage
# Requisitos: python3 con PySide6 y PyInstaller instalados.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="${PYTHON:-python3}"
ARCH="${ARCH:-x86_64}"
BUILD_DIR="${BUILD_DIR:-$(mktemp -d)}"
APPDIR="$BUILD_DIR/AppDir"
DIST="$BUILD_DIR/dist"
OUT="$ROOT/release/Ploy-${ARCH}.AppImage"

if ! "$PYTHON" -c "import PySide6, PyInstaller" 2>/dev/null; then
    echo "Error: faltan PySide6 o PyInstaller para $PYTHON" >&2
    echo "Instálalos con: $PYTHON -m pip install PySide6 pyinstaller" >&2
    exit 1
fi

"$PYTHON" -m PyInstaller \
    --noconfirm --clean --windowed \
    --name ploy \
    --add-data "$ROOT/icons:icons" \
    --distpath "$DIST" \
    --workpath "$BUILD_DIR/build" \
    --specpath "$BUILD_DIR/spec" \
    "$ROOT/ploy.py"

mkdir -p "$APPDIR/usr/bin" \
         "$APPDIR/usr/share/applications" \
         "$APPDIR/usr/share/icons/hicolor/512x512/apps"
cp -r "$DIST/ploy/." "$APPDIR/usr/bin/"

cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/bin/ploy" "$@"
EOF
chmod +x "$APPDIR/AppRun"

cat > "$APPDIR/ploy.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Ploy
Comment=Reproductor de audio y video
Exec=ploy %F
Icon=ploy
Terminal=false
Categories=AudioVideo;Player;
StartupWMClass=ploy
EOF
cp "$APPDIR/ploy.desktop" "$APPDIR/usr/share/applications/ploy.desktop"
cp "$ROOT/icons/logo.png" "$APPDIR/ploy.png"
cp "$ROOT/icons/logo.png" "$APPDIR/.DirIcon"
cp "$ROOT/icons/logo.png" "$APPDIR/usr/share/icons/hicolor/512x512/apps/ploy.png"

APPIMAGETOOL="${APPIMAGETOOL:-}"
if [ -z "$APPIMAGETOOL" ]; then
    APPIMAGETOOL="$BUILD_DIR/appimagetool"
    curl -fsSL -o "$APPIMAGETOOL" \
        "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${ARCH}.AppImage"
    chmod +x "$APPIMAGETOOL"
fi

mkdir -p "$ROOT/release"
cd "$BUILD_DIR"
ARCH="$ARCH" "$APPIMAGETOOL" "$APPDIR" "$OUT"
echo "AppImage creado en: $OUT"
