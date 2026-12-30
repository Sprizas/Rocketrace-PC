import os
import threading
from datetime import datetime

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import windows as win
from .config import BINDINGS, KEYS, RANGES, Config, read, save
from .stats import Stats
from .worker import Runner

STYLE = """
QWidget { background:#0c111b;color:#e6edf9;font: 10pt "Segoe UI"; }
QFrame#card,QTabWidget::pane {background:#131d2b;border:1px solid #263449;border-radius:12px;}
QLabel,QCheckBox {background:transparent;}
QLabel#kicker {color:#58dfbf;font:bold 9pt "Segoe UI";}
QLabel#title {font:bold 19pt "Segoe UI";}
QLabel#small {color:#96aac2;font:9pt "Segoe UI";}
QLabel#value {font:bold 15pt "Segoe UI";}
QLabel#status {background:#192d36;color:#84eed5;border-radius:12px;padding:7px 14px;font:bold 10pt "Segoe UI";}
QLabel#preview {background:#080d15;border-radius:8px;color:#90a4bf;}
QPushButton, QComboBox, QSpinBox {border:1px solid #354460; border-radius:6px; background:#1b283b; padding:6px 9px;}
QPushButton:hover, QComboBox:hover {background:#263751;}
QPushButton#go{background:#5ce2bd;color:#062e28;font:bold 11pt "Segoe UI";border:none;}
QPushButton#stop{background:#43232f;color:#ff9ca5;font:bold 11pt "Segoe UI";border:none;}
QPushButton#go:hover{background:#8ff0d1;}
QPushButton#stop:hover{background:#642a39;}
QPushButton:disabled,QPushButton#go:disabled,QPushButton#stop:disabled,QComboBox:disabled,QSpinBox:disabled {background:#162132;color:#62738c;}
QCheckBox {spacing:8px;padding:4px;}
QTabBar::tab {padding:8px 13px;color:#a6bad3;}
QTabBar::tab:selected {color:#60e9c2;border-bottom:2px solid #60e9c2;}
QScrollArea {border:none;}
QPlainTextEdit {border:none;background:#101926;font:9pt "Consolas";color:#adc3de;}
QToolTip {color:white;background:#162132;border:1px solid #4b617a;}
"""


def label(text, name=""):
    q = QLabel(text)
    q.setObjectName(name)
    return q


def card(horizontal=False):
    w = QFrame()
    w.setObjectName("card")
    layout = QHBoxLayout(w) if horizontal else QVBoxLayout(w)
    layout.setSpacing(9)
    layout.setContentsMargins(15, 13, 15, 13)
    return w, layout


def button(text, slot, name=""):
    b = QPushButton(text)
    b.setObjectName(name)
    b.clicked.connect(slot)
    return b


