import unittest

from rocketpc.config import Config
from rocketpc.engine import Engine, State
from rocketpc.model import Gauge, Mark, View
from rocketpc.model import Screen as S
from rocketpc.pilot import Pilot
from tests.test_vision import observe


class CycleTests(unittest.TestCase):
    def setUp(self):
        self.engine = Engine(Config())
        self.entrance = View(S.LOBBY)
        self.menu = View(S.MENU, (479, 387))
        self.flight = View(
            S.FLIGHT, (903, 503), Gauge(12, 0.8, 0.96, (True, True, True)), 3
        )
        self.dialog = View(S.DIALOG, (395, 351))

    def test_backward_release_even_if_tooltip(self):
        step = self.engine.step
        step(0, self.entrance)
        self.assertEqual(step(0.1, self.entrance).keys, ("S",))
        covered = View(S.MENU, tooltip=True)
        self.assertEqual(step(0.11, covered).keys, ())
        self.assertIsNone(step(0.34, covered).click)
        self.assertIsNotNone(step(0.35, covered).park)

    def test_bound_and_no_unknown_movement(self):
        e = Engine(Config(attempts=2, walk_ms=100, settle_ms=200, back="B"))
        for i in range(24):
            p = e.step(0.05 * i, self.entrance)
            if p.keys:
                self.assertEqual(p.keys, ("B",))
        self.assertEqual(e.approach.used, 2)
        self.assertEqual(e.state, State.STOP)
        self.assertEqual(e.stats.recoveries, 1)
        self.assertFalse(self.engine.step(0, View()).keys)

    def test_no_single_frame_or_stale_max(self):
        f = self.flight
        step = self.engine.step
        for t, v in (
            (0, f),
            (0.01, f),
            (0.1, View()),
            (0.15, f),
            (0.41, f),
            (0.45, f),
            (0.46, View(S.FLIGHT, (12, 55), Gauge(12, 0.8, 0.62))),
            (0.47, f),
        ):
            self.assertIsNone(step(t, v).click)
        self.assertEqual(step(0.52, f).click, f.button)
        self.assertIsNone(step(0.61, f).click)
        self.assertAlmostEqual(self.engine.maximum, 0.52)

    def test_unowned_dialog(self):
        for i in range(9):
            self.assertFalse(self.engine.step(i * 0.1, self.dialog).click)

    def test_clip_order_with_actual_fixtures(self):
        events = [
            (0, "lobby"),
            (0.1, "lobby"),
            (1.2, "menu"),
            (1.27, "menu"),
            (4, "loading"),
            (11, "ready"),
            (19, "early"),
            (39, "cloud"),
            (45, "eight"),
            (53, "almost"),
            (53.33, "twelve"),
            (53.39, "twelve"),
            (55.5, "yes"),
            (55.57, "yes"),
            (55.68, "yes"),
            (58, "finish"),
            (60, "return"),
            (61.8, "lobby"),
            (61.93, "lobby"),
            (62.5, "reward"),
            (62.59, "reward"),
            (68, "dim"),
            (68.41, "menu2"),
            (68.48, "menu2"),
            (68.53, "menu2"),
        ]
        commands = []
        walk = []
        for t, name in events:
            p = self.engine.step(t, observe(name))
            if p.click:
                commands.append(p.reason)
            if p.until:
                walk.append(t)
        self.assertEqual(
            commands, ["Start race", "End race", "Confirm exit", "Start race"]
        )
        self.assertEqual(walk, [0.1])
        self.assertEqual(self.engine.stats.success, 1)
        self.assertEqual(self.engine.stats.completed, 1)
        self.assertIsNone(self.engine.maximum)
        self.assertIsNone(self.engine.pending)
        self.assertFalse(self.engine.exit_owned)

    def test_premature_end_reentry_then_success(self):
        e = self.engine
        e.step(0, View(S.READY))
        e.step(2, View(S.FLIGHT))
        e.step(3, View(S.FINISH))
        e.step(4, View(S.REWARDS))
        e.step(4.09, View(S.REWARDS))
        e.step(9, self.entrance)
        self.assertEqual(e.step(9.11, self.entrance).keys, ("S",))
        self.assertEqual(e.stats.completed, 1)
        self.assertEqual(e.stats.success, 0)
        e.step(10, self.menu)
        e.step(10.08, self.menu)
        e.step(18, self.flight)
        self.assertTrue(e.step(18.06, self.flight).click)
        e.step(19, self.dialog)
        e.step(19.08, self.dialog)
        for t in (21, 21.1, 21.19):
            e.step(t, View(S.REWARDS))
        e.step(26, self.entrance)
        e.step(26.11, self.entrance)
        self.assertEqual((e.stats.completed, e.stats.success), (2, 1))
        self.assertAlmostEqual(e.stats.fastest, 17)
        self.assertEqual(e.stats.display()["Success"], "50.0%")

    def test_no_restart(self):
        e = Engine(Config(restart=False))
        e.step(0, View(S.FLIGHT))
        e.step(1, View(S.REWARDS))
        e.step(1.1, View(S.REWARDS))
        e.step(2, self.menu)
        self.assertIsNone(e.step(2.1, self.menu).click)
        self.assertEqual(e.state, State.STOP)

    def test_delayed_load_and_missing_rewards(self):
        e = self.engine
        e.step(0, View(S.LOADING))
        self.assertIsNone(e.step(35, View(S.LOADING)).click)
        e.step(36, View(S.READY))
        e.step(39, View(S.FLIGHT))
        for i in range(35):
            self.assertFalse(e.step(40 + i / 10, self.entrance).keys)
        self.assertTrue(e.step(43.6, self.entrance).keys)
        self.assertEqual(e.stats.completed, 1)

    def test_unknown_timeout_stops(self):
        self.engine.step(0, View())
        self.engine.step(11, View())
        self.assertEqual(self.engine.state, State.RECOVER)
        self.engine.step(61, View())
        self.assertEqual(self.engine.state, State.STOP)


class SteeringTests(unittest.TestCase):
    def test_control_signs_and_lock(self):
        p = Pilot(Config(up="UP", right="RIGHT"))
        v = View(
            S.FLIGHT,
            player=Mark(480, 330, 17),
            rings=[Mark(550, 191, 35), Mark(240, 277, 12)],
        )
        a = p.step(0, v, 0)
        self.assertEqual(set(a.keys), {"UP", "RIGHT"})
        old = p.lock
        v.rings = [Mark(553, 197, 38)]
        p.step(0.04, v, 0.02)
        self.assertIs(old, p.lock)
        self.assertGreater(old.vx, 0)
        v.rings = []
        self.assertIsNone(p.step(0.45, v, 0).target)
        v.player = None
        self.assertFalse(p.step(0.7, v, 0).keys)

    def test_collision_override(self):
        v = View(
            S.FLIGHT,
            player=Mark(480, 330, 17),
            rings=[Mark(500, 354, 54)],
            hazards=[Mark(482, 289, 47, kind="cloud")],
            hp=1,
        )
        a = Pilot(Config()).step(0, v, 0)
        self.assertEqual(a.reason, "Avoid hazard")
        self.assertIn("W", a.keys)
        self.assertNotIn("W", Pilot(Config(avoidance=0)).step(0, v, 0).keys)
