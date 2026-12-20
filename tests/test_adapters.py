from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from celeste_lab import Button as B, Env, Initial, pit_room
from celeste_lab.replay import read_replay, write_replay

try:
    import gymnasium
except ImportError:
    gymnasium = None


class ReplayTests(unittest.TestCase):
    def test_replay_roundtrip(self):
        env = Env(pit_room(gap=5), max_frames=77)
        env.reset(initial=Initial(10, 70, rx=0.25, vx=1))
        actions = bytes([2]*14+[18]+[2]*12+[38]+[2]*50)
        env.advance(actions)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "replay.json"
            write_replay(path, env, actions)
            restored, masks = read_replay(path)
        self.assertEqual(restored.room, env.room)
        self.assertEqual(masks, actions)
        self.assertEqual(restored.advance(masks), env.frame)
        self.assertEqual(restored.state(), env.state())


@unittest.skipIf(gymnasium is None, "Gymnasium es opcional")
class GymTests(unittest.TestCase):
    def test_gym_api(self):
        from gymnasium.utils.env_checker import check_env
        from celeste_lab.gym_env import GymEnv
        check_env(GymEnv(actions=[0, B.RIGHT]), skip_render_check=True)
        env = GymEnv(max_frames=1, actions=[B.RIGHT])
        obs, info = env.reset(seed=4)
        self.assertTrue(env.observation_space.contains(obs))
        self.assertEqual(info["frame"], 0)
        obs, reward, terminated, truncated, info = env.step(0)
        self.assertEqual((reward, terminated, truncated, info["outcome"]), (0, False, True, "timeout"))
        self.assertTrue(env.observation_space.contains(obs))


if __name__ == "__main__":
    unittest.main()
