"""Enumera dashes de un fotograma desde un salto tardío común."""

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path

from .env import Button as B, Env

DIRECTIONS = {
    "frente": B.DASH, "←": B.DASH | B.LEFT, "→": B.DASH | B.RIGHT,
    "↑": B.DASH | B.UP, "↖": B.DASH | B.UP | B.LEFT, "↗": B.DASH | B.UP | B.RIGHT,
    "↓": B.DASH | B.DOWN, "↙": B.DASH | B.DOWN | B.LEFT, "↘": B.DASH | B.DOWN | B.RIGHT,
}
SCENARIOS = ("foso", "elevada", "techo")
LATE_JUMP = bytes([B.RIGHT]*17 + [B.RIGHT | B.JUMP])


@dataclass
class Trial:
    wait: int | None
    direction: str
    dash_frame: int | None
    outcome: str
    frame: int
    path: list
    actions: bytes

    @property
    def valid(self):
        return self.dash_frame is not None and self.outcome == "goal"


def compare(env, snapshot, programs):
    """Simula secuencias arbitrarias con sus etiquetas, conservando el estado de entrada."""
    current = env.save()
    try:
        traces = {}
        for label, sequence in programs.items():
            env.restore(snapshot)
            states = [env.state()]
            for action in sequence:
                if env.done:
                    break
                env.tick(action)
                states.append(env.state())
            traces[label] = states
        return traces
    finally:
        env.restore(current)


def recover(name, max_wait=20, horizon=70):
    env = Env(name, max_frames=horizon)
    env.advance(LATE_JUMP)
    state = env.state()
    p = state["player"]
    if env.done or not p or state["has_dashed"] or not (p["grace"] == 0 and p["vy"] > 0 and p["dashes"] > 0):
        raise RuntimeError("El prefijo debe terminar cayendo, fuera del coyote time y con dash")
    start = env.save()

    def run(wait, direction, mask):
        dash_frame = None
        actions = []
        path = [env.state()]
        for t in range(horizon - env.frame):
            if env.done:
                break
            actions.append(mask if t == wait else B.RIGHT)
            env.tick(actions[-1])
            state = env.state()
            if t == wait and state["has_dashed"]:
                dash_frame = state["frame"] - 1
            path.append(state)
        return Trial(wait, direction, dash_frame, env.outcome, env.frame, path, bytes(actions))

    baseline = run(None, "sin dash", None)
    if baseline.outcome != "death":
        raise RuntimeError("La trayectoria de control debe acabar en muerte")
    trials = [baseline]
    for wait in range(max_wait + 1):
        for label, mask in DIRECTIONS.items():
            env.restore(start)
            trials.append(run(wait, label, mask))
    env.restore(start)
    return env, trials


def write_csv(out, trials):
    with out.open("w", newline="", encoding="utf-8") as file:
        csv_file = csv.writer(file)
        csv_file.writerow(("espera", "dirección", "fotograma_dash", "resultado", "fotograma_final", "válido"))
        for t in trials:
            csv_file.writerow((t.wait, t.direction, t.dash_frame, t.outcome, t.frame, int(t.valid)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=(*SCENARIOS, "todos"), default="todos")
    parser.add_argument("--max-wait", type=int, default=20)
    parser.add_argument("--out", type=Path, default=Path("resultados"))
    parser.add_argument("--plot", action="store_true", help="Exportar una figura PNG con Matplotlib")
    parser.add_argument("--view", action="store_true", help="Abrir el visor con todas las trayectorias")
    args = parser.parse_args()
    if args.max_wait < 0:
        parser.error("--max-wait debe ser no negativo")
    args.out.mkdir(parents=True, exist_ok=True)
    for name in SCENARIOS if args.scenario == "todos" else (args.scenario,):
        env, trials = recover(name, args.max_wait)
        write_csv(args.out / f"{name}.csv", trials)
        active = sum(t.dash_frame is not None for t in trials)
        print(f"\n{name} · estado común en {env.frame} · {sum(t.valid for t in trials)}/{active} dashes ejecutados con llegada")
        print("Dirección | Esperas válidas (fotogramas)")
        for direction in DIRECTIONS:
            waits = [str(t.wait) for t in trials if t.valid and t.direction == direction]
            if waits:
                print(f"{direction:^9} | {', '.join(waits)}")
        path_file = args.out / f"{name}_trayectorias.csv"
        with path_file.open("w", newline="", encoding="utf-8") as file:
            csv_file = csv.writer(file)
            csv_file.writerow(("espera", "dirección", "válido", "fotograma", "x", "y", "vx", "vy", "freeze", "resultado"))
            for t in trials:
                for s in t.path:
                    p = s["player"] or {}
                    csv_file.writerow((t.wait, t.direction, int(t.valid), s["frame"],
                                       *(p.get(k) for k in ("x", "y", "vx", "vy")), s["freeze"], s["outcome"]))
        if args.plot:
            from .plot import plot_recoveries
            plot_recoveries(args.out / f"{name}.png", env, trials)
        if args.view:
            from .viewer import Viewer
            Viewer(env, trials=trials).run()


if __name__ == "__main__":
    main()
