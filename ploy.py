import sys
import os
import shutil
from pathlib import Path
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QHBoxLayout, QVBoxLayout,
    QListWidget, QListWidgetItem, QPushButton, QLabel, QSlider,
    QFileDialog, QSplitter, QSizePolicy, QStackedWidget
)
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput, QMediaMetaData
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtCore import Qt, QUrl, QTime, QEvent, QSize
from PySide6.QtGui import QPixmap, QImage, QIcon, QDragEnterEvent, QDropEvent

SUPPORTED_EXTENSIONS = {
    ".mp3", ".wav", ".ogg", ".flac", ".m4a", ".aac", ".opus",
    ".mp4", ".webm", ".mkv", ".avi", ".mov"
}
VIDEO_EXTENSIONS = {".mp4", ".webm", ".mkv", ".avi", ".mov"}

APP_ID = "ploy"


def _asset_path(name):
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / "icons" / name


def _icon(name):
    return QIcon(str(_asset_path(f"{name}.svg")))


def install_desktop_entry():
    """Instala el lanzador .desktop y el icono en la primera ejecución."""
    if os.environ.get("PLOY_SYSTEM_INSTALL") == "1":
        return
    data_home = Path(
        os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local/share")
    )
    config_home = Path(
        os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")
    )
    apps_dir = data_home / "applications"
    desktop_path = apps_dir / f"{APP_ID}.desktop"
    marker = config_home / APP_ID / ".desktop-installed"
    if marker.exists() and desktop_path.exists():
        return

    appimage = os.environ.get("APPIMAGE")
    if appimage:
        exec_cmd = f'"{appimage}" %F'
    elif getattr(sys, "frozen", False):
        exec_cmd = f'"{sys.executable}" %F'
    else:
        script = str(Path(__file__).resolve())
        exec_cmd = f'"{sys.executable}" "{script}" %F'

    icon_dest = data_home / "icons/hicolor/512x512/apps" / f"{APP_ID}.png"
    try:
        icon_dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(_asset_path("logo.png"), icon_dest)
        apps_dir.mkdir(parents=True, exist_ok=True)
        desktop_path.write_text(
            "[Desktop Entry]\n"
            "Type=Application\n"
            "Name=Ploy\n"
            "Comment=Reproductor de audio y video\n"
            f"Exec={exec_cmd}\n"
            f"Icon={icon_dest}\n"
            "Terminal=false\n"
            "Categories=AudioVideo;Player;\n"
            f"StartupWMClass={APP_ID}\n",
            encoding="utf-8",
        )
        desktop_path.chmod(0o755)
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("1", encoding="utf-8")
    except OSError:
        pass


class TitleBar(QWidget):
    """Barra de título simulada para una ventana sin marco."""

    def __init__(self, window):
        super().__init__(window)
        self._window = window
        self._drag_offset = None
        self.setObjectName("titleBar")
        self.setFixedHeight(34)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 0, 0, 0)
        layout.setSpacing(0)

        lbl_title = QLabel("Ploy")
        lbl_title.setObjectName("titleBarTitle")
        layout.addWidget(lbl_title)
        layout.addStretch()

        self.btn_min = QPushButton()
        self.btn_min.setObjectName("titleBarBtn")
        self.btn_min.setIcon(_icon("minimize"))
        self.btn_min.setIconSize(QSize(16, 16))
        self.btn_min.setFixedSize(40, 34)
        self.btn_min.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_min.setToolTip("Minimizar")
        self.btn_min.clicked.connect(window.showMinimized)

        self.btn_max = QPushButton()
        self.btn_max.setObjectName("titleBarBtn")
        self.btn_max.setIcon(_icon("maximize"))
        self.btn_max.setIconSize(QSize(16, 16))
        self.btn_max.setFixedSize(40, 34)
        self.btn_max.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_max.setToolTip("Maximizar")
        self.btn_max.clicked.connect(window.toggle_maximize)

        self.btn_close = QPushButton()
        self.btn_close.setObjectName("titleBarClose")
        self.btn_close.setIcon(_icon("close"))
        self.btn_close.setIconSize(QSize(16, 16))
        self.btn_close.setFixedSize(40, 34)
        self.btn_close.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_close.setToolTip("Cerrar")
        self.btn_close.clicked.connect(window.close)

        layout.addWidget(self.btn_min)
        layout.addWidget(self.btn_max)
        layout.addWidget(self.btn_close)

    def update_max_icon(self, maximized):
        self.btn_max.setIcon(_icon("restore" if maximized else "maximize"))
        self.btn_max.setToolTip("Restaurar" if maximized else "Maximizar")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self._window.windowHandle()
            if handle is not None and handle.startSystemMove():
                event.accept()
                return
            self._drag_offset = (
                event.globalPosition().toPoint()
                - self._window.frameGeometry().topLeft()
            )
            event.accept()

    def mouseMoveEvent(self, event):
        if (
            self._drag_offset is not None
            and event.buttons() & Qt.MouseButton.LeftButton
        ):
            self._window.move(
                event.globalPosition().toPoint() - self._drag_offset
            )
            event.accept()

    def mouseReleaseEvent(self, event):
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._window.toggle_maximize()
            event.accept()


