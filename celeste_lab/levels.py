"""Habitaciones de 16×16 teselas y estados iniciales, en coordenadas de Cppleste."""

from dataclasses import dataclass, fields
from math import isfinite
from operator import index

TILE_IDS = {
    ".": 0, "#": 32, "^": 17, "v": 27, "<": 59, ">": 43, "p": 1,
    "b": 22, "c": 23, "s": 18, "l": 11, "r": 12, "f": 26, "F": 28,
    "w": 64, "k": 8, "h": 20, "H": 96,
}
SPIKES = (17, 27, 43, 59)


def integer(value, low, high, name):
    value = index(value)
    if not low <= value <= high:
        raise ValueError(f"{name} debe estar en [{low}, {high}]")
    return value


@dataclass(frozen=True)
class Initial:
    x: int
    y: int
    vx: float = 0
    vy: float = 0
    rx: float = 0
    ry: float = 0
    grace: int = 0
    dashes: int = 1

    def values(self):
        integer(self.x, -1, 121, "x")
        integer(self.y, -4, 128, "y")
        integer(self.grace, 0, 6, "grace")
        integer(self.dashes, 0, 2, "dashes")
        for value, limit in ((self.vx, 16), (self.vy, 16), (self.rx, 0.5), (self.ry, 0.5)):
            if not isfinite(value) or abs(value) > limit:
                raise ValueError("Velocidad o residuo inicial fuera de rango")
        return tuple(getattr(self, f.name) for f in fields(self))


@dataclass(frozen=True)
class Goal:
    left: int
    right: int
    y: int
    full_support: bool = True

    def values(self):
        integer(self.left, 0, 127, "left")
        integer(self.right, self.left + 1, 128, "right")
        integer(self.y, 0, 128, "y")
        return self.left, self.right, self.y, self.full_support


@dataclass(frozen=True)
class Room:
    name: str
    classic_id: int = 0
    tiles: tuple[int, ...] | None = None
    initial: Initial | None = None
    goal: Goal | None = None

    def __post_init__(self):
        integer(self.classic_id, 0, 30, "classic_id")
        if self.tiles is not None:
            if self.classic_id != 0 or len(self.tiles) != 256 or self.initial is None:
                raise ValueError("Una sala propia requiere 256 teselas y una posición inicial")
            object.__setattr__(self, "tiles", tuple(integer(t, 0, 255, "tesela") for t in self.tiles))

    @classmethod
    def classic(cls, number, *, initial=None, goal=None):
        return cls(f"clásica {number}", number, initial=initial, goal=goal)

    @classmethod
    def ascii(cls, rows, *, initial=None, goal=None, name="personalizada"):
        rows = rows.strip().splitlines() if isinstance(rows, str) else rows
        rows = tuple(row.strip() for row in rows)
        if len(rows) != 16 or any(len(row) != 16 for row in rows):
            raise ValueError("La sala debe tener 16 filas de 16 caracteres")
        chars = "".join(rows)
        if set(chars) - TILE_IDS.keys():
            raise ValueError(f"Teselas desconocidas: {sorted(set(chars) - TILE_IDS.keys())}")
        if chars.count("p") > 1:
            raise ValueError("Solo se admite un marcador p")
        if initial is None and "p" in chars:
            i = chars.index("p")
            initial = Initial(i % 16 * 8, i // 16 * 8)
        return cls(name, tiles=tuple(TILE_IDS[c] for c in chars), initial=initial, goal=goal)


def pit_room(*, name="foso", origin_width=5, origin_row=11, gap=4, rise=0,
             target_width=None, spikes_row=15, roof=None, initial=None, full_support=True):
    """Medidas en teselas. roof=(columna, ancho, fila de pinchos), o None."""
    origin_width = integer(origin_width, 1, 14, "origin_width")
    origin_row = integer(origin_row, 1, 15, "origin_row")
    gap = integer(gap, 1, 15 - origin_width, "gap")
    left = origin_width + gap
    target_width = 16 - left if target_width is None else integer(target_width, 1, 16-left, "target_width")
    right = left + target_width
    top = integer(origin_row - index(rise), 1, 15, "fila de destino")
    spikes_row = integer(spikes_row, 0, 15, "spikes_row")

    room = [["."] * 16 for _ in range(16)]
    for x0, x1, row in ((0, origin_width, origin_row), (left, right, top)):
        for y in range(row, 16):
            room[y][x0:x1] = ["#"] * (x1-x0)
    room[spikes_row][origin_width:left] = ["^"] * gap
    if roof is not None:
        x, width, row = roof
        x = integer(x, 0, 15, "columna de techo")
        width = integer(width, 1, 16-x, "ancho de techo")
        row = integer(row, 1, min(top, origin_row)-1, "fila de techo")
        for y in range(row + 1):
            room[y][x:x+width] = ["v" if y == row else "#"] * width
    if initial is None:
        initial = Initial(min(16, 8 * (origin_width-1)), 8 * (origin_row-1), vx=1, grace=6)
    return Room.ascii(["".join(row) for row in room], initial=initial, name=name,
                      goal=Goal(left*8, right*8, top*8, full_support))


def scenario(name):
    if name == "foso":
        return pit_room()
    if name == "elevada":
        return pit_room(name=name, rise=1)
    if name == "techo":
        return pit_room(name=name, roof=(7, 3, 9))
    if name.startswith("clasica:"):
        return Room.classic(int(name.split(":", 1)[1]))
    raise ValueError(f"Escenario desconocido: {name}")
