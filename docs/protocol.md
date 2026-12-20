# Recovery protocol v1

The unit of analysis is a recovery context. It records the room tiles, goal, initial position, velocity and subpixel residuals, the jump input frame, and the simulator commit. A recovery context can have zero, one, or several successful continuations. Any reported count of continuations is conditional on the menu, time discretization and terminal rule below.

## Inputs, timing, and outcomes

A frame consumes one mask of the six Cppleste buttons, including during freeze. Frame numbers are zero-based. The first input is applied at frame 0, and a snapshot with `env.frame == t` is taken immediately before applying the input for frame `t`.

- The diagnostic holds right, taps jump at frame `j`, and branches at frame `j + 1`. Its default is `j = 17`. The start state of each eligible branch has a live player falling, off the ground, outside coyote time, and with an unused dash.
- The control holds right to the end of the episode. The recovery diagnostic requires this control to die. Log prefix failures, other ineligible states, and control outcomes separately from eligible contexts with zero solutions.
- The **v1 menu contains 190 programs**. One holds right without dashing. The other 189 combine waits from 0 to 20 frames inclusive with the nine dash masks below. Each program holds right during the wait, emits the selected mask for one frame, and then holds right again until termination. Wait 0 applies the mask to the first frame after the snapshot. The horizon is 70 frames from the start of the episode, including the prefix and freeze.

| Dash | Mask |
| --- | ---: |
| Along the current facing direction | 32 |
| Left | 33 |
| Right | 34 |
| Up | 36 |
| Up-left | 37 |
| Up-right | 38 |
| Down | 40 |
| Down-left | 41 |
| Down-right | 42 |

A goal is reached on contact with its surface, with zero vertical velocity and the entire horizontal hitbox inside the landing interval. Death, leaving the room, or reaching the horizon without landing counts as failure. The no-dash control is an explicit program. Dash orders after a terminal leave the executed-dash count unchanged. Cppleste can execute a dash and kill the player in the same frame. Such a dash counts as executed and failed.

Count successful **programs**, not distinct physical trajectories. For example, a neutral dash when facing right may agree with the explicit right dash. Report the executed-dash denominator separately. For sensitivity analysis, repeat with even waits only and without the neutral dash. Recompute the labels on that menu and label these results separately. The [historical pilot](../experiments/pilot/README.md) used 49 programs and has its [own protocol](pilot-protocol.es.md). Its recoverability counts are tied to that menu.

## Geometry-only diagnostic

Run `python -m experiments.geometry_diagnostic`. This evaluates the three original rooms, then takes all combinations of:

- Family, spanning the pit, raised landing, and spiked ceiling. The gap ranges from four to eight tiles. The ceiling stays at the same offset from the landing as the gap changes.
- Initial x-coordinate of 16 or 23 px, with fixed y-coordinate of 80 px. The initial horizontal velocity is 0.5 or 1.0 px per frame and vertical velocity is zero.
- Initial horizontal and vertical subpixel residuals independently sampled from the grid `{-0.375, 0, 0.375}` px.
- Jump input at frame 16, 17, or 18. The snapshot follows that input.

The height rule chooses an up-right dash after zero frames if the goal y-coordinate is 80 px and after four frames otherwise. The fitted geometry baseline picks one fixed program for each exact geometry from the eligible x=16 calibration contexts. It maximizes the number of landings. Ties use the first program in wait order and then table order. It falls back to the control if no calibration program succeeds. Evaluation fixes that decision across all x=23 contexts in the same geometry. The enumeration oracle chooses a successful program per context if any exists.

The diagnostic generates 810 calibration and 810 evaluation contexts. It excluded 45 calibration starts that were still grounded, still within coyote time, or not falling at the branch point. All 810 evaluation contexts were eligible. The height rule recovered 137, the fitted geometry rule 382, and the enumeration oracle 665. These are aggregate counts over the declared within-room split. The CSV records each input, split, exclusion reason, and successful program set. This is a shortcut diagnostic on known geometries.

## Paired world-model study

For the proposed training comparison, pair nominal jump frame `j` with a one-frame delay at `j + 1`. Branch both at the same absolute frame `j + 2` and give them the v1 menu and the same absolute horizon. The nominal prefix holds right for the additional frame. Require both prefixes to be alive at the fork, an eligible delayed recovery state, and a successful nominal program. Record the excluded contexts and retain eligible delayed contexts with zero successful rescues.

Let **A** be the successful nominal program IDs and **B** the successful delayed program IDs. For either branch, represent any successful continuation that reaches the goal without executing its proposed dash by the no-dash program alone. Use the same ID space across branches. Define fragility as **F = |A ∖ B| / |A|** and recoverability as **M = |B|**. For positive **M**, compare prioritizing by **F/M** against prioritizing by **F** and uniform sampling. Give zero priority to zero-recovery contexts in the **F/M** component and retain their uniform draws. Use the same amount of uniform data, model and controller capacity, optimization budget and evaluation conditions across arms.

Before training, freeze a manifest of room families, relative geometry groups, initial-state grids, perturbations, seeds and data budgets. Keep all translated copies and nominal and delayed branches of a relative geometry in the same partition. Retain the within-room x-shift diagnostic and evaluate generalization separately on held-out geometry groups. Fit the geometry-only rule on calibration contexts only. On unseen geometry, the exact-room lookup falls back to a single program chosen on training contexts. Report the height rule separately. Model inputs and geometry-only rules must exclude future actions, terminal outcomes, branch success labels and computed recoverability.

Use delayed landing rate as the primary control metric, first averaging over successful nominal programs within each context when applicable, then over contexts within each geometry, and then over geometries. Report nominal success, recovery among broken plans, failures introduced on plans that would have succeeded, and results by **M**. Compare identical seed pairs and treat a geometry group, not a branch, as a replicate. If geometry alone approaches the oracle on validation, revise the context distribution before freezing the study. The training comparison and its held-out manifest are pending.
