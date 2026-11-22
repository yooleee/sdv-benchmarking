# Roadmap

## Goal

The goal is a model that plays Stardew Valley in free play: it chooses its own goals and carries them out through its own actions. The project began on November 10, 2026 with two parts. The first is letting a model control the game and giving it the knowledge it needs. The second is improving its play through training, such as fine-tuning or reinforcement learning.

Work so far has addressed only the first part. No training has been done, and the model in use (GPT-6 Luna) is available only through an API, so its weights cannot be trained here. A benchmark for several models is a later idea that depends on first showing that one model can play.

Results are in [PROGRESS.md](PROGRESS.md), known problems in [issues.md](issues.md), setup in [README.md](README.md), and other projects in [related_work.md](related_work.md).

## Where things stand

The best runs plant and water the 15 gift parsnips and sleep each night through Spring 4. Play improved from November 11 to November 18 and has not improved since. No run has harvested a crop, bought anything, or earned more than 8g. The three-day protocol ends one day before parsnips mature, so it could not have shown a harvest.

On the farm, control is no longer the main obstacle. In the two latest runs, 82% to 89% of tool uses had a verified effect and 3% to 11% of moves ended without displacement. The observed failures are in tracking state: both runs kept searching for gift seeds they had already planted. Travel between areas remains unreliable and consumed most of the first week.

## Current stage: close the farming loop on the farm

**Objective.** One prompted model, with no assigned goal, plants, waters, harvests and ships its crops and receives the payment. Only the area is restricted. What to do within it stays the model's choice.

**Why this stage.** It tests whether the model can sustain a plan across days and track what it has already done, which is where the latest runs fail. It removes travel between areas, the largest source of past failure and of unresolved harness problems. It also produces the first outcome measure, which any later training method will need for evaluation.

### Protocol

- Fresh Spring 1 save, starting in the farmhouse.
- Farm and FarmHouse only. The runner refuses exits to other areas and the instructions say so.
- The episode ends on the morning of Spring 7, or after 1,700 decisions. The cap is twice the 850 used for the three-day runs, because the episode covers six days. Parsnips planted on Spring 1 mature on Spring 5 and are paid for on Spring 6. The extra day allows for late planting.
- Radius3 observations, medium reasoning effort, a 4,096-token output cap, the YAML guidance and the seated mod build.
- The existing eight actions, unchanged.

Radius3 is a working default chosen on cost. Four paid rounds with one run per mode did not show that Viewport plays better, and it costs three to four times as much. This is not an established ranking.

### Measures

These are for the evaluator only and never reach the model.

- **Primary:** parsnips harvested and shipped, from 0 to 15. Money at the end of the episode corroborates it, since 12 parsnips bring at least 420g.
- **Secondary:** crop-days watered out of those required, decisions per game day, rejected actions, plans that return to a goal already completed, and interruptions.

The reference for a full result is all 15 gift parsnips shipped. The baseline is the current agent under this protocol, which has never been measured.

### Acceptance

In at least 4 of 5 episodes, the run completes without a harness interruption and the model harvests and ships at least 12 of its 15 parsnips.

Five episodes cannot detect a small difference between two configurations. The criterion is an absolute threshold for that reason, not a comparison.

### Steps

1. **Entry point and boundary.** Add one tracked command that runs this protocol, replacing the one-off operator scripts. Add the area restriction. Verify both with offline tests and a live preflight that makes no model call.
2. **Baseline.** Run five episodes with the agent unchanged.
3. **Intervene, at most twice.** If the baseline falls short, choose one change from a review of the traces. The first candidates come from the [November 20 audit](PROGRESS.md#november-20-offline-plan-action-and-progress-audit): the notebook keeps no record that the gift seeds were used, and the notebook rule that rejects a whole action, including `close_menu`, when its finding links a tile that is not currently listed. No tile is listed while a menu is open. Check each change on archived decisions first, then run five episodes.

### Continue, change or stop

- **Criterion met.** The stage is complete. The next decision is how the model should learn, and whether to add Town so it can buy seeds.
- **Criterion not met after two interventions, or more than one episode in five interrupted.** Stop adjusting prompts and memory. Reconsider the action interface or the model.
- **Budget.** There is no standing project budget. Each batch needs explicit approval of its own spending ceiling before it starts. An episode that uses all 1,700 decisions is estimated at $0.60 to $0.95 and about 130 minutes, scaled from the three-day runs. Five such episodes cost $3.00 to $4.75.

## Deferred

Each item has a condition for reopening it.

| Deferred | Reopen when |
| --- | --- |
| Town, shops and travel between areas | The farm criterion is met. |
| Model-chosen waypoints or other higher-level actions | Travel between areas is reopened, or the farm stage shows control is the obstacle after all. |
| Viewport observations | A specific failure is traced to something outside the three-tile view. |
| Learning across episodes, fine-tuning, reinforcement learning | The farm criterion is met, so there is a baseline and a measure to improve on. |
| Decision trees or scripted policies | A reference player or a low-level controller is needed. These would not choose goals, so they would not replace the model. |
| Benchmark and a second model | One model meets a stated criterion under a frozen protocol. |
| Human labelling of past actions | A training method that needs labels has been chosen. |

**What training would need.** Reinforcement learning in the live game is not feasible yet. The game runs in real time on one instance at about 4.6 seconds per decision, the current model cannot be trained, and no reward has been validated. Two routes are feasible sooner. One is learning across episodes without changing weights, where the model carries written lessons from one episode to the next. The other is fine-tuning an open-weight model on filtered traces. Either needs the outcome measure this stage establishes.

**What a benchmark would need beyond one working model.** A frozen protocol, an interface that accepts other models, a defensible score for self-chosen goals, several episodes per model to show variance, a portable mod build, and enough throughput to run them.

## Principles

- **The evaluator stays out of the model's inputs.** Scores, routes and outcome measures are for analysis only.
- **Claims are checked against observed effects.** A note in the model's memory records intent. Inventory, tile, location and day changes establish what happened.
- **The action interface defines what is measured.** Results state which interface they used. The current interface is direct control with assists, described in the [README](README.md#how-it-works).
- **Change one thing at a time.** When a comparison changes several things, say so and treat the result as descriptive.
- **Size an experiment to the question.** Decide before running what result would change the next step. One run per condition cannot rank two conditions.
- **Fix the harness before measuring the model.** Several past failures blamed on the model were harness faults, such as the pointer redirecting tool use.
- **No model calls or game sessions without an approved budget.**

## Parked questions

These were open when the stage above was chosen. The evidence for each is in [PROGRESS.md](PROGRESS.md).

- **Does the order of choices in the action schema bias the model?** One replay suggested it might.
- **Do the notebook's memory features help?** Batches of five navigation trials could not separate them.
- **Can execution be scored automatically against the model's stated intent?** A prototype and a labelling packet were built and are retired at tag `pre-cleanup-2026-11-21`. Three trial labels showed that a labeller needs to know what the model could see, should judge actions and not plans, and should record whether a bad stretch had a harness cause.
- **What causes the readiness hang after some walk-on exits?** It was not reproduced in 39 scripted crossings. The farm stage still crosses between Farm and FarmHouse, so it can recur.
- **How much run-to-run variance is there?** Most configurations have one episode.
