"""Optional replay window. No capture, hotkeys or native input."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QApplication, QLabel, QSizePolicy, QVBoxLayout, QWidget

from .overlay import annotate


class Viewer:
    def __init__(self):
        self.app = QApplication.instance() or QApplication([])
        self.window = QWidget()
        self.window.setWindowTitle("Rocket Race   /   Offline replay")
        self.window.resize(986, 630)
        self.window.setStyleSheet(
            'background:#0c111b;color:#70e1c5;font:11pt "Segoe UI";'
        )
        layout = QVBoxLayout(self.window)
        self.info = QLabel("OFFLINE REPLAY")
        self.info.setWordWrap(True)
        self.image = QLabel()
        self.image.setAlignment(Qt.AlignCenter)
        self.image.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)
        layout.addWidget(self.info)
        layout.addWidget(self.image, 1)
        self.window.show()
        self.app.processEvents()

    def show(self, t, frame, v, plan, state):
        self.app.processEvents()
        if not self.window.isVisible():
            return False
        img = annotate(frame, v, plan)
        h, w = img.shape[:2]
        pix = QPixmap.fromImage(
            QImage(img.data, w, h, img.strides[0], QImage.Format_BGR888)
        )
        self.image.setPixmap(
            pix.scaled(self.image.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        )
        action = "+".join(plan.keys) or (
            f"Click {plan.click}" if plan.click else "Neutral"
        )
        bar = (
            f"×{v.gauge.level}   ·   Fill {v.gauge.fill:.0%}   ·   Confidence {v.gauge.confidence:.0%}"
            if v.gauge.rect
            else "Bar unavailable"
        )
        self.info.setText(
            f"REPLAY    {t:.3f} s   /   {state.value}   /   {bar}\n{action}   ·   {plan.reason or v.screen.value}   ·   Rings {len(v.rings)}   ·   Hazards {len(v.hazards)}"
        )
        self.app.processEvents()
        return self.window.isVisible()

    def close(self):
        self.window.close()
        self.app.processEvents()
