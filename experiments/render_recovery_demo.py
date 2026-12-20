"""Render the README animation from the exact roof-room rollouts."""

import argparse
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
import random

from PIL import Image, ImageColor, ImageDraw, ImageFont

from celeste_lab import Env, scenario
from celeste_lab.experiment import DEFAULT_HORIZON, LATE_JUMP, recover

BACKGROUND = "#120a28"
PANEL = "#1a1234"
BORDER = "#393255"
TEXT = "#f4efff"
MUTED = "#b5accd"
CYAN = "#35ebdb"
PINK = "#fe819b"
GOLD = "#ffca81"
SCALE = 3
OFFSET = (8, -49)
SCENE_SIZE = (144, 84)
SIZE = (932, 470)


@dataclass
class Panel:
    start_x: int
    env: Env
    prefix: list
    branches: dict
    impact_tile: tuple[int, int]


def sample(start_x):
    base = scenario("techo")
    room = replace(base, initial=replace(base.initial, x=start_x))
    env, trials = recover(room)
    branches = {t.wait: t for t in trials if t.direction == "↗" and t.wait in (0, 4)}
    prefix_env = Env(room, max_frames=DEFAULT_HORIZON)
    prefix = [prefix_env.state()] + [prefix_env.step(mask) for mask in LATE_JUMP]
    assert prefix[-1] == env.state()

    # Find the spike involved by replaying the failed dash with one ceiling tile removed.
    failed = next(t for t in branches.values() if t.outcome == "death")
    impacts = []
    for index, tile in enumerate(room.tiles):
        if tile != 27:  # Down-facing spike.
            continue
        alternate = list(room.tiles)
        alternate[index] = 0
        prefix_env.reset(room=replace(room, tiles=tuple(alternate)))
        prefix_env.advance((LATE_JUMP + failed.actions)[:failed.frame])
        if prefix_env.outcome != "death":
            impacts.append((index % 16, index // 16))
    impact_tile, = impacts
    return Panel(start_x, env, prefix, branches, impact_tile)


def scene_xy(x, y):
    return int(x + OFFSET[0]), int(y + OFFSET[1])


def pixel_box(draw, x, y, w, h, color):
    draw.rectangle((x, y, x + w - 1, y + h - 1), fill=color)


def spikes(draw, x, y, upward, flash=False):
    colors = ("#e05a88", "#ffa0aa") if not flash else (PINK, "#fff0db")
    for start in (0, 4):
        for row, width in enumerate((4, 3, 1)):
            at = y + 7 - row if upward else y + row
            pixel_box(draw, x + start + (4-width)//2, at, width, 1, colors[int(row > 0)])


def terrain(env):
    scene = Image.new("RGB", SCENE_SIZE, "#160e31")
    draw = ImageDraw.Draw(scene)
    rng = random.Random(18)
    for _ in range(55):
        x, y = rng.randrange(144), rng.randrange(84)
        draw.point((x, y), fill=rng.choice(("#362747", "#494066", "#63547e")))
    draw.polygon(((0, 48), (22, 23), (36, 39), (64, 18), (94, 43), (116, 22), (144, 40),
                  (144, 84), (0, 84)), fill="#211840")
    draw.polygon(((0, 65), (14, 58), (30, 66), (52, 48), (83, 64), (111, 44), (144, 62),
                  (144, 84), (0, 84)), fill="#2a2150")
    for j, row in enumerate(env.tiles):
        for i, tile in enumerate(row):
            x, y = scene_xy(8*i, 8*j)
            if tile in (17, 27):
                spikes(draw, x, y, upward=tile == 17)
            if not env.tile_flags[tile] & 1:
                continue
            tone = ("#333259", "#363961", "#303451")[(i + 2*j) % 3]
            pixel_box(draw, x, y, 8, 8, tone)
            pixel_box(draw, x, y+7, 8, 1, "#272745")
            pixel_box(draw, x+7, y+1, 1, 6, "#292843")
            pixel_box(draw, x+1+i%3, y+2+j%3, 3, 1, "#43466d")
            if j and not env.tile_flags[env.tiles[j-1][i]] & 1:
                pixel_box(draw, x, y, 8, 1, "#8582ae")
                pixel_box(draw, x, y+1, 8, 1, "#595983")
    goal = env.room.goal
    x, y = scene_xy(goal.left, goal.y)
    pixel_box(draw, x, y, goal.right-goal.left, 1, "#50c4ba")
    pixel_box(draw, x+6, y-12, 1, 12, "#72bec5")
    draw.polygon(((x+7, y-12), (x+13, y-12), (x+10, y-9), (x+7, y-9)), fill=CYAN)
    return scene


def actor(draw, state, color, ghost=False):
    p = state["player"]
    x, y = scene_xy(p["x"], p["y"])
    if ghost:
        draw.rectangle((x, y+1, x+6, y+7), outline=color)
        pixel_box(draw, x+3, y+2, 3, 1, color)
        return
    palette = {"o": "#08091c", "a": color, "h": "#e4ffff", "v": "#173451",
               "b": "#496b91", "s": "#273552"}
    sprite = ("..ooo..", ".oahho.", "oaaavvo", "oaaavvo", ".oabao.", ".obsso.", ".oo.oo.")
    for dy, row in enumerate(sprite):
        for dx, k in enumerate(row):
            if k != ".":
                draw.point((x+dx, y+1+dy), fill=palette[k])


def center(state):
    p = state["player"]
    return scene_xy(p["x"]+3, p["y"]+5)


def tint(color, alpha):
    return (*ImageColor.getrgb(color), alpha)


def dash_marker(draw, x, y, age, color):
    # The marker is anchored to the pose at the dash input, before the next movement.
    radius = 4 + min(age, 3)
    draw.rectangle((x-radius, y-radius, x+radius, y+radius), outline=tint(color, 240-28*age))
    draw.line((x+3, y-3, x+9, y-9), fill=tint(color, 255), width=1)
    draw.line((x+5, y-9, x+9, y-9, x+9, y-5), fill=tint(color, 255), width=1)


def scene_frame(panel, backdrop, absolute, phase):
    scene = backdrop.copy()
    draw = ImageDraw.Draw(scene)
    fork = panel.env.frame
    if phase != "branches":
        actor(draw, panel.prefix[absolute], CYAN)
        if phase in ("jump", "decision"):
            x, y = center(panel.prefix[absolute])
            color = GOLD if phase == "jump" else CYAN
            for ox, oy in ((-6, -7), (6, -7), (-6, 5), (6, 5)):
                draw.point((x+ox, y+oy), fill=color)
        return scene

    overlay = Image.new("RGBA", SCENE_SIZE)
    overlay_draw = ImageDraw.Draw(overlay)
    # Draw the unsuccessful branch first so the solid agent stays identifiable.
    for trial in sorted(panel.branches.values(), key=lambda t: t.valid):
        color = CYAN if trial.valid else PINK
        i = min(absolute - fork, len(trial.path)-1)
        poses = [s for s in trial.path[:i+1] if s["player"]]
        points = [center(s) for s in poses]
        if len(points) > 1:
            overlay_draw.line(points, fill=tint(color, 160 if trial.valid else 102), width=1)
        state = trial.path[i]
        if state["player"]:
            actor(overlay_draw, state, tint(color, 145) if not trial.valid else color, ghost=not trial.valid)
        if trial.dash_frame is not None and 0 <= absolute - trial.dash_frame <= 5:
            event_state = trial.path[trial.dash_frame - fork]
            dash_marker(overlay_draw, *center(event_state), absolute - trial.dash_frame, color)
        if state["outcome"] == "death":
            tx, ty = panel.impact_tile
            x, y = scene_xy(tx*8, ty*8)
            spikes(overlay_draw, x, y, upward=False, flash=True)
            overlay_draw.line((x+1, y-1, x+6, y-1), fill=tint(PINK, 215))
            if absolute - trial.frame <= 5:
                for dx, dy in ((0, 5), (2, 7), (7, 5), (9, 3), (6, 9), (-1, 8)):
                    overlay_draw.point((x+dx, y+dy), fill="#ffe5dd")
    return Image.alpha_composite(scene.convert("RGBA"), overlay).convert("RGB")


@lru_cache(maxsize=None)
def font(size):
    return ImageFont.load_default(size=size)


def status_mark(draw, x, y, passed, color):
    if passed:
        draw.line((x, y+5, x+4, y+9, x+12, y), fill=color, width=3)
    else:
        draw.line((x+1, y+1, x+10, y+10), fill=color, width=3)
        draw.line((x+10, y+1, x+1, y+10), fill=color, width=3)


PHASES = {
    "run": ("APPROACH", "Both agents run right. Their starting positions differ by 7 px."),
    "jump": ("LATE JUMP", "Jump is pressed after the agents have left the ledge."),
    "decision": ("RECOVERY DECISION", "Dash up-right now or wait four frames?"),
    "branches": ("DASH COMPARISON", "Solid agent: successful branch. Pink outline: alternate dash."),
}


def paint(panels, backdrops, absolute, phase):
    img = Image.new("RGB", SIZE, BACKGROUND)
    draw = ImageDraw.Draw(img)
    width, _ = SIZE
    tag, message = PHASES[phase]
    draw.text((20, 15), "Recovering a late jump", fill=TEXT, font=font(26))
    draw.text((width-20, 20), f"SIM FRAME {absolute:02}", fill=MUTED, font=font(14), anchor="ra")
    accent = GOLD if phase == "jump" else CYAN
    draw.text((20, 52), tag, fill=accent, font=font(14))
    draw.text((189, 50), message, fill=TEXT, font=font(16))

    for column, (panel, backdrop) in enumerate(zip(panels, backdrops)):
        left = 16 + column*456
        draw.rounded_rectangle((left, 82, left+443, 450), radius=8, fill=PANEL, outline=BORDER, width=1)
        draw.text((left+13, 94), f"Start x = {panel.start_x} px", fill=TEXT, font=font(19))
        if phase == "branches":
            relative = absolute - panel.env.frame
            draw.text((left+429, 98), f"+{relative} frames", fill=MUTED, font=font(14), anchor="ra")
        scene = scene_frame(panel, backdrop, absolute, phase)
        img.paste(scene.resize((SCENE_SIZE[0]*SCALE, SCENE_SIZE[1]*SCALE), Image.Resampling.NEAREST),
                  (left+6, 125))

        for row, wait in enumerate((0, 4)):
            trial = panel.branches[wait]
            y = 390 + row*28
            ended = phase == "branches" and absolute >= trial.frame
            fired = phase == "branches" and trial.dash_frame is not None and absolute >= trial.dash_frame
            color = (CYAN if trial.valid else PINK) if fired else MUTED
            draw.text((left+13, y), "Dash now" if wait == 0 else "Wait 4 frames", fill=color, font=font(16))
            if ended:
                status_mark(draw, left+301, y+3, trial.valid, color)
                result = "Lands" if trial.valid else "Ceiling hit"
                draw.text((left+322, y), result, fill=color, font=font(16))
            elif fired:
                dash_age = absolute - trial.dash_frame
                draw.text((left+322, y), "Dash input" if dash_age <= 5 else "In flight", fill=color, font=font(16))
    return img


def render(path):
    panels = [sample(x) for x in (16, 23)]
    backdrops = [terrain(p.env) for p in panels]
    fork = panels[0].env.frame
    end = max(t.frame for p in panels for t in p.branches.values())
    timing = [(t, "run", 500 if t == 0 else 52 if t < 12 else 85) for t in range(fork)]
    timing += [(fork, "jump", 610), (fork, "decision", 720)]
    timing += [(t, "branches", 1750 if t == end else 110) for t in range(fork, end+1)]
    frames = [paint(panels, backdrops, t, phase) for t, phase, _ in timing]
    # A shared palette keeps unchanged pixels identical across frames for GIF delta compression.
    samples = (0, fork, fork+1, fork+2, (fork+2+len(frames))//2, len(frames)-1)
    colors = Image.new("RGB", (SIZE[0], SIZE[1]*len(samples)))
    for row, i in enumerate(samples):
        colors.paste(frames[i], (0, row*SIZE[1]))
    palette = colors.quantize(colors=160)
    frames = [frame.quantize(palette=palette, dither=Image.Dither.NONE) for frame in frames]
    path.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(path, save_all=True, append_images=frames[1:],
                   duration=[ms for _, _, ms in timing], loop=0, disposal=1, optimize=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("assets/recovery-demo.gif"))
    render(parser.parse_args().out)
