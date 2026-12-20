"""Rendimiento de un hilo desde Python sobre una secuencia válida del foso."""

import argparse
import gc
import platform
from statistics import median
from time import perf_counter

from .env import Env
from .experiment import LATE_JUMP, recover


def measure(work, count, repeats):
    times = []
    for _ in range(repeats):
        start = perf_counter()
        work(count)
        times.append(perf_counter()-start)
    return median(times)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episodes", type=int, default=3000)
    parser.add_argument("--snapshots", type=int, default=100_000)
    parser.add_argument("--repeats", type=int, default=5)
    args = parser.parse_args()
    if min(args.episodes, args.snapshots, args.repeats) < 1:
        parser.error("Los recuentos deben ser positivos")
    _, branches = recover("foso")
    sequence = LATE_JUMP + next(t.actions for t in branches if t.valid and t.direction == "↗")
    env = Env("foso")
    initial = env.save()
    env.advance(sequence)
    assert env.success and env.frame == len(sequence)

    def simulate(n, step):
        for _ in range(n):
            env.restore(initial)
            if step is None:
                env.advance(sequence)
            else:
                for a in sequence:
                    step(a)

    def save(n):
        for _ in range(n):
            snapshot = env.save()
            del snapshot

    def restore(n):
        for _ in range(n):
            env.restore(saved)

    def snapshot_cost(label, snapshot_count):
        nonlocal saved
        saved = env.save()
        print(f"Snapshot {label}")
        for name, work in (("guardar y liberar", save), ("restaurar", restore)):
            seconds = measure(work, snapshot_count, args.repeats)
            print(f"  {name:19s} {seconds/snapshot_count*1e6:8.3f} µs/operación")

    saved = initial
    print(f"Python {platform.python_version()} · {platform.machine()} · mediana de {args.repeats}")
    print(f"{len(sequence)} fotogramas por episodio · incluye restaurar el inicio")
    gc_was_enabled = gc.isenabled()
    gc.disable()
    try:
        for name, step in (("advance en C++", None), ("tick desde Python", env.tick),
                           ("step con observación", env.step)):
            simulate(30, step)
            seconds = measure(lambda n: simulate(n, step), args.episodes, args.repeats)
            frames = args.episodes*len(sequence)
            print(f"{name:23s} {frames/seconds:12,.0f} fotogramas/s")
        env.restore(initial)
        snapshot_cost("foso", args.snapshots)
        env.reset(room="clasica:12")
        env.advance(bytes(35))
        snapshot_cost(f"clásica 12 ({len(env.state()['objects'])} interactivos)", args.snapshots)
    finally:
        if gc_was_enabled:
            gc.enable()


if __name__ == "__main__":
    main()
