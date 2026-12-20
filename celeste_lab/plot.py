"""Figura reproducible sin servidor gráfico para la comparación contrafactual."""

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.patches import Polygon, Rectangle


def draw_terrain(ax, env):
    for y, row in enumerate(env.tiles):
        for x, tile in enumerate(row):
            if env.tile_flags[tile] & 1:
                ax.add_patch(Rectangle((8*x, 8*y), 8, 8, facecolor="#e2e8ee", edgecolor="none"))
            if tile in (17, 27):
                edge, tip = (8, 4) if tile == 17 else (0, 4)
                ax.add_patch(Polygon([(8*x, 8*y+edge), (8*x+4, 8*y+tip), (8*x+8, 8*y+edge)],
                                     facecolor="#ce685b", edgecolor="none"))
    goal = env.room.goal
    ax.hlines(goal.y, goal.left, goal.right, color="#12614d", linewidth=2)


def plot_recoveries(path, env, trials):
    baseline = trials[0]
    diagonal = [t for t in trials if t.direction == "↗" and t.dash_frame is not None]
    immediate = diagonal[0] if diagonal else None
    other = next((t for t in diagonal if immediate and t.valid != immediate.valid), None)
    if other is None and len(diagonal) > 1:
        other = diagonal[-1]
    selected = [baseline] + [t for t in (immediate, other) if t is not None]
    fig = Figure(figsize=(7.1, 5.3), layout="constrained")
    FigureCanvasAgg(fig)
    ax = fig.add_subplot()
    draw_terrain(ax, env)
    for t, color in zip(selected, ("#555969", "#a93a59", "#096c8d")):
        points = [(p["x"]+4, p["y"]+5.5) for s in t.path if (p := s["player"])]
        px, py = zip(*points)
        result = {"goal": "llega", "death": "muere", "timeout": "agota el horizonte", "exit": "sale"}[t.outcome]
        label = "Sin dash" if t.wait is None else f"Dash ↗ tras {t.wait} fotogramas"
        ax.plot(px, py, color=color, linewidth=1.6, linestyle="-" if t.valid else "--",
                label=f"{label} · {result}")
        if t.dash_frame is not None:
            k = t.dash_frame - env.frame
            ax.scatter(px[k], py[k], color=color, marker="D", s=32, zorder=4)
        ax.scatter(px[-1], py[-1], color=color, marker="o" if t.valid else "x", s=40, zorder=4)
    ax.set(title=f"{env.room.name.capitalize()} · ramas desde el fotograma {env.frame}",
           xlabel="x (píxeles)", ylabel="y (píxeles)", xlim=(24, 128), ylim=(128, 40))
    ax.set_aspect("equal")
    ax.legend(loc="upper left", fontsize=9)
    fig.savefig(path, dpi=160)
