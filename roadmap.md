# Roadmap

## Goal

The goal is a model that plays Stardew Valley in free play: it chooses its own goals and carries them out through its own actions. The project began on November 10, 2026 with two parts. The first is letting a model control the game and giving it the knowledge it needs. The second is improving its play through training, such as fine-tuning or reinforcement learning.

Work so far has addressed only the first part. No training has been done, and the model in use (GPT-6 Luna) is available only through an API, so its weights cannot be trained here. A benchmark for several models is a later idea that depends on first showing that one model can play.

Results are in [PROGRESS.md](PROGRESS.md), known problems in [issues.md](issues.md), setup in [README.md](README.md), and other projects in [related_work.md](related_work.md).

## Where things stand

Under the three-day protocol the best runs planted and watered the 15 gift parsnips and slept each night through Spring 4. That protocol ended one day before parsnips mature. On November 24 the first six-day baseline episode harvested 12 parsnips, shipped 9 and earned 323g, the first harvest and the first crop income in the project. No run has bought anything.

On the farm, control is no longer the main obstacle. In the two latest runs, 82% to 89% of tool uses had a verified effect and 3% to 11% of moves ended without displacement. The observed failures are in tracking state: both runs kept searching for gift seeds they had already planted. Travel between areas remains unreliable and consumed most of the first week.

