#!/usr/bin/env bash
# Genera en release/:
#   - Ploy-x86_64.AppImage
#   - ploy_<version>_amd64.deb
#   - ploy-<version>-1.x86_64.rpm
# Requisitos: python3 con PySide6 y PyInstaller; curl; ar/tar para comprimir.
# Opcionales: APPIMAGETOOL y NFPM apuntando a binarios ya descargados.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PYTHON="${PYTHON:-python3}"
ARCH="${ARCH:-x86_64}"
VERSION="${VERSION:-1.0.1}"
BUILD_DIR="${BUILD_DIR:-$(mktemp -d)}"
DIST="$BUILD_DIR/dist"
STAGE="$BUILD_DIR/stage"
mkdir -p "$BUILD_DIR" "$ROOT/release"

if ! "$PYTHON" -c "import PySide6, PyInstaller" 2>/dev/null; then
    echo "Error: faltan PySide6 o PyInstaller para $PYTHON" >&2
    echo "Instálalos con: $PYTHON -m pip install PySide6 pyinstaller" >&2
    exit 1
fi

# ── Binario con PyInstaller ──────────────────────────────────────────
"$PYTHON" -m PyInstaller \
    --noconfirm --clean --windowed \
    --name ploy \
    --add-data "$ROOT/icons:icons" \
    --distpath "$DIST" \
    --workpath "$BUILD_DIR/build" \
    --specpath "$BUILD_DIR/spec" \
    "$ROOT/ploy.py"

# ── AppImage ─────────────────────────────────────────────────────────
APPDIR="$BUILD_DIR/AppDir"
rm -rf "$APPDIR"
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
(cd "$BUILD_DIR" && ARCH="$ARCH" APPIMAGE_EXTRACT_AND_RUN=1 "$APPIMAGETOOL" "$APPDIR" "$ROOT/release/Ploy-${ARCH}.AppImage")

# ── Paquetes .deb y .rpm ─────────────────────────────────────────────
rm -rf "$STAGE"
mkdir -p "$STAGE/usr/lib/ploy" \
         "$STAGE/usr/bin" \
         "$STAGE/usr/share/applications" \
         "$STAGE/usr/share/icons/hicolor/512x512/apps"
cp -r "$DIST/ploy/." "$STAGE/usr/lib/ploy/"

cat > "$STAGE/usr/bin/ploy" <<'EOF'
#!/bin/sh
export PLOY_SYSTEM_INSTALL=1
exec /usr/lib/ploy/ploy "$@"
EOF
chmod 755 "$STAGE/usr/bin/ploy"
cp "$APPDIR/ploy.desktop" "$STAGE/usr/share/applications/ploy.desktop"
chmod 644 "$STAGE/usr/share/applications/ploy.desktop"
cp "$ROOT/icons/logo.png" "$STAGE/usr/share/icons/hicolor/512x512/apps/ploy.png"
chmod 644 "$STAGE/usr/share/icons/hicolor/512x512/apps/ploy.png"

NFPM="${NFPM:-}"
if [ -z "$NFPM" ]; then
    NFPM="$BUILD_DIR/nfpm"
    curl -fsSL -o "$BUILD_DIR/nfpm.tar.gz" \
        "https://github.com/goreleaser/nfpm/releases/download/v2.43.0/nfpm_2.43.0_Linux_x86_64.tar.gz"
    tar -xzf "$BUILD_DIR/nfpm.tar.gz" -C "$BUILD_DIR" nfpm
    chmod +x "$NFPM"
fi

cat > "$BUILD_DIR/nfpm.yaml" <<EOF
name: ploy
arch: amd64
platform: linux
version: "${VERSION}"
release: "1"
section: sound
priority: optional
maintainer: "Roy Quintanar <rodrigoqyt@gmail.com>"
description: "Reproductor de audio y video"
homepage: "https://github.com/perseoq/ploy"
license: "GPL-3.0-or-later"
contents:
  - src: "$STAGE/usr/lib/ploy"
    dst: /usr/lib/ploy
  - src: "$STAGE/usr/bin/ploy"
    dst: /usr/bin/ploy
    file_info:
      mode: 0755
  - src: "$STAGE/usr/share/applications/ploy.desktop"
    dst: /usr/share/applications/ploy.desktop
  - src: "$STAGE/usr/share/icons/hicolor/512x512/apps/ploy.png"
    dst: /usr/share/icons/hicolor/512x512/apps/ploy.png
overrides:
  deb:
    depends:
      - libc6
      - libstdc++6
      - libgcc-s1
      - libgl1
      - libegl1
      - libxkbcommon0
      - libxkbcommon-x11-0
      - libfontconfig1
      - libfreetype6
      - libdbus-1-3
      - libglib2.0-0
      - libx11-6
      - libxcb1
      - libxcb-cursor0
      - libxcb-icccm4
      - libxcb-image0
      - libxcb-keysyms1
      - libxcb-randr0
      - libxcb-render-util0
      - libxcb-shape0
      - libxext6
      - libxrender1
      - libxi6
      - libsm6
      - libice6
      - libpulse0
  rpm:
    depends:
      - glibc
      - libstdc++
      - libgcc
      - mesa-libGL
      - libglvnd-egl
      - libxkbcommon
      - libxkbcommon-x11
      - fontconfig
      - freetype
      - dbus-libs
      - glib2
      - libX11
      - libxcb
      - xcb-util-cursor
      - xcb-util-wm
      - xcb-util-image
      - xcb-util-keysyms
      - xcb-util-renderutil
      - libXext
      - libXrender
      - libXi
      - libSM
      - libICE
      - pulseaudio-libs
EOF

"$NFPM" package --config "$BUILD_DIR/nfpm.yaml" \
    --packager deb \
    --target "$ROOT/release/ploy_${VERSION}_amd64.deb"
"$NFPM" package --config "$BUILD_DIR/nfpm.yaml" \
    --packager rpm \
    --target "$ROOT/release/ploy-${VERSION}-1.${ARCH}.rpm"

echo "Artefactos generados en $ROOT/release:"
ls -lh "$ROOT/release"
