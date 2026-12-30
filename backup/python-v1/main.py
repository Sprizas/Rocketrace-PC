import os
import sys

from rocketpc.windows import dpi_aware


def main():
    test = "--self-test" in sys.argv
    if not test and os.name != "nt":
        raise SystemExit(
            "Live controls require Windows. Use python -m rocketpc.replay for offline analysis."
        )
    dpi_aware()
    if test:
        os.environ["QT_QPA_PLATFORM"] = "offscreen"
    from PySide6.QtCore import QLockFile
    from PySide6.QtWidgets import QApplication, QMessageBox

    from rocketpc.config import HOME
    from rocketpc.gui import Dashboard

    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    if not test:
        HOME.mkdir(exist_ok=True, parents=True)
        lock = QLockFile(str(HOME / "running.lock"))
        if not lock.tryLock(0):
            QMessageBox.warning(
                None, "Rocket Race", "Another instance owns the controls."
            )
            return 1
    window = Dashboard(test)
    if test:
        from rocketpc.vision import BASE, template

        assert len(list(BASE.glob("*.png"))) >= 16
        for path in BASE.glob("*.png"):
            assert template(path.stem, 1.0).size > 0
        assert window.settings_value().back == "S"
        window.show()
        app.processEvents()
        window.close()
        return 0
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
