import csv
import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from rocketpc.model import Plan
from rocketpc.overlay import annotate
from rocketpc.replay import replay
from rocketpc.vision import Vision
from tests.test_vision import img


class DesktopTests(unittest.TestCase):
    def test_preview_copy(self):
        im = img("twelve")
        v = Vision().read(im)
        copy = im.copy()
        painted = annotate(im, v, Plan(target=v.rings[0] if v.rings else None))
        self.assertTrue(np.array_equal(copy, im))
        self.assertFalse(np.array_equal(painted, im))

    def test_replay_uses_pts_not_frame_count(self):
        frames = [
            SimpleNamespace(
                pts=t, time_base=0.001, to_ndarray=lambda format: img("twelve")
            )
            for t in (2000, 2010, 2019, 2053)
        ]
        with (
            patch("av.open") as open_video,
            tempfile.TemporaryDirectory() as loc,
            redirect_stdout(io.StringIO()),
        ):
            open_video.return_value.__enter__.return_value.decode.return_value = frames
            dest = Path(loc) / "out.csv"
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
            engine = replay("unused.mkv", dest, preview=True)
            self.assertAlmostEqual(engine.maximum, 2.053)
            with dest.open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len([r for r in rows if r["proposed_click"]]), 1)
            self.assertTrue(rows[-1]["proposed_click"])

    def test_qt_settings_and_preview(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication

        from rocketpc.gui import Dashboard

        app = QApplication.instance() or QApplication([])
        d = Dashboard(test=True)
        d.edits["back"].setCurrentText("B")
        self.assertEqual(d.settings_value().back, "B")
        d.show()
        app.processEvents()
        im = img("early")
        v = Vision().read(im)
        d.job = SimpleNamespace(
            is_alive=lambda: True,
            cfg=d.cfg,
            latest=(
                annotate(im, v, Plan()),
                "Flying",
                30.0,
                v,
                Plan(),
                d.stats.display(),
            ),
        )
        d.update_view()
        self.assertFalse(d.preview.pixmap().isNull())
        self.assertIn("HP 3", d.info.text())
        d.job = None
        d.close()
