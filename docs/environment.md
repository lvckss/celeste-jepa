# Simulator integration

`celeste_lab` is a standalone Python package. pybind11 calls Cppleste in-process. The simulator advances one input frame at a time without wall-clock synchronization. The C++ adapter preserves both `PICO8::_update()` and `_draw()` through `PICO8::step()`. The draw hook affects the horizontal bounds and the chest and orb mechanics. Tk renders the observable state separately. The build patches a temporary checkout copy to initialize three object timers and bound iteration during room transitions. [Pinned Cppleste source](https://github.com/CelesteClassic/Cppleste/tree/2c1b44c2cec93f6c862a3e30b2f47e9e931e6ec7)

`Env.tick(mask)` advances a frame and returns the status. `Env.step(mask)` also constructs an observation. `Env.advance(masks)` runs a sequence in C++ and returns the number of consumed frames, stopping at termination. `Env.reset()` restores the constructor configuration. Pass `room` or `initial` to override the next episode. `Env("clasica:0")` through `Env("clasica:30")` load classic rooms with their spawning animation unless an explicit initial state is given. Masks can be combined with `|`. Pass `actions=[0, B.RIGHT, B.RIGHT | B.JUMP]` to restrict the accepted masks.

## Snapshots and observations

`env.save()` returns an opaque in-memory snapshot. `env.restore(snapshot)` can restore it in the same simulator or a different instance, including after the original instance is gone. The snapshot captures the room and immutable map configuration, frame counters, input mask, object fields and ordering, gameplay flags, goal, horizon, and termination status. Cloned objects rebind their references to the destination simulator. Searcheline's search state stores fewer fields and its transition skips pauses and clears freeze and restart timers. [Searcheline source](https://github.com/CelesteClassic/Cppleste/blob/2c1b44c2cec93f6c862a3e30b2f47e9e931e6ec7/Searcheline.h)

`env.state()` returns diagnostic data on position, hitbox, velocities, subpixel residuals, wall and ground contact, ice, coyote time, jump buffer, dash and freeze, prior buttons, and interactive objects. It returns an immutable tile grid indexed by row then column. The axes originate at the top left, y grows downward, and a tile is eight pixels square. `player` can be `None` during spawning and after death. Use `observation=lambda state: ...` to derive a model input. The destination instance keeps its observation function and accepted action menu after restoring.

The optional `celeste_lab.gym_env.GymEnv` accepts indices in its action menu. It returns a reward of 1 for a successful episode and 0 otherwise, with time limits marked as truncations. Its default observation includes vectors of player and room state, the tile grid, the goal and the outcome. Supply both `observation` and `observation_space` to expose other fields, including moving objects.

## Custom rooms

```python
from celeste_lab import Env, Goal, Initial, Room, pit_room

room = pit_room(gap=5, rise=1, target_width=3, origin_row=11, roof=(8, 2, 8),
                initial=Initial(16, 80, vx=1, grace=6))
env = Env(room, max_frames=90)

rows = ["." * 16 for _ in range(16)]
rows[10] = "..p............."
rows[11] = "#####....#######"
rows[15] = ".....^^^^......."
env.reset(room=Room.ascii(rows, goal=Goal(72, 128, 88)))
```

Gap, width and rise are measured in tiles. A positive rise raises the destination platform. The roof tuple gives its column, width and spike row. Initial state and goal coordinates are in pixels. The ASCII format uses `#` for solid ground, `.` for air, `p` for spawn, and `^v<>` for spikes. It also supports balloons (`b`), falling floor (`c`), springs (`s`) and moving platforms (`l/r`). The full mapping lives in [levels.py](../celeste_lab/levels.py).

A room without a goal succeeds on exiting upward. A room with a goal defaults to full horizontal hitbox support on landing. Pass `full_support=False` for a partial-overlap goal.

## Viewer and replay

Tk requires a graphical session such as WSLg. Install `tk` on Arch or `python3-tk` on Debian or Ubuntu. Snapshots are kept in memory. Persist a room and its inputs with a replay JSON file to reproduce an episode in another process.

```bash
python -m celeste_lab.viewer --scenario techo --record replay.json
python -m celeste_lab.viewer --replay replay.json --paused
python -m celeste_lab.experiment --scenario techo --view
```

Use the arrow keys to move, **Z** to jump and **X** to dash. **Space** pauses, **N** steps, **R** restarts, **I** toggles the diagnostic state, **G** saves the inputs, and **P** loads and plays the configured replay. In branch mode, select multiple trajectories to advance them together. `experiment.compare(env, snapshot, programs)` accepts a dictionary of named sequences for custom branching.

## Verification

The test suite checks exact deterministic replays, freeze and button edges, moving objects, room transitions, and snapshots restored in independent instances. It also replays six recorded pilot trajectories and compares every recorded state with the precision of the original CSV. The archived full pilot aggregation was previously reproduced byte for byte with the original C++ pilot. The geometry diagnostic confirms the disjoint recovery windows using the current engine. [Tests](../tests/) · [Historical pilot](../experiments/pilot/)
