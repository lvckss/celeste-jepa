"""Formato de replay reproducible para habitaciones y secuencias de acciones."""

from dataclasses import asdict
import json

from .env import Env
from .levels import Goal, Initial, Room


def write_replay(path, env, actions):
    payload = {"version": 1, "room": asdict(env.room), "max_frames": env.max_frames,
               "max_dashes": env.max_dashes, "actions": list(actions)}
    path.write_text(json.dumps(payload, ensure_ascii=False) + "\n", encoding="utf-8")


def read_replay(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["version"] != 1:
        raise ValueError("Versión de replay desconocida")
    room = data["room"]
    if room["initial"] is not None:
        room["initial"] = Initial(**room["initial"])
    if room["goal"] is not None:
        room["goal"] = Goal(**room["goal"])
    actions = bytes(data["actions"])
    if any(a > 63 for a in actions):
        raise ValueError("Máscara inválida en replay")
    return Env(Room(**room), max_frames=data["max_frames"], max_dashes=data["max_dashes"]), actions
