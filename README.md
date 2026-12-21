# Ploy

Reproductor de audio y video de escritorio para Linux, escrito en Python con PySide6 (Qt 6). Interfaz oscura, ventana sin marco con barra de título propia e iconos SVG.

## Características

- Lista de reproducción: añadir archivos o carpetas, drag & drop, quitar y limpiar.
- Formatos de audio: MP3, WAV, OGG, FLAC, M4A, AAC, OPUS.
- Formatos de video: MP4, WebM, MKV, AVI, MOV.
- Vista de video o carátula para audio, con metadatos (título, artista, álbum y portada embebida).
- Controles: reproducir/pausar, detener, anterior, siguiente, volumen y silencio.
- Barra de progreso con búsqueda y avance automático al terminar una pista.
- Ventana sin bordes con barra de título simulada (arrastrar, minimizar, maximizar/restaurar y cerrar) y redimensionado por los bordes.
- Icono de aplicación incluido (`icons/logo.png`).
- Integración con el escritorio: el AppImage instala su lanzador `.desktop` y su icono en `~/.local/share/applications` e `~/.local/share/icons` durante la primera ejecución.

## Instalación

Descarga los paquetes desde la página de [releases](https://github.com/perseoq/ploy/releases).

### AppImage

```bash
chmod +x Ploy-x86_64.AppImage
./Ploy-x86_64.AppImage
```

En el primer arranque se crea el acceso directo en el menú de aplicaciones.

### Debian / Ubuntu (.deb)

```bash
sudo apt install ./ploy_<version>_amd64.deb
```

### Fedora / RHEL (.rpm)

```bash
sudo dnf install ./ploy-<version>-1.x86_64.rpm
```

Los paquetes `.deb` y `.rpm` instalan el lanzador en `/usr/bin/ploy`, el icono y el archivo `/usr/share/applications/ploy.desktop`.

## Uso

- Añade pistas con **+ Archivos**, **+ Carpeta** o arrastrándolas sobre la ventana.
- Doble clic en una pista para reproducirla.
- Arrastra desde cualquier zona libre de la barra de título para mover la ventana; doble clic en ella para maximizar o restaurar.

## Compilación

Requisitos: Python 3 con PySide6 y PyInstaller.

```bash
python3 -m pip install PySide6 pyinstaller
./build_release.sh
```

El script genera en `release/`:

- `Ploy-x86_64.AppImage`
- `ploy_<version>_amd64.deb`
- `ploy-<version>-1.x86_64.rpm`

Se puede ajustar la versión con `VERSION=<version> ./build_release.sh`.

Al empujar un tag `v*` se ejecuta el workflow de GitHub Actions (`.github/workflows/release.yml`), que compila los tres paquetes y crea el release con ellos adjuntos.

## Estructura del proyecto

```text
ploy.py                 Aplicación principal
icons/                  Iconos SVG y logo.png
build_release.sh        Script de empaquetado (AppImage, deb, rpm)
.github/workflows/      Workflow de publicación de releases
LICENSE                 Licencia GPL v3
```

## Autor y mantenedor

**Roy Quintanar** ([@perseoq](https://github.com/perseoq)) — creador y mantenedor del proyecto.

## Licencia

Este proyecto se distribuye bajo la **GNU General Public License v3.0 (GPL v3)**. Consulta el archivo [LICENSE](LICENSE) para el texto completo.
