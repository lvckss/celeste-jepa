<p align="center">
  <img src="assets/logo.png" width="160" alt="Celeste JEPA logo">
</p>

<h1 align="center">Celeste JEPA</h1>

<p align="center"><em>Can predictive world models learn better representations by focusing on situations where recovery is difficult?</em></p>

<p align="center">
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat&amp;logo=python&amp;logoColor=white" alt="Python 3.10+"></a>
  <a href="native/bindings.cpp"><img src="https://img.shields.io/badge/C%2B%2B-20-00599C?style=flat&amp;logo=cplusplus&amp;logoColor=white" alt="C++20"></a>
  <a href="https://github.com/CelesteClassic/Cppleste"><img src="https://img.shields.io/badge/Motor-Cppleste-8B5CF6?style=flat&amp;logo=github&amp;logoColor=white" alt="Motor Cppleste"></a>
  <a href="celeste_lab/gym_env.py"><img src="https://img.shields.io/badge/API-Gymnasium-008875?style=flat" alt="Gymnasium opcional"></a>
  <a href="#installation"><img src="https://img.shields.io/badge/Linux-WSL-D49328?style=flat&amp;logo=linux&amp;logoColor=white" alt="Linux y WSL"></a>
</p>

Celeste JEPA is an experimental research project exploring how the distribution of training experiences influences representation learning in Joint Embedding Predictive Architectures.

Using a deterministic platforming environment, we investigate whether prioritizing states with limited recovery options improves downstream control and generalization under execution errors.

**Current status.** Experimental environment implemented. World model experiments in development.

<p align="center">
  <img src="assets/recovery-demo.gif" width="900" alt="Three up-right dashes after the same missed jump. Dashing immediately hits the ceiling spikes, waiting 5 frames lands on the platform, and waiting 9 frames falls short.">
</p>

<p align="center"><em>Same state. Same dash. The agent lands only if it waits 4, 5 or 6 frames.</em></p>

## Research motivation

If two mistakes are equally likely, one may leave the agent with many ways to recover while the other leaves only a brief opportunity. We use exact counterfactual rollouts to count the successful continuations from a given state. The research question is whether allocating more training experience to states with few successful continuations improves control under execution errors.

Varying room geometry alone left a shortcut in our first benchmark. A rule that only reads the goal height solved all 15 geometry variants. Changing the player's initial x-coordinate in the same room produced disjoint recovery windows, which gives us a test of whether a model uses the player's dynamic state. See the [recovery protocol](docs/protocol.md).

## Experimental setup

The Python package `celeste_lab` advances the original Cppleste simulation frame by frame through pybind11. Each environment owns its state. Snapshots can be restored across instances, and observation functions are independent of simulator state. The package supports classic and custom rooms, optional Gymnasium integration, and a separate Tk viewer.

| Directory | Contents |
| --- | --- |
| [`celeste_lab/`](celeste_lab/) | Python environment and C++ bindings interface |
| [`native/`](native/) | C++ adapter and patch for pinned Cppleste |
| [`experiments/`](experiments/) | Recovery diagnostics, animation script and [historical pilot](experiments/pilot/) |
| [`tests/`](tests/) | Physics, determinism and API checks |
| [`assets/`](assets/) | Logo and experiment figures |
| [`docs/`](docs/) | [Recovery protocol](docs/protocol.md) and [simulator integration](docs/environment.md) |

## Installation

Linux or WSL with Python 3.10+, Git, `patch` and a C++20 compiler.

```bash
git clone https://github.com/lvckss/celeste-jepa.git
cd celeste-jepa
git clone https://github.com/CelesteClassic/Cppleste.git .deps/Cppleste
git -C .deps/Cppleste checkout --detach 2c1b44c2cec93f6c862a3e30b2f47e9e931e6ec7
/usr/bin/python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
```

