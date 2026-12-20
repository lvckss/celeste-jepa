"""Visor de colisiones para Linux/WSL con Tk, a 30 fotogramas por segundo."""

import argparse
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from .env import Button as B, Env
from .levels import SPIKES
from .replay import read_replay, write_replay

KEYS = {"Left": B.LEFT, "Right": B.RIGHT, "Up": B.UP, "Down": B.DOWN,
        "z": B.JUMP, "x": B.DASH}
COLORS = ("#75e0bd", "#ffae85", "#adbbff", "#ffde7a", "#e5aaff", "#94dfef")


class Viewer:
    def __init__(self, env, *, replay_path=Path("replay.json"), playback=None, trials=None,
                 start_paused=False):
        if trials is None and env.frame:
            raise ValueError("La grabación manual debe comenzar en el fotograma cero")
        self.env = env
        self.start = env.save()
        self.replay_path = replay_path
        self.playback = playback
        self.trials = trials
        self.actions = []
        self.pending = set()
        self.held = set()
        self.paused = start_paused or trials is not None
        self.debug = True
        self.time = 0

        root = self.root = tk.Tk()
        root.title("Celeste Lab · " + env.room.name)
        root.configure(padx=16, pady=14, background="#f1f3f5")
        bar = ttk.Frame(root)
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        self.pause_button = ttk.Button(bar, command=self.toggle_pause)
        self.pause_button.pack(side="left")
        ttk.Button(bar, text="Un fotograma", command=self.single).pack(side="left", padx=5)
        ttk.Button(bar, text="Reiniciar", command=self.restart).pack(side="left")
        ttk.Button(bar, text="Estado interno", command=self.toggle_debug).pack(side="left", padx=5)
        if trials is None:
            ttk.Button(bar, text="Guardar acciones", command=self.save_replay).pack(side="left")
            ttk.Button(bar, text="Reproducir", command=self.play_replay).pack(side="left", padx=5)
        self.canvas = tk.Canvas(root, width=512, height=512, background="#131d29", highlightthickness=0)
        self.canvas.grid(row=1, column=0, sticky="n")
        panel = ttk.Frame(root, padding=(12, 0, 0, 0))
        panel.grid(row=1, column=1, sticky="nsew")
        self.status = ttk.Label(panel, width=39, justify="left")
        self.status.pack(anchor="w", pady=(0, 12))
        if trials is not None:
            ttk.Label(panel, text="Selecciona las trayectorias que quieres comparar").pack(anchor="w")
            self.branches = tk.Listbox(panel, width=38, height=15, selectmode=tk.EXTENDED,
                                       exportselection=False)
            scroll = ttk.Scrollbar(panel, orient="vertical", command=self.branches.yview)
            self.branches.configure(yscrollcommand=scroll.set)
            scroll.pack(side="right", fill="y")
            self.branches.pack(anchor="w", fill="both", expand=True)
            self.display_trials = sorted(trials, key=lambda t: (
                t.wait is not None, not t.valid, t.wait is None or t.dash_frame is None))
            for t in self.display_trials:
                label = "Control sin dash" if t.wait is None else f"{t.direction} · espera {t.wait}"
                self.branches.insert("end", f"{label}   [{t.outcome if t.dash_frame is not None or t.wait is None else 'dash no ejecutado'}]")
            self.branches.selection_set(0)
            for want in (True, False):
                chosen = next((i for i, t in enumerate(self.display_trials)
                               if t.wait is not None and t.direction == "↗" and t.valid == want
                               and t.dash_frame is not None), None)
                if chosen is not None:
                    self.branches.selection_set(chosen)
            self.branches.bind("<<ListboxSelect>>", lambda _: self.paint())
        self.hint = ttk.Label(root, text="Flechas · Z salto · X dash     Espacio pausa · N paso · R reinicio · I estado")
        self.hint.grid(row=2, column=0, columnspan=2, sticky="w", pady=(9, 0))
        root.bind("<KeyPress>", self.press)
        root.bind("<KeyRelease>", self.release)
        root.bind("<FocusOut>", lambda _: (self.held.clear(), self.pending.clear()))
        self.paint()

    def press(self, event):
        key = event.keysym
        if key in self.held:
            return
        self.held.add(key)
        if key in KEYS and (not self.paused or key in ("z", "x")):
            self.pending.add(key)
        commands = {"space": self.toggle_pause, "n": self.single, "r": self.restart, "i": self.toggle_debug}
        if self.trials is None:
            commands.update(g=self.save_replay, p=self.play_replay)
        if key in commands:
            commands[key]()
            return "break"
        if key in KEYS and self.trials is None:
            return "break"

    def release(self, event):
        self.held.discard(event.keysym)

    def toggle_pause(self):
        self.paused = not self.paused
        self.paint()

    def single(self):
        self.paused = True
        self.tick()
        self.paint()

    def restart(self):
        self.time = 0
        self.actions.clear()
        self.pending.clear()
        if self.trials is None:
            self.env.restore(self.start)
        self.paint()

    def toggle_debug(self):
        self.debug = not self.debug
        self.paint()

    def save_replay(self):
        try:
            write_replay(self.replay_path, self.env, self.actions)
            self.hint.configure(text=f"Acciones guardadas en {self.replay_path}")
        except OSError as exc:
            self.hint.configure(text=str(exc))

    def play_replay(self):
        try:
            self.env, self.playback = read_replay(self.replay_path)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            self.hint.configure(text=f"Replay: {exc}")
            return
        self.root.title("Celeste Lab · " + self.env.room.name)
        self.start = self.env.save()
        self.restart()
        self.paused = False

    def selected(self):
        return [self.display_trials[i] for i in self.branches.curselection()]

    def tick(self):
        if self.trials is not None:
            n = max((len(t.path) for t in self.selected()), default=1)
            self.time = min(self.time+1, n-1)
            if self.time >= n-1:
                self.paused = True
            return
        if self.env.done or (self.playback is not None and len(self.actions) == len(self.playback)):
            self.paused = True
            return
        action = (self.playback[len(self.actions)] if self.playback is not None else
                  sum(mask for key, mask in KEYS.items() if key in self.held or key in self.pending))
        self.pending.clear()
        self.env.tick(action)
        self.actions.append(action)

    def box(self, x, y, w, h, color, outline=""):
        self.canvas.create_rectangle(x*4, y*4, (x+w)*4, (y+h)*4, fill=color, outline=outline)

    def terrain(self, state):
        for j, row in enumerate(state["tiles"]):
            for i, tile in enumerate(row):
                x, y = i * 8, j * 8
                flag = state["tile_flags"][tile]
                if flag & 1:
                    self.box(x, y, 8, 8, "#67919e" if flag & 16 else "#344657", "#253747")
                if tile in SPIKES:
                    # Each triangle points inward from the tile edge that Cppleste tests.
                    shapes = {17: (0, 8, 4, 4, 8, 8), 27: (0, 0, 4, 4, 8, 0),
                              43: (0, 0, 4, 4, 0, 8), 59: (8, 0, 4, 4, 8, 8)}
                    points = [(n + (x if k % 2 == 0 else y))*4 for k, n in enumerate(shapes[tile])]
                    self.canvas.create_polygon(points, fill="#ef997f")
        goal = state["goal"]
        if goal and state["room"] == self.env.room.classic_id:
            self.box(goal.left, goal.y, goal.right-goal.left, 1, "#75e0bd")

    def character(self, p, color):
        if p:
            a, b, w, h = p["hitbox"]
            self.box(p["x"]+a, p["y"]+b, w, h, color, "#141e29")

    def paint(self):
        self.pause_button.configure(text="Continuar" if self.paused else "Pausar")
        self.canvas.delete("all")
        state = self.env.state()
        self.terrain(state)
        if self.trials is None:
            for obj in state["objects"]:
                if obj["sprite"] != 0:
                    color = "#c9a0f4" if obj["collideable"] else "#5d627b"
                    self.character(obj, color)
                    x, y = obj["x"]*4, obj["y"]*4
                    self.canvas.create_text(x, y-2, text=obj["type"], anchor="sw", fill="#e1ecf5",
                                            font=("TkDefaultFont", 8))
            self.character(state["player"], "#ffd584")
            p = state["player"]
            msg = f"{self.env.room.name} · fotograma {state['frame']}\n{state['outcome']}"
            if self.debug:
                msg += f"\n\nFreeze {state['freeze']} · botones {state['buttons']}"
                if p:
                    msg += (f"\nPosición ({p['x']:.0f}, {p['y']:.0f})"
                            f"\nVelocidad ({p['vx']:.3f}, {p['vy']:.3f})"
                            f"\nResiduo ({p['rx']:.3f}, {p['ry']:.3f})"
                            f"\nCoyote {p['grace']} · búfer {p['jump_buffer']}"
                            f"\nDashes {p['dashes']} · temporizador {p['dash_time']}"
                            f"\nSuelo {int(p['on_ground'])} · paredes "
                            f"{int(p['wall_left'])}/{int(p['wall_right'])}")
        else:
            msg = f"{self.env.room.name} · fotograma {state['frame'] + self.time}\n"
            for i, row in enumerate(self.branches.curselection()):
                t = self.display_trials[row]
                color = COLORS[i % len(COLORS)]
                self.branches.itemconfigure(row, selectbackground="#263748", selectforeground=color)
                coords = [c for s in t.path if (p := s["player"]) for c in ((p["x"]+4)*4, (p["y"]+5.5)*4)]
                if len(coords) >= 4:
                    self.canvas.create_line(coords, fill=color, width=2, dash=() if t.valid else (4, 3))
                pose = t.path[min(self.time, len(t.path)-1)]
                self.character(pose["player"], color)
                if self.debug and i < 6:
                    msg += f"\n{t.direction} · espera {t.wait if t.wait is not None else '–'} · {pose['outcome']}"
        self.status.configure(text=msg)

    def loop(self):
        if not self.paused:
            self.tick()
            self.paint()
        self.root.after(33, self.loop)

    def run(self):
        self.loop()
        self.root.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", default="foso")
    parser.add_argument("--record", default=Path("replay.json"), type=Path)
    parser.add_argument("--replay", type=Path)
    parser.add_argument("--paused", action="store_true")
    args = parser.parse_args()
    env, playback = read_replay(args.replay) if args.replay else (Env(args.scenario), None)
    try:
        Viewer(env, replay_path=args.replay or args.record, playback=playback, start_paused=args.paused).run()
    except tk.TclError as exc:
        parser.exit(1, f"El visor necesita una sesión gráfica con Tk. {exc}\n")


if __name__ == "__main__":
    main()
