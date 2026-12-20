"""API de simulación. El motor y el menú de acciones viven en capas separadas."""

from dataclasses import dataclass, replace
from enum import IntFlag
from typing import Callable

from . import _native
from .levels import Initial, Room, integer, scenario


class Button(IntFlag):
    LEFT = 1
    RIGHT = 2
    UP = 4
    DOWN = 8
    JUMP = 16
    DASH = 32


OUTCOMES = ("running", "death", "goal", "exit", "timeout")


@dataclass(frozen=True)
class Snapshot:
    _state: _native.Snapshot
    room: Room
    max_frames: int
    max_dashes: int


class Env:
    def __init__(self, room: Room | str = "foso", *, max_frames: int = 600, max_dashes: int = 1,
                 actions=None, observation: Callable[[dict], object] | None = None):
        self._sim = _native.Simulator()
        self._default_room = scenario(room) if isinstance(room, str) else room
        self._default_frames = integer(max_frames, 1, 10**8, "max_frames")
        self._default_dashes = integer(max_dashes, 0, 2, "max_dashes")
        self.actions = None if actions is None else tuple(integer(a, 0, 63, "acción") for a in actions)
        if self.actions is not None and (not self.actions or len(set(self.actions)) != len(self.actions)):
            raise ValueError("El menú debe contener máscaras distintas")
        self._allowed = None if self.actions is None else frozenset(self.actions)
        self.observation = observation
        self.tile_flags = tuple(self._sim.tile_flags())
        self._reset()

    def _reset(self, *, room=None, initial: Initial | None = None):
        room = self._default_room if room is None else scenario(room) if isinstance(room, str) else room
        room = room if initial is None else replace(room, initial=initial)
        i = room.initial
        if i is not None and i.dashes > self._default_dashes:
            raise ValueError("El número inicial de dashes excede max_dashes")
        self._sim.reset(room.classic_id, room.tiles, None if i is None else _native.Initial(*i.values()),
                        None if room.goal is None else _native.Goal(*room.goal.values()),
                        self._default_frames, self._default_dashes)
        self.room = room
        self.max_frames = self._default_frames
        self.max_dashes = self._default_dashes
        self._read_tiles()

    def reset(self, *, room=None, initial: Initial | None = None):
        self._reset(room=room, initial=initial)
        return self.observe()

    def _read_tiles(self):
        self._tile_room = self._sim.room
        ids = self._sim.tiles()
        self._tiles = tuple(tuple(ids[i:i+16]) for i in range(0, 256, 16))

    @property
    def tiles(self):
        if self._tile_room != self._sim.room:
            self._read_tiles()
        return self._tiles

    @property
    def frame(self):
        return self._sim.frame

    @property
    def outcome(self):
        return OUTCOMES[self._sim.status]

    @property
    def done(self):
        return self._sim.status != 0

    @property
    def success(self):
        return self.outcome == ("goal" if self.room.goal is not None else "exit")

    def state(self):
        """Lectura estructurada para diagnóstico, independiente de la observación elegida."""
        state = self._sim.observe()
        state.update(tiles=self.tiles, tile_flags=self.tile_flags, goal=self.room.goal,
                     outcome=self.outcome, done=self.done, success=self.success,
                     remaining=self.max_frames-self.frame)
        return state

    def observe(self):
        state = self.state()
        return state if self.observation is None else self.observation(state)

    def tick(self, action):
        """Un fotograma sin construir la observación. Devuelve el resultado del episodio."""
        action = integer(action, 0, 63, "acción")
        if self._allowed is not None and action not in self._allowed:
            raise ValueError("La acción queda fuera del menú")
        return OUTCOMES[self._sim.step(action)]

    def step(self, action):
        self.tick(action)
        return self.observe()

    def advance(self, actions):
        """Procesa máscaras en C++ y devuelve los fotogramas ejecutados hasta el terminal."""
        actions = actions if isinstance(actions, bytes) else bytes(actions)
        if self._allowed is not None and not self._allowed.issuperset(actions):
            raise ValueError("La secuencia contiene una acción fuera del menú")
        return self._sim.advance(actions)

    def save(self):
        return Snapshot(self._sim.save(), self.room, self.max_frames, self.max_dashes)

    def restore(self, snapshot: Snapshot):
        self._sim.restore(snapshot._state)
        if self.room is not snapshot.room:
            self._tile_room = -1
        self.room = snapshot.room
        self.max_frames = snapshot.max_frames
        self.max_dashes = snapshot.max_dashes
