import unittest
from pathlib import Path

import cv2 as cv
import numpy as np

from rocketpc.gauge import measure
from rocketpc.model import Screen as S
from rocketpc.objects import scan
from rocketpc.vision import Vision, normalized

FIX = Path(__file__).parent / "fixtures"


def img(name):
    return cv.imread(
        str(FIX / (name + (".png" if name.startswith("android") else ".jpg")))
    )


def observe(name):
    return Vision().read(img(name))


class FrameTests(unittest.TestCase):
    def test_screens(self):
        for name, state in [
            ("lobby", S.LOBBY),
            ("menu", S.MENU),
            ("tooltip", S.MENU),
            ("loading", S.LOADING),
            ("ready", S.READY),
            ("early", S.FLIGHT),
            ("yes", S.DIALOG),
            ("finish", S.FINISH),
            ("return", S.RETURN),
            ("reward", S.REWARDS),
            ("menu2", S.MENU),
        ]:
            with self.subTest(name=name):
                self.assertEqual(observe(name).screen, state)

    def test_click_targets(self):
        for name, x, y in [
            ("menu", 479, 387),
            ("twelve", 903, 503),
            ("dialog", 395, 351),
            ("yes", 395, 351),
        ]:
            point = observe(name).button
            self.assertLess(abs(point[0] - x) + abs(point[1] - y), 5)
        for name in ("tooltip", "reward", "ready", "dim", "return", "loading"):
            self.assertIsNone(observe(name).button, name)

    def test_dialog_requires_context(self):
        for name in ["yes", "menu"]:
            im = img(name)
            im[80:220, 200:710] = 0
            self.assertNotIn(Vision().read(im).screen, (S.MENU, S.DIALOG))

    def test_pc_milestones(self):
        for name, level, hp in [
            ("early", 1, 3),
            ("cloud", 5, 2),
            ("eight", 8, 2),
            ("almost", 8, 2),
            ("twelve", 12, 2),
            ("bonus", 12, 2),
        ]:
            v = observe(name)
            with self.subTest(name=name):
                self.assertEqual(v.gauge.level, level)
                self.assertEqual(v.hp, hp)
                self.assertGreater(v.gauge.confidence, 0.84)
        self.assertGreater(observe("almost").gauge.fill, 0.77)
        self.assertFalse(observe("almost").gauge.stars[2])

    def test_android_inner_bar_transfer(self):
        for state, n in [("five", 5), ("eight", 8), ("twelve", 12)]:
            self.assertEqual(measure(img("android_" + state)).level, n)

    def test_partial_or_discontinuous_bar(self):
        im = img("twelve")
        for region in [(210, 249), (357, 399), (320, 344), (252, 284), (171, 204)]:
            a = im.copy()
            a[region[0] : region[1], 889:925] = (55, 34, 38)
            self.assertNotEqual(Vision().read(a).gauge.level, 12, region)
        im[153:416, 887:925] = (10, 255, 124)
        self.assertNotEqual(Vision().read(im).gauge.level, 12)

    def test_temporal_independence_of_label(self):
        v = Vision()
        for name in ("early", "almost", "twelve", "eight", "ready"):
            o = v.read(img(name))
            self.assertEqual(o.gauge.level == 12, name == "twelve")

    def test_pc_window_scales(self):
        for size in [(640, 360), (1280, 720), (1920, 1072), (2560, 1440)]:
            for name in ["twelve", "menu", "yes"]:
                v = Vision().read(normalized(cv.resize(img(name), size)))
                self.assertIsNotNone(v.button, (name, size))
                if name == "twelve":
                    self.assertEqual(v.gauge.level, 12)

    def test_ui_zoom(self):
        for zoom in (0.76, 0.85, 0.93, 1.0, 1.07, 1.19):
            for name in ("menu", "yes", "twelve", "reward"):
                center = (960.0, 536.0) if name == "twelve" else (480.0, 268.0)
                frame = cv.warpAffine(
                    img(name), cv.getRotationMatrix2D(center, 0, zoom), (960, 536)
                )
                v = Vision().read(frame)
                with self.subTest(name=name, zoom=zoom):
                    if name == "reward":
                        self.assertEqual(v.screen, S.REWARDS)
                    else:
                        self.assertIsNotNone(v.button)
                    if name == "twelve":
                        self.assertEqual(v.gauge.level, 12)

    def test_ultrawide_right_anchor(self):
        im = img("twelve")
        a = np.zeros((536, 1300, 3), np.uint8)
        a[:, 340:] = im
        v = Vision().read(a)
        self.assertEqual(v.gauge.level, 12)
        self.assertAlmostEqual(v.button[0], 1243, delta=3)

    def test_player_hoop_and_cloud(self):
        v = observe("early")
        self.assertLess(abs(v.player.x - 477) + abs(v.player.y - 334), 16)
        self.assertTrue(
            any(abs(z.x - 558) + abs(z.y - 226) < 11 and 45 < z.r < 74 for z in v.rings)
        )
        v = observe("cloud")
        self.assertTrue(any(abs(z.x - 445) + abs(z.y - 269) < 12 for z in v.hazards))

    def test_night_and_space_shapes(self):
        night = np.full((536, 960, 3), (158, 56, 28), np.uint8)
        cv.rectangle(night, (410, 200), (482, 221), (31, 209, 204), -1)
        for i in range(413, 479, 14):
            cv.rectangle(night, (i, 200), (i + 5, 221), (255, 255, 255), -1)
        self.assertIn("firework", [z.kind for z in scan(night, 100)[2]])
        space = np.zeros_like(night)
        cv.circle(space, (507, 250), 27, (92, 87, 91), -1)
        self.assertIn("asteroid", [z.kind for z in scan(space, 100)[2]])

    def test_transition_fast_path_expires(self):
        v = Vision()
        for frame in (
            np.zeros((536, 960, 3), np.uint8),
            np.full((536, 960, 3), 255, np.uint8),
        ):
            self.assertEqual(v.read(frame).screen, S.UNKNOWN)
        for _ in range(3):
            self.assertEqual(v.read(img("loading")).screen, S.LOADING)
        self.assertEqual(v.read(img("ready")).screen, S.READY)
        self.assertEqual(v.read(img("early")).screen, S.FLIGHT)
