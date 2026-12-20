"""Adaptador opcional. Importar este módulo requiere `celeste-lab[gym]`."""

import gymnasium as gym
from gymnasium import spaces
import numpy as np

from .env import Env, OUTCOMES

PLAYER_FIELDS = (
    "x", "y", "vx", "vy", "rx", "ry", "on_ground", "wall_left", "wall_right",
    "wall_jump_left", "wall_jump_right", "on_ice", "grace", "jump_buffer", "dashes",
    "dash_time", "dash_effect_time", "prev_jump", "prev_dash", "facing_left",
)
GLOBAL_FIELDS = ("freeze", "pause_player", "max_dashes", "buttons", "remaining", "has_dashed",
                 "has_key", "got_fruit", "prev_got_fruit", "restart_delay")


def default_observation(state):
    p = state["player"]
    char = [p[f] for f in PLAYER_FIELDS] + [*p["dash_target"], *p["dash_accel"]] if p else [0]*24
    goal = state["goal"]
    return {
        "player": np.asarray(char, dtype=np.float32),
        "has_player": int(p is not None),
        "tiles": np.asarray(state["tiles"], dtype=np.uint8),
        "global": np.asarray([state[f] for f in GLOBAL_FIELDS], dtype=np.float32),
        "goal": np.array([goal.left, goal.right, goal.y, goal.full_support] if goal else [-1]*4,
                         dtype=np.float32),
        "outcome": OUTCOMES.index(state["outcome"]),
    }


class GymEnv(gym.Env):
    """Usa índices en un menú fijo. El simulador subyacente acepta máscaras."""
    metadata = {"render_modes": [], "render_fps": 30}

    def __init__(self, room="foso", *, actions=None, max_frames=600, max_dashes=1,
                 observation=None, observation_space=None):
        if (observation is None) != (observation_space is None):
            raise ValueError("Proporciona juntos observation y observation_space")
        self.action_masks = tuple(range(64)) if actions is None else tuple(actions)
        self.sim = Env(room, actions=self.action_masks, max_frames=max_frames, max_dashes=max_dashes,
                       observation=default_observation if observation is None else observation)
        self.action_space = spaces.Discrete(len(self.action_masks))
        self.observation_space = (spaces.Dict({
            "player": spaces.Box(-np.inf, np.inf, (24,), np.float32),
            "has_player": spaces.Discrete(2),
            "tiles": spaces.Box(0, 255, (16, 16), np.uint8),
            "global": spaces.Box(0, np.inf, (len(GLOBAL_FIELDS),), np.float32),
            "goal": spaces.Box(-1, 128, (4,), np.float32),
            "outcome": spaces.Discrete(len(OUTCOMES)),
        }) if observation_space is None else observation_space)
        self.render_mode = None

    def _info(self):
        return {"outcome": self.sim.outcome, "success": self.sim.success, "frame": self.sim.frame}

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        return self.sim.reset(**(options or {})), self._info()

    def step(self, action):
        if not self.action_space.contains(action):
            raise ValueError("Índice de acción fuera del menú")
        obs = self.sim.step(self.action_masks[int(action)])
        truncated = self.sim.outcome == "timeout"
        return obs, float(self.sim.success), self.sim.done and not truncated, truncated, self._info()
