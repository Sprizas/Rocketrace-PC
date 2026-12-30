import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rocketpc import config, windows
from rocketpc.config import Config
from rocketpc.inputs import Controls
from rocketpc.model import Plan, Screen, View
from rocketpc.stats import Stats
from rocketpc.worker import Runner


class Device:
    def __init__(self):
        self.ok = True
        self.fail = False
        self.events = []

    def valid(self, rect):
        return self.ok

    def key(self, key, down):
        if self.fail and key == "A" and down:
            raise OSError("blocked")
        self.events.append((key, down))

    def pointer(self, x, y, click, rect):
        self.events.append((x, y, click))


class Safety(unittest.TestCase):
    def setUp(self):
        self.now = 2.0
        self.d = Device()
        self.c = Controls(self.d, lambda: self.now)
        self.v = View(Screen.MENU, (479, 387))
        self.rect = (-1920, 70, 0, 1142)

    def apply(self, p):
        self.c.apply(p, self.v, self.rect, 2.0)

    def test_expiry_on_frozen_capture(self):
        self.apply(Plan(("S",), until=2.06))
        self.now = 2.061
        self.assertTrue(self.c.check())
        self.assertEqual(self.d.events, [("S", True), ("S", False)])
        self.apply(Plan(("A",)))
        self.now = 2.2
        self.c.check()
        self.assertEqual(self.d.events[-1], ("A", False))

    def test_focus_loss_permanently_revokes(self):
        self.apply(Plan(("S", "A")))
        self.d.ok = False
        self.assertFalse(self.c.check())
        self.d.ok = True
        self.apply(Plan(("W",)))
        self.assertFalse(self.c.held)
        self.assertEqual(set(self.d.events[-2:]), {("S", False), ("A", False)})

    def test_stop_overrides_late_command(self):
        self.apply(Plan(("W",)))
        self.c.close()
        self.c.close()
        self.apply(Plan(click=self.v.button))
        self.assertEqual(self.d.events, [("W", True), ("W", False)])

    def test_error_releases_keys(self):
        self.d.fail = True
        with self.assertRaises(OSError):
            self.apply(Plan(("W", "A")))
        self.assertIn(("W", False), self.d.events)
        self.assertFalse(self.c.held)

    def test_release_before_click_and_coordinates(self):
        self.apply(Plan(("S",)))
        self.apply(Plan(click=self.v.button))
        self.assertEqual(self.d.events, [("S", True), ("S", False), (-962, 844, True)])

    def test_wrong_click_or_stale_rejected(self):
        self.now = 2.15
        self.apply(Plan(click=self.v.button))
        self.assertFalse(self.d.events)
        self.now = 2.04
        with self.assertRaises(ValueError):
            self.apply(Plan(click=(12, 15)))
        self.assertFalse(self.d.events)

    def test_no_input_backend_in_preview(self):
        with patch.object(windows, "Native", side_effect=AssertionError):
            runner = Runner(None, Config(dry=True), Stats(completed=9), print)
            self.assertIsNone(runner.controls)
            self.assertEqual(runner.stats.completed, 0)
            runner.stop()

    def test_runner_emergency_stop(self):
        with patch.object(windows, "Native", return_value=self.d):
            job = Runner(None, Config(), Stats(), print)
            job.controls = self.c
            self.apply(Plan(("W", "A")))
            job.stop()
            self.assertFalse(self.c.held)
            self.assertTrue(job.stop_event.is_set())

    @unittest.skipUnless(os.name == "nt", "Win32 ABI")
    def test_windows_abi(self):
        import ctypes

        self.assertEqual(ctypes.sizeof(windows.Input), 40)
        self.assertEqual(windows.Keyboard.extra.offset, 16)

    def test_stats_roundtrip(self):
        with (
            tempfile.TemporaryDirectory() as loc,
            patch.object(config, "HOME", Path(loc)),
        ):
            s = Stats(runtime=1800)
            s.record(62, 41)
            s.record(73, None)
            config.save("s.json", s)
            loaded = config.read("s.json", Stats)
            self.assertEqual(loaded, s)
            self.assertEqual(loaded.display()["×12 / hour"], "2.0")
            self.assertEqual(loaded.display()["Avg cycle"], "67.5 s")
            cfg = Config(walk_ms=565, left="G")
            config.save("settings.json", cfg)
            self.assertEqual(config.read("settings.json", Config), cfg)

    def test_conflicting_controls_rejected(self):
        with self.assertRaises(ValueError):
            Config(up="S").validate()
        with self.assertRaises(ValueError):
            Config(attempts=1000).validate()

    def test_worker_releases_on_capture_exception(self):
        import numpy as np

        logs = []
        with (
            patch.object(windows, "Native", return_value=self.d),
            patch.object(windows, "roblox", return_value=True),
            patch.object(windows, "focused", return_value=True),
            patch.object(windows, "bounds", return_value=self.rect),
            patch("rocketpc.worker.Capture") as camera,
            patch("rocketpc.worker.Vision") as detector,
            patch("rocketpc.worker.save") as save_stats,
        ):
            camera.return_value.grab.side_effect = [
                np.zeros((536, 960, 3), np.uint8),
                OSError("capture ended"),
            ]
            detector.return_value.read.return_value = View(Screen.LOBBY)
            job = Runner(
                windows.Window(123, 456, "Roblox"), Config(), Stats(), logs.append
            )
            with patch.object(job.engine, "step", return_value=Plan(("S",))):
                job.run()
            self.assertEqual(self.d.events, [("S", True), ("S", False)])
            self.assertTrue(any("capture ended" in line for line in logs))
            camera.return_value.close.assert_called_once()
            save_stats.assert_called_once()