class MediaPlayer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window
        )
        self.setWindowTitle("Ploy - Reproductor Audio / Video")
        self.setWindowIcon(QIcon(str(_asset_path("logo.png"))))
        self.resize(1020, 620)
        self.setAcceptDrops(True)

        # Estado
        self.playlist_paths = []
        self.current_index = -1
        self._resize_margin = 6
        self._current_cursor = None

        # Motor multimedia
        self.player = QMediaPlayer()
        self.audio_output = QAudioOutput()
        self.player.setAudioOutput(self.audio_output)
        self.audio_output.setVolume(0.7)

        self._build_ui()
        self._apply_styles()
        self._connect_signals()
        QApplication.instance().installEventFilter(self)

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        outer_layout = QVBoxLayout(central)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        self.title_bar = TitleBar(self)
        outer_layout.addWidget(self.title_bar)

        content = QWidget()
        outer_layout.addWidget(content, stretch=1)
        main_layout = QHBoxLayout(content)
        main_layout.setContentsMargins(10, 10, 10, 10)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        main_layout.addWidget(splitter)

        # ── COLUMNA IZQUIERDA: PLAYLIST ──────────────────────────────
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 6, 0)
        left_layout.setSpacing(6)

        lbl_playlist = QLabel("PLAYLIST")
        lbl_playlist.setObjectName("sectionTitle")
        left_layout.addWidget(lbl_playlist)

        self.playlist_widget = QListWidget()
        self.playlist_widget.setAlternatingRowColors(False)
        left_layout.addWidget(self.playlist_widget)

        playlist_btns = QHBoxLayout()
        playlist_btns.setSpacing(4)
        self.btn_add_files = QPushButton("+ Archivos")
        self.btn_add_folder = QPushButton("+ Carpeta")
        self.btn_remove = QPushButton("Quitar")
        self.btn_clear = QPushButton("Limpiar")
        for b in (self.btn_add_files, self.btn_add_folder, self.btn_remove, self.btn_clear):
            playlist_btns.addWidget(b)
        left_layout.addLayout(playlist_btns)

        # ── COLUMNA DERECHA: VIDEO/CARÁTULA + INFO + CONTROLES ───────
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(6, 0, 0, 0)
        right_layout.setSpacing(10)

        # Stack para alternar entre Carátula (audio) y Video
        self.display_stack = QStackedWidget()
        self.display_stack.setObjectName("displayArea")
        self.display_stack.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )

        # Vista 0: Carátula
        self.cover_label = QLabel("Sin reproducción")
        self.cover_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover_label.setObjectName("coverLabel")
        self.display_stack.addWidget(self.cover_label)

        # Vista 1: Video
        self.video_widget = QVideoWidget()
        self.player.setVideoOutput(self.video_widget)
        self.display_stack.addWidget(self.video_widget)

        right_layout.addWidget(self.display_stack, stretch=1)

        # Información de la pista
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)
        self.lbl_title = QLabel("—")
        self.lbl_title.setObjectName("trackTitle")
        self.lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lbl_meta = QLabel("Arrastra archivos o agrégalos desde la playlist")
        self.lbl_meta.setObjectName("trackMeta")
        self.lbl_meta.setAlignment(Qt.AlignmentFlag.AlignCenter)

        info_layout.addWidget(self.lbl_title)
        info_layout.addWidget(self.lbl_meta)
        right_layout.addLayout(info_layout)

        # Barra de progreso
        progress_layout = QHBoxLayout()
        self.lbl_time_cur = QLabel("00:00")
        self.lbl_time_cur.setObjectName("timeLabel")
        self.slider_progress = QSlider(Qt.Orientation.Horizontal)
        self.slider_progress.setRange(0, 0)
        self.lbl_time_tot = QLabel("00:00")
        self.lbl_time_tot.setObjectName("timeLabel")

        progress_layout.addWidget(self.lbl_time_cur)
        progress_layout.addWidget(self.slider_progress, stretch=1)
        progress_layout.addWidget(self.lbl_time_tot)
        right_layout.addLayout(progress_layout)

        # Controles de reproducción y volumen
        controls_layout = QHBoxLayout()
        controls_layout.setSpacing(8)

        self.btn_prev = QPushButton()
        self.btn_prev.setIcon(_icon("prev"))

        self.btn_play = QPushButton()
        self.btn_play.setObjectName("playBtn")
        self.btn_play.setIcon(_icon("play"))

        self.btn_stop = QPushButton()
        self.btn_stop.setIcon(_icon("stop"))

        self.btn_next = QPushButton()
        self.btn_next.setIcon(_icon("next"))

        self.btn_mute = QPushButton()
        self.btn_mute.setIcon(_icon("volume"))

        self.slider_volume = QSlider(Qt.Orientation.Horizontal)
        self.slider_volume.setRange(0, 100)
        self.slider_volume.setValue(70)
        self.slider_volume.setFixedWidth(100)

        controls_layout.addStretch()
        controls_layout.addWidget(self.btn_prev)
        controls_layout.addWidget(self.btn_play)
        controls_layout.addWidget(self.btn_stop)
        controls_layout.addWidget(self.btn_next)
        controls_layout.addStretch()
        controls_layout.addWidget(self.btn_mute)
        controls_layout.addWidget(self.slider_volume)
        right_layout.addLayout(controls_layout)

        splitter.addWidget(left_panel)
        splitter.addWidget(right_panel)
        splitter.setSizes([280, 740])

    def _apply_styles(self):
        self.setStyleSheet("""
            QMainWindow, QWidget {
                background-color: #18181b;
                color: #e4e4e7;
                font-family: sans-serif;
                font-size: 13px;
            }
            #titleBar {
                background-color: #18181b;
            }
            #titleBarTitle {
                font-size: 12px;
                font-weight: bold;
                color: #a1a1aa;
            }
            #titleBarBtn, #titleBarClose {
                background-color: transparent;
                border: none;
                border-radius: 0px;
                padding: 0px;
            }
            #titleBarBtn:hover, #titleBarClose:hover {
                background-color: #27272a;
            }
            #titleBarBtn:pressed {
                background-color: #3f3f46;
            }
            #titleBarClose:hover {
                background-color: #c42b1c;
            }
            #titleBarClose:pressed {
                background-color: #a02317;
            }
            #sectionTitle {
                font-size: 11px;
                font-weight: bold;
                color: #a1a1aa;
                letter-spacing: 1px;
            }
            QListWidget {
                background-color: #202024;
                alternate-background-color: #1d1d21;
                border: 1px solid #2e2e34;
                border-radius: 6px;
                outline: none;
            }
            QListWidget::item {
                background-color: #202024;
                color: #e4e4e7;
                padding: 6px 8px;
                border-bottom: 1px solid #27272c;
            }
            QListWidget::item:selected {
                background-color: #3f3f46;
                color: #ffffff;
            }
            QListWidget::item:hover {
                background-color: #2b2b31;
            }
            #displayArea {
                background-color: #0f0f12;
                border: 1px solid #2e2e34;
                border-radius: 8px;
            }
            #coverLabel {
                color: #71717a;
                font-size: 14px;
            }
            #trackTitle {
                font-size: 16px;
                font-weight: bold;
                color: #fafafa;
            }
            #trackMeta {
                font-size: 12px;
                color: #a1a1aa;
            }
            #timeLabel {
                font-family: monospace;
                font-size: 12px;
                color: #a1a1aa;
                min-width: 42px;
            }
            QPushButton {
                background-color: #27272a;
                border: 1px solid #3f3f46;
                border-radius: 5px;
                padding: 6px 10px;
                color: #e4e4e7;
            }
            QPushButton:hover {
                background-color: #3f3f46;
            }
            QPushButton:pressed {
                background-color: #52525b;
            }
            #playBtn {
                background-color: #e4e4e7;
                color: #18181b;
                padding: 6px 16px;
            }
            #playBtn:hover {
                background-color: #ffffff;
            }
            QSlider::groove:horizontal {
                height: 4px;
                background: #3f3f46;
                border-radius: 2px;
            }
            QSlider::sub-page:horizontal {
                background: #e4e4e7;
                border-radius: 2px;
            }
            QSlider::handle:horizontal {
                width: 12px;
                height: 12px;
                margin: -4px 0;
                background: #ffffff;
                border-radius: 6px;
            }
        """)

    def _connect_signals(self):
        # Playlist
        self.btn_add_files.clicked.connect(self.add_files)
        self.btn_add_folder.clicked.connect(self.add_folder)
        self.btn_remove.clicked.connect(self.remove_selected)
        self.btn_clear.clicked.connect(self.clear_playlist)
        self.playlist_widget.itemDoubleClicked.connect(self.on_item_double_clicked)

        # Controles
        self.btn_play.clicked.connect(self.toggle_play)
        self.btn_stop.clicked.connect(self.player.stop)
        self.btn_prev.clicked.connect(self.play_prev)
        self.btn_next.clicked.connect(self.play_next)
        self.btn_mute.clicked.connect(self.toggle_mute)
        self.slider_volume.valueChanged.connect(self.set_volume)
        self.slider_progress.sliderMoved.connect(self.player.setPosition)

        # Eventos del reproductor
        self.player.positionChanged.connect(self.on_position_changed)
        self.player.durationChanged.connect(self.on_duration_changed)
        self.player.playbackStateChanged.connect(self.on_state_changed)
        self.player.mediaStatusChanged.connect(self.on_media_status_changed)
        self.player.metaDataChanged.connect(self.update_metadata)

    # ── GESTIÓN DE PLAYLIST ──────────────────────────────────────────
    def add_files(self):
        exts = " ".join(f"*{e}" for e in sorted(SUPPORTED_EXTENSIONS))
        files, _ = QFileDialog.getOpenFileNames(
            self, "Seleccionar audio o video", "",
            f"Multimedia ({exts});;Todos (*)"
        )
        if files:
            self._append_paths(files)

    def add_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Seleccionar carpeta")
        if folder:
            found = [
                str(p) for p in sorted(Path(folder).iterdir())
                if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
            ]
            self._append_paths(found)

    def _append_paths(self, paths):
        was_empty = len(self.playlist_paths) == 0
        for path in paths:
            if path in self.playlist_paths:
                continue
            self.playlist_paths.append(path)
            name = os.path.basename(path)
            tag = "[V]" if Path(path).suffix.lower() in VIDEO_EXTENSIONS else "[A]"
            item = QListWidgetItem(f"{tag} {name}")
            item.setToolTip(path)
            self.playlist_widget.addItem(item)
        if was_empty and self.playlist_paths:
            self.load_track(0, autoplay=False)

    def remove_selected(self):
        row = self.playlist_widget.currentRow()
        if row < 0:
            return
        self.playlist_widget.takeItem(row)
        self.playlist_paths.pop(row)
        if row == self.current_index:
            self.player.stop()
            self.current_index = -1
            self.lbl_title.setText("—")
            self.lbl_meta.setText("")
            self.cover_label.setPixmap(QPixmap())
            self.cover_label.setText("Sin reproducción")
        elif row < self.current_index:
            self.current_index -= 1

    def clear_playlist(self):
        self.player.stop()
        self.playlist_widget.clear()
        self.playlist_paths.clear()
        self.current_index = -1
        self.display_stack.setCurrentIndex(0)
        self.cover_label.setPixmap(QPixmap())
        self.cover_label.setText("Sin reproducción")
        self.lbl_title.setText("—")
        self.lbl_meta.setText("")

    # Drag & Drop en la ventana
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        paths = []
        for url in event.mimeData().urls():
            p = Path(url.toLocalFile())
            if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS:
                paths.append(str(p))
            elif p.is_dir():
                for child in sorted(p.iterdir()):
                    if child.is_file() and child.suffix.lower() in SUPPORTED_EXTENSIONS:
                        paths.append(str(child))
        if paths:
            self._append_paths(paths)

    # ── REPRODUCCIÓN ─────────────────────────────────────────────────
    def on_item_double_clicked(self, item):
        row = self.playlist_widget.row(item)
        self.load_track(row, autoplay=True)

    def load_track(self, index, autoplay=True):
        if not (0 <= index < len(self.playlist_paths)):
            return
        self.current_index = index
        path = self.playlist_paths[index]
        self.playlist_widget.setCurrentRow(index)

        # Cambiar vista según sea audio o video
        is_video = Path(path).suffix.lower() in VIDEO_EXTENSIONS
        self.display_stack.setCurrentIndex(1 if is_video else 0)
        if not is_video:
            self.cover_label.setPixmap(QPixmap())
            self.cover_label.setText("Audio")

        self.lbl_title.setText(Path(path).stem)
        self.lbl_meta.setText(Path(path).suffix.upper().lstrip("."))

        self.player.setSource(QUrl.fromLocalFile(path))
        if autoplay:
            self.player.play()

    def toggle_play(self):
        if self.player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.player.pause()
        else:
            if self.current_index == -1 and self.playlist_paths:
                self.load_track(0, autoplay=True)
            else:
                self.player.play()

    def play_next(self):
        if not self.playlist_paths:
            return
        nxt = (self.current_index + 1) % len(self.playlist_paths)
        self.load_track(nxt, autoplay=True)

    def play_prev(self):
        if not self.playlist_paths:
            return
        prv = (self.current_index - 1) % len(self.playlist_paths)
        self.load_track(prv, autoplay=True)

    def toggle_mute(self):
        muted = not self.audio_output.isMuted()
        self.audio_output.setMuted(muted)
        self.btn_mute.setIcon(_icon("volume-muted" if muted else "volume"))

    # ── VENTANA SIN MARCO ────────────────────────────────────────────
    def toggle_maximize(self):
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def changeEvent(self, event):
        if event.type() == QEvent.Type.WindowStateChange:
            self.title_bar.update_max_icon(self.isMaximized())
        super().changeEvent(event)

    def closeEvent(self, event):
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        super().closeEvent(event)

    def _edges_at(self, local_pos):
        if self.isMaximized() or self.isFullScreen():
            return Qt.Edge(0)
        x, y = local_pos.x(), local_pos.y()
        w, h = self.width(), self.height()
        m = self._resize_margin
        edges = Qt.Edge(0)
        if x <= m:
            edges |= Qt.Edge.LeftEdge
        elif x >= w - m:
            edges |= Qt.Edge.RightEdge
        if y <= m:
            edges |= Qt.Edge.TopEdge
        elif y >= h - m:
            edges |= Qt.Edge.BottomEdge
        return edges

    def _set_edge_cursor(self, edges):
        if not edges:
            if self._current_cursor is not None:
                self.unsetCursor()
                self._current_cursor = None
            return

        left = bool(edges & Qt.Edge.LeftEdge)
        right = bool(edges & Qt.Edge.RightEdge)
        top = bool(edges & Qt.Edge.TopEdge)
        bottom = bool(edges & Qt.Edge.BottomEdge)
        horizontal = left or right
        vertical = top or bottom

        if horizontal and vertical:
            if (left and top) or (right and bottom):
                cursor = Qt.CursorShape.SizeFDiagCursor
            else:
                cursor = Qt.CursorShape.SizeBDiagCursor
        elif horizontal:
            cursor = Qt.CursorShape.SizeHorCursor
        else:
            cursor = Qt.CursorShape.SizeVerCursor

        if cursor != self._current_cursor:
            self.setCursor(cursor)
            self._current_cursor = cursor

    def eventFilter(self, obj, event):
        etype = event.type()
        if (
            etype in (QEvent.Type.MouseMove, QEvent.Type.MouseButtonPress)
            and isinstance(obj, QWidget)
            and obj.window() is self
        ):
            local_pos = self.mapFromGlobal(event.globalPosition().toPoint())
            edges = self._edges_at(local_pos)
            if etype == QEvent.Type.MouseMove:
                self._set_edge_cursor(edges)
            elif edges and event.button() == Qt.MouseButton.LeftButton:
                handle = self.windowHandle()
                if handle is not None and handle.startSystemResize(edges):
                    return True
        elif etype == QEvent.Type.Leave and obj is self:
            self._set_edge_cursor(Qt.Edge(0))
        return super().eventFilter(obj, event)

    def set_volume(self, value):
        self.audio_output.setVolume(value / 100.0)

    # ── ACTUALIZACIÓN DE INTERFAZ ────────────────────────────────────
    def on_position_changed(self, pos):
        if not self.slider_progress.isSliderDown():
            self.slider_progress.setValue(pos)
        self.lbl_time_cur.setText(self._fmt_time(pos))

    def on_duration_changed(self, dur):
        self.slider_progress.setRange(0, dur)
        self.lbl_time_tot.setText(self._fmt_time(dur))

    def on_state_changed(self, state):
        icon = (
            "pause"
            if state == QMediaPlayer.PlaybackState.PlayingState
            else "play"
        )
        self.btn_play.setIcon(_icon(icon))

    def on_media_status_changed(self, status):
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self.play_next()

    def update_metadata(self):
        if self.current_index == -1:
            return
        meta = self.player.metaData()
        title = meta.value(QMediaMetaData.Key.Title)
        artist = meta.value(QMediaMetaData.Key.ContributingArtist)
        album = meta.value(QMediaMetaData.Key.AlbumTitle)

        if title:
            self.lbl_title.setText(str(title))

        details = []
        if artist:
            details.append(", ".join(artist) if isinstance(artist, list) else str(artist))
        if album:
            details.append(str(album))
        if details:
            self.lbl_meta.setText(" — ".join(details))

        # Carátula embebida (para MP3/FLAC/OGG/M4A)
        if self.display_stack.currentIndex() == 0:
            cover = meta.value(QMediaMetaData.Key.CoverArtImage)
            if not cover:
                cover = meta.value(QMediaMetaData.Key.ThumbnailImage)
            if isinstance(cover, QImage) and not cover.isNull():
                pix = QPixmap.fromImage(cover).scaled(
                    self.cover_label.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self.cover_label.setPixmap(pix)

    @staticmethod
    def _fmt_time(ms):
        t = QTime(0, 0, 0).addMSecs(ms)
        return t.toString("hh:mm:ss" if ms >= 3_600_000 else "mm:ss")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setApplicationName("Ploy")
    app.setDesktopFileName(APP_ID)
    app.setWindowIcon(QIcon(str(_asset_path("logo.png"))))
    install_desktop_entry()
    window = MediaPlayer()
    window.show()
    sys.exit(app.exec())
