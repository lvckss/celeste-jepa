"""Render a side-by-side GIF of the fixed-geometry recovery example."""

import argparse
from dataclasses import replace
from pathlib import Path

from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from celeste_lab import scenario
from celeste_lab.experiment import recover
from celeste_lab.plot import draw_terrain


def render(path):
    room = scenario("techo")
    fig = Figure(figsize=(8, 3.9), layout="constrained")
    FigureCanvasAgg(fig)
    fig.suptitle("Same room, different recovery windows", fontweight="bold")
    artists = []
    for ax, x in zip(fig.subplots(1, 2), (16, 23)):
        env, trials = recover(replace(room, initial=replace(room.initial, x=x)))
        draw_terrain(ax, env)
        ax.set(title=f"Initial x = {x} px", xlim=(36, 112), ylim=(127, 57), aspect="equal")
        ax.set_xticks([])
        ax.set_yticks([])
        for wait, color in ((0, "#7735a5"), (4, "#087894")):
            trial = next(t for t in trials if t.wait == wait and t.direction == "↗")
            xs, ys = zip(*[(p["x"]+4, p["y"]+5.5) for s in trial.path if (p := s["player"])])
            line, = ax.plot([], [], lw=1.6, color=color, linestyle="-" if trial.valid else "--")
            dot, = ax.plot([], [], ls="none", marker="o", ms=5, color=color)
            end = "lands" if trial.valid else "fails"
            label = ax.text(0.03, 0.96 - wait*0.075/4, f"Dash after {wait} frames", transform=ax.transAxes,
                            va="top", fontsize=9, color=color)
            artists.append((xs, ys, trial, line, dot, label, end))
    frame_text = fig.supxlabel("", fontsize=9)
    length = max(len(branch.path) for _, _, branch, *_ in artists)

    def update(frame):
        frame_text.set_text(f"{min(frame, length-1)} frames after the recovery decision")
        for xs, ys, branch, line, dot, label, end in artists:
            i = min(frame, len(xs)-1)
            line.set_data(xs[:i+1], ys[:i+1])
            dot.set_data([xs[i]], [ys[i]])
            finished = frame >= len(branch.path)-1
            dot.set_marker(("o" if branch.valid else "x") if finished else "o")
            label.set_text(f"Dash after {branch.wait} frames" + (f" · {end}" if finished else ""))

    path.parent.mkdir(parents=True, exist_ok=True)
    animation = FuncAnimation(fig, update, frames=length+14, interval=100)
    animation.save(path, dpi=105, writer=PillowWriter(fps=10))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("assets/recovery.gif"))
    render(parser.parse_args().out)
