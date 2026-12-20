import csv
from dataclasses import asdict, is_dataclass, replace
import gc
import json
from pathlib import Path
import random
import unittest

from celeste_lab import Button as B, Env, Goal, Initial, Room, pit_room, scenario
from celeste_lab.experiment import DIRECTIONS, compare, recover
from experiments.geometry_diagnostic import DIAGONAL, evaluate, fit_geometry_policy, geometry_cases, height_check

ROOT = Path(__file__).resolve().parents[1]


def exact(state):
    return json.dumps(state, default=lambda obj: asdict(obj) if is_dataclass(obj) else obj)


class SnapshotTests(unittest.TestCase):
    def assert_replay(self, env, inputs, other=None):
        target = env if other is None else other
        snap = env.save()
        initial = exact(env.state())
        expected = []
        for mask in inputs:
            if env.done:
                break
            expected.append(exact(env.step(mask)))
        target.restore(snap)
        self.assertEqual(exact(target.state()), initial)
        actual = [exact(target.step(mask)) for mask in inputs[:len(expected)]]
        self.assertEqual(actual, expected)

    def test_freeze_and_button_edges(self):
        env = Env()
        env.advance(bytes([B.RIGHT])*18)
        env.tick(B.RIGHT | B.UP | B.DASH)
        self.assertEqual(env.state()["freeze"], 2)
        self.assertTrue(env.state()["player"]["prev_dash"])
        self.assert_replay(env, [38, 38, 38, 18, 18, 2, 0, 16, 2]*6)

    def test_restore_between_instances_and_after_destruction(self):
        env = Env(pit_room(gap=5, roof=(8, 3, 9)))
        env.advance(bytes([2])*18)
        snap = env.save()
        program = bytes([2])*4 + bytes([38]) + bytes([2])*51
        expected = compare(env, snap, {"ref": program})["ref"]
        self.assertEqual(env.frame, 18)
        self.assertEqual(env.outcome, "running")
        env.reset(room="clasica:12")
        del env
        gc.collect()
        target = Env()
        target.restore(snap)
        self.assertEqual(target.room.name, "foso")
        self.assertEqual(exact(target.state()), exact(expected[0]))
        for mask, state in zip(program, expected[1:]):
            self.assertEqual(exact(target.step(mask)), exact(state))

    def test_interactive_state_and_original_room(self):
        rows = [list("." * 16) for _ in range(16)]
        rows[10][2] = "c"
        rows[10][7] = "r"
        rows[10][9] = "s"
        rows[10][11] = "H"
        rows[10][13] = "F"
        rows[12] = list("#" * 16)
        custom = Room.ascii(["".join(row) for row in rows], initial=Initial(16, 72))
        source = Env(custom)
        source.advance(bytes(5))
        objects = source.state()["objects"]
        self.assertEqual(next(o for o in objects if o["type"] == "fall floor")["state"], 1)
        self.assertNotEqual(next(o for o in objects if o["type"] == "platform")["x"], 52)
        self.assert_replay(source, [0]*110, Env("clasica:3"))
        source.reset(room="clasica:3")
        expected = Env("clasica:3")
        self.assertEqual(exact(source.state()), exact(expected.state()))
        source.advance(bytes(14))
        self.assert_replay(source, [0]*22 + [2]*22 + [26, 2, 38] + [2]*50, expected)

    def test_draw_changes_chest_and_orb(self):
        rows = ["."*16]*16
        rows[10] = "....H..........."
        rows[12] = "#"*16
        room = Room.ascii(rows, initial=Initial(34, 88))
        env = Env(room, max_frames=160)
        env.tick(0)
        self.assertTrue(env.state()["pause_player"])
        self.assert_replay(env, [0]*69)
        self.assertFalse(env.state()["pause_player"])
        self.assertTrue(any(o["type"] == "orb" for o in env.state()["objects"]))

    def test_terminal_restore_and_room_transition(self):
        rows = ["."*16]*16
        custom = Room.ascii(rows, initial=Initial(40, -4, vy=-3))
        env = Env(custom)
        initial = env.save()
        before = env.state()
        self.assertEqual(env.tick(B.UP | B.DASH), "exit")
        terminal = env.save()
        expected = exact(env.state())
        env.restore(initial)
        self.assertEqual(env.state(), before)
        env.restore(terminal)
        self.assertEqual(exact(env.state()), expected)
        self.assertEqual(env.advance(bytes(10)), 0)
        env.reset()
        self.assertEqual(env.frame, 0)
        self.assertEqual(env.state()["tiles"], before["tiles"])

    def test_isolation_with_interleaved_rooms(self):
        envs = [Env(pit_room(gap=4)), Env(pit_room(gap=7)), Env("clasica:5")]
        controls = [Env(e.room) for e in envs]
        rng = random.Random(44)
        masks = [rng.randrange(64) for _ in range(110)]
        for a in masks:
            for e in envs:
                if not e.done:
                    e.tick(a)
        for e, c in zip(envs, controls):
            c.advance(masks)
            self.assertEqual(exact(e.state()), exact(c.state()))


