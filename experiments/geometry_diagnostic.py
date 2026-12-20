"""Check whether recovery can be solved from room geometry alone."""

import argparse
from collections import Counter
import csv
from dataclasses import dataclass, replace
from itertools import product
import json
from pathlib import Path

from celeste_lab import Env, pit_room, scenario
from celeste_lab.experiment import (
    DEFAULT_HORIZON, DEFAULT_JUMP_FRAME, DIRECTIONS, LATE_JUMP, SCENARIOS,
    late_jump_inputs, recovery_menu, recovery_state_issue,
)

POSITIONS = (16, 23)
SPEEDS = (0.5, 1.0)
RESIDUALS = (-0.375, 0.0, 0.375)
JUMP_FRAMES = (16, 17, 18)
RIGHT = b"\x02"
PROGRAMS = {
    (wait, int(mask)): RIGHT*wait + bytes([mask]) + RIGHT*DEFAULT_HORIZON
    for wait, _, mask in recovery_menu()
}
DIAGONAL = int(DIRECTIONS["↗"])


def geometry_cases():
    for gap, family in product(range(4, 9), SCENARIOS):
        roof = (5 + gap - 2, 3, 9) if family == "techo" else None
        yield family, gap, pit_room(name=family, gap=gap, rise=int(family == "elevada"), roof=roof)


def height_policy(goal_y):
    return (0 if goal_y == 80 else 4, DIAGONAL)


def height_check(room):
    env = Env(room, max_frames=DEFAULT_HORIZON)
    env.advance(LATE_JUMP + PROGRAMS[height_policy(room.goal.y)])
    return env.success


@dataclass
class Case:
    x: int
    vx: float
    rx: float
    ry: float
    jump_frame: int
    issue: str | None
    wins: set[tuple[int, int]]


def evaluate(env, initial, jump_frame):
    env.reset(initial=initial)
    env.advance(late_jump_inputs(jump_frame))
    issue = recovery_state_issue(env.state())
    wins = set()
    if issue is None:
        start = env.save()
        env.advance(RIGHT*DEFAULT_HORIZON)
        if env.outcome != "death":
            issue = "control_" + env.outcome
        else:
            for program, masks in PROGRAMS.items():
                env.restore(start)
                env.advance(masks)
                if env.success:
                    wins.add(program)
            env.restore(start)
    return Case(initial.x, initial.vx, initial.rx, initial.ry, jump_frame, issue, wins)


def fit_geometry_policy(calibration):
    """Select one fixed continuation for this geometry using calibration contexts."""
    counts = Counter(plan for case in calibration if case.issue is None for plan in case.wins)
    if not counts:
        return None  # Continue right without a dash.
    return max(PROGRAMS, key=counts.__getitem__)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("resultados/geometry_diagnostic.csv"))
    args = parser.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)

    original = sum(height_check(scenario(name)) for name in SCENARIOS)
    print(f"Height heuristic: {original}/{len(SCENARIOS)} original rooms")
    cases = list(geometry_cases())
    print(f"Height heuristic: {sum(height_check(room) for _, _, room in cases)}/{len(cases)} geometry variants")
    fixed_geometry = scenario("techo")
    probe = Env(fixed_geometry, max_frames=DEFAULT_HORIZON)
    for x in POSITIONS:
        case = evaluate(probe, replace(fixed_geometry.initial, x=x), DEFAULT_JUMP_FRAME)
        windows = sorted(wait for wait, mask in case.wins if mask == DIAGONAL)
        print(f"Same roof geometry, initial x={x}: diagonal waits {windows}")

    fields = ("family", "gap", "goal_y", "split", "x", "vx", "rx", "ry", "jump_frame",
              "status", "recovery_count", "winning_programs", "height_win",
              "geometry_wait", "geometry_mask", "geometry_win")
    counts = Counter()
    excluded = Counter()
    with args.out.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        for family, gap, room in cases:
            env = Env(room, max_frames=DEFAULT_HORIZON)
            runs = [evaluate(env, replace(room.initial, x=x, vx=vx, rx=rx, ry=ry), jump_frame)
                    for x, vx, rx, ry, jump_frame in product(
                        POSITIONS, SPEEDS, RESIDUALS, RESIDUALS, JUMP_FRAMES)]
            chosen = fit_geometry_policy(c for c in runs if c.x == POSITIONS[0])
            for c in runs:
                split = "calibration" if c.x == POSITIONS[0] else "evaluation"
                eligible = c.issue is None
                height_win = height_policy(room.goal.y) in c.wins
                geometry_win = chosen in c.wins
                if split == "evaluation":
                    if eligible:
                        counts.update(eligible=1, solvable=bool(c.wins), height=height_win, geometry=geometry_win)
                    else:
                        excluded[c.issue] += 1
                writer.writerow(dict(
                    family=family, gap=gap, goal_y=room.goal.y, split=split,
                    x=c.x, vx=c.vx, rx=c.rx, ry=c.ry, jump_frame=c.jump_frame, status=c.issue or "eligible",
                    recovery_count=len(c.wins) if eligible else None,
                    winning_programs=json.dumps(sorted(c.wins)) if eligible else None,
                    height_win=int(height_win) if eligible else None,
                    geometry_wait=chosen[0] if chosen else None, geometry_mask=chosen[1] if chosen else None,
                    geometry_win=int(geometry_win) if eligible and split == "evaluation" else None,
                ))
    print(f"Held-out x=23: {counts['eligible']} eligible, {sum(excluded.values())} excluded ({dict(excluded)})")
    for label, key in (("Height heuristic", "height"), ("Fitted geometry policy", "geometry"),
                       ("Enumeration oracle", "solvable")):
        print(f"{label}: {counts[key]}/{counts['eligible']} on eligible held-out contexts")
    print(args.out)


if __name__ == "__main__":
    main()