Install with `python -m pip install -e '.[gym,plot]'` for Gymnasium and plots. Set `CPPLESTE_DIR` to use an existing checkout of the pinned commit. The [viewer instructions](docs/environment.md#viewer-and-replay) cover Tk and keyboard controls.

## Quick start

Reproduce the three up-right dashes shown above.

```python
from celeste_lab import Button as B, Env

env = Env("techo", max_frames=70)
env.advance(bytes([B.RIGHT] * 17 + [B.RIGHT | B.JUMP]))
saved = env.save()

for wait in (0, 5, 9):
    env.restore(saved)
    env.advance(bytes([B.RIGHT] * wait + [B.RIGHT | B.UP | B.DASH] + [B.RIGHT] * 51))
    print(wait, env.outcome)  # 0 death, 5 goal, 9 timeout
```

Use `python -m celeste_lab.viewer --scenario techo` to play manually. See [custom rooms and observations](docs/environment.md) for parametrized geometry and alternative model inputs.

## Experiments

```bash
python -m celeste_lab.experiment --plot
python -m experiments.geometry_diagnostic
python -m experiments.animate_recovery
python -m experiments.render_recovery_demo
```

The last command renders the README animation from simulator trajectories. Pass `--font /path/to/SpaceGrotesk_700Bold.ttf` to match the lettering in the published GIF. By default it uses the bundled Pillow font if Space Grotesk Bold is unavailable.

The first command reproduces the three reference scenes and exports plans and traces to `resultados/`. The diagnostic checks the height shortcut, then varies initial position, speed, subpixel residuals, jump timing and room geometry. It fits one fixed program per geometry at **x = 16 px** and evaluates it on contexts at **x = 23 px**.

| Reference room | Successful dashes out of 117 executed | Successful up-right waits |
| --- | ---: | --- |
| Pit | 14 | 0–6 frames |
| Raised landing | 9 | 0–3 frames |
| Spiked ceiling | 5 | 4–6 frames |

In the same spiked-ceiling room, moving the initial position from 16 to 23 px changes the up-right window from **4–6** to **0–3** frames. Across 810 held-out starting conditions, the height rule recovered **137**, the fitted geometry rule **382**, and exhaustive enumeration found a successful program in **665**. These measurements are simulator and baseline results. The [v1 protocol](docs/protocol.md) fixes the 190-program menu and its relation to the historical 49-program pilot.

<details>
<summary>Coordinate plots of the four recovery trajectories</summary>

<p align="center">
  <img src="assets/recovery.gif" width="760" alt="Coordinate plots of immediate and delayed dashes for both starting positions.">
</p>
</details>

## Performance

`python -m celeste_lab.benchmark` measures a single thread and includes restoring the start of each 44-frame episode.

| Interface | Frames per second |
| --- | ---: |
| `advance()`, C++ batch | 5.00 million |
| `tick()`, Python call per frame | 1.79 million |
| `step()`, structured observation per frame | 116,000 |

On the same i7-10510U, saving and releasing a pit snapshot took **0.96 µs** and restoring it took **0.38 µs**, measured as medians over five repeats with Python 3.14.10 and GCC 16.2.1.

## References

- Yann LeCun, *A Path Towards Autonomous Machine Intelligence*. [OpenReview](https://openreview.net/pdf?id=BZ5a1r-kVsf)
- Mahmoud Assran et al., *Self-Supervised Learning from Images with a Joint-Embedding Predictive Architecture*. [CVPR 2023](https://openaccess.thecvf.com/content/CVPR2023/html/Assran_Self-Supervised_Learning_From_Images_With_a_Joint-Embedding_Predictive_Architecture_CVPR_2023_paper.html)
- *Cppleste*, the C++ simulation engine used here. [Pinned source](https://github.com/CelesteClassic/Cppleste/tree/2c1b44c2cec93f6c862a3e30b2f47e9e931e6ec7)
- *celeste-rl*, a reference for lockstep stepping and trajectory validation. [Repository](https://github.com/shihaab453/celeste-rl)