class Dashboard(QWidget):
    message = Signal(str)
    request_start = Signal()

    def __init__(self, test=False):
        super().__init__()
        self.setWindowTitle("Rocket Race  /  Flight control")
        self.resize(1120, 790)
        self.setMinimumSize(876, 622)
        self.setStyleSheet(STYLE)
        self.test = test
        self.job = None
        self.seen = None
        self.cfg = Config() if test else read("settings.json", Config)
        self.stats = Stats() if test else read("stats.json", Stats)
        self.closed = threading.Event()
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 14, 20, 16)
        root.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(label("Rocket Race", "title"))
        top.addSpacing(10)
        top.addWidget(label("PC    /    FLIGHT CONTROL", "kicker"))
        top.addStretch()
        self.rate = label("— FPS", "small")
        top.addWidget(self.rate)
        top.addSpacing(14)
        self.state = label("Stopped", "status")
        top.addWidget(self.state)
        root.addLayout(top)
        launch, row = card(True)
        self.window = QComboBox()
        self.window.setMinimumWidth(210)
        self.refresh = button("Refresh", self.reload)
        self.dry = QCheckBox("Detection only")
        self.dry.setChecked(self.cfg.dry)
        self.go = button("Start   F8", self.start, "go")
        self.stop_btn = button("Stop   F9", self.stop, "stop")
        row.addWidget(self.window, 3)
        row.addWidget(self.refresh)
        row.addWidget(self.dry)
        for b in (self.go, self.stop_btn):
            b.setMinimumHeight(38)
            row.addWidget(b, 1)
        root.addWidget(launch)
        main = QHBoxLayout()
        main.setSpacing(14)
        left = QVBoxLayout()
        display, box = card()
        head = QHBoxLayout()
        head.addWidget(label("LIVE VIEW", "kicker"))
        head.addStretch()
        self.debug = QCheckBox("Debug preview")
        self.debug.setChecked(True)
        head.addWidget(self.debug)
        box.addLayout(head)
        self.preview = label("Focus Roblox and press F8 to begin", "preview")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumHeight(145)
        self.preview.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        box.addWidget(self.preview, 1)
        self.info = label("×12 target     ·     Waiting for game window", "small")
        self.info.setWordWrap(True)
        box.addWidget(self.info)
        left.addWidget(display, 4)
        logs, lb = card()
        lb.addWidget(label("EVENTS", "kicker"))
        self.logview = QPlainTextEdit()
        self.logview.setReadOnly(True)
        self.logview.setMaximumBlockCount(300)
        self.logview.setMinimumHeight(62)
        lb.addWidget(self.logview)
        left.addWidget(logs, 1)
        main.addLayout(left, 5)
        right = QWidget()
        right.setMinimumWidth(333)
        right.setMaximumWidth(408)
        controls = QVBoxLayout(right)
        controls.setContentsMargins(0, 0, 0, 0)
        tabs = QTabWidget()
        self.tabs = tabs
        overview = QWidget()
        grid = QGridLayout(overview)
        grid.setSpacing(9)
        self.metrics = {}
        for i, k in enumerate(self.stats.display()):
            w, body = card()
            body.setSpacing(3)
            body.addWidget(label(k, "small"))
            self.metrics[k] = label("—", "value")
            body.addWidget(self.metrics[k])
            grid.addWidget(w, i // 2, i % 2)
        self.reset = button("Reset statistics", self.reset_stats)
        grid.addWidget(self.reset, 5, 0, 1, 2)
        self.settings = QWidget()
        form = QGridLayout(self.settings)
        form.setVerticalSpacing(9)
        self.restart = QCheckBox("Automatically restart")
        self.restart.setChecked(self.cfg.restart)
        form.addWidget(self.restart, 0, 0, 1, 2)
        self.edits = {}
        names = [
            "Processing limit",
            "Steering",
            "Ring detection",
            "Obstacle avoidance",
            "Backwards hold",
            "Retry pause",
            "Maximum attempts",
            "Input lag estimate",
        ]
        for i, ((k, limits), title) in enumerate(zip(RANGES.items(), names), 1):
            box = QSpinBox()
            box.setRange(*limits)
            box.setValue(getattr(self.cfg, k))
            box.setSuffix(
                " ms"
                if k.endswith("_ms")
                else " FPS"
                if k == "fps"
                else ""
                if k == "attempts"
                else " %"
            )
            self.edits[k] = box
            form.addWidget(QLabel(title), i, 0)
            form.addWidget(box, i, 1)
        form.addWidget(label("KEY BINDINGS", "kicker"), 9, 0, 1, 2)
        for i, k in enumerate(BINDINGS, 10):
            box = QComboBox()
            box.addItems(KEYS)
            box.setCurrentText(getattr(self.cfg, k))
            self.edits[k] = box
            form.addWidget(
                QLabel("Walk backwards" if k == "back" else "Fly " + k), i, 0
            )
            form.addWidget(box, i, 1)
        form.setRowStretch(15, 1)
        form.setColumnStretch(0, 1)
        for page, title in ((overview, "Statistics"), (self.settings, "Settings")):
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(page)
            tabs.addTab(scroll, title)
        controls.addWidget(tabs)
        main.addWidget(right, 3)
        root.addLayout(main, 1)
        self.message.connect(self.log)
        self.request_start.connect(self.start)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_view)
        self.timer.start(90)
        self.busy(False)
        self.show_stats(self.stats.display())
        self.hk = None
        if not test:
            self.reload()
            if os.name == "nt":
                self.hk = threading.Thread(
                    target=win.hotkeys,
                    args=(
                        self.closed,
                        self.request_start.emit,
                        self.stop,
                        self.message.emit,
                    ),
                    daemon=True,
                )
                self.hk.start()
        self.log("F9 stops all input. Losing focus stops the session.")

    def log(self, line):
        self.logview.appendPlainText(datetime.now().strftime("%H:%M:%S") + "   " + line)

    def reload(self):
        self.window.clear()
        for w in win.windows():
            self.window.addItem(f"{w.title}   ·   PID {w.pid}", w)
        if not self.window.count():
            self.window.addItem("No Roblox window detected")

    def busy(self, flag):
        for q in (
            self.go,
            self.window,
            self.refresh,
            self.dry,
            self.reset,
            self.settings,
        ):
            q.setEnabled(not flag)
        self.stop_btn.setEnabled(flag)

    def show_stats(self, values):
        for k, v in values.items():
            self.metrics[k].setText(v)

    def settings_value(self):
        return Config(
            restart=self.restart.isChecked(),
            dry=self.dry.isChecked(),
            **{
                k: q.currentText() if k in BINDINGS else q.value()
                for k, q in self.edits.items()
            },
        ).validate()

    def start(self):
        if self.job or self.closed.is_set():
            return
        window = self.window.currentData()
        if not window:
            self.reload()
            window = self.window.currentData()
        if not window:
            self.log("Open the Roblox desktop player, then press Refresh.")
            return
        try:
            self.cfg = self.settings_value()
            save("settings.json", self.cfg)
        except (OSError, ValueError) as e:
            self.log(str(e))
            return
        self.log(
            "Detection only · session statistics are temporary"
            if self.cfg.dry
            else "Live session · focus the selected Roblox client"
        )
        self.busy(True)
        self.state.setText("Waiting for focus")
        self.job = Runner(window, self.cfg, self.stats, self.message.emit)
        if not self.cfg.dry:
            win.activate(window)
        self.job.start()

    def stop(self):
        # Also called directly by the hotkey thread. Never touch Qt here.
        job = self.job
        if job:
            job.stop()

    def reset_stats(self):
        if self.job:
            return
        if (
            QMessageBox.question(
                self,
                "Reset statistics",
                "Erase the saved race totals and timing history?",
            )
            == QMessageBox.Yes
        ):
            try:
                save("stats.json", Stats())
            except OSError as e:
                self.log(str(e))
                return
            self.stats = Stats()
            self.show_stats(self.stats.display())
            self.log("Statistics reset")

    def update_view(self):
        if not self.job:
            return
        job = self.job
        job.preview = self.debug.isChecked()
        if not job.is_alive():
            if not job.cfg.dry:
                self.stats = job.stats
            self.show_stats(self.stats.display())
            self.job = self.seen = None
            self.busy(False)
            self.state.setText("Stopped")
            self.rate.setText("— FPS")
            self.preview.setText("Focus Roblox and press F8 to begin")
            self.info.setText("×12 target     ·     No inputs active")
            return
        snap = job.latest
        if snap is None or self.seen is snap:
            return
        self.seen = snap
        img, status, fps, v, p, stats = snap
        self.state.setText(("Preview · " if job.cfg.dry else "") + status)
        self.rate.setText(f"{fps:.1f} FPS")
        self.show_stats(stats)
        keys = " + ".join(p.keys) or "neutral"
        hp = str(v.hp) if v.hp is not None else "—"
        gauge = (
            f"×{v.gauge.level}   Fill {v.gauge.fill:.0%}   Confidence {v.gauge.confidence:.0%}"
            if v.gauge.rect
            else "Bar unavailable"
        )
        self.info.setText(
            f"{gauge}    ·    HP {hp}    ·    Rings {len(v.rings)}    ·    Hazards {len(v.hazards)}\n{p.reason or v.screen.value}    ·    {keys}"
        )
        if img is None:
            self.preview.setText("Debug preview disabled")
        else:
            h, w = img.shape[:2]
            image = QImage(img.data, w, h, img.strides[0], QImage.Format_BGR888)
            self.preview.setPixmap(
                QPixmap.fromImage(image).scaled(
                    self.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
                )
            )

    def closeEvent(self, event):
        self.closed.set()
        self.stop()
        if self.hk:
            self.hk.join(0.3)
        if self.job:
            self.job.join(2)
        if not self.test:
            try:
                save("settings.json", self.settings_value())
            except (OSError, ValueError):
                pass
        event.accept()