On November 27, with the whole screen in view, four of five farm episodes shipped at least 12 parsnips, which is the count the criterion below asks for ([results](PROGRESS.md#viewport-series-results-november-27)). The owner reads this as the farming loop closed and not as play on the farm. In those five episodes 408 of 409 tool uses were the hoe, the seeds or the watering can, no day's last action came after 9:40 in the morning, and the model cleared almost nothing once the guidance explained the loop. Crafting, placing, storing and eating are not available through the eight actions, so organizing the farm is closed by the interface ([audit](PROGRESS.md#what-the-farm-stage-has-and-has-not-shown-audit-of-november-28)). The owner recorded the stage as complete on November 29, and the order of what follows is under [Next steps](#next-steps-agreed-november-29-2026).

## Current stage: close the farming loop on the farm

**Status.** Complete as of November 29, 2026. The stage met its minimum goal, a set number of parsnips harvested and shipped in four of five episodes. It did not show play on the farm, and the section is kept as the record of what was run.

**Objective.** One prompted model, with no assigned goal, plants, waters, harvests and ships its crops and receives the payment. Only the area is restricted. What to do within it stays the model's choice.

**Why this stage.** It tests whether the model can sustain a plan across days and track what it has already done, which is where the latest runs fail. It removes travel between areas, the largest source of past failure and of unresolved harness problems. It also produces the first outcome measure, which any later training method will need for evaluation.

### Protocol

- Fresh Spring 1 save, starting in the farmhouse.
- Farm and FarmHouse only. The runner refuses exits to other areas and the instructions say so.
- The episode ends on the morning of Spring 7, after 7,200 decisions, or after 9.5 hours. The cap allows 1,200 decisions for each of six days. Archived runs took 30 to 60 decisions per game hour, so a model that stays awake for a whole day needs 600 to 1,200. The cap is set at the top of that range so that an episode is not cut short on a late day. A typical day has been far shorter: the median finished day at medium effort with the YAML guidance took about 100 decisions, because the model went to bed by mid-afternoon. Parsnips planted on Spring 1 mature on Spring 5 and are paid for on Spring 6. The extra day allows for late planting.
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

The criterion is narrower than the objective. It counts one crop through one loop. It does not show that the model chooses among activities, uses the day, or does anything on the farm beyond that loop, and no measure for self-chosen activity existed when it was set (owner's note, November 28). One was defined on November 30 under [Next steps](#next-steps-agreed-november-29-2026).

### Steps

1. **Entry point and boundary.** Add one tracked command that runs this protocol, replacing the one-off operator scripts. Add the area restriction. Verify both with offline tests and a live preflight that makes no model call. *Done on November 23, 2026.* The command is [farm_episode.py](farm_episode.py), described in the [README](README.md#running). The live preflight crossed from FarmHouse to Farm, was refused at all four BusStop exits, re-entered through the door and restored the profile ([evidence](runs/20261123-farm-preflight/boundary.json)). Replaying the boundary rule over 13,714 archived moves from Farm and FarmHouse refused all 173 departures and none of the 120 crossings between the two areas. What remains untested is listed in [issues.md](issues.md#connections-and-run-control).
2. **Baseline.** Run five episodes with the agent unchanged. *Done on November 25, 2026. The criterion was not met: 0 of 5.* A first attempt on November 23 was stopped after three episodes and does not count. None watered after Spring 2, and one read the objective's area sentence as closing the farmhouse door. The sentence was reworded on November 24. The same attempt exposed a harness fault when the model declined the sleep question, which is fixed and verified in a live preflight ([results](PROGRESS.md#farm-stage-baseline-attempt-november-23)). The baseline started again on November 24 with the new wording. Episode 1 completed, harvested 12 parsnips and shipped 9, which is short of the criterion ([results](PROGRESS.md#farm-stage-baseline-from-november-24)). Episode 2 harvested 14 parsnips, shipped none and was interrupted on its last night by a harness fault: the game's overnight level-up screen blocked the wait for morning. The mod was changed on November 25 to press OK on that screen, and four scripted nights verified it ([fault and fix](PROGRESS.md#harness-faults-found-and-fixed)). The new mod build needs a new preflight before the next paid episode. Episode 2 does not count toward the five, because the harness ended it and not the model. The baseline resumed on November 25 after a new preflight. Episode 3 completed, with the level-up fix holding on a level earned by play. It harvested 14 parsnips and shipped none, as episode 2 had. Two counted episodes have now missed the criterion, so this baseline can reach at most 3 of 5. Episode 4 completed, harvested all 15 parsnips and also shipped none. Episode 5 completed, harvested 14 and shipped none. It planned to ship on Spring 5, lost the step from its plan, and on Spring 6 treated the harvested parsnips as seeds. Episode 6 completed, skipped watering on Spring 4, harvested 7 and shipped none. All five counted episodes completed without a harness interruption. Four harvested at least 12 parsnips and only the first shipped any, so the missing step is shipping.

   After the five episodes, review two questions before choosing an intervention.
   - **Memory structure.** If searching again for the gift seeds that were already planted is common across the episodes, re-examine how the notebook is structured, not only whether it records that the seeds were used.
   - **Clearing and gathering.** Check whether the YAML guidance gives the model any understanding of clearing the farm and collecting resources. A regular player does this routinely. The guidance currently says which tool removes which obstacle, and may not say why clearing or gathering is worth doing.
3. **Intervene, at most twice.** If the baseline falls short, choose one change from a review of the traces. The [review of November 25](PROGRESS.md#review-of-the-six-episodes-november-25) points at three candidates that the earlier list below does not hold: the objective and guidance never state harvesting or selling, a crop's growth stage is not observable, and the notebook's single plan is replaced each turn and drops later steps. On November 25 the objective gained one sentence, "The farm earns money by selling what it grows." It informs and does not require. The first intervention combines two changes that serve the same loop and counts as one: the guidance now states harvesting, produce and how to ship, and the observation marks a crop that is ready to harvest, which a scripted live check confirmed ([details](PROGRESS.md#first-intervention-prepared-november-25)). Its five episodes ran on November 25. Two of five met the criterion, so it was not met. Every harvested parsnip was shipped (43 of 43, against 9 of 62 in the baseline), so the harvest and shipping step now holds. The misses came from growing: seeds planted after Spring 1, and days without watering, including one episode that slept through Spring 4 and 5 ([results](PROGRESS.md#first-intervention-results-november-25)). The second and last intervention ran on November 26. Two of five met the criterion, with a third one parsnip short, so it was not met, and both interventions are now used. Planting moved to Spring 1, no sunny day was skipped and all 50 harvested parsnips were shipped. The harvest is now capped by the watering can: it holds 40 uses, 15 parsnips need 45 before the harvest, and no episode refilled it in time ([results](PROGRESS.md#second-intervention-results-november-26)). Under the rule below, adjusting prompts and memory stops here and the next step is the owner's decision. The intervention combined two changes that serve one step: the guidance states that a crop grows only on a night after a day it was watered and that parsnips need four such nights, and the observation shows each growing crop's stage, such as `2 of 4`, which a scripted live check confirmed ([details](PROGRESS.md#second-intervention-prepared-november-25-and-26)). Changing the plan structure is deferred to a larger notebook redesign (see Deferred). The first candidates come from the [November 20 audit](PROGRESS.md#november-20-offline-plan-action-and-progress-audit): the notebook keeps no record that the gift seeds were used (seen again in the third episode of November 23), and the notebook rule that rejects a whole action, including `close_menu`, when its finding links a tile that is not currently listed. No tile is listed while a menu is open. Check each change on archived decisions first, then run five episodes.
4. **Viewport series.** *Done on November 27, 2026. Four of five episodes shipped at least 12 parsnips.* The owner reopened Viewport observations under the Deferred table after the second intervention, as an observation change and not a third intervention. The five episodes used the guidance of the second intervention and a mod build with two faults corrected. They shipped 10, 13, 15, 13 and 15 parsnips, and each of the four that emptied the watering can refilled it and finished the round ([results](PROGRESS.md#viewport-series-results-november-27)). The comparison with Radius3 is confounded by the build and by the `diggable: false` mark. The count was reached on the fourth condition tried, after the stop rule below had applied to prompts and memory. On November 29 the owner recorded the stage as complete, because it passed its intended minimum goal. The owner's reading is that the loop is closed and that play on the farm is not shown.

### Continue, change or stop

- **Criterion met.** The stage is complete. The next decision is how the model should learn, and whether to add Town so it can buy seeds.
- **Criterion not met after two interventions, or more than one episode in five interrupted.** Stop adjusting prompts and memory. Reconsider the action interface or the model.
- **Budget.** There is no standing project budget. Each batch needs explicit approval of its own spending ceiling before it starts. The estimates below scale the November 20 Radius3 run, which cost $0.2259 for 400 decisions in 31 minutes. They are estimates, not bounds, and no run has been longer than 400 decisions. An episode that uses all 7,200 decisions would cost about $4.07 and take about 9.3 hours, so five would cost about $20. An episode of 600 to 1,000 decisions, which is what the archived days suggest if the model keeps sleeping early, would cost $0.34 to $0.57 and take 45 to 80 minutes. There is no data for days 4 to 6. The spending ledger reserves a worst case of $0.53 before each request, so a run stops when less than that remains under its ceiling.

## Next steps (agreed November 29, 2026)

**What self-chosen play means here (owner's definition).** The model makes its own decisions and acts on them. A decision may rest on mechanics the guidance explains. It is not self-chosen when the model treats the guidance as a script, as in the farm-stage episodes: finish the day's farming task, sleep, and repeat, with no other mechanic used in between. Two signs would indicate self-chosen play. The model uses other mechanics between the task and sleep. And episodes given the same guidance, mechanics and information differ from one another, while their actions still make sense within the game.

The order below was agreed with the owner. Each step still needs its own plan and approval, and no paid work is approved by this list.

1. **A measure for self-chosen play.** *Done on November 30, 2026.* Defined from the owner's statement above and tried on the 25 farm-stage traces, which cost nothing to read. Parsnips shipped cannot tell play from a routine. The measure has three parts, read together and never one alone.
   - **After the task.** For each day, the game time and the number of distinct other mechanics between the last farming action and going to bed. Farming actions are tilling, planting, watering, refilling, harvesting and shipping. The gift box is setup for the loop and is not counted as another mechanic. Movement, item selection, doors, the bed and menu dismissals are not mechanics.
   - **Variety.** Each episode is reduced to its ordered sequence of activities, with the farming loop as one token. The score is the normalised edit distance between episodes of the same condition, from 0 for identical to 1.
   - **Sense.** For actions outside the loop, the share with an observed effect, the count of actions repeated where the same action had already done nothing that day, and the count of repeat looks at the map, television, mailbox or gift box.

   Self-chosen play is indicated only when all three hold: other mechanics appear after the task, episodes differ by more than the scripted reference, and the actions outside the loop have effects with few repeats. The Viewport series is the scripted reference. It had no other mechanic after the task on any day, bed 10 to 20 game minutes after the last farming action, and a variety score of 0.25 against 0.63 in the baseline. The measure cannot see purpose. Two long episodes looked active on the first part and were a search for seeds already planted and a ten-hour hunt for water, which the repeat counts flagged and the plan text explained. A high score still needs a read of the plans. Five episodes per condition give ten pairs, so small differences in variety mean nothing.
2. **The mod decision.** *Done on December 1, 2026.* A read-only audit of every StarDojo routine the runner calls ([results](PROGRESS.md#the-mod-audit-december-1)), then a choice between extending the patch and writing a separate mod. The owner chose to extend the patch, with three constraints. New routines go in new files whose decision logic can be tested without the game, so they can move to a separate mod later. A routine calls the game's own handler where one exists, and `place_item` and `eat_food` stay unused. The untested routes for placing, eating and depositing are run in a scripted session before any mod code is written. Four findings would reopen the choice: that session shows `use` and `interact` need rewriting, step 4 replaces most of the routines on the model's path, the build stops working after a game update or the loss of the recovered `TestUtils`, or the mod has to be built or shared away from this machine.
3. **Notebook redesign.** Steps fell out of the plan in three of the five Viewport episodes, and a day with several tasks will strain the plan more than a day with one.
4. **More done per decision.** Movement range matched to the view, then commands that name a target tile. A Viewport decision costs about $0.0026 and the model now makes about 50 a day. A full day at the 30 to 60 decisions per game hour of earlier runs would be 600 to 1,200, so a six-day episode of real play would cost roughly $10 to $19. These figures belong to the present phase, in which a model called through an API is used to find what interface, observation and guidance let a model play. The owner expects training to use an open-weight model, since a training loop through a paid API is not feasible (owner's note, November 29). The pressure then changes form and does not go away. The game runs in real time on one instance at about 4.6 seconds per decision, and a Viewport observation lists about 730 tiles that a smaller model must read on every decision. Traces from this phase are also the likely training data, and their value depends on the action set staying stable, which is a reason to settle the mod and the actions before collecting many more episodes.
5. **Actions for crafting, placing, storing and eating, with guidance that gives them a purpose.** Then one series of farm episodes scored with the measure from step 1. The farm alone has a low ceiling, so this is a proving ground for the interface and the notebook and not a stage to polish. The mod audit found that placing, eating and depositing need no new mod routine and that crafting does. The step starts with a scripted session on the selected build that tries one placement, one bite and one deposit. It makes no model call and needs approval for the game launch.
6. **Town**, so the model can buy seeds.

Steps 3 and 4 may swap if cost comes to matter more than dropped steps.

## Deferred

Each item has a condition for reopening it.

| Deferred | Reopen when |
| --- | --- |
| Town, shops and travel between areas | The farm criterion is met. *Met on November 29, 2026. Placed sixth under Next steps.* |
| Notebook redesign: standing goals kept apart from the current step, goals that change slowly, and completion facts recorded by the runner ([survey](related_work.md#memory-designs-surveyed-november-25-2026)) | The combined guidance and crop-readiness intervention has been run. Then revise the guidance to match the new notebook. |
| Model-chosen waypoints or other higher-level actions | Travel between areas is reopened, or the farm stage shows control is the obstacle after all. |
| Viewport observations | A specific failure is traced to something outside the three-tile view. *Reopened on November 26, 2026.* A search for water missed the pond by one tile beyond the view, and three episodes ended a watering round while dry crops lay outside it ([results](PROGRESS.md#second-intervention-results-november-26)). A series of Viewport episodes with the guidance of the second intervention is to be compared with its five Radius3 episodes. This is an observation change under this row and not a third intervention. The first episode was interrupted at decision 35 and exposed a mod fault at the shipping bin and a weakness in how tillable ground was shown, both since changed ([account](PROGRESS.md#viewport-series-first-episode-november-26-and-27)). The series ran on November 27: four of five episodes shipped at least 12 parsnips against two of five, at 2.6 times the cost per episode ([results](PROGRESS.md#viewport-series-results-november-27)). |
| Movement range matched to the view: under Viewport, a move to any tile on screen in place of the limit of three tiles per axis. The limit dates from the Legacy and Radius3 views (owner's note, November 26) | The Viewport series has run with the three-tile limit, so the effect of seeing further and the effect of moving further can be told apart. *Condition met on November 27, 2026.* |
| Commands that name a target tile within reach, as a click does, in place of four facing directions. The game ships from a diagonal tile beside the bin and the model cannot ([issue](issues.md#observations-and-feedback)) | The action interface is redesigned, together with the movement range above. |
| Actions for crafting, placing an object, putting items in a chest and eating, with what the model needs to see for each. Only crafting needs new mod code ([mod audit](PROGRESS.md#the-mod-audit-december-1)) | The owner has chosen between extending the StarDojo patch and writing a separate mod. *Met on December 1, 2026. Placed fifth under Next steps.* |
| Guidance that says why clearing, gathering and a longer day are worth the time | The actions above exist, so that gathered materials have a use. |
| Learning across episodes, fine-tuning, reinforcement learning | The farm criterion is met, so there is a baseline and a measure to improve on. *Met on November 29, 2026. Not yet placed in the order of next steps.* |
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
