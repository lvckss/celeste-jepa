"""Render three up-right dash timings from the same missed jump in the roof room."""

import argparse
from functools import lru_cache
import math
from pathlib import Path
import random

from PIL import Image, ImageDraw, ImageFont

from celeste_lab import Env, scenario
from celeste_lab.experiment import DEFAULT_HORIZON, LATE_JUMP, recover

WAITS = (0, 5, 9)
SIZE = (1200, 484)
REVEAL = 36  # The late dash has already peaked below the ledge by this point.
BACKGROUND, TEXT, MUTED = "#100e24", "#f7f5ff", "#bbb7d6"
CYAN, PINK, GOLD = "#5df3d7", "#ff789c", "#ffd77d"
SPRITE = ("..wwww..", ".wccccw.", "wckkkkkc", "wckwwkwk",
          "cckkkkkc", ".bccccb.", ".ck..kc.", "kkk..kkk")
COLORS = {"w": TEXT, "c": CYAN, "k": "#0b102b", "b": "#4782af"}


def sample():
    room = scenario("techo")
    env, trials = recover(room)
    up_right = {t.wait: t for t in trials if t.direction == "↗"}
    window = {wait for wait, trial in up_right.items() if trial.valid}
    outcomes = tuple(up_right[w].outcome for w in WAITS)
    if window != {4, 5, 6} or outcomes != ("death", "goal", "timeout"):
        raise ValueError("The reference rollouts changed. Review the demo and README labels.")

    runner = Env(room, max_frames=DEFAULT_HORIZON)
    prefix = [runner.state()] + [runner.step(action) for action in LATE_JUMP]
    if prefix[-1] != env.state():
        raise ValueError("The approach must end at the shared recovery state.")

    # Frame zero is the snapshot. Keep the final live pose for the impact marker.
    tracks = {}
    for wait in WAITS:
        path = prefix[:-1] + up_right[wait].path
        tracks[wait] = {
            t: (p["x"] - 8, p["y"] - 56)
            for t, state in enumerate(path, start=-env.frame)
            if (p := state["player"]) is not None
        }
    return tracks, window, env.tiles