class InterfaceTests(unittest.TestCase):
    def test_restrictions_and_observation(self):
        env = Env(actions=[0, B.RIGHT], max_frames=3, observation=lambda s: s["player"]["x"])
        self.assertEqual(env.reset(), 16)
        self.assertEqual(env.step(B.RIGHT), 18)
        with self.assertRaises(ValueError):
            env.advance([B.RIGHT, B.JUMP])
        with self.assertRaises(ValueError):
            env.tick(B.JUMP)
        self.assertEqual(env.frame, 1)
        self.assertEqual(env.advance([0]*20), 2)
        self.assertEqual(env.outcome, "timeout")
        with self.assertRaises(RuntimeError):
            env.tick(B.RIGHT)

    def test_scenario_recoveries(self):
        for name, valid in (("foso", range(7)), ("elevada", range(4)), ("techo", range(4, 7))):
            env, branches = recover(name)
            diagonal = [t.wait for t in branches if t.direction == "↗" and t.valid]
            self.assertEqual(diagonal, list(valid))
            self.assertEqual(branches[0].outcome, "death")
            self.assertEqual(env.frame, 18)
            self.assertEqual(len(branches), 1+21*len(DIRECTIONS))
            self.assertEqual(sum(t.dash_frame is not None for t in branches), 117)
            self.assertTrue(all(t.outcome == "death" and t.frame == t.dash_frame + 1
                                for t in branches if t.wait == 12))
            self.assertTrue(all(t.dash_frame is None for t in branches if t.wait == 13))

    def test_roof_spikes_change_early_dash(self):
        env = Env("techo", max_frames=70)
        clean = Room("sin pinchos de techo", tiles=tuple(0 if t == 27 else t for t in env.room.tiles),
                     initial=env.room.initial, goal=env.room.goal)
        actions = bytes([2]*17+[18, 38]+[2]*55)
        env.advance(actions)
        self.assertEqual(env.outcome, "death")
        env.reset(room=clean)
        env.advance(actions)
        self.assertEqual(env.outcome, "goal")

    def test_geometry_shortcut_and_disjoint_recovery_windows(self):
        self.assertTrue(all(height_check(room) for _, _, room in geometry_cases()))
        room = scenario("techo")
        env = Env(room, max_frames=70)
        early_start = evaluate(env, room.initial, 17)
        late_start = evaluate(env, replace(room.initial, x=23), 17)
        for case, expected in ((early_start, {4, 5, 6}), (late_start, {0, 1, 2, 3})):
            self.assertIsNone(case.issue)
            self.assertEqual({wait for wait, mask in case.wins if mask == DIAGONAL}, expected)
        self.assertTrue(early_start.wins.isdisjoint(late_start.wins))
        chosen = fit_geometry_policy([early_start])
        self.assertIn(chosen, early_start.wins)
        self.assertNotIn(chosen, late_start.wins)

    def test_pilot_recorded_transitions(self):
        rows = [["."]*16 for _ in range(16)]
        for y in range(11, 16):
            rows[y][:5] = ["#"]*5
        for y in range(8, 16):
            rows[y][10:12] = ["#"]*2
        room = Room.ascii(["".join(row) for row in rows], goal=Goal(80, 96, 64),
                          initial=Initial(16, 80, vx=1, grace=6))
        env = Env(room, max_frames=70)
        with (ROOT / "experiments/pilot/datos/ejemplo.csv").open(newline="") as file:
            for row in csv.DictReader(file):
                t = int(row["t"])
                if t == 0:
                    env.reset()
                s = env.state()
                p = s["player"]
                self.assertEqual(t, s["frame"])
                for key in ("x", "y", "grace", "dashes", "dash_time", "prev_jump", "prev_dash"):
                    self.assertEqual(p[key], int(row[key]))
                self.assertEqual(s["freeze"], int(row["freeze"]))
                self.assertEqual(p["jump_buffer"], int(row["buffer"]))
                for key in ("vx", "vy", "rx", "ry"):
                    self.assertAlmostEqual(p[key], float(row[key]), places=8)
                env.tick(int(row["buttons"]))
                self.assertEqual(env.done, bool(int(row["terminal"])))
                self.assertEqual(env.success, bool(int(row["reward"])))


if __name__ == "__main__":
    unittest.main()