def terrain(tiles):
    """Pixel art for the 96 × 72 crop at (8, 56) of the reference room."""
    rng = random.Random(22)
    world = Image.new('RGB', (96, 72), '#181538')
    draw = ImageDraw.Draw(world)
    for j in range(72):
        draw.line((0, j, 95, j), fill=(24 + j // 2, 20 + j // 3, 56 + j))
    for j in range(68):
        x, y = (rng.randrange(96), rng.randrange(49))
        draw.point((x, y), rng.choice(['#554a88', '#514b85', '#7773a2']))
    for x, y in [(15, 10), (84, 18), (41, 26), (51, 6)]:
        draw.line((x, y - 1, x, y + 1), '#8979b3')
        draw.line((x - 1, y, x + 1, y), '#8979b3')
        draw.point((x, y), '#f4edff')
    for x, y, w in [(0, 19, 21), (23, 12, 17), (39, 21, 17), (63, 25, 26), (90, 13, 22)]:
        draw.polygon([(x - w, y + 26), (x, y), (x + w, y + 26)], fill='#393362')
        draw.polygon([(x, y), (x + w, y + 26), (x + 3, y + 17), (x + 5, y + 18), (x - 2, y + 5)], fill='#2b2756')
        draw.polygon([(x, y), (x + 4, y + 5), (x + 1, y + 4), (x, y + 6), (x - 1, y + 4), (x - 4, y + 6)], fill='#69609b')
    for x, y in [(0, 35), (22, 26), (48, 38), (80, 29), (95, 31)]:
        draw.polygon([(x - 26, y + 26), (x, y), (x + 26, y + 26)], fill='#28254d')
    for x in range(32, 64):
        height = rng.randrange(4, 18)
        draw.line((x, 71, x, 71 - height), '#201d41')
    for x in range(0, 96, 8):
        for y in range(0, 72, 8):
            if tiles[(y + 56) // 8][(x + 8) // 8] != 32:
                continue
            tone = rng.choice(['#383456', '#353254', '#3b375e'])
            draw.rectangle((x, y, x + 7, y + 7), '#231f41')
            draw.rectangle((x, y, x + 6, y + 6), tone)
            draw.line((x, y, x + 6, y), '#4c476f')
            draw.line((x, y, x, y + 5), '#4a426a')
            k = rng.randrange(1, 5)
            draw.line((x + k, y + 3, x + k + 1, y + 3), '#534a72')
            if y == 32:
                draw.line((x, 32, x + 7, 32), CYAN if x >= 64 else '#c2b9f1')
                draw.line((x, 33, x + 7, 33), '#33797d' if x >= 64 else '#746997')
                draw.line((x + 1, 34, x + 3, 34), '#33797d' if x >= 64 else '#746997')
    for x in range(48, 72, 4):
        draw.polygon([(x, 16), (x + 3, 16), (x + 1, 19)], PINK)
        draw.line((x, 16, x + 1, 18), '#ffbdc4')
    for x in range(32, 64, 4):
        draw.polygon([(x, 71), (x + 3, 71), (x + 1, 67)], PINK)
        draw.line((x, 71, x + 1, 68), '#ffbdc4')
    draw.line((84, 18, 84, 31), '#bbb5dc')
    draw.polygon([(85, 18), (92, 18), (90, 20), (92, 23), (85, 23)], CYAN)
    draw.line((85, 23, 92, 23), '#34b9af')
    draw.point((84, 17), TEXT)
    return world


def draw_actor(draw, x, y, dashing):
    if dashing:
        draw.line((x-3, y+6, x-6, y+9), CYAN)
        draw.line((x-1, y+9, x-3, y+11), CYAN)
    for dy, row in enumerate(SPRITE):
        for dx, key in enumerate(row):
            if key != ".":
                draw.point((x+dx, y+dy), COLORS[key])


def draw_impact(draw, x, y, age):
    distance = min(10, 3 + 2*age)
    for j in range(8):
        angle = j * math.pi / 4
        u = round(x+4 + distance*math.cos(angle))
        v = round(y+4 + distance*math.sin(angle))
        draw.rectangle((u, v, u+1, v+1), (PINK, "#ffb4a1")[j % 2])
    for shift, color in [(1, BACKGROUND), (0, PINK)]:
        for sign in (-1, 1):
            draw.line((x+4-3*sign, y+1+shift, x+4+3*sign, y+7+shift), color, 2)


def scene(world, track, t, wait):
    image = world.copy()
    draw = ImageDraw.Draw(image)
    last = min(t, max(track))
    x, y = track[last]
    for j in range(1, last+1):
        a, b = track[j-1]
        c, d = track[j]
        draw.line((a+3, b+5, c+3, d+5), "#4cb4b7" if j > wait else "#c7b8ee")

    dashing = t > 0 and 0 <= t - wait < 6
    if t >= wait and t > 0:
        u, v = track[wait]
        u, v = u+3, v+5
        draw.rectangle((u-1, v-1, u+1, v+1), GOLD)
        if dashing:
            draw.line((u+4, v-4, u+10, v-10), GOLD)
            draw.line((u+6, v-10, u+10, v-10, u+10, v-6), GOLD)
    if wait == 0 and t > last:
        draw_impact(draw, x, y, t-last-1)
    else:
        draw_actor(draw, x, y, dashing)
    return image.resize((384, 288), Image.Resampling.NEAREST)


@lru_cache(maxsize=None)
def font(path, size):
    if path:
        return ImageFont.truetype(str(path), size)
    try:
        return ImageFont.truetype("SpaceGrotesk_700Bold.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def status(draw, cx, t, wait, track, font_path):
    if t < 0:
        return
    end = {0: max(track)+1, 5: max(track), 9: REVEAL}[wait]
    face = font(font_path, 23)
    if t >= end:
        label = {0: "Too early", 5: "Landed", 9: "Too late"}[wait]
        x = int(cx - face.getlength(label)/2 - 14)
        color = CYAN if wait == 5 else PINK
        if wait == 5:
            draw.line((x-7, 373, x-2, 378, x+8, 367), color, 4)
        else:
            for sign in (-1, 1):
                draw.line((x-6, 373-6*sign, x+6, 373+6*sign), color, 4)
        cx += 13
    elif t == 0:
        label, color = "Jump missed", GOLD
    elif t < wait:
        label, color = "Waiting", MUTED
    elif t - wait < 6:
        label, color = "Dashing", GOLD
    else:
        label, color = "In flight", MUTED
    draw.text((cx, 372), label, font=face, anchor="mm", fill=color)


def paint(t, tracks, window, world, font_path):
    frame = Image.new("RGB", SIZE, BACKGROUND)
    draw = ImageDraw.Draw(frame)

    def text(x, y, label, color=TEXT, size=24):
        draw.text((x, y), label, font=font(font_path, size), anchor="mm", fill=color)

    for i, wait in enumerate(WAITS):
        left = 12 + 396*i
        cx = left + 192
        text(cx, 30, f"Wait {wait} frames" if wait else "Dash now", size=26)
        frame.paste(scene(world, tracks[wait], t, wait), (left, 57))
        status(draw, cx, t, wait, tracks[wait], font_path)

    draw.line((14, 399, 1186, 399), "#353052", 2)
    if t < 0:
        text(600, 439, "One missed jump. Three ways to time the same dash.", size=25)
    elif t == 0:
        text(600, 439, "When should the agent dash up and right?", GOLD)
    elif t < REVEAL:
        unit = "frame" if t == 1 else "frames"
        text(600, 439, f"{t} {unit} after the missed jump", MUTED)
    else:
        text(285, 439, "Successful dash window")
        for n in range(11):
            x = 490 + 46*n
            draw.rounded_rectangle((x-20, 420, x+20, 460), 6, CYAN if n in window else "#292543")
            text(x, 439, str(n), BACKGROUND if n in window else MUTED, 21)
        text(1050, 439, "frames", MUTED, 22)
    return frame


def render(path, font_path=None):
    tracks, window, tiles = sample()
    world = terrain(tiles)
    start, stop = -len(LATE_JUMP), DEFAULT_HORIZON - len(LATE_JUMP)
    times = range(start, stop+1)
    frames = [paint(t, tracks, window, world, font_path) for t in times]
    pauses = {start: 420, 0: 850, 5: 190, 9: 190, stop: 1900}
    durations = [pauses.get(t, 50 if t < 0 else 90 if t < 25 else 40) for t in times]

    # Sample the action, status and result colors for one shared GIF palette.
    samples = (start, 0, 5, 12, 26, REVEAL)
    palette = Image.new("RGB", (SIZE[0], SIZE[1]*len(samples)))
    for row, t in enumerate(samples):
        palette.paste(frames[t-start], (0, row*SIZE[1]))
    palette = palette.quantize(colors=240)
    frames = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in frames]
    path.parent.mkdir(parents=True, exist_ok=True)
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=durations,
                   loop=0, disposal=1, optimize=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("assets/recovery-demo.gif"))
    parser.add_argument("--font", type=Path, help="Optional path to Space Grotesk Bold")
    args = parser.parse_args()
    render(args.out, args.font)
