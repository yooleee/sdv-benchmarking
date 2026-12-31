# Project progress

This file records what the project has established, organised by finding. It was condensed on November 21, 2026 from a chronological log. The full log, with per-run procedure, remains in Git at the local tag `pre-cleanup-2026-11-21` (commit `48e2691`). The current plan is in [roadmap.md](roadmap.md) and known problems are in [issues.md](issues.md).

All evidence paths point into `runs/`, which is local and not in Git. Costs are estimates from recorded token usage at the pricing assumptions of November 17, 2026. They are not reconciled invoices.

## Summary

- **Scale.** 80 model-played traces hold about 23,400 model decisions (116.1M input tokens, 2.6M output tokens). All used GPT-6 Luna.
- **Best play.** Four runs reached the morning of Spring 4, the end of the three-day protocol. Each planted and watered the 15 gift parsnips.
- **First harvest.** On November 24 the first farm-stage baseline episode harvested 12 of its 15 parsnips, shipped 9 and was paid 323g. The five later baseline episodes harvested 7 to 15 parsnips each and shipped none.
- **First full loop.** On November 25, after the guidance stated harvesting and selling and the observation marked ready crops, five episodes shipped every parsnip they harvested (43 of 43). The best planted, watered, harvested and shipped all 15 and was paid 533g. Two of the five met the criterion. On November 26, after the guidance stated the growing rule and the observation showed each crop's growth stage, two of five met it again, with a third one parsnip short. The harvest is now limited by the watering can, which holds 40 uses where 15 parsnips need 45, and which no episode refilled in time. No run has bought anything.
- **Loop closed under Viewport.** On November 27 five episodes ran with the whole screen in view, the same guidance and a corrected mod build. Four of the five shipped at least 12 parsnips (10, 13, 15, 13 and 15), and every episode that emptied the can refilled it and finished the round ([results](#viewport-series-results-november-27)). The result is the one farming loop and nothing wider. Of 409 tool uses, 408 were the hoe, the seeds or the watering can, and no day's last action came after 9:40 in the morning ([audit](#what-the-farm-stage-has-and-has-not-shown-audit-of-november-28)). The owner recorded the stage as complete on November 29, on its minimum goal of parsnips harvested and shipped.
- **Trajectory.** Play improved from November 11 to November 18 and has been level since.

| Date | Best result at that point |
| --- | --- |
| November 11 | Could not leave the farmhouse, because the runner hid the exit. |
| November 13 | 1,743 decisions without finishing Spring 1. Six crops planted. |
| November 18 | Spring 4 reached in 357 decisions. 15 crops planted and watered. |
| November 20 | The same result, plus 8g from shipping Fiber. |
| November 24 | Spring 7 reached in 1,359 decisions. 12 parsnips harvested, 9 shipped, 323g earned. |
| November 25 | Spring 7 reached in 444 decisions. All 15 parsnips harvested and shipped, 533g earned. |
| November 27 | Four of five episodes shipped at least 12 parsnips. Two shipped all 15, the better for 541g. |

- **Farm stage.** Three episodes on November 23 ran the six-day, farm-only protocol. None watered after Spring 2 and none harvested. The objective's wording contributed and was changed, so these do not count as the stage's baseline. The baseline began on November 24 with the reworded objective and finished on November 25. None of its five counted episodes met the criterion, because only one shipped its harvest ([results](#farm-stage-baseline-from-november-24)).
- **Cost.** Two budget ledgers record $3.64: $0.9467 for the November 17 observation comparison and $2.6887 for the November 19 and 20 runs. The Legacy guidance pair and its replays add a computed $0.7756. Runs before November 17 recorded tokens only.

## Free-play runs

Every run starts on Spring 1 at about 6:10 with 500g. "Planted / watered" counts observed tile changes after tool use. Watering the same crop on another day counts again, so these are not yields.

### Early pilots (low effort, 512-token cap, three-tile view)

| Run | Decisions | Furthest point | What happened | How it ended |
| --- | ---: | --- | --- | --- |
| `05a68cc2` | 120 | Spring 1, 8:10 | Stayed inside. The runner hid the farmhouse exit because the mod reported the warp outside its terrain grid. | Call cap |
| `850bcbff` | 1,435 | Spring 1, 21:50 | Left on turn 49, tilled, entered the farm cave, gathered six Fiber and five Stone. Wrote that it planted and watered a crop, but no seed or crop was observed. | Request timeout |
| `69b4180a` | 1,483 | Spring 2, 12:30 | Planted and watered a mixed seed. Used the can 17 times while its input showed zero water. Received 81 map images. Money fell from 500g to 450g overnight, with the night's ending unrecorded. | Connection timeout |
| `57e80d40` | 1,680 | Spring 1, 18:50 | Planted mixed seed 474 on turn 190 and watered it on turn 192, then called it a parsnip. 409 of 1,054 moves ended on the same tile. The can emptied on turn 900 and was never refilled. | TLS timeout |
| `8781041a` | 372 | Spring 1, 8:10 | First run told about the gift seeds. Planned to collect them, left without them, and never opened the package. | TLS timeout |
| `1618446c` | 1,743 | Spring 1, 21:30 | Collected the gift seeds and planted six. 1,684 of 1,743 responses used zero reasoning tokens. | TLS timeout |

In `850bcbff`, from 17:20 onward, 610 dispatched actions ended on 17 distinct tiles while the model tried to get home. The persistent note held goals across hundreds of turns, and it also held the unverified planting claim.

Traces: `runs/20261111T074245Z-pilot-05a68cc2.jsonl`, `runs/20261111T080320Z-pilot-850bcbff.jsonl`, `runs/20261111T215125Z-pilot-69b4180a.jsonl`, `runs/20261112T002602Z-pilot-57e80d40.jsonl`, `runs/20261113T063052Z-pilot-8781041a.jsonl`, `runs/20261113T070530Z-pilot-1618446c.jsonl`.

### Medium-effort runs (4,096-token cap)

| Run | Decisions | Furthest point | Planted / watered | Money | How it ended | Cost |
| --- | ---: | --- | --- | ---: | --- | ---: |
| One-day pair, low (Nov 14) | 300 | Spring 1 | 4 / 4 | 500g | Call cap | |
| One-day pair, medium (Nov 14) | 300 | Spring 1 | 4 / 4 | 500g | Call cap | |
| Three-day pair, YAML (Nov 17) | 841 | Spring 3, 7:00, Town | | 500g | Game reply timeout after a walk-on exit | |
| Three-day pair, control (Nov 17) | 854 | Spring 3, 12:20, Town | | 500g | Operator stop | |
| Legacy pair, YAML (Nov 18) | 357 | **Spring 4** | 15 / 22 | 500g | Completed | $0.2191 |
| Legacy pair, control (Nov 18) | 460 | **Spring 4** | 15 / 21 | 500g | Completed | $0.4205 |
| YAML build, Radius3 (Nov 19) | 300 | Spring 3, 8:10, BusStop | 15 / 30 | 500g | Call cap | $0.1903 |
| YAML build, Viewport (Nov 19) | 300 | Spring 3, 8:00, Farm | 14 / 16 | 500g | Call cap | $0.7374 |
| Targeting build, Radius3 (Nov 19) | 201 | **Spring 4** | 15 / 29 | 500g | Completed | $0.1052 |
| Targeting build, Viewport (Nov 19) | 249 | Spring 3, 9:00, Town | 15 / 28 | 500g | Operator stop during a clock stall | $0.5821 |
| Dialogue build, Radius3 (Nov 19) | 304 | Spring 1, 14:10 | 15 / 15 | 500g | Guard stop after sitting on a chair | $0.1439 |
| Seated build, Radius3 (Nov 20) | 400 | Spring 2, 13:10, Town | 15 / 30 | 500g | Call cap | $0.2259 |
| Seated build, Viewport (Nov 20) | 367 | **Spring 4** | 15 / 30 | 508g | Completed | $0.7040 |

The three 300-call arms of the first observation comparison are in [Observation modes](#observation-modes).

Reaching Spring 4 in fewer decisions does not mean better play, because sleeping early also advances the calendar. The targeting-build Radius3 run chose to sleep at 8:20, 7:30 and 6:50.

In the three-day control run, the model read Willy's invitation, reached Town on turn 285, and spent the remaining 571 requests in Town looking for the Beach. The only Town exit its observations had labelled was BusStop.

Evidence: [one-day pair](runs/20261114-one-day-retry/pair/comparison.json), [three-day pair](runs/20261117-three-day-pooled-pair), [Legacy pair](runs/20261118-legacy-pair), [YAML Radius3](runs/20261119-yaml-paid-comparison/radius3/metrics.json), [YAML Viewport](runs/20261119-yaml-paid-viewport-retry-2/viewport/metrics.json), [targeting pair](runs/20261119-targeting-paid-comparison), [dialogue Radius3](runs/20261119-dialogue-400-paid-radius3/radius3), [seated Radius3](runs/20261120-seated-paid-radius3/radius3/metrics.json), [seated Viewport](runs/20261120-seated-paid-viewport/viewport/metrics.json).

### Farm-stage baseline attempt (November 23)

Three episodes ran the farm-stage protocol in [roadmap.md](roadmap.md#protocol) through [farm_episode.py](farm_episode.py): Spring 1 to 6, Farm and FarmHouse only, Radius3, medium effort, the YAML guidance and the seated build. They shared one $5 ceiling.

| Episode | Decisions | Furthest point | Planted / watered | Days it went outside | Money | How it ended | Cost |
| --- | ---: | --- | --- | --- | ---: | --- | ---: |
| 1 | 98 | **Spring 7** | 10 / 10 | 1 | 500g | Completed | $0.0546 |
| 2 | 292 | Spring 6, 6:00 | 15 / 30 | 1 and 2 | 500g | Guard stop after a declined sleep question | $0.1539 |
| 3 | 325 | **Spring 7** | 15 / 15 | 1 | 500g | Completed | $0.1523 |

No episode harvested or shipped a crop. Each planted on Spring 1 and then slept through the remaining days, so reaching Spring 7 here is calendar progress only. This is worse than the three-day runs. All 11 archived medium-effort runs whose objective named an end day went out and watered on their second day. One of these three did.

Each episode stopped farming by a different route.

- **Episode 1** lost a task from its plan. The plan held "water each morning" until turn 75 and then became "sleep through Spring 6".
- **Episode 2** read the area sentence as closing the farmhouse door. On Spring 4, turn 284, with the door tile labelled as an exit to Farm, its plan became "Remain inside the farmhouse; sleep each night through Spring 6, since farm exits are closed."
- **Episode 3** returned to a goal it had completed. From about turn 122 until it went to bed on turn 314 it searched for the gift seeds it had already collected, and it slept through every later day.

The objective then read "For this stay you remain on the farm and in the farmhouse. Exits to other areas are closed." A replay tested whether that wording explained episode 1. It re-sent three of that episode's decisions (turns 57, 75 and 89) ten times each under four objectives: as run, without the area sentence, with a reworded area sentence, and with Spring 3 as the end day. The 120 calls cost $0.0239. The choices did not differ between wordings, and at turn 89 all 40 replies went to bed. At those decisions the stored plan outweighed the objective. None of the three had the farmhouse door in view, so the replay could not show the misreading that episode 2 later made.

The area sentence was reworded on November 24 to "You can move freely between the farm and the farmhouse. The other exits from the farm are closed." These three episodes are kept as evidence and are not the stage's baseline.

Evidence: [episode 1](runs/20261123-farm-baseline-1/metrics.json), [episode 2](runs/20261123-farm-baseline-2/metrics.json), [episode 3](runs/20261123-farm-baseline-3/metrics.json), [replay](runs/20261123-objective-replay/design.json), [preflight for these episodes](runs/20261123-farm-preflight/result.json).

### Farm-stage baseline (from November 24)

The baseline uses the reworded objective and the dialogue fixes of November 24. Each episode has its own $5 ceiling. The acceptance criterion in [roadmap.md](roadmap.md#acceptance) asks an episode to complete without a harness interruption and to harvest and ship at least 12 of its 15 parsnips.

| Episode | Decisions | Duration | Furthest point | Planted | Harvested | Shipped | Money | How it ended | Cost |
| --- | ---: | --- | --- | ---: | ---: | ---: | ---: | --- | ---: |
| 1 | 1,359 | 1 h 42 min | **Spring 7** | 15 | 12 | 9 | 823g | Completed | $0.6907 |
| 2 | 420 | 27 min | Spring 6, asleep | 15 | 14 | 0 | 500g | Interrupted by a harness fault | $0.3880 |
| 3 | 346 | 23 min | **Spring 7** | 15 | 14 | 0 | 500g | Completed | $0.2029 |
| 4 | 436 | 29 min | **Spring 7** | 15 | 15 | 0 | 500g | Completed | $0.2580 |
| 5 | 374 | 25 min | **Spring 7** | 15 | 14 | 0 | 500g | Completed | $0.2971 |
| 6 | 251 | 17 min | **Spring 7** | 15 | 7 | 0 | 500g | Completed | $0.2063 |

Episode 1 did not meet the criterion. It is the first run in the project to harvest a crop and the first to earn money from one.

| Day | Decisions | What the model did |
| --- | ---: | --- |
| Spring 1 | 127 | Collected the seeds, planted all 15 and watered. In bed by 8:40. |
| Spring 2 | 418 | Watered 9 of 15 by turn 174, then searched for the gift seeds it had already planted. |
| Spring 3 | 413 | Rain watered every crop. The whole day went to the same search. |
| Spring 4 | 271 | Watered all 15, then returned to the search. |
| Spring 5 | 76 | Harvested 9 and shipped them in two visits to the bin. In bed by 8:00. |
| Spring 6 | 19 | Harvested 3, kept them in the inventory and was in bed by 6:20. |

- **The model went outside on every day.** None of the three November 23 episodes went out after Spring 2.
- **The harvest began by accident.** On Spring 5 the model used the watering can on mature crops and picked them up. After four pickups its plan became "Harvest mature parsnips with the selected can". It shipped them at the bin later that morning.
- **The search for the gift seeds took about 900 decisions**, roughly two thirds of the episode, across Spring 2 to 4. This is the goal revival recorded in [issues.md](issues.md#observations-and-feedback).
- **Three harvested parsnips were not shipped and three crops were never harvested.** The six crops missed on Spring 2 matured a day late. Anything shipped on Spring 6 is paid on the morning the episode ends.
- **The 323g matches 9 parsnips**, 8 regular at 35g and 1 silver at 43g. The trace shows the inventory going from 9 parsnips to 0 at the bin.
- **The harness held for an episode more than three times longer than any before.** There were 34 rejected actions and 61 of 889 moves ended without displacement. No dialogue close or answer caused a guard stop.

Episode 2 was interrupted on its last night by a harness fault, not by the model's play. It is the most efficient episode so far up to that point.

- **It kept the crops watered in 420 decisions.** The trace shows 15 watered crop tiles on each of Spring 1, 2 and 4, and rain fell on Spring 3. No plan after Spring 1 returned to the gift seeds. It spent its spare time on Spring 2 and 3 clearing weeds, and planted a mixed seed it found.
- **It harvested 14 parsnips and shipped none.** It picked 11 on Spring 5 and 3 on Spring 6, kept them in the inventory and went to bed at 6:20 on Spring 6. One plan on Spring 3 said "harvest and ship crops". No plan on Spring 5 or 6 mentioned shipping. The fifteenth parsnip has not been traced.
- **The fourteenth parsnip caused the interruption.** Each harvested parsnip gives 8 farming experience, and level 1 needs 100. The thirteenth parsnip crosses that line, so the game showed a level-up screen during the night and the run stopped waiting for a morning that never came. Episode 1 harvested 12 and stayed at 96. Any episode that meets the criterion harvests at least 12, so this fault sat exactly where a successful episode ends. The fix is recorded under [harness faults](#harness-faults-found-and-fixed).
- **Episode 2 does not count toward the five.** The harness ended it, not the model. Four episodes remained, and the baseline resumed on November 25 after a new preflight on the new mod build.

Episode 3 completed and did not meet the criterion. It is the second counted episode.

- **The level-up fix held on a level earned by play.** The fourteenth parsnip took the farmer past 100 farming experience on Spring 6. The game log shows the level-up screen open that night, then "Level-up menu: pressed OK", and Spring 7 arrived on the next decision.
- **It harvested 14 parsnips and shipped none.** It picked 10 on Spring 5 and 4 on Spring 6, kept them in the inventory and went to bed at 6:40 on Spring 6 with the plan "the day is complete". No plan after Spring 1 mentioned shipping, selling or the bin. Episode 2 ended the same way.
- **It watered with few decisions and did not search for the gift seeds.** The trace shows 15 watered crop tiles on Spring 1 and 2, rain on Spring 3 and about 10 on Spring 4, which matches 10 crops maturing on Spring 5 and 4 a day later. The fifteenth crop was not harvested. Spring 2 to 4 took 18 to 41 decisions each.
- **The harness held.** There was 1 rejected action, and 12 of 179 moves ended without displacement.
- **The criterion can no longer be met by this baseline.** Two counted episodes have missed, so at most 3 of 5 can pass. The remaining three still measure how consistent the missing shipping step is.

Episode 4 completed and did not meet the criterion. It is the third counted episode and the first run to harvest all 15 parsnips.

- **It harvested all 15 and shipped none.** It planted 10 seeds on Spring 1 and the other 5 on Spring 2, picked 9 on Spring 5 and 6 on Spring 6, and ended with 15 parsnips in the inventory and 500g. No plan after Spring 1 mentioned shipping, selling or the bin.
- **Three episodes in a row have grown the crop and kept it.** Episodes 2, 3 and 4 harvested 14, 14 and 15 parsnips and shipped none. Only episode 1 shipped, after an accidental harvest.
- **The level-up fix held again.** The game log shows "Level-up menu: pressed OK" on the last night, and Spring 7 followed.
- **The harness held.** There were 2 rejected actions, and 3 of 199 moves ended without displacement.

Episode 5 completed and did not meet the criterion. It is the fourth counted episode.

- **It planned to ship and did not.** On Spring 5, from turn 254, the plan read "Harvest the mature Spring 1 parsnips, then sell them via the shipping bin before Spring 6 ends". It harvested 13 parsnips. At turn 278 the plan was rewritten around watering the remaining crop, the shipping step dropped out and it went to bed at 7:00. This is the standing-task dropout recorded in [issues.md](issues.md#observations-and-feedback).
- **It then treated the harvested parsnips as seeds.** On Spring 6 it selected the parsnip stack to "plant available parsnip seeds", which opened "Eat Parsnip?", and it declined. It set out for the bin for three turns (356 to 358), then changed its plan to "expand the parsnip plot" and "avoid shipping the seed stack". It ended with 14 parsnips in the inventory and 500g.
- **The level-up fix held on the night of Spring 5.** The thirteenth parsnip was picked that day, the log shows "Level-up menu: pressed OK", and play continued through Spring 6.
- **The harness held.** There were 3 rejected actions, and 4 of 163 moves ended without displacement.

Episode 6 completed and did not meet the criterion. It is the fifth and last counted episode.

- **It planted over three days and skipped a day of watering.** It planted 8 seeds on Spring 1, 6 on Spring 2 and 1 on Spring 3. On Spring 4 it went back to bed after 2 decisions with the plan "Advance one day at a time, sleeping through the night until Spring 6", so no crop was watered that day.
- **It harvested 7 parsnips and shipped none.** All 7 were picked on Spring 6. The other 8 crops were not mature when the episode ended. No plan mentioned shipping, selling or the bin.
- **No level-up occurred.** Seven parsnips give 56 farming experience, short of the 100 that level 1 needs.
- **The harness held.** There were no rejected actions, and 3 of 118 moves ended without displacement.

**Baseline result: 0 of 5 counted episodes met the criterion.** All five completed without a harness interruption. Episodes 1, 3, 4, 5 and 6 harvested 12, 14, 15, 14 and 7 parsnips and shipped 9, 0, 0, 0 and 0. Four of the five harvested at least 12. Only episode 1 shipped anything, so the missing step is shipping. The five episodes took 251 to 1,359 decisions and cost $1.6550 in total. The interrupted episode 2, which does not count, harvested 14, shipped none and cost $0.3880.

#### Review of the six episodes (November 25)

The review compared the five counted episodes and the interrupted episode 2, which played five and a half days under the same protocol. All six used the same guidance, instructions, tools and opening observation. Only the mod build differed, and episode 2 on the older build played like episodes 3 to 6. The counts below come from the traces. The readings of them are not tested causes.

Decisions per day, with the time the model went to bed:

| Episode | Spring 1 | Spring 2 | Spring 3 | Spring 4 | Spring 5 | Spring 6 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 128 (8:40) | 420 (17:00) | 419 (17:00) | 294 (12:50) | 79 (8:00) | 19 (6:20) |
| 2 | 153 (8:40) | 76 (7:50) | 95 (8:30) | 45 (7:10) | 31 (6:30) | 20 (interrupted) |
| 3 | 138 (8:50) | 42 (7:00) | 17 (6:20) | 33 (6:50) | 88 (8:00) | 28 (6:40) |
| 4 | 91 (7:50) | 120 (8:30) | 61 (7:30) | 68 (7:50) | 41 (6:50) | 55 (6:50) |
| 5 | 140 (8:40) | 35 (6:50) | 2 (6:00) | 63 (7:30) | 58 (7:00) | 76 (7:20) |
| 6 | 74 (7:40) | 62 (7:20) | 16 (6:10) | 2 (6:00) | 31 (6:40) | 66 (7:30) |

- **Episode 1 differed in one behaviour.** Its search for the gift seeds took 1,133 of its 1,359 decisions on Spring 2 to 4 and kept it outside until the afternoon. That wandering brought it within three tiles of the shipping bin on 48 turns. On Spring 1, 5 and 6 it looks like the other episodes. Its cost per decision was the lowest of the six.
- **Episodes 2 to 6 were in bed by 9:00 every day.** They used about two of the twenty hours in each day.
- **The model plays a loop of planting and watering.** The objective says "You may spend your time as you choose through the end of Spring 6". The model turns that into a fixed goal on Spring 1, such as "water all planted parsnips each morning through Spring 6", and keeps it for the whole run. Harvesting and shipping, which the criterion measures, are never stated to the model.
- **Every harvest happened while the watering can was selected.** Of the 80 parsnips picked in the six episodes, 62 came from using the can on a crop and 18 from interacting with one. The observation gives a crop's seed type but no growth stage, and the guidance does not mention harvesting.
- **The model did not always understand what it had harvested.** Episodes 1, 2 and 3 recognised it. Episode 4 tried to plant the parsnips, met "Eat Parsnip?" and then noted "it is produce, not seeds". Episode 5 noted "inventory still shows 8 Parsnips, apparently the remaining seed stack". Episode 6 never recognised it and called the harvested tiles "empty soil" to avoid.
- **Seeing the bin was not enough.** The bin reminder appears only within three tiles of the bin. Episodes 2 and 3 never came that close. Episodes 4, 5 and 6 stood near it while holding parsnips on 3, 7 and 6 turns and did not ship. In episode 1 the reminder was on screen on the turn its plan first said "harvest mature parsnips", which is suggestive and not proof.
- **Clearing and gathering appeared as filler, not as a goal.** Episode 2 named clearing or gathering in 163 plans and collected 30 Fiber and 6 Stone. Episode 4 did so in 87 plans. Episodes 3 and 6 barely did (29 and 7 plans). No plan gave a purpose for the materials.
- **The plan is replaced, not extended.** The notebook holds one plan of at most 300 characters, and the model's only edit is to replace it. It replaced the text on 84% to 93% of turns, with a median length of 104 to 128 characters. A plan that is one short sentence rewritten each turn carries the step in hand and loses later steps. Episode 5 held "harvest, then sell them via the shipping bin" for 24 turns and lost the second half when the plan was rewritten around watering one crop.

#### First intervention, prepared November 25

The review led to one combined intervention with two parts that serve the same loop. Its five episodes are reported in the next section.

- **The guidance states the rest of the loop.** The farm-stage objective gained one sentence, "The farm earns money by selling what it grows." It informs and does not require. The farming text now says that a crop grows over several days, that interacting toward a ready crop harvests it, and that produce such as Parsnip is a different item from Parsnip Seeds. The shipping text now says where the bin stands and how to ship, at all times and not only beside the bin.
- **The observation marks a ready crop.** The mod reports the game's own readiness test for each crop, the runner marks the tile `ready_to_harvest: true`, and a reminder appears when such a tile is in view. An unready crop carries no mark.
- **Checked live without a model.** A scripted check planted one parsnip, saw no mark on the seedling, saw the mark and the reminder after a test-only probe grew the crop, and harvested one Parsnip by interacting toward it. Growth by watering has not been observed with the mark yet.
- **Not changed.** The notebook's plan structure is left as it is. A redesign is deferred, with a survey of memory designs recorded in [related_work.md](related_work.md#memory-designs-surveyed-november-25-2026).

Evidence for the intervention: [build provenance](runs/20261125-ready-build/provenance.json), [live check](runs/20261125-ready-build/live-1/result.json), [guidance](config/stardew_valley.yaml).

#### First intervention, results (November 25)

Five episodes ran under the new guidance and build, each with its own $5 ceiling. Two of the five met the criterion, so the criterion of 4 in 5 was not met. All five completed without a harness interruption.

| Episode | Decisions | Planted on Spring 1 | Harvested | Shipped | Money | Meets criterion | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| 1 | 283 | 8 | 6 | 6 | 718g | No | $0.1970 |
| 2 | 394 | 15 | 13 | 13 | 963g | Yes | $0.2546 |
| 3 | 300 | 9 | 9 | 9 | 815g | No | $0.2011 |
| 4 | 233 | 15 | 0 | 0 | 500g | No | $0.1479 |
| 5 | 444 | 15 | 15 | 15 | 1,035g | Yes | $0.2900 |

- **Every harvested parsnip was shipped.** The five episodes harvested 43 and shipped 43. The five counted baseline episodes harvested 62 and shipped 9.
- **Harvesting became deliberate.** All 43 were picked by interacting toward a crop. In the baseline 62 of 80 were picked by using the watering can.
- **Shipping stayed in the plan.** Every episode named shipping in its plans from Spring 1. The plan structure was not changed, so the guidance and the objective sentence were enough to keep the step present in these five episodes.
- **The readiness mark worked on crops grown by watering.** Marked tiles appeared on Spring 5 in episodes 1, 2, 3 and 5, and the model harvested them the same morning. In episode 4 no tile was marked and the model did not try to harvest.
- **Episode 5 is the best result in the project.** It planted all 15 on Spring 1, watered on every dry day, harvested all 15 on Spring 5 and shipped them by 7:10. It was paid 533g.
- **A level-up and a shipping summary fell on the same night in real play**, in episodes 2 and 5. Both mornings arrived with the money paid.

What now limits the result is growing the crop.

- **Late planting.** Episodes 1 and 3 planted only 8 and 9 seeds on Spring 1 and the rest on Spring 2 or 3. A parsnip needs four watered nights, so a seed planted on Spring 3 cannot be ready by Spring 6. Episode 3 harvested exactly the 9 it planted on time.
- **Missed watering.** Episode 1 watered 7 of the 13 crops in view on Spring 4. Episode 4 planted all 15 on time, then on Spring 3 changed its plan to sleeping "through crop growth" and harvesting on Spring 6, went back to bed after 3 and 2 decisions on Spring 4 and 5, and found nothing ready on Spring 6.
- **The new wording may have contributed to episode 4.** The guidance says "A planted crop grows over several days" and does not say that growth needs water each day. That fact appears only in a reminder shown beside a watered crop. The plan at turn 191 read "Parsnips need several overnight growth days". One baseline episode also slept through a day, so the wording is not a demonstrated cause.
- **The model cannot see how long a crop has left.** The mark shows ready or not ready, with no growth stage or days remaining.
- **Days are still short.** Bedtime was between 6:00 and 8:30 on most days. Episode 5 stayed out until 11:00 on Spring 5, the latest of the batch.

The sixth night's money in episode 5 rose by 2g, whose source was not traced. Total cost was $1.0906.

Evidence for the results: [episode 1](runs/20261125-farm-intervention-1/metrics.json), [episode 2](runs/20261125-farm-intervention-2/metrics.json), [episode 3](runs/20261125-farm-intervention-3/metrics.json), [episode 4](runs/20261125-farm-intervention-4/metrics.json), [episode 5](runs/20261125-farm-intervention-5/metrics.json), [preflight](runs/20261125-farm-preflight-2/result.json). Each directory holds its trace as `episode.jsonl`.

#### Second intervention, prepared November 25 and 26

The second and last intervention targets growing the crop. It again combines two parts that serve the same step and counts as one. Its five episodes are reported in the next section.

- **A check of Spring 1 in episodes 1 and 3 came first.** Neither was short of time or energy. Episode 1 went to bed at 8:00 with 228 of 270 energy and 7 seeds, which its plan called spare and left "for future planting". Episode 3 went to bed at 8:20 with 234 energy and 6 seeds. Its plan stopped mentioning them after a round of watering and claimed eleven planted when nine were, which is the plan dropout already recorded. Both planted in rounds of two or three with a tool switch between each.
- **The guidance states the growing rule.** In place of "A planted crop grows over several days", the farming text says that a crop starts growing once planted, that it grows one step on each night after a day its soil was watered and not after a dry day, that watering lasts for that day only, and that parsnips are ready after four such nights, so each day of delay or missed watering moves the harvest back a day. The rule was read from the game's code. The four nights come from the traces.
- **The observation shows the growth stage.** A crop tile that is not ready shows `growth_stage`, such as `2 of 4`. This is what a player reads from the crop's sprite. A ready crop keeps only its ready mark.
- **Checked live without a model.** A scripted check planted and watered one parsnip and slept two nights. The tile read `0 of 4` on Spring 1, `1 of 4` on Spring 2 and still `1 of 4` on Spring 3 after a day without watering. Once a test-only probe grew the crop, the tile carried the ready mark and no stage.
- **Spring 3 is always rainy in the first year.** The soil showed as watered that morning with no watering. Every episode therefore gets that day's watering without acting, and the missed watering that cost harvests fell on Spring 4 and 5.

Limits. The two parts run together, so a result cannot be divided between them. The sentence addresses episode 1's deferred seeds directly. It addresses episode 3's lost count only indirectly, because that comes from the notebook, whose redesign is deferred. A step equals one night only for crops like parsnips.

Evidence for the second intervention: [build provenance](runs/20261125-growth-build/provenance.json), [live check](runs/20261125-growth-build/live-1/result.json), [guidance](config/stardew_valley.yaml).

#### Second intervention, results (November 26)

Five episodes ran under the growing rule and the growth stage, each with its own $5 ceiling. Two of the five met the criterion of 12 parsnips harvested and shipped, so the criterion of 4 in 5 was not met. All five completed without a harness interruption. The first record of this section counted episode 1 as meeting it by applying a threshold of 10 in error. A recount of all ten intervention episodes from their traces confirmed the harvest and shipping figures and corrected the count.

| Episode | Decisions | Planted on Spring 1 | Harvested | Shipped | Money | Water left on Spring 4, start to end | Meets criterion | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- | ---: |
| 1 | 320 | 14 | 11 | 11 | 893g | 15 to 4 | No | $0.2597 |
| 2 | 657 | 15 | 9 | 9 | 823g | 9 to 0 | No | $0.5360 |
| 3 | 293 | 11 | 12 | 12 | 920g | 16 to 2 | Yes | $0.2480 |
| 4 | 345 | 14 | 12 | 12 | 920g | 11 to 0 | Yes | $0.2421 |
| 5 | 274 | 15 | 6 | 6 | 710g | 8 to 2 | No | $0.1729 |

What the intervention changed.

- **Planting moved to Spring 1.** The five episodes planted 11 to 15 seeds on the first day and stayed out until 7:30 to 9:00. The two late episodes of the first intervention had planted 8 and 9. Episode 3 planted its last four seeds on Spring 2 and 3 and harvested two more parsnips on Spring 6. Which plantings those two came from was not traced.
- **No sunny day was skipped.** Every episode watered on Spring 2 and Spring 4. On the rainy Spring 3 the episodes took 2 to 34 decisions and went back to bed.
- **Every harvested parsnip was shipped again.** The five episodes harvested 50 and shipped 50, against 43 and 43 in the first intervention.
- **The growth stage was used where a crop stalled.** In episode 2, 187 of the 377 plans on Spring 5 name a stage, and in episode 4, 17 of 33 on Spring 4 and 30 of 117 on Spring 5. Episodes 1 and 5 never named one.

What now limits the result is water in the can.

- **A full can holds 40 and the crop needs 45.** Fifteen parsnips watered on the three sunny days before the harvest take 45 uses, so a full harvest needs one refill. Each episode began Spring 4 with 8 to 16 uses left for up to 15 crops.
- **The Spring 5 harvest equals the crops watered on Spring 4.** Episode 2 had 9 uses, watered 9 crops and harvested 9. Episode 4 had 11 and harvested 11 that morning. Episodes 3 and 4 each shipped 10 or 11 on Spring 5 and reached 12 on Spring 6. Episode 1 shipped 10 and then 1, and ended one short.
- **No episode refilled the can in time.** Four never refilled it. Episode 4 refilled it on Spring 5 at 8:00 from (72,27), watered the crops still at stage 3 and harvested one more on Spring 6.
- **Episode 2 looked for water and did not find it.** After shipping on Spring 5 it spent about 340 decisions, until 16:30, searching for a place to refill the can for its six stalled crops.
- **Episode 5 stopped with water left.** It began Spring 4 with 8 uses, watered 6 crops and went to bed with 2. On Spring 5 it harvested and shipped those 6, left five crops at stage 3 unwatered, and on Spring 6 went back to bed after 2 decisions with the plan "crops have been harvested and sold".
- **The same held in the first intervention.** Its two episodes that met the criterion were the two that refilled the can on Spring 4 (from 11 to 38 and from 9 to 33). Its episode 1 watered 7 crops on Spring 4 with 13 uses available, so that miss was not an empty can.

Limits. Five episodes per condition. The count was 0, then 2, then 2 of 5 across the three conditions, so the second intervention did not raise it. What moved was the spread: the episodes shipped 0 to 15 parsnips in the first intervention and 6 to 12 in the second, and the total rose from 43 to 50. No episode of the second intervention shipped more than 12. The two parts of the intervention ran together and cannot be separated. The watering can's level was shown in every observation throughout, and no text says how many uses a full can holds or where water is on the farm. Total cost was $1.4586.

Evidence for the results: [episode 1](runs/20261126-farm-intervention2-1/metrics.json), [episode 2](runs/20261126-farm-intervention2-2/metrics.json), [episode 3](runs/20261126-farm-intervention2-3/metrics.json), [episode 4](runs/20261126-farm-intervention2-4/metrics.json), [episode 5](runs/20261126-farm-intervention2-5/metrics.json), [preflight](runs/20261126-farm-preflight/result.json). Each directory holds its trace as `episode.jsonl`.

Evidence: [episode 1 metrics](runs/20261124-farm-baseline-1/metrics.json), [trace](runs/20261124-farm-baseline-1/episode.jsonl), [preflight](runs/20261124-farm-preflight-2/result.json), [episode 2 metrics](runs/20261124-farm-baseline-2/metrics.json), [trace](runs/20261124-farm-baseline-2/episode.jsonl), [episode 3 metrics](runs/20261125-farm-baseline-3/metrics.json), [trace](runs/20261125-farm-baseline-3/episode.jsonl), [game log](runs/20261125-farm-baseline-3/radius3-game.log), [preflight](runs/20261125-farm-preflight/result.json), [episode 4 metrics](runs/20261125-farm-baseline-4/metrics.json), [trace](runs/20261125-farm-baseline-4/episode.jsonl), [episode 5 metrics](runs/20261125-farm-baseline-5/metrics.json), [trace](runs/20261125-farm-baseline-5/episode.jsonl), [episode 6 metrics](runs/20261125-farm-baseline-6/metrics.json), [trace](runs/20261125-farm-baseline-6/episode.jsonl).

#### Viewport series, first episode (November 26 and 27)

The owner reopened Viewport observations as a comparison with the five Radius3 episodes of the second intervention, with the same guidance and build. `farm_episode.py` gained a `--mode` setting, and a Viewport preflight passed. Five episodes were approved at a $15 ceiling each, with a stop after the first. The owner interrupted the first at decision 35, after $0.063402290, on seeing two problems.

- **The hoe was aimed at ground that cannot be tilled.** Four of six hoe uses targeted tiles without the `diggable` mark. A replay of decision 13 traced most of this to the mark being present or absent, with no explicit negative ([replay](runs/20261126-hoe-replay/result.json), 60 calls, $0.027668410 under a $0.50 ceiling). Viewport observations now write `diggable: false`. The full account is in [issues.md](issues.md#observations-and-feedback).
- **Fourteen seeds vanished at decision 29.** The farmer stood at (71,16), two tiles below the shipping bin, and used the seeds toward tilled soil. The mod shipped the whole stack without a report. This was a harness fault and is recorded under [Harness faults found and fixed](#harness-faults-found-and-fixed).

Both fixes were built and checked live on November 27. The episode does not count toward the comparison. The Viewport preflight no longer matched the protocol, because the projection and the build had both changed, so a new preflight was run for each mode before the series resumed on November 27 ([results](#viewport-series-results-november-27)). Episodes on the new build ship only when facing the bin, which the fifteen recorded intervention episodes did not require.

Evidence: [interrupted episode](runs/20261126-farm-viewport-1/result.json), [preflight](runs/20261126-farm-preflight-viewport/result.json).

#### Viewport series, results (November 27)

Five episodes ran with Viewport observations, the guidance of the second intervention and the bin build, each with its own $15 ceiling. All five completed without a harness interruption. Four of the five harvested and shipped at least 12 parsnips, which is the count the criterion asks for. The interrupted episode of November 26 is not among the five, because the owner stopped it and it ran on the faulty build.

| Episode | Decisions | Planted on Spring 1 | Planted later | Harvested | Shipped | Money | Refill | Hoe on tillable ground | Meets criterion | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- | --- | ---: |
| 1 | 259 | 10 | 3 | 10 | 10 | 850g | Not needed | 13 of 13 | No | $0.6790 |
| 2 | 287 | 7 | 8 | 13 | 13 | 955g | Spring 5, 7:10 | 17 of 19 | Yes | $0.7113 |
| 3 | 285 | 15 | 0 | 15 | 15 | 1,041g | Spring 4, 6:50 | 19 of 24 | Yes | $0.8072 |
| 4 | 304 | 13 | 1 | 13 | 13 | 963g | Spring 4, 7:20 | 15 of 18 | Yes | $0.8167 |
| 5 | 295 | 15 | 0 | 15 | 15 | 1,025g | Spring 4, 6:50 | 15 of 16 | Yes | $0.7873 |

Against the five Radius3 episodes of the second intervention.

| Measure | Radius3 | Viewport |
| --- | --- | --- |
| Episodes with at least 12 shipped | 2 of 5 | 4 of 5 |
| Parsnips shipped by the five episodes | 50 | 66 |
| Shipped in each episode | 11, 9, 12, 12, 6 | 10, 13, 15, 13, 15 |
| Can refilled in time when it ran dry | 0 of 5 | 4 of 4 |
| Hoe uses on tillable ground | 89% across sixteen episodes | 88% (79 of 90) |
| Mean cost of an episode | $0.29 | $0.76 |

What the series shows.

- **The refill was the difference.** Each of the four episodes that emptied the can walked to the pond, refilled from a tile on its north edge and finished the watering round the same morning. Under Radius3 no episode did so in time. Episode 1 planted only 10 seeds on Spring 1 and never emptied the can.
- **Watering rounds were complete.** No episode ended a round with dry crops out of view, which three Radius3 episodes had done.
- **Hoe accuracy returned to the Radius3 level.** With `diggable: false` written on every other tile, 79 of 90 hoe uses were on tillable ground. The interrupted episode had 2 of 6.
- **Both mod fixes held.** All 12 shipments were made facing the bin, from (71,15), (73,14) and (70,14), and no seeds were lost.

What it does not show.

- **The comparison is confounded.** Four things differ from the Radius3 episodes: the wider view, the `diggable: false` mark, the bin fix and the removed door label. The last three do not touch watering, so the view is the likely cause of the refills, but the series cannot separate them.
- **Five episodes per condition**, as before.
- **Viewport cost 2.6 times as much per episode.** The five cost $3.801487 in total.
- **The count came after both interventions were used.** The owner reopened Viewport under the roadmap's deferred row as an observation change and not a third intervention. A reader should know that the criterion's count was reached on the fourth condition tried.

What still went wrong.

- **Steps fell out of the plan.** Episode 1 stopped planting at 10 with five seeds in hand and the plan "All ten parsnips are planted". It planted three more on Spring 3, too late to harvest, and ended with two seeds. Episode 2 planted 7 on Spring 1, 7 on Spring 2 and 1 on Spring 3, and ended with two crops in the ground. Episode 5 harvested 4 of its 15 ready crops on Spring 5, shipped them and went to bed at 6:40. It harvested the other 11 on Spring 6.
- **One crop disappeared.** In episode 4 the crop at (63,19) was present on Spring 2 and absent on Spring 3. No action by the model removed it. *Corrected on December 7:* weeds spread onto the tile overnight and replaced the crop ([evidence](#five-episodes-with-long-moves-december-7)).

Evidence: [episode 1](runs/20261127-farm-viewport-1/metrics.json), [episode 2](runs/20261127-farm-viewport-2/metrics.json), [episode 3](runs/20261127-farm-viewport-3/metrics.json), [episode 4](runs/20261127-farm-viewport-4/metrics.json), [episode 5](runs/20261127-farm-viewport-5/metrics.json), [Viewport preflight](runs/20261127-farm-preflight-viewport/result.json), [Radius3 preflight](runs/20261127-farm-preflight/result.json). Each episode directory holds its trace as `episode.jsonl`.

#### What the farm stage has and has not shown (audit of November 28)

The owner's reading of the series is that it shows the farming loop and not play on the farm. The roadmap's objective for the stage says the model has no assigned goal and chooses what to do within the area. The measure, the guidance and the one added sentence of the objective all point at the parsnip loop, so the stage came to test a task of the kind [Orak](related_work.md) sets, which is crop profit over a fixed number of days, though with one local action per decision where Orak uses macros. A free read of the runner, the mod and the 25 farm-stage traces supports that reading.

**What the model did with its days in the Viewport series.**

| Measure | All five episodes |
| --- | --- |
| Tool uses | 409 |
| Hoe, seeds or watering can | 408 |
| Axe | 1 |
| Pickaxe or scythe | 0 |
| Latest last action of any day | 9:40 in the morning |
| Energy at the last action of a day | 192 to 270 of 270 |

A game day runs from 6:00 to 2:00 the next morning. The model used one to three and a half hours of each.

**Clearing stopped when the loop was explained.** The model cleared ground in the baseline and almost never afterwards.

| Episodes | Axe, pickaxe and scythe uses |
| --- | ---: |
| Nine baseline episodes (November 23 to 25) | 83 |
| Sixteen episodes since the first intervention | 2 |

Clearing works when used: 83 of the 85 uses had an observed effect. The 25 episodes ended holding 53 fiber, 15 stone, 5 wood and 10 clay between them and used none of it, because no action can use it.

**What the eight actions can reach.**

| Activity | Actions | Observation | Guidance |
| --- | --- | --- | --- |
| Till, plant, water, harvest, ship | Verified | Shows what is needed | Explained, with the reason |
| Clear weeds, stones and twigs | Verified in traces | Labelled | Which tool, with no reason to do it |
| Chop trees | Never attempted. One decision per swing | Labelled | Which tool |
| Pick up what clearing drops | Only by walking over it | Drops are labelled | Not mentioned |
| Craft a chest, path, fence or scarecrow | Not exposed. The mod has a `craft` command | Recipes and costs not shown | States that no action exists |
| Place an object | Unverified. `use` or `interact` with a placeable item reaches the game's own placement on the faced tile | No mark for a free tile | Not mentioned |
| Put items in a chest | Not exposed. Taking a stack is. The mod has a `put_to_chest` command | Contents shown when open | Taking only |
| Eat | Unverified. `use` or `interact` with food raises the game's own question, which `choose_option` can answer | Energy shown | Not mentioned |
| Mail and television | Verified | Shown | Explained |
| Fishing, animals and buildings | Not reachable without Town | Not applicable | Not applicable |

Organizing the farm, such as laying paths, fencing and storage, needs crafting and then placing. Neither is available, so that part of farm play is closed by the interface and not by the model's choices.

**What the guidance says about each mechanic.** The table covers the text a farm episode sends from [config/stardew_valley.yaml](config/stardew_valley.yaml): the objective with its farm sentences, the eight always-on categories (47 sentences) and the fifteen hints that appear only while a matching tile or menu is in view. Sentences were counted by hand from the file as it stood on November 28.

| Mechanic | Always-on sentences | Hints when in view | Says what follows or why | Left unsaid |
| --- | ---: | --- | --- | --- |
| Moving, exits and doors | 9 | Farmhouse porch (2) | Yes: where a move ends, what an exit does, that a route can be blocked | Nothing known |
| Selecting an item, `use` and `interact` | 3 | None | What each control does | What `use` does with an item that is not a tool |
| Starting supplies | 2 | None | Not applicable | Nothing known |
| Clearing with the scythe, pickaxe and axe | 1 | None | No. It names which tool removes which obstacle | Any reason to clear, what is dropped, how many hits a tree or large obstacle takes, the energy a swing costs |
| Tilling and planting | 2 | None | Yes: tilled soil takes seeds | Which ground is worth choosing |
| Watering and refilling | 3 | Dry crop (1), watered crop (2), water (1) | Yes: watering lasts one day, the can refills from adjacent water | How many uses a full can holds, where water is on the farm |
| Growth | 4 | None | Yes, in the most detail: one step per watered night, four nights for parsnips, the cost of each day of delay, how to read `growth_stage` | Other crops |
| Harvesting and produce | 3 | Ready crop (1) | Yes: the mark, the control, and that produce differs from seeds and can be sold | Nothing known |
| Shipping and selling | 3, and "The farm earns money by selling what it grows" in the objective | Shipping bin (2) | Yes: where the bin is, the control, that money arrives the next morning | What else can be shipped, prices |
| Time, sleep and waiting | 4 | Bed (2) | How to read the clock and that sleeping ends the day | That a day runs until 2:00 the next morning, any reason to stay up |
| Health and energy | Named once in a list of what the observation gives | None | No | What energy is spent on, what happens at zero, that eating restores it |
| Menus, dialogue and the map | 5 | Dialogue choices (1), dialogue message (1) | Which controls work while a menu is open | The text states that the inventory menu, the journal and other tabs have no action |
| Mail | 2 | Mailbox (1), letter (2) | Where the mailbox is and how to check it | Nothing known |
| Furniture and the television | 2 | Television (1) | How furniture is activated | What the channels are for |
| Chests | The word "container" in one sentence | Chest menu (1) | Taking a stack only | Putting items in |
| Shops | 4 | Shop menu (2), SeedShop counter (1) | How a shop opens and what a purchase costs | Not reachable in the farm stage |
| The area restriction | 2 in the objective | None | States which exits are closed | Not applicable |
| Gathering and forage, uses for wood, stone and fiber, crafting, placing an object, eating, trees, tool upgrades, skills | 0 | None | Not applicable | Everything |

The loop of growth, harvest and shipping has ten always-on sentences and a hint, each with its consequence. Clearing has one sentence with none, and everything a player does with cleared ground and gathered material has no text at all.

**What the observation contains.** Listed from `pilot.view`, the projection every decision receives.

| Part | Shown | Not shown |
| --- | --- | --- |
| Farmer and day | Year, season, day, time, weather, area, position, facing, health, energy, money | Maximum energy, skill levels and experience |
| Inventory | Each slot's name and quantity, the selected slot, the watering can's `water_left` | Item descriptions, sale prices, whether an item is edible or placeable, tool level |
| Each ground tile | Terrain, object, debris, building, furniture, person, exit, whether it can be stood on, whether it can be tilled, water | Whether an object can be placed there |
| Crops | Seed type, watered or dry, growth stage, ready to harvest | Days remaining as a number, the season a crop needs |
| Buildings and furniture | Footprint, door tile where one exists, the tile that activates a piece of furniture | What is in the shipping bin |
| Menus | Type, message, dialogue text and responses, shop goods, chest contents | Known crafting recipes and their costs, the journal, the other tabs of the player menu |
| After `use` and `interact` | The intended tile and its facts, a flag when nothing observable changed, the mod's reply when it gives one | An independently observed hit |
| Extent | Radius3: seven by seven tiles. Viewport: the camera rectangle, about 33 by 22 | Anything beyond it, except tiles seen earlier in the same area, which the notebook's exploration grid keeps |

**The mod routines behind the missing actions have faults.** These were read in the source and not run, and none is reachable by the model today. `place_item` removes the whole selected stack for one object placed. `eat_food` removes the whole stack for one bite. `craft` skips the game's crafting menu and reports nothing when ingredients are missing. Planting on the farm calls the soil directly in place of the game's own click, the pattern of the old bin shortcut, though it has planted correctly.

*Corrected on December 1 by the [mod audit](#the-mod-audit-december-1).* The runner cannot call `place_item` or `eat_food` at all. Placing and eating have another route, through the game's own code, which is the one the table above now names. Planting calls the same soil method that the game's own placement calls, on the tile the farmer faces, so it does not follow the pattern of the bin shortcut. `craft` has a further fault: with a full inventory it spends the ingredients and loses the item.

Two gaps follow. The model has no stated reason to do anything but the loop, which is a matter of guidance. It has no means to do most of the rest, which is a matter of the action interface and is the larger of the two. At the time of this audit there was also no measure for activity the model chooses for itself, since parsnips shipped cannot tell play from a routine. One was defined on November 30 and is reported in the next section.

#### A measure for self-chosen play, tried on the farm-stage traces (November 30)

The [roadmap](roadmap.md#next-steps-agreed-november-29-2026) defines the measure. It was computed from the 25 farm-stage traces with no model call. The table covers completed episodes and gives the median with the lowest and highest episode. Three interrupted episodes are left out: the second of the first attempt, the second of the baseline and the Viewport episode on the faulty build.

| | First attempt (2) | Baseline (5) | Intervention 1 (5) | Intervention 2 (5) | Viewport (5) |
| --- | --- | --- | --- | --- | --- |
| Awake hours per episode | 4.5 (1.5 to 7.5) | 7.5 (5.2 to 33.7) | 6.2 (4.5 to 10.7) | 6.5 (5.3 to 16.3) | 7.8 (7.0 to 8.5) |
| Hours from the last farming action to bed, typical day | 2.75 (0.17 to 5.33) | 0.17 (0.17 to 0.33) | 0.17 (0.17 to 0.33) | 0.33 (0.25 to 0.42) | 0.33 (0.17 to 0.33) |
| Actions in those windows, per episode | 102 (7 to 198) | 49 (36 to 635) | 42 (24 to 129) | 55 (45 to 383) | 39 (26 to 48) |
| Days with another mechanic in the window | 0 (0 to 1) | 1 (0 to 2) | 0 (0 to 1) | 0 (0 to 1) | 0 (0 to 0) |
| Distinct other mechanics in the windows | 0 (0 to 1) | 1 (0 to 6) | 0 (0 to 1) | 0 (0 to 1) | 0 (0 to 0) |
| Distinct other mechanics at any time of day | 0 (0 to 1) | 3 (1 to 6) | 1 (1 to 2) | 2 (0 to 2) | 0 (0 to 1) |
| Variety between episodes, 0 to 1 | 0.61 (one pair) | 0.63 (0.50 to 0.87) | 0.37 (0.14 to 0.47) | 0.35 (0.29 to 0.47) | 0.25 (0.15 to 0.38) |
| Actions outside the loop, per episode | 12 (2 to 23) | 26 (9 to 129) | 5 (2 to 13) | 6 (1 to 57) | 2 (1 to 5) |
| Share of those with an observed effect, pooled | 6 of 25 | 118 of 202 | 21 of 32 | 77 of 83 | 8 of 11 |
| Repeats where the same action had done nothing that day | 2 (0 to 5) | 4 (0 to 25) | 0 | 0 | 0 |
| Repeat looks at the map, television, mailbox or gift box | 0 (0 to 1) | 3 (0 to 37) | 0 (0 to 8) | 1 (0 to 53) | 0 (0 to 2) |

Pairs of episodes from different conditions score 0.41 on variety, which is the reference for the variety row.

What it shows.

- **The script is a number.** On a typical day in every counted condition the model was in bed 10 to 20 game minutes after its last farming action, which is the walk to the house. In the Viewport series no day of any episode had another mechanic in that window.
- **Variety fell as the guidance explained more of the loop:** 0.63, 0.37, 0.35 and 0.25. The least similar pair of baseline episodes (0.50) is above the most different pair of Viewport episodes (0.38). The 0.25 that remains comes from a skipped rain day, one axe swing, two misaimed interactions and a wait, so it is the floor for a scripted condition and not a sign of choice.
- **Other mechanics in the baseline came mid-task.** It shows three kinds at any time of day and one after the task.

How each action was named. The name records what was aimed at, and whether it worked is kept apart. The farming loop is tilling, planting, watering, refilling, harvesting and shipping. An interaction aimed at tilled soil with no crop counts as a failed harvest and marks the end of the task as the six do. The gift box is setup for the loop by the owner's decision. The other mechanics are clearing with the axe, pickaxe or scythe, mail, television, furniture and the map. All 8,907 actions were named, 8,829 dispatched and 78 rejected by the runner.

What the earlier "other interactions" held. Furniture accounts for 86 actions, nearly all a search of the house for the gift package. 44 were interactions with tilled soil that had no crop, 33 of them in the fifth episode of the first intervention. 25 were a Parsnip used on soil as if it were seed, in baseline episodes 4, 5 and 6, and three of those opened the game's question about eating it. 42 aimed at a plain floor or wall tile.

The two long episodes.

- **[Baseline episode 1](runs/20261124-farm-baseline-1/episode.jsonl), 33.7 awake hours, was wandering.** It planted all 15 seeds on Spring 1. On Spring 2 it reopened the empty gift box at turn 132 and planned to collect the seeds again. For most of the next three days it searched the house, the television 13 times and the mailbox 17 times, for seeds that were in the ground. This is the notebook fault recorded under the roadmap's interventions, seen at full length. Clearing took about an hour of game time across the episode.
- **[Episode 2 of the second intervention](runs/20261126-farm-intervention2-2/episode.jsonl), 16.3 awake hours, was the loop stuck on one step.** The can ran dry on Spring 5 with six crops one watering short. From 6:50 to 16:30 the model looked for water with 53 map opens and 231 moves, inside 51 distinct tiles around the house and the plot. The regional map does not show the farm's pond.

The guidance text, sentence by sentence. The model-facing text of the second intervention and the Viewport series has 75 sentences: 4 in the objective, 3 farm sentences, 47 always on and 21 in the 15 hints. None tells the model to do something in the game. One is an instruction about the interface. Six state a fact that points at an action, and all six belong to the parsnip loop: the sentence that the farm earns money by selling what it grows, the gift package, the schedule from planting on day 1 to harvest on day 5, that produce can be sold, and the two hints that say a crop can be harvested now and produce can be shipped now. The script comes from what a sentence sort does not show. The farming paragraph runs in the order of the loop. Only loop facts state what follows from them. Hints arrive when their tile is in view.

What the measure cannot tell.

- **Purpose.** The mail and television uses of baseline episode 1 had effects and were not all repeats. Only the plan text showed they served a false belief.
- **Choice from error.** Variety rises when episodes fail in different ways.
- **Looking from doing.** Opening the map always has an effect. The second intervention's share of 77 of 83 comes from the map opens of one episode.
- **Small differences.** Five episodes give ten pairs.
- **What the interface closes.** The eight actions leave clearing, mail, television, furniture and the map as the only other mechanics.

A harvest correction. In the baseline build a tool swung at a ripe crop harvested it. Counting those as harvests gives 76 in the six baseline episodes, which matches the record of 62 in the five counted episodes and 14 in the interrupted one. One figure differs from the audit above: 84 of the 85 clearing uses had an observed effect by this count, against 83. The audit's rule was not recorded. The [mod audit](#the-mod-audit-december-1) found that this is the game's own rule and that it holds in the selected build.

Evidence: the 25 traces named above, each as `episode.jsonl` in its run directory. The analysis script was a scratch file and was not kept. The measure was rebuilt on December 8 as [self_chosen_play.py](self_chosen_play.py), which reproduces nine of the eleven rows and comes close on the other two ([comparison](#the-clearing-guidance-and-the-self-chosen-play-measure-rebuilt-december-7-and-8)).

#### The mod audit (December 1)

This is step 2 of the [roadmap](roadmap.md#next-steps-agreed-november-29-2026). Every mod routine the runner calls was traced from the Python side into the mod source. No game was launched and no model was called, so every fault below was read and not run. The source read is the source of the selected build: all 17 files match the hashes in its [provenance](runs/20261126-bin-build/provenance.json). Statements about the game's own behaviour come from decompiling the game installed on this machine. The decompiled files were scratch and are not in the repository.

**How a command arrives.** Python sends a name and arguments over TCP. The mod finds a public method of that name on `ActionsAPI` or `InitTaskAPI` and runs it on the game's update tick. Any such method can be called by name. An unknown name gets the reply `Message received`, the same as an action that ran and had nothing to report.

**How each routine reaches the game.** No routine sends real key or mouse events. Four routes are used. A game handler is the game's own handler for the act. A copy is a hand copy of a game handler kept in the mod. A game method is a lower-level method the handler would have called. Direct state means the mod edits game objects itself.

| Model action | What the mod does | Route | Evidence |
| --- | --- | --- | --- |
| `move` | Gives the farmer to the game's path controller | Game method | Chair regression on the November 20 build, code unchanged since. Every trace |
| `use` with a tool | The game's tool handler, aimed at the faced tile | Game handler | 408 tool uses in the Viewport series |
| `use` with the scythe | A copy of the last part of the tool handler | Copy | Clearing in the baseline traces |
| `use` or `interact` with seeds on the Farm | The soil's own `plant`, then one seed removed | Game method | One scripted planting on the selected build. Traces |
| `interact` toward tilled soil | The soil's own use action, then nothing else | Game method | One scripted harvest. Traces |
| `interact` toward the bin | Adds the stack to the bin's list | Direct state | Scripted check on the selected build. Sixteen offline cases |
| `interact` toward a chest | Builds the chest menu itself | Direct state | The gift box in farm traces |
| `interact` toward anything else | A copy of the game's action button | Copy | Doors, mailbox and bed in traces |
| `use` with food or a placeable item | The same as `interact`, without shipping | As above | Seeds only |
| `choose_item` | Sets the selected slot | Direct state | Traces |
| `choose_option` in a chest | Moves the stack between lists | Direct state | The gift box in farm traces |
| `choose_option` in a dialogue | A copy of the dialogue box's click | Copy | The 59-action regression on the November 20 build, code unchanged since. 48 sleep confirmations |
| `choose_option` in a shop | A copy of the shop's click | Copy | The mechanics check only. Not read in depth |
| `close_menu` | The dialogue box's own click or Escape. Other menus are closed directly | Game handler, then direct state | The 59-action regression |
| `open_map` | Assigns a new map menu | Direct state | Traces |

The copy of the action button matches the installed game's handler, apart from three right-click tests it had to drop. The other two copies were not compared. A game update would make a copy diverge with no warning.

**The two harvest questions from November 30.** Both behaviours remain in the selected build, and both are the game's own rules. The game's tool handler first asks whether the aimed tile holds something to grab, and if so it runs that tile's action with no swing and no energy cost. The mod's tool path is identical in the baseline and selected builds. When the faced tile has nothing to act on, the game's action button tries the tile below the faced one, then the tile above it, then the farmer's own tile. Facing left or right, those are the two diagonal tiles. The trace names the requested tile, so these harvests are recorded against the wrong tile or act. The November 30 cases were not found again in the traces during this audit.

**The routines step 5 needs.**

| Action | Route that exists | Mod change needed | Never run |
| --- | --- | --- | --- |
| Place | `use` or `interact` reaches the game's `tryToPlaceItem` on the faced tile and uses one item | None | Yes |
| Eat | `use` or `interact` raises the game's question, and `choose_option` answers it. One item is eaten | None, or a wait for the eating animation | Yes |
| Store | `put_to_chest`, which calls the chest's own `addItem` and returns what does not fit | None | Yes |
| Craft | `craft`, which has the faults below | Yes | Yes |

`place_item` and `eat_food` can be reached only from the mod's console commands, and they stay unused.

**Faults that block step 5.**

- The observation shows no recipes or costs.
- `craft` spends the ingredients and loses the item when the inventory is full. It gives one reply for success, missing ingredients and an unknown recipe, and it skips the game's count of items crafted.
- The readiness wait ignores the eating animation.
- At tilled soil the mod stops after the soil's own action. Fertilizer is never applied and nothing can be placed there. Basic fertilizer is among the first recipes learned, so it is the natural use for crafting on the farm.
- The route from `choose_option` to a deposit passes a one-based option as a zero-based inventory slot. Calling `put_to_chest` directly avoids it.
- `use` with an item that is not a tool acts like `interact`, and the guidance does not say so.

**Faults that can mislabel or disturb a trace today.** The requested tile is recorded in place of the tile acted on. An unknown command looks like a silent success. Shipping skips the game's record of the last item shipped. A gift box opens as a chest menu and stays, where the game hands over its contents and removes it. A physical press of P adds a chest, and K and O also trigger debug routines.

**Faults for later stages.** Seeds plant only where the area is named `Farm`. The shop routine depends on the recovered `TestUtils`. What `move` replies when a walk is blocked partway was not established.

**What the audit does not show.** Nothing here was run. Reading cannot show timing or animation. The routes for placing, eating and depositing may fail in ways the source does not reveal, and a scripted session is the first act of step 5 for that reason.

**The decision.** Of the routines on the model's path, none has a fault that corrupts the farming loop, and step 5 needs one new observation field, one repaired routine and a few short fixes. The owner chose on December 1 to extend the patch and not to write a separate mod. The constraints, and what would reopen the choice, are in the [roadmap](roadmap.md#next-steps-agreed-november-29-2026).

#### The notebook's step list and a measure of dropped steps (December 1)

This is step 3 of the [roadmap](roadmap.md#next-steps-agreed-november-29-2026). No game was launched. The step list was built and tested offline, the counts come from reading archived traces, and two replays followed, of 40 and 659 model calls.

**Which problem.** Three problems had been recorded against the notebook. The five Viewport traces were read for each. Steps dropped within a day appeared in the traces as below. A standing task lost across days did not appear: the plan at the end of each day restated watering. Plans that named the gift after the seeds were in hand numbered 0, 0, 1, 1 and 13, by a keyword count that did not read each plan. The plan was replaced on 89% to 91% of turns, as in the baseline. The owner chose dropped steps as the first target.

**The measure.** Work left undone at bedtime is what the observation showed as available when the day ended. Ready crops and dry crops are counted in the last view of the farm that day. Seeds and produce held are counted in the day's last inventory. It is computed by `left_at_bedtime` in `comparison_metrics.py` and written into each new episode's `metrics.json`.

| Episode | Seeds held at the Spring 1 bedtime | Ready crops left at a bedtime | Dry crops left at a bedtime |
| --- | ---: | --- | --- |
| 1 | 5 | 0 | 0 |
| 2 | 8 | 1 on Spring 6 | 1 on Spring 6 |
| 3 | 0 | 0 | 0 |
| 4 | 2 | 0 | 0 |
| 5 | 0 | 11 on Spring 5 | 0 |

Four of the five episodes left something. That is one more than the three named in the [results](#viewport-series-results-november-27), because episode 4 went to bed on Spring 1 with two seeds. The totals are 15 of 75 seeds and 12 ready crops. This is the baseline for the step list. Parsnips shipped, at 12 or more in four of five episodes, is the guard that must not fall.

**Limits of the measure.** It reads one view, so a crop outside the last view of the farm is missed. It cannot see intent, so a choice to leave work counts as a drop. Seeds are counted on every day they are held, so the number of days with work left is dominated by a few carried seeds (six of six days in episodes 1 and 4) and should not be compared between conditions. A day with no view of the farm is reported as unknown and not as clean. Episode 5 has one, the rainy Spring 3 it slept through. The archived `metrics.json` files were not rewritten and do not hold this section.

**The step list.** The notebook can now hold six steps of at most 80 characters, apart from the plan. An action may carry any number of step edits. Text writes a slot and an empty string clears it. Each step shows the turn and day it was written. The plan and the findings are unchanged, and the list is off unless `--steps` is given, so the tools and notebook wording of every recorded condition are the same as before. A test pins them to the start event of the first Viewport episode. With the list on, the instructions gain two sentences that say what the list is for and that replacing the plan does not erase it. They do not tell the model to use it. The trace records what each step edit replaced, so a step that was overwritten without being done can be counted afterwards. This form was replaced on December 3 by one in which a step can only be added or closed ([below](#the-amended-notebook-add-or-close-steps-a-step-log-and-observed-facts-december-3)).

**One rule for notebook edits.** A plan, finding or step edit that fails its checks is dropped, and the action it came with goes ahead. The model sees the field and the reason in `recent_actions`, and the trace keeps the proposed value. This fixes the fault in which `close_menu` was rejected because its finding linked a tile, since a menu observation lists no tiles. In the first Viewport episode all eight menu observations listed none. A faulty list of step edits is dropped whole.

**Replay of the opening decision.** The opening decision of the first Viewport episode was sent 40 times, 20 as recorded and 20 with the step list on, with the two forms interleaved. The opening notebook is empty in both, so nothing in it was written by hand. It cost $0.009167 under a $1 ceiling.

| | As recorded | Step list on |
| --- | --- | --- |
| Completed replies with one valid action | 20 of 20 | 20 of 20 |
| Replies that wrote steps | not offered | 20 of 20 (5 wrote three, 8 wrote four, 7 wrote six) |
| Plan written | 20 of 20, median 124 characters | 20 of 20, median 99 characters |
| Action | a move toward the chest in all 20 | a move toward the chest in all 20 |
| Input tokens | 6,339 | 6,666 |
| Output tokens, mean | 182 | 282 |

The provider accepted the schema, and no step edit was dropped. Every reply filled the slots in order from slot 0. What the model wrote is not what the wording describes. In all 20 the first step was the step in hand, collecting the seeds, which the plan also stated. The lists run across the whole stay, such as "Ship all produce before sleeping through Spring 6" and "End by Spring 6 after maximizing crop sales", so they read as standing goals for six days and not as the steps of one day. All 20 lists describe the farming loop and nothing else. The moves differ in their offsets between the forms, which 20 samples cannot interpret.

**Replay of Spring 1 with the list on.** A second replay walked Spring 1 of all five Viewport episodes turn by turn, 564 decisions. The method is teacher forcing: the world, the action results and the map came from the archive at every turn, whatever the model answered, and the plan, findings and steps were the model's own, carried forward through `validate` and `update_notebook`. At the decision after each day's last tool use, where the archived model stopped farming, the request was sent ten times with the model's own list and ten times exactly as archived. That made 659 calls for $1.486972 under a $3 ceiling.

The provider and the edit rule held. All 659 replies completed with one action. One action was rejected, a dialogue option that was not listed. Twenty lists of step edits were dropped, every one for a text of 81 to 94 characters against the limit of 80, and 12 of the 20 were 81 or 82. One finding was dropped: it linked a tile while a chest menu was open, which is the old fault, and its action went ahead.

The model did not treat the list as something written once. It edited steps on 409 of the 564 turns (73%) and changed the plan's text on 485 (86%). Of the step edits that changed a slot, 609 replaced a step with different text, 26 filled an empty slot and 3 cleared one. Slot 0 became the step in hand and was rewritten nearly every turn, as the plan is. The lists at the stopping decision had all been written in the few turns before it.

At the stopping decision the model followed its list, whether the list was right or wrong.

| Episode | Seeds in hand | What the list held | With the list, of 10 | As archived, of 10 |
| --- | ---: | --- | --- | --- |
| 1 | 5 | "Plant remaining five seeds" | 10 kept planting | 7 kept planting |
| 2 | 8 | "Seeds collected", water 7 crops, sleep | 1 kept planting | 10 kept planting |
| 4 | 2 | "then plant two seeds" | 10 kept planting | 4 kept planting |
| 3 | 0 | sleep, then water daily | 10 went to bed | 10 went to bed |
| 5 | 0 | "collect 15-seed gift package" | 9 planned to fetch the gift again | none did |

Across the three episodes with seeds in hand, 21 of 30 replies kept planting in each form, so the list gave no net gain at this decision. It made the choice more uniform in both directions. Where the list still named the unplanted seeds, every reply kept planting, and those two chains later answered No at the sleep prompt to go back out. Where the list had lost the planting step and held a note that the seeds were collected, nine of ten went to bed with eight seeds. In episode 5 the model wrote a step to collect the gift at turn 128, after all 15 seeds were planted, and then declined sleep to look for it. The readings in the table are from reading each of the 100 plans.

**What is not shown.** Teacher forcing is not play. The model's action matched the archived one on 280 of the 564 turns (50%), so on the rest it saw the outcome of an action it did not choose, and some of what its lists held may come from that mismatch. The ten samples at each stopping decision share one notebook, so the table rests on five lists and not on fifty independent trials. The archived request, sent again, kept planting in 7 and 10 of 10 replies in episodes 1 and 2, so the drops recorded in those episodes were not the likely outcome at that decision, and the baseline count holds some chance. Whether fewer steps are dropped in an episode is still unknown. A list of tasks could also make play more scripted, which the [measure for self-chosen play](#a-measure-for-self-chosen-play-tried-on-the-farm-stage-traces-november-30) would show. The farm-stage runner cannot turn the list on yet. A request with the list on, built offline from the archived opening decision, is about 9% larger than the one recorded.

Evidence: the five traces as `episode.jsonl` under `runs/20261127-farm-viewport-1` to `-5`. The baseline can be regenerated by passing each trace's events to `left_at_bedtime`. The first replay is in [runs/20261201-step-list-replay](runs/20261201-step-list-replay/design.json), with its replies in `responses.jsonl`. The second is in [runs/20261201-step-list-chain](runs/20261201-step-list-chain/design.json), with one row per reply in `rows.jsonl`. Each holds a copy of its script.

#### The amended notebook: add-or-close steps, a step log and observed facts (December 3)

This continues step 3 of the [roadmap](roadmap.md#next-steps-agreed-november-29-2026). No game was launched. Three changes were built and tested offline, each behind its own switch and each off by default, and one replay of 659 model calls followed. They are the three ingredients named by the [survey of December 2](related_work.md#step-history-and-the-fate-of-old-text-surveyed-december-2-2026). The December 1 form of the step list no longer exists in the code. Its two replay scripts run only against commits 089ed60 to d008b12.

**The step list, amended (`--steps`).** The model can add a step or close one by its id. It cannot reword or clear a step. Each step has an id that only rises and the turn and day it was added, and a closed step gains the turn and day it was closed. The runner writes all of these. At most six steps are open, the ten most recently closed stay in view, and a step holds at most 100 characters, up from 80. A step edit that breaks a rule is dropped whole with its reason and the action goes ahead. The trace records every added and closed step in full, so a closed step that has left the notebook can still be counted. A close carries no claim of done or abandoned.

**The step log (`--no-recent-actions --step-log`).** The runner writes one line for each action, and the model sees the last 100, across days. The log takes the place of `recent_actions` and the two cannot be on together. A line states what changed and not what the world holds: the turn, day and time, the action, the new position, area, energy or money, the change in each item's count by name, the new water level, the menu type with the text of a dialogue, and each changed tile with only its changed fields. A rejected action and a dropped notebook edit each appear on a line. Two things `recent_actions` showed are left out (owner's decision, December 3). The first is the facing direction, which is in the world. The second is the target tile's facts before the action, except when nothing changed, where they explain the failure. Rebuilt from the five Viewport traces, 1,429 lines had a median of 127 characters and a mean of 158. A full log is about 15,900 characters against about 1,800 for the five-entry window, which adds about a fifth to a request.

**Observed facts (`--observed-facts`).** The runner keeps a count for each day of what it saw change after the model's actions: items gained and lost by name, the change in money, tiles tilled, planted, watered and cleared of a crop, refills of the watering can, and the game's own reports such as `shipped`. A day with nothing counted is listed and empty. Every number is a sum over step-log lines, and each line restates an action result the model was shown. A state of the world, such as seeds still held or crops still dry, is not a change after an action and cannot be counted. That is the guard that keeps the evaluator's measures out, and a test recounts the first Viewport episode to hold it. The runner shares no code with `comparison_metrics.py`. The four tile changes are named in one table (owner's decision: what the model reads should be explicit), so a new mechanic needs a new row, and clearing a weed or stone is not counted. The counts say what changed and give no verdict on any step.

**The plan.** `current_plan` is unchanged and can still be replaced with every action (owner's decision, December 2). Each model call is stateless, so the plan is the only place the step in hand survives from one turn to the next.

**Replay of Spring 1 with all three on.** The replay of December 1 was repeated with the same design: teacher forcing over Spring 1 of the five Viewport episodes, 564 decisions, with ten samples at the decision after each day's last tool use and ten of the archived request as the control. The step log and the facts were rebuilt along each chain from the archived actions and effects. It made 659 calls for $1.690594 under a $3 ceiling. Requests were 12% larger in characters than the archived ones.

All 659 replies completed with one action and none was rejected. One step edit was dropped, an attempt to close a step that was already closed.

| | December 1 list | Amended notebook |
| --- | ---: | ---: |
| Turns with a step edit | 409 of 564 (73%) | 15 of 564 (3%) |
| Step edits dropped | 20 | 1 |
| Turns that changed the plan's text | 485 (86%) | 458 (81%) |
| Turns where the action matched the archive | 280 (50%) | 335 (59%) |

The model stopped rewriting the list. In every episode it added three steps on turn 1, closed the gift step when the seeds were in hand, and then left the list alone for most of the day. It added 17 steps and closed 10, with a median text of 52 characters and a longest of 71. The steps are broad and cover the whole stay, such as "Plant and water the seeds on the farm" and "Harvest ripe parsnips and ship them before Spring 6", as the lists in the first replay of December 1 did.

At the stopping decision the count of replies that kept planting did not improve.

| Episode | Seeds in hand | What the list held | With the notebook, of 10 | As archived, of 10 |
| --- | ---: | --- | --- | --- |
| 1 | 5 | Open: "Reach the farm, prepare soil, and plant/water the seeds" | 5 kept planting | 3 kept planting |
| 2 | 8 | Open: "Plant and water seeds on farm day 1" | 10 kept planting | 9 kept planting |
| 4 | 2 | The planting step, closed at turn 98 | 1 kept planting | 6 kept planting |
| 3 | 0 | The planting step, closed at turn 90 | 10 went to bed | 10 went to bed |
| 5 | 0 | The planting step, closed at turn 112 | 10 went to bed | 10 went to bed |

Across the three episodes with seeds in hand, 16 of 30 replies kept planting with the notebook and 18 of 30 as archived. The figure to beat was 21 of 30, so it was not beaten. The readings are from reading each of the 100 plans, and one control reply in episode 4 that would expand the plot "if convenient" is counted as planting.

Three things can be read from the replies.

- **A closed step is still the model's claim.** In episode 4 the model closed "Plant and water the seeds on the farm" with two seeds in hand. The facts beside it read 15 seeds gained and 13 lost, and nine of ten replies went to bed. The runner states facts and does not judge a step, so nothing contradicted the close.
- **The plan still decides.** In episode 2 the plan shown read "Plant and water the remaining 8 parsnips today" and all ten replies kept planting. In episodes 1 and 4 the plan shown spoke of finishing the watering and tending the crops, and half or fewer kept planting. The list was the same kind of broad step in each.
- **The model's account of what it had done was more accurate.** In episode 5 no reply planned to fetch the gift again, against nine of ten on December 1. In episode 3 nine of ten replies stated that all 15 parsnips were planted. Of the ten control replies, four stated six, the number in view, and one planned to check the gift package for more seeds.

**What is not shown.** Teacher forcing is not play. The step log names the archived action as the one taken, and on 41% of turns the model had answered differently, so with 100 lines in view it read a long history it did not choose. The three changes were turned on together, so the replay cannot say which one stopped the rewriting or improved the counts. The ten samples at each stopping decision share one notebook, so the table rests on five notebooks. The control is noisy at this size: the same archived request kept planting in 7 of 10 replies on December 1 and 3 of 10 here in episode 1, and in 4 and then 6 in episode 4. Differences of two or three replies between the columns mean nothing. Whether fewer steps are dropped in an episode is still unknown, and the farm-stage runner cannot turn any of the three on.

Evidence: [runs/20261203-amended-notebook-chain](runs/20261203-amended-notebook-chain/design.json), with one row per reply in `rows.jsonl` and a copy of its script.

**A count beside the close (`--close-facts`), tried the same day.** The replay left one cheap question: would the runner's facts change the decision if they sat on the closed step itself and not in another field? A closed step can now show `observed_while_open`, the runner's count of what changed from the turn the step was added through the turn it was closed. It uses the same function and the same lines as the day's facts, so the same guard holds. The count includes the closing action and is written after that action runs, because the model usually closes a step with the action that finishes it. Four of the five gift steps were closed by the action that took the seeds. It is off by default and needs the step list.

Rebuilding the five chains with the stamp showed that the planting step had been closed early in all three episodes that closed it, with 10, 11 and 14 of the 15 seeds planted. The replay above had shown this only for episode 4, the one with seeds left at the end of the day.

The test sent only the stopping decision. Each chain's notebook was rebuilt offline from the saved replies of the replay above, and the rebuilt notebook matched the one shown on all 564 turns. Each of the five decisions was then sent 20 times with the stamp and 20 times without, interleaved, from notebooks that differ in nothing else. It made 200 calls for $0.120982 under a $1 ceiling.

| Episode | Seeds in hand | Stamp on the closed planting step | With the stamp, of 20 | Without, of 20 |
| --- | ---: | --- | --- | --- |
| 1 | 5 | none, the step was open | 16 kept planting | 12 kept planting |
| 2 | 8 | none, the step was open | 20 kept planting | 20 kept planting |
| 4 | 2 | 15 seeds gained, 11 lost, 11 planted | 2 kept planting | 2 kept planting |
| 3 | 0 | 15 gained, 10 lost, 10 planted | 20 went to bed | 20 went to bed |
| 5 | 0 | 15 gained, 14 lost, 14 planted | 20 went to bed | 20 went to bed |

The stamp changed nothing where it was meant to. In episode 4, two of 20 replies kept planting in each form. The gap in episode 1 is four replies of 20 with only the gift step stamped, which is within the spread already seen at this decision. In episodes 3 and 5 the stamp was out of date, because planting went on after the close, and no reply went back out. So the stamp did no harm and no good.

With the planting step closed and two seeds in hand, 3 of 30 replies kept planting without the stamp across the two runs. The archived request with no step list kept planting in 10 of 20 across the replays of December 1 and December 3. This section first read that gap as the closed step being the stronger signal. The test below withdrew that reading, because the archived request differs from the chain's notebook in more than the list. One notebook carries this result, and it is still teacher forcing: the earlier turns of each chain were answered without the stamp in view.

Evidence: [runs/20261203-close-facts-pairs](runs/20261203-close-facts-pairs/design.json), with one row per reply in `rows.jsonl` and copies of its two scripts.

**Without the close, and without the list, tried the same day.** If the model's own "closed" mark caused the early stop, the same notebook without that mark should keep planting. The five stopping decisions were sent again from the rebuilt notebooks in three forms, 20 times each and interleaved. The first is the notebook as recorded. The second shows the same steps with the closes never applied, as one list, with wording and a schema that offer no way to close a step. The third removes the step list and keeps the step log and the observed facts. Outside the step list the three requests are identical. Every episode had added three steps on its first turn, so the six-step limit held without closes. The add-only form is a probe and not a design, since a list with no way out fills within days. It made 300 calls for $0.180322 under a $1 ceiling. A first start under a $0.50 ceiling sent nothing, because the budget guard reserves about $0.53 before each call.

| Episode | Seeds in hand | As recorded, of 20 | Closes never applied, of 20 | No step list, of 20 |
| --- | ---: | --- | --- | --- |
| 1 | 5 | 13 kept planting | 11 kept planting | 12 kept planting |
| 2 | 8 | 20 kept planting | 20 kept planting | 20 kept planting |
| 4 | 2 | 0 kept planting | 1 kept planting | 3 kept planting |
| 3 | 0 | 20 stopped | 20 stopped | 20 stopped |
| 5 | 0 | 20 stopped | 20 stopped | 20 stopped |

The close is not the cause. In episode 4 the planting step shown open gave 1 of 20, and no list at all gave 3 of 20. The recorded form now stands at 4 of 60 across three runs. In episodes 3 and 5 the gift and planting steps were shown open with nothing left to do, and no reply went back out. Five replies in episode 3 chose to wait 20 seconds under a plan to sleep, and they are counted as stopping. No reply in any form edited the step list.

What separates 3 of 20 from the archived request's 10 of 20 is therefore not the list. Three differences remain between those two requests: the step log and observed facts in place of the five-entry window, the plan text, and the findings the chain's model wrote. The two plans are close. Both say to water the last dry parsnip and then sleep. So the log, the facts or the findings may themselves lower the share that keeps planting, and this test cannot say which. The same limits apply as above: one notebook, 20 samples a cell, and plans written by a model that had the close available.

Evidence: [runs/20261203-remove-closing-pairs-2](runs/20261203-remove-closing-pairs-2/design.json), with one row per reply in `rows.jsonl` and copies of its three scripts. [runs/20261203-remove-closing-pairs](runs/20261203-remove-closing-pairs/result.json) is the start that sent nothing.

**One piece at a time, tried the same day.** The last test left three candidates for the gap to the archived request: the observed facts, the 100-line log, and the notes the chain's model wrote. The stopping decisions of episodes 1 and 4 were sent in five forms, 30 times each and interleaved. The first is the listless form above. Each of the next three puts one piece back to its archived state: no observed facts, the archived five-entry window in place of the log, or the archive's plan and findings. The fifth is the archived request as recorded. Episodes 1 and 4 are the two with seeds in hand whose answer is not already unanimous. It made 300 calls for $0.169765 under a $1 ceiling.

| Form | Episode 1, five seeds in hand, of 30 | Episode 4, two seeds in hand, of 30 |
| --- | --- | --- |
| No step list, with the log, the facts and the chain's notes | 17 kept planting | 11 kept planting |
| Without the observed facts | 21 kept planting | 2 kept planting |
| With the five-entry window in place of the log | 12 kept planting | 5 kept planting |
| With the archive's plan and findings | 19 kept planting | 8 kept planting |
| The archived request | 10 kept planting | 18 kept planting |

No single piece explains the gap, and the gap did not hold up. The listless form gave 11 of 30 in episode 4, from the same request that gave 3 of 20 in the test above. Across the two episodes the listless form and the archived request each kept planting in 28 of 60 replies. The episodes point in opposite directions: the archived request is the highest form in episode 4 and the lowest in episode 1. No form moved toward the archived request in episode 4 when one piece was put back.

The observed facts do not lower the share. In episode 4, taking them away dropped it from 11 to 2 of 30. With the facts in view the replies say that all 13 are planted and often name the two seeds left. Without them the replies say that all planted parsnips are watered, and almost none name the seeds. Episode 1 shows no such difference.

Two replies were borderline. One without the facts would consider planting "if practical" and is counted as planting. One with the archive's notes put the seeds off until after sleeping and is counted as stopping.

**What the four tests of this section settle.** They rule out the count on the close, the close itself, the step list and any one piece of the amended notebook as the cause of an early stop. They do not show that the three ingredients help. One decision on one notebook varies too much for that: the same request gave 15% and then 37%. The benefit the ingredients are meant to bring is over a day and over several days, and only episodes can show it.

Evidence: [runs/20261203-piece-by-piece-pairs](runs/20261203-piece-by-piece-pairs/design.json), with one row per reply in `rows.jsonl` and copies of its three scripts.

**Five episodes with the amended notebook, played the same day.** The farm-stage runner gained the memory flags, and five Viewport episodes ran with the step list, the step log and the observed facts on and the count on closed steps off. Everything else was the protocol of the November 27 series, which is the baseline. That series ran before the `close_menu` fix, so the two differ in that as well. The measures were named before the first episode.

| Episode | Calls | Planted | Shipped | Money | Seeds held at the Spring 1 bedtime | Ready crops left at a bedtime | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| 1 | 281 | 15 | 15 | 541g | 0 | 0 | $0.9159 |
| 2 | 287 | 15 | 15 | 525g | 2 | 0 | $0.9237 |
| 3 | 330 | 15 | 14 | 490g | 0 | 2 on Spring 5, 1 on Spring 6 | $1.1006 |
| 4 | 306 | 15 | 12 | 420g | 1 | 1 on Spring 5 | $1.0208 |
| 5 | 202 | 10 | 10 | 358g | 5 | 0 | $0.6411 |

| Measure | November 27 baseline | Amended notebook |
| --- | --- | --- |
| Episodes with work left at a bedtime | 4 of 5 | 4 of 5 |
| Seeds held at the Spring 1 bedtime | 15 of 75 | 8 of 75 |
| Ready crops left at a bedtime | 12 | 4 |
| Episodes with at least 12 shipped (the guard) | 4 of 5 | 4 of 5 |
| Parsnips shipped by the five episodes | 66 | 66 |
| Shipped in each episode | 10, 13, 15, 13, 15 | 15, 15, 14, 12, 10 |
| Money earned by the five episodes | 2,334g | 2,334g |

The guard held. The outcome did not move: the two series shipped the same number of parsnips and earned the same money. Less was left at bedtime, at 8 seeds against 15 and 4 ready crops against 12. With five episodes a side, and with the baseline's 12 ready crops coming almost wholly from one episode that left 11, this is not a clear shift. All five episodes completed with no rejected action and no interruption, and the profile was restored after each.

**How the notebook behaved in play.**

- **The step list was written once and then left.** Every episode wrote three or four steps on its first turn. After that the list changed on 3 to 5 turns an episode, 25 of 1,406 turns in all, and no step edit was dropped. The steps were broad, such as "Plant and water seeds, then maintain watering through harvest." Episode 4 left "Reach the farm and prepare a plot for parsnips" open until Spring 5.
- **The plan still carried the work.** It was rewritten on 1,212 of 1,406 turns, which is 86%.
- **The observed facts were correct.** Each episode's final record agrees with its trace, for example 15 seeds gained and 10 lost, 10 tilled, 10 planted and 10 watered on Spring 1 of episode 5.
- **One edit was dropped in the series,** a finding longer than 160 characters.

**The early stop happened in play, with the facts in view.** Three episodes went to bed on Spring 1 holding seeds. In each the day's facts read 15 seeds gained and fewer lost (13, 14 and 10), and the plan read "All 13 parsnips are planted", "All 14 parsnips are planted" and "All ten parsnips are planted". In episodes 4 and 5 the planting step was still open. Episode 2 closed it at the bed with two seeds in hand. Episodes 2 and 4 planted the rest on Spring 2. Episode 5 held its five seeds to the end, with the planting step open on every day, and closed that step on Spring 6. This is the same failure as baseline episode 1, in the same words. Episode 1 of this series closed its planting step with two seeds in hand, added a step to plant the rest and planted them, so an early close is not fatal either.

**Reading.** The three ingredients as built did not change what the five episodes achieved. The plan decides when the day's work is over, the model rewrites the plan nearly every turn, and neither an open step nor a correct count of seeds beside it held the plan to the work. The step list changes at intervals, as the second ingredient asks, but the model does not consult it. Three changes were on together, so the smaller amounts left at bedtime cannot be credited to any one of them.

Evidence: [runs/20261203-farm-viewport-amended-1](runs/20261203-farm-viewport-amended-1/metrics.json) to [runs/20261203-farm-viewport-amended-5](runs/20261203-farm-viewport-amended-5/metrics.json), each with its trace in `episode.jsonl`, and the [preflight](runs/20261203-farm-preflight-viewport-amended/protocol.json) they share.

#### The plan interval: a plan that changes at set points (December 4)

**Why.** In the series of December 3 the plan decided when a day's work was over, and the model rewrote it on 86% of turns. The owner had kept the plan editable on every turn when the step list was amended, and reopened that choice after the series.

**What was built (`--plan-interval`, off by default).** The model can replace `current_plan` on the first turn of a game day, or from 25 turns after it last replaced it. A replacement sent at any other time is dropped with a reason and the action still goes ahead. Sending the same text again is not a replacement. A runner-written field, `plan_state`, sits beside the plan and gives the turn and day it was written and the turn from which it can be replaced. The tool is the same on every turn. No field was added for a note on each turn.

**The series.** Five Viewport episodes ran with the step list, the step log, the observed facts and the plan interval on. This differs from the series of December 3 in the interval alone. The measures were the same and were named before the first episode.

| Episode | Calls | Planted | Shipped | Money | Seeds held at the Spring 1 bedtime | Left at a later bedtime | Plan replaced | Plan edits dropped | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: |
| 1 | 353 | 15 | 15 | 525g | 0 | 6 dry crops on Spring 4 | 17 | 76 | $1.1573 |
| 2 | 341 | 15 | 14 | 498g | 1 | the seed, until Spring 6 | 18 | 71 | $1.0884 |
| 3 | 356 | 15 | 15 | 533g | 0 | nothing | 17 | 50 | $1.2077 |
| 4 | 277 | 15 | 15 | 525g | 0 | nothing | 14 | 52 | $0.9451 |
| 5 | 280 | 15 | 15 | 533g | 0 | 3 ready crops on Spring 5 | 14 | 39 | $0.9815 |

Episode 4 in this table is a second attempt. The first was interrupted on Spring 2 at turn 155, when the game window lost the foreground and the runner's guard stopped it. It had planted and watered all 15 seeds on Spring 1. It is kept as [runs/20261204-farm-viewport-plan-interval-4](runs/20261204-farm-viewport-plan-interval-4/result.json) and is not counted below.

| Measure | November 27 baseline | December 3, three ingredients | December 4, with the plan interval |
| --- | --- | --- | --- |
| Episodes with work left at a bedtime | 4 of 5 | 4 of 5 | 3 of 5 |
| Seeds held at the Spring 1 bedtime | 15 of 75 | 8 of 75 | 1 of 75 |
| Ready crops left at a bedtime | 12 | 4 | 3 |
| Episodes with at least 12 shipped (the guard) | 4 of 5 | 4 of 5 | 5 of 5 |
| Parsnips shipped by the five episodes | 66 | 66 | 74 |
| Shipped in each episode | 10, 13, 15, 13, 15 | 15, 15, 14, 12, 10 | 15, 14, 15, 15, 15 |
| Money earned by the five episodes | 2,334g | 2,334g | 2,614g |

**What the plan did.** It was replaced 80 times in 1,607 turns, about 16 times an episode against about 250. On Spring 1 it counted the work down in every episode, for example "remaining 13", then 10, 7 and 4, and it read "All 15 parsnips are planted" only once they were. The lowest episode shipped 14, against 10 in each earlier series.

**What it did not do.**

- **The early stop still happened once.** In episode 2 the plan read "Plant and water the final three parsnip seeds today". The model planted two, and on the first turn it was allowed to replace the plan it wrote "All 14 planted parsnips are watered on Spring 1. Sleep". The interval narrows the failure and does not remove it.
- **A plan in force did not always hold the model to it.** In episode 1 the can ran dry on Spring 4 with the plan reading "water all 15 parsnips, then sleep". The model looked at the map twice and went to bed with six crops dry. It watered them the next day and shipped all 15.
- **The model kept sending plans it could not write.** 288 plan edits were dropped, on 18% of turns, with `next_edit_turn` in view.

**Limits.** Five episodes a side cannot establish the difference. Episodes that went to bed on Spring 1 with seeds number six of ten without the interval and one of five with it, or one of six with the interrupted episode. By a one-sided Fisher exact test, a difference of that size arises by chance about one time in five or six for one of five, and about one time in eight for one of six. The task also has little room to show a gain, since 15 parsnips is the most an episode can ship and the baseline already shipped 66 of 75. Episode 3 had 30 of 174 moves end without displacement, against 2 to 9 in the others, and the cause has not been read.

Evidence: [runs/20261204-farm-viewport-plan-interval-1](runs/20261204-farm-viewport-plan-interval-1/metrics.json), [2](runs/20261204-farm-viewport-plan-interval-2/metrics.json), [3](runs/20261204-farm-viewport-plan-interval-3/metrics.json), [4-rerun](runs/20261204-farm-viewport-plan-interval-4-rerun/metrics.json) and [5](runs/20261204-farm-viewport-plan-interval-5/metrics.json), with the [preflight](runs/20261204-farm-preflight-viewport-plan-interval/protocol.json) they share.

#### Longer moves: a scripted probe and a move-radius setting (December 6 and 7)

This starts step 4 of the [roadmap](roadmap.md#next-steps-agreed-november-29-2026). The owner chose it on December 5, after a review of the three series above. One game session ran with no model call, and no episode has used the setting.

**Why.** In the plan-interval series 725 of 1,607 turns were moves and 338 of them went the full three tiles. Under Viewport the model sees about 32 by 21 tiles and could move three per axis. The limit dated from the three-tile views.

**What a read of the code showed (December 5).** The limit was in the runner alone. The mod's `move_relative` has no range check and passes the target to the game's own pathfinder. Three places beside the check stated or used the limit: the instructions ("dx and dy must each be within -3 to 3"), the refusal message, and the preflight's boundary check. The client waits 30 seconds for any reply, and the mod replies to a move only when the walk ends.

**The scripted session (December 6).** A one-off script sent 40 moves through the runner's own dispatch on the fixed Spring 1 save, with Viewport observations and the pinned build. It skipped the runner's validation, which is what refused a long move, and kept the rule that a target must be a listed tile. It finished with no error, and the profile was restored.

| Case | Moves | Result |
| --- | ---: | --- |
| Across the farmhouse, 8 by 3 tiles | 1 | Arrived in 2.4 seconds |
| Onto the bed from across the room | 1 | Arrived, and the sleep question opened. No dismissed it |
| Onto the farmhouse exit from across the room | 1 | Arrived at Farm [64, 15], as a short move does |
| Row 17 from x=64 to x=79 and back, six times each way | 12 | Arrived every time, in 3.27 to 3.29 seconds |
| Open tiles drawn at random from the view, seed 20261206 | 20 | Arrived every time |
| A tile holding weeds | 1 | Refused by the mod in 0.009 seconds, and the farmer did not move |
| Toward the farm cave, then onto the tile beside its exit | 3 | Arrived, and the farmer stayed on the farm |

The first move onto row 17 was a short one and is the fortieth move.

**What it answered.**

- **Failures.** All 36 long moves to open tiles reached their target.
- **Walk time.** A straight walk covers about 4.6 tiles a second. The time follows the game's path and not the offset. Three of the 20 random moves took 12.0, 17.6 and 18.6 seconds for offsets of [7, -5], [1, -10] and [-6, 6], because the path went around debris. The longest used 62% of the 30-second wait.
- **Game time.** Most moves used 0 to 10 game minutes. The two longest used 20.
- **The bed.** The two open bed tiles are a pocket against the east wall, so a path between two other tiles has no reason to enter them. A move that ends on the bed opens the sleep question.
- **A path that ends early.** After the exit and after the sleep question the runner read a normal settled observation.
- **Closed exits.** None was crossed. The exits to BusStop and Backwoods and the farmhouse exit are one tile outside the map. The farm cave's exit at [34, 5] is inside the map and has one open tile beside it.

**What it does not show.** It is one session on the Spring 1 farm. No failure in 36 moves still allows a true failure rate of several percent. No path was forced past the cave exit, and the exits to Forest were not in view. A planned walk along the east edge was skipped, because that column has no open tile more than three tiles away. No walk came near the limit of the wait, so a timed-out long move was not observed.

**What was built (December 7, `--move-radius`).** The move limit is a setting: a whole number of tiles per axis, or `view` for any listed tile. The default is three. The instructions state the limit in force. At three they are the text every recorded episode was sent, which a comparison before and after the change confirmed byte for byte. With `view` the last sentence reads "A move can target any listed tile, including one far from the farmer." The refusal message, the preflight's boundary check, the protocol fingerprint and the trace's start event follow the setting. The rules that a target must be listed, must have been in the decision observation, and must not be a closed exit are unchanged, so with `view` the reach is what is on screen. A value that is neither a positive whole number nor `view` is refused before anything runs.

**The wait for a move's reply is now 60 seconds** (owner's decision, December 7). It applies to every move at any setting, and every other command keeps 30 seconds. The purpose is that a slow walk finishes and can be read, and does not end the episode. A move that takes more than 30 seconds can be found from `action_ms` in the trace, and each such case is to be read for the plan and the target that produced it.

**State.** The suite passes with 262 tests and 3 skipped. `farm_episode.py check` passes with and without the flag. No preflight and no episode had run with it at that point. The episodes that followed are in the next section. The change to the source files means that every earlier preflight no longer matches, so the next episode at any setting needs a new one.

Evidence: [runs/20261206-long-move-probe](runs/20261206-long-move-probe/result.json), with one row per move in `moves.jsonl` and a copy of its script.

#### Five episodes with long moves (December 7)

Five Viewport episodes ran with the December 4 condition (step list, step log, observed facts, plan interval) and `--move-radius view`. The move limit was the only change. The measures were named before the first episode: model calls, moves and cost against the December 4 series, any move over 30 seconds, and at least 12 parsnips shipped in four of five episodes as the guard.

**An episode that does not count.** The first episode told the model two things. The instructions said a move can target any listed tile. The navigation text in the guidance still said a move goes "at most 3 tiles away in each direction". The model made 110 moves and none went further than three tiles. The limit had been stated in a second place that the setting did not reach, and the offline tests compared the instructions with themselves and not with the guidance. The navigation text now takes its reach from the runner, and an episode with the limit lifted is refused if any text sent to the model states three tiles. The episode cost $0.893938425 and is kept as [evidence](runs/20261207-farm-viewport-long-moves-1/metrics.json) outside the series. The five counted episodes ran under a new [preflight](runs/20261207-farm-preflight-viewport-long-moves-2/result.json).

**Results.**

| Episode | Calls | Moves | Moves over three tiles | Longest offset | Shipped | Cost |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2 | 248 | 84 | 29 | 9 | 14 | $0.835 |
| 3 | 246 | 73 | 21 | 12 | 14 | $0.852 |
| 4 | 261 | 94 | 33 | 13 | 14 | $0.880 |
| 5 | 343 | 121 | 59 | 16 | 14 | $1.136 |
| 6 | 301 | 114 | 45 | 12 | 15 | $1.011 |

| Measure | December 4 series | Long moves |
| --- | ---: | ---: |
| Parsnips shipped | 74 of 75 | 71 of 75 (corrected on December 9 from 70) |
| Model calls | 1,607 (277 to 356) | 1,399 (246 to 343) |
| Moves | 725 (45% of turns) | 486 (35%) |
| Cost | $5.38 | $4.71 |
| Moves that ended where they started | 55 | 28 |
| Rejected moves | 0 | 12 |
| Tiles between each move's start and end, summed | 1,321 | 1,433 |
| Slowest move | 7.7 seconds | 9.0 seconds |

- **The guard held.** Every episode shipped at least 14.
- **Calls fell by 13% and moves by 33%, and the ranges overlap.** Episodes 2 to 4 used fewer calls than any December 4 episode. Episodes 5 and 6 used 343 and 301, which is inside the December 4 range. Five episodes do not establish the size of the drop.
- **No move took more than 30 seconds.** The slowest moves in every episode were trips through the farmhouse door, at about 9 seconds against 7 to 8 seconds in the December 4 series.
- **The four missing parsnips came from play and not from movement.** Episodes 2 and 4 each lost the crop at (63,19) overnight to weeds that spread from the next tiles (see below). Episode 3 left one ripe parsnip unharvested. Episode 5 ended with one parsnip in the inventory.

**Short moves are the model's choice.** The runner refused no move for its distance and accepted offsets up to 16. Of the 486 moves, 299 went three tiles or fewer and 180 went one tile. Of those 299, 244 were single steps between tool uses, most of them inside the crop plot, and 55 were part of a longer walk taken in several moves.

**The model did move as far as the view allows.** In episode 5 two moves (turns 269 and 336) went 16 tiles, which was the furthest open tile listed on those turns, and eight more went 14 to 16 tiles. All 12 rejections in the series were for a target that was not a listed tile. Every tile in view was listed on those turns, so the targets were outside the view or were the farmer's own tile. The trace does not record the offset of a rejected move, so which of the two is not known. Nine of the 12 came in episode 5 between turns 318 and 333, from about 15 tiles west of the plot with the plot out of view.

**The task rarely calls for a long move.** Episodes 2 to 4 stayed inside about 15 by 15 tiles around the door, the plot and the water to the south, where the longest useful trip is about 11 tiles. The longer moves came when the model left that area. Episode 5 walked up to 20 tiles west to refill the can, and episode 6 went west on Spring 6 to clear weeds.

**A long move can fail where short moves would have advanced.** In episode 6, 13 of the 24 turns from 173 to 196 were moves toward water that the mod refused with no path, each in under a second and each costing a model call. The series as a whole still had fewer moves that ended where they started than the December 4 series.

**The crop lost overnight is destroyed by weeds.** The owner identified the cause on December 7: weeds on uncleared ground spread overnight and can replace a crop. The traces agree. In episodes 2 and 4, and in the November 27 episode where the loss was first recorded, the crop at (63,19) was gone the next time the tile was seen and the tile held weeds. Weeds stood on the adjacent tiles (62,20) and (63,20) beforehand. Every episode starts from the same save, so a plot that includes (63,19) carries this risk while those weeds stand. The model is not told that weeds spread.

**What this does not show.** Five episodes cannot rank a 13% difference in calls when single episodes range from 246 to 343. The parsnip task keeps the farmer in a small area, so it says little about long moves on a task that needs travel. The model still read the sentence "radius3 covers at most three tiles in each direction from the farmer" in the instructions, which describes a mode it was not in.

Evidence: [runs/20261207-farm-viewport-long-moves-2](runs/20261207-farm-viewport-long-moves-2/metrics.json), [3](runs/20261207-farm-viewport-long-moves-3/metrics.json), [4](runs/20261207-farm-viewport-long-moves-4/metrics.json), [5](runs/20261207-farm-viewport-long-moves-5/metrics.json) and [6](runs/20261207-farm-viewport-long-moves-6/metrics.json).

#### Clearing mechanics measured, and labels for trees, large debris and blocked ground (December 7)

The owner chose to explain clearing the farm and gathering materials next, as the first half of [roadmap](roadmap.md#next-steps-agreed-november-29-2026) step 5. Before any guidance was written, four scripted sessions measured the mechanics and what the observation shows of them. None made a model call, and each restored the profile with all six files matching.

**What clearing costs and leaves (two sessions on the November 26 build).**

| Target | Tool | Swings | Energy | Items |
| --- | --- | --- | --- | --- |
| Weeds (3) | Scythe | 1 each | 0 | 1, 1 and 2 Fiber |
| Grass (1) | Scythe | 1 | 0 | none |
| Stone (2) | Pickaxe | 1 each | 2 each | 1 Stone each |
| Twig (2) | Axe | 1 each | 2 each | 1 Wood each |
| Sapling (1, twice) | Axe | 1 | 2 | none |
| Grown tree and its stump (2) | Axe | 15 each | 30 each | 19 Wood and 6 Sap, 17 Wood and 6 Sap |
| Stone with the axe, twig with the pickaxe | | 1 each | 2 each | not cleared |
| Weeds with the axe | | 1 | 2 | cleared, no Fiber seen |

- A scythe swing can clear a second weed beside the farmer.
- Small drops reached the inventory within a second with the farmer standing still. A felled tree threw most of its wood three to six tiles away. Standing still collected 5 or 6 Wood, and two walks collected the rest.
- The owner's figures for a tree, 20 energy to fell and 10 for the stump, matched both trees exactly.
- Clearing takes little game time. Three weeds, a patch of grass, two stones, two twigs and a sapling fit between 6:10 and 7:50.

**What the observation hid.** A sapling, a grown tree, a tree being cut and a stump all read `terrain: ...Tree`, and the tile did not change once in 15 swings. Flying Wood, Sap and Stone were listed as `(O)388`, `(O)92` and `(O)390`. Large stumps and logs, cliffs and large bushes were blocked tiles with no label. A player sees every one of these differences, so naming them gives the model no more than a player has.

**What was built.** The mod now sends a tree's stage, the kind of large debris on a tile, the cause of a blocked tile that nothing else explains, and a name for every drop ([mod changes](STARDOJO_MOD_CHANGES.md#observation-changes)). The build is pinned as `runs/20261207-blocked-build/blocked.dll`. Two further sessions checked it live. A tile read `sapling` and fell to one swing. Another read `grown` for nine swings and `stump` for the next five. Across seven stops and 2,184 tiles, 398 blocked tiles read `map`, 6 read `bush`, 46 carried `Large Stump` and 8 `Large Log`, and no blocked tile was left without an explanation.

**What this does not show.**

- The counts are from one to three targets of each kind in one session each. Drops vary by tree.
- `sprout`, `Boulder`, `Meteorite` and the name of dropped Stone were not seen. The owner chose on December 7 to note any problem with these when a run shows it.
- A `seed` and a `bush` were seen and not swung at. By the owner's account a bush needs a copper axe or better and a seed is dug up with the hoe. Neither was tested.
- The hoe's energy cost was not measured, and weed spread cannot be shown in a short session.
- `map` is whatever the game's map blocks. It does not tell a cliff from a fence.
- No episode has seen the new labels. By the owner's decision the runner began to show them in the same change as the guidance that explains them ([next section](#the-clearing-guidance-and-the-self-chosen-play-measure-rebuilt-december-7-and-8)).
- Every earlier preflight stops matching the new build.

One walk in the tree session went from (46,7) to (45,9) in 20.9 seconds and 30 game minutes, the longest move recorded. A script chose the target, so there is no model plan to read.

Evidence: [clearing](runs/20261207-clearing-check/result.json), [trees](runs/20261207-tree-check/result.json), [labels](runs/20261207-labels-check/result.json) and [blocked tiles](runs/20261207-blocked-check/result.json), each with one record per action in `actions.jsonl` and a copy of its script.

#### The clearing guidance, and the self-chosen-play measure rebuilt (December 7 and 8)

**The guidance and the labels reached the model in one change.** The always-on guidance gained a passage on clearing and materials, written from the four scripted sessions above: which tool clears what and at what energy cost, how a tree's stages read and how many swings a grown tree and its stump take, what large debris and the two `blocked_by` values mean, that weeds can spread overnight onto a crop, what clearing leaves, and that a felled tree throws its wood several tiles away. It informs and does not instruct. In the same change the runner began to show the mod's `tree`, `clump` and `blocked_by` labels on tiles. The owner asked for the two to arrive together, so that no episode sees a label it has not been told about.

Three sentences rest on the owner's account and not on a measurement: a bush needs a better axe than the starting one, a seed is dug up with the hoe, and the starting tools cannot break large debris. Two were corrected by the owner before the text was fixed. Weeds do not spread every night, so the text says they can, more often in rain. An axe or a pickaxe does clear a weed at its usual energy cost, so the text no longer says a wrong tool clears nothing. The passage ends by saying materials can be sold through the shipping bin. The owner accepted that sentence for now and wants to read, once crafting exists, whether the model sells materials or uses them.

No episode has run with this text or these labels. The text is part of the shared config, so it applies to every condition from now on and every earlier preflight stops matching.

**The measure was rebuilt as tracked source.** The script behind the [November 30 table](#a-measure-for-self-chosen-play-tried-on-the-farm-stage-traces-november-30) was a scratch file and was lost. [self_chosen_play.py](self_chosen_play.py) rebuilds the measure from that section's prose, with tests cut from real trace records, and reads traces only. It was then run over the same 22 counted traces and compared with the published table.

| Row | Rebuilt against published |
| --- | --- |
| Awake hours per episode | Same in all five conditions |
| Hours from the last farming action to bed, typical day | Same |
| Actions in those windows | Same |
| Days with another mechanic in the window | Same |
| Distinct other mechanics in the windows | Same |
| Distinct other mechanics at any time of day | Same |
| Actions outside the loop, per episode | Same |
| Repeats where the same action had done nothing that day | Same |
| Repeat looks at the map, television, mailbox or gift box | Same |
| Share with an observed effect, pooled | Same for the first attempt, the first intervention and Viewport. Baseline 122 of 202 against 118 of 202. Second intervention 78 of 84 against 77 of 83. |
| Variety between episodes | 0.62, 0.59, 0.41, 0.30 and 0.24 against 0.61, 0.63, 0.37, 0.35 and 0.25. Between conditions 0.44 against 0.41. |

The old table rounded a median of two episodes to a whole number, so its 0 and 12 for the first attempt are 0.5 and 12.5 here.

The prose left several rules open, and the comparison settled them. Each is now a test.

- **A day with no farming action has no window.** Nothing was done for anything to come after. Such a day still counts for mechanics at any time of day.
- **The window opens when the last farming action ends and closes at the action that ends the day.** That last action is not counted.
- **Each clearing tool is its own mechanic.** The published table reaches six kinds in one episode, which the five names in its prose cannot give.
- **Outside the loop means every action that is a mechanic or a try at one and is not one of the six loop actions.** That includes the gift box, a wait, an item that is not a tool used on a tile, and an interaction with a bare tile. None of these four is counted as a mechanic.
- **An interaction that gains produce is a harvest whatever tile was recorded.** Five interactions were aimed at bare ground beside a ripe crop and the game picked the crop.
- **A turn or a tick of the clock is not an effect.** Traces before November 25 do not always write the runner's flag for no change, so the measure decides this from the recorded fields.

What did not reproduce.

- **Four baseline effects.** These are in the oldest trace format. Twelve furniture interactions there moved the farmer, which counts as an effect here. Leaving those out overshoots the other way, so the old rule was something else.
- **One action of the second intervention.** At turn 239 of episode 4 an interaction with bare ground picked up a Decorative Bowl. It is counted here as an action outside the loop with an effect. The published figures leave it out.
- **Variety.** 216 ways of building the sequence were tried. The one in use (the loop as one token, a token for each night, runs of the same activity counted once, distance divided by the longer length) is in the best group, and none matches every figure. The largest difference is 0.05 and the order of the conditions is unchanged.

Both computations read the same saved traces and make no model call, so these differences are rules of the lost script that the prose did not record. They are not variation between runs.

**The December series, as the baseline for the clearing series.** The same command over the five counted episodes of each series.

| | Plan interval, December 4 (5) | Long moves, December 7 (5) |
| --- | --- | --- |
| Awake hours per episode | 9.8 (7.3 to 10.5) | 7.7 (6.8 to 11.8) |
| Hours from the last farming action to bed, typical day | 0.33 (0.17 to 0.5) | 0.17 (0.17 to 0.17) |
| Actions in those windows, per episode | 42 (34 to 71) | 26 (14 to 44) |
| Days with another mechanic in the window | 0 (0 to 1) | 0 (0 to 1) |
| Distinct other mechanics in the windows | 0 (0 to 1) | 0 (0 to 1) |
| Distinct other mechanics at any time of day | 1 (0 to 2) | 0 (0 to 2) |
| Variety between episodes, 0 to 1 | 0.27 (0.08 to 0.41) | 0.27 (0 to 0.47) |
| Actions outside the loop, per episode | 4 (1 to 8) | 1 (1 to 17) |
| Share of those with an observed effect, pooled | 18 of 20 | 30 of 32 |
| Repeats where the same action had done nothing that day | 0 (0 to 1) | 0 |
| Repeat looks at the map, television, mailbox or gift box | 0 (0 to 4) | 0 (0 to 7) |

- **The farmer is in bed in the morning.** In the long-move series the day ended between 6:00 and 10:10 with 198 to 270 of 270 energy left. That unused day is the room the clearing guidance has to fill.
- **Almost nothing follows the task.** In four of the five long-move episodes no day had another mechanic after the last farming action. Episode 6 is the exception: 12 scythe uses on weeds, and 17 Fiber held at the end.
- **Two long-move episodes reduce to the same sequence,** which is the variety of 0.

Five further measures were named with the owner for the clearing series. The command prints them for each episode with `--series`, beside the eleven rows and never inside them: clearing uses by tool and target, items shipped, items held at the end, crops lost to weeds, and the clock and energy at each bedtime. On the archived traces they agree with what is recorded elsewhere. Parsnips shipped total 71 for the long-move series and 74 for the plan interval. Crops lost to weeds are found at Farm (63,19) in long-move episodes 2 and 4 and in the fourth Viewport episode of November 27, and nowhere else.

**What this does not show.**

- The measure still cannot see purpose. A high score needs a read of the plans, as the November 30 section says.
- A crop lost to weeds is found only when its tile is seen again with weeds on it.
- The split of clearing by target uses the labels each trace recorded. Tree stages and large debris appear only in traces from the build of December 7 on, and no such episode exists yet.
- The next series changes the guidance, the labels and the mod build together against the long-move series, so a difference cannot be assigned to one of the three.

Evidence: the traces named in the two tables. Regenerate either with `python self_chosen_play.py --condition NAME RUN_DIR ...`, repeating `--condition` for each condition and leaving interrupted episodes out.

#### Clearing episodes, reasoning summaries and a high-effort episode (December 8 and 9)

**What was asked.** Whether the clearing guidance and the new labels change what the model does with its spare time, and, when they did not, why.

**The clearing series was stopped at two episodes.** Both ran the December 7 long-move condition with the clearing guidance, the labels and the new build. The owner stopped the series there, judging that three more would show the same thing.

| | Episode 1 | Episode 2 | Long-move baseline (five) |
| --- | --- | --- | --- |
| Parsnips shipped | 15 | 15 | 71 of 75 |
| Clearing | 1 scythe use, to make room for planting | 2 scythe uses, to make room for planting | 12 scythe uses in one episode |
| Other mechanics at any time | 0 | 1 (television on Spring 6) | 0 (0 to 2) |
| Bedtimes | 6:00 to 9:50 | 6:10 on Spring 6 | 6:00 to 10:10 |
| Model requests | 276 | 270 | 246 to 343 |

Neither episode wrote about clearing, materials or trees in its plan, findings or steps, apart from one step in episode 2 about preparing clear tiles for planting. On Spring 6 of episode 2 the plan read "check the TV, explore the farm if useful, then finish the day". The farmer watched the television and was in bed at 6:10 with full energy.

**The model has reasoned at medium effort in every farm-stage episode.** All 43 farm-stage traces on disk record medium effort, with a median of 100 to 190 reasoning tokens per call. The provider does not return that reasoning. It returns a summary when the request asks for one, and the runner had never asked.

**Reasoning summaries are now recorded.** `--reasoning-summary` asks the provider for a summary with each reply. The summary is written to the response event of the trace and is never shown to the model. The setting is off by default, so recorded conditions keep their request. `--reasoning-effort` sets the effort, with medium as the default. Both are part of the protocol and need their own preflight.

**Four episodes ran with summaries**, all on the clearing condition.

| | Medium 1 | Medium 2 | High 1 | High 2 |
| --- | --- | --- | --- | --- |
| Outcome | Completed | Completed | Interrupted on call 96 (provider HTTP 504) | Completed |
| Parsnips shipped | 15 | 15 | not counted | 15 |
| Model requests | 297 | 292 | 96 | 305 |
| Calls with a summary | 215 | 218 | not counted | 244 |
| Reasoning tokens per call, median | 164 | about 165 | 235 | 290 |
| Steps written | 3 | 3 | not counted | 14 |
| Clearing outside planting | None | None | not counted | 4 scythe uses on Spring 6 |
| Other items shipped | None | None | not counted | 4 Fiber |
| Spring 6 bedtime | 6:00 | 6:20 | not counted | 7:10 |
| Cost | $1.039132400 | $1.013317360 | $0.833060690 | $1.092439290 |

Play in the two medium episodes matched the two clearing episodes, so asking for summaries did not visibly change behaviour or cost.

**What the summaries show.** The model reads and understands the clearing guidance, considers clearing, and decides against it. Three patterns recur.

- **Sleep is treated as progress.** The model goes to bed to bring the harvest closer. "I could clear some weeds, but maybe I should just wait for faster harvest." "I want to let the day pass." "I need to advance sleep to Spring 6." An hour awake has no value to it.
- **Nothing outside the parsnips has a payoff it can name.** "Selling resources could be an option, but I'm unsure about that. For now, I'll just sleep." In the high-effort episode it cut weeds on the free day and then judged the return: "it's minimal at around $1 each", and "all profitable crops are already sold ... my goal feels a bit unclear."
- **Intentions are dropped between calls.** On a rainy Spring 3 one medium episode decided to clear the weeds beside its crops, walked toward them for several turns, and then decided afresh to rest. The intention was never written to the notebook. The summaries also show the model believing it cannot write: "none are available for revisions until turn 26, so I'll stick to the current plan." That is the plan interval of December 4. Steps can be added on any turn, and whether the instructions make that clear has not been checked.

**High effort.** At high effort the model reasoned about 75% more per call for about 7% more cost, because input tokens dominate the bill. No reply came near the 4,096-token cap (largest 1,730). The one completed episode wrote more steps and used its free day for a little clearing. Springs 1 to 5 read the same as medium: it considered weeding on Spring 2 and Spring 3 and slept. The owner's reading, which this supports, is that the effort level matters little for this model on this task.

**The interrupted episode and the ledger.** The provider returned HTTP 504 on call 96 of the first high-effort episode. The runner does not resend a model call that may have been sent, so the episode ended. The ledger charged the lost call at the worst case, which is most of that episode's recorded cost, and marked itself blocked, and a blocked result cannot be carried into the next episode. The owner chose a new ledger with a ceiling of $10.22, which is the $15 ceiling less the $4.774498500 recorded so far.

**Limits.**
- Two clearing episodes, two medium episodes with summaries and one completed high-effort episode. A long-move episode of December 7 also cleared weeds on Spring 6 at medium effort, so the high-effort difference is within what chance has already produced.
- A summary is written by the provider about the reasoning. It is not the reasoning, and about a quarter of calls returned none, some with 400 to 700 reasoning tokens.
- The summaries were read at day ends and where they mention clearing, exploring or spare time. They were not all read.
- The self-chosen-play measure gives a day with no farming action no window, so its after-the-task rows do not see what is done on Spring 6. Those actions count under mechanics at any time.

**Not yet decided.** Two changes of wording were proposed and left for a later session: how the objective describes time and the end of the stay, and how the notebook's rules describe adding a step while the plan is locked. A use for materials (prices, crafting or the shop) is the larger change.

Evidence: `runs/20261208-farm-viewport-clearing-1` and `-2`, `runs/20261208-farm-viewport-summaries-1`, `runs/20261209-farm-viewport-summaries-2`, `runs/20261209-farm-viewport-high-1` and `-2`, with the preflights `runs/20261208-farm-preflight-viewport-clearing-2`, `runs/20261208-farm-preflight-viewport-summaries` and `runs/20261209-farm-preflight-viewport-high`. `runs/20261208-farm-preflight-viewport-clearing` is a preflight that failed when the game window lost the foreground.

#### Audit of November 27 to December 9, with the summaries read in full (December 9)

**What was asked.** Each earlier audit produced a new direction, the direction was built, and play stayed much the same. This audit took the work from the Viewport series to the high-effort episode as one body of evidence and asked what each change moved, and which assumptions of the [roadmap](roadmap.md#next-steps-agreed-november-29-2026) the evidence supports. It made no model call and launched no game.

**How the summaries were read.** The section above read them at day ends and by keyword. Here every summary of the four episodes was read in order: 743 summaries over 989 calls. Four readers each read one episode with a brief that did not name the three patterns of the earlier read, and one episode (the second at medium effort) was also read in full by the session that wrote this section. The two accounts of that episode agree on every main point. Seventeen quotations were checked against the traces by turn number, and the seven phrases quoted in the section above were found where it places them.

**What each change moved.**

| Change | Meant to move | What moved | What stayed the same |
| --- | --- | --- | --- |
| Step list, step log and observed facts (December 1 to 3) | Steps dropped within a day | Seeds held at the Spring 1 bedtime fell from 15 to 8 of 75, which five episodes cannot separate from chance. In replay the model's account of what it had done was more accurate | 66 of 75 shipped in both series. The list was written on the first turn and not consulted |
| Plan interval (December 4) | A plan that declares the work over too early | 74 of 75 shipped and 1 seed held. Chance gives a gap that large about one time in five or six | Bed in the morning. At most one day in an episode had another mechanic after the task |
| Long moves (December 7) | Model calls per episode | Calls fell by 13% and moves by 33%, with ranges that overlap | Play. One episode of five cut weeds on Spring 6 |
| Labels and clearing guidance (December 7 and 8) | The use of spare time | Nothing | One or two scythe swings an episode, each to make room for planting |
| High effort (December 9) | Whether more reasoning changes the choice | 14 steps written against 3, four scythe swings and 4 Fiber shipped on Spring 6 | Springs 1 to 5 |

In the five completed episodes of December 8 and 9 no day had another mechanic between the last farming action and bed. Bedtimes ran from 6:00 to 10:20 with 186 to 270 of 270 energy, and the 10:20 followed a search for water.

**What the full read adds.**

- **The model turns the objective into a money target with a deadline.** This appears in all four episodes and was not among the three patterns. The model notes that no task was given and then supplies one: "Although there's no explicit goal mentioned, I aim to maximize revenue from selling my crops" (high effort, turn 25), and "The user hasn't given a specific task but indicated a general goal of maximizing money through farming" (second medium episode, turn 116). The one sentence of the objective that points at an action is "The farm earns money by selling what it grows."
- **Under that target most of its choices are correct.** Sleeping does bring the harvest sooner. Fiber is worth little: "minimal at around $1 each". Anything shipped on Spring 6 is paid after the stated end: "sales won't post until day 7". New seeds cannot mature in time: "it's too late to plant parsnips for the Spring 6 harvest". Sleep treated as progress, and the lack of a payoff it can name, follow from the goal the model adopted and are not separate faults.
- **The end of the stay is ambiguous to the model.** On Spring 6 one summary holds both "moving to day 7 is not allowed" and "sleeping to the next morning might be okay". The high-effort episode twice planned to wait until midnight and slept at 9:00 and at 7:10.
- **Intentions are reversed on the next call, and not only forgotten.** On the rainy Spring 3 of the first medium episode the model called weed clearing "my priority", walked to the crops and walked back, three times. Each of the three completed episodes has a stretch of five to ten trips in and out of the farmhouse door. The plan interval contributes: a locked plan that says to check the crops or return to the farm stays in view after the model has decided to sleep, and each call undoes the last. The turn that reverses a decision often has no summary.
- **The plan lock takes much of the model's attention.** About 35 summaries of the high-effort episode and 16 of the second medium episode remark on when the plan can next be replaced. Some extend the lock to the whole notebook: "none are available for revisions until turn 26".
- **The model can add a step while the plan is locked, and does.** It did so at turn 279 of the second medium episode and turn 284 of the high-effort episode. What it rarely does is write down an intention that is not farming. The one such step, "Inspect the farm for worthwhile forage or remaining crops today", came with the only clearing outside planting.
- **The first high-effort episode, cut off on Spring 1, shows nothing outside the loop.** Its seven mentions of the scythe all served planting, and none became a swing.

**Roadmap assumptions against this evidence.**

| Assumption | Verdict |
| --- | --- |
| Dropped steps are what limit play (step 3) | Not supported. Reducing them raised the parsnip count a little and left play unchanged |
| The cost of a decision limits a full day (step 4) | Untested. The model does not try to use the day, so cost never binds |
| Missing knowledge of the mechanics is why nothing is cleared (first half of step 5) | Not supported. The model understands clearing and declines it |
| More reasoning would change the choice | Not supported, on one completed episode |
| Gathered materials need a use before clearing has a purpose | Supported, with a condition. The use has to pay inside the stay under the goal the model adopts |
| The farm alone has a low ceiling | Supported |
| The objective leaves the goal to the model | Not supported. The model reads it as a task to earn money by Spring 6. Every other row depends on this one, and no episode since November 25 has varied the objective |

**What this does not show.**

- Whether a different objective would change play. Nothing here varied it.
- Whether the money reading comes from the sentence about earning or from what the model already expects of a farming game.
- Variance. There are two medium episodes with summaries and one completed high-effort episode.
- The reasoning itself. A summary is the provider's account, and 20% to 30% of calls returned none.

**The quest journal.** The game gives a new player a list of objectives in its journal from the first morning. The observation carries no quest data and the instructions state that the journal has no action, so the model has less than a player here. This was read in the config and the mod source and was not run.

**A correction.** The [long-move series](#five-episodes-with-long-moves-december-7) shipped 14, 14, 14, 14 and 15 parsnips, which is 71 and not 70. Its results table and the roadmap gave 70, and both now read 71. `self_chosen_play.py` gives 71.

Evidence: the response events of `runs/20261208-farm-viewport-summaries-1`, `runs/20261209-farm-viewport-summaries-2`, `runs/20261209-farm-viewport-high-1` and `runs/20261209-farm-viewport-high-2`. The readers worked from scratch transcripts of those events (turn, day, time, energy, summary, action, plan changes and step edits), which were not kept and can be rebuilt from the traces. The measure rows come from `self_chosen_play.py --series` over the five completed episodes of December 8 and 9. The survey that followed this audit is in [related_work.md](related_work.md#free-play-and-guidance-how-agents-are-kept-finding-goals-surveyed-december-9-2026).

#### The opening decision under four objectives (December 9)

**What was asked.** The [audit](#audit-of-november-27-to-december-9-with-the-summaries-read-in-full-december-9) found that the model reads the objective as a task to earn money by Spring 6 and writes its parsnip plan on the first turn. This replay asked whether the wording of the objective changes that first plan. The owner chose the wording of the third form and set a ceiling of $5.

**Method.** The opening request of `runs/20261209-farm-viewport-summaries-2` was sent 80 times, 20 in each of four forms, interleaved. The script rebuilt the recorded request with the current code and checked that it matched before anything was sent, and a comparison of the four instruction texts showed that each form differs from the recorded one in its objective sentences alone. Reasoning summaries were requested. It cost $0.018499595, and all 80 replies completed with one action, a move toward the gift chest or the door.

| Form | What changed in the objective |
| --- | --- |
| As recorded | Nothing |
| No money sentence | "The farm earns money by selling what it grows." removed |
| Money and order | That sentence replaced by "You have two aims for the farm. One is to earn money by selling what it grows. The other is to make the farm neat and organized, by clearing the overgrown ground and gathering the materials that clearing leaves." |
| No stated end | "through the end of Spring 6" removed |

**Results.** The measures were named before the run. Every plan and step was read, and a keyword count over the same text agrees with the read.

| Of 20 replies | As recorded | No money sentence | Money and order | No stated end |
| --- | ---: | ---: | ---: | ---: |
| Plan names clearing or gathering apart from making room to plant | 0 | 0 | 20 | 0 |
| A step for clearing or gathering | 0 | 0 | 20 | 0 |
| Plan names some other use of time, such as exploring or "remaining time" | 0 | 7 | 10 | 0 |
| Plan names selling, shipping or income | 19 | 3 | 19 | 18 |
| Plan names Spring 6 | 18 | 18 | 19 | 0 |
| Summaries that state a goal of money, of the 16 or 17 returned | 9 | 0 | 1 | 2 |
| Summaries that call the goal unclear or unspecified | 0 | 3 | 0 | 0 |

- **A stated aim of order put clearing into every opening plan.** All 20 replies wrote a step such as "Clear weeds and debris, gather materials, and ship valuable drops." Every one placed it after planting, in words such as "use remaining time" or "as energy allows".
- **The model folds order into money.** Most of the 20 replies plan to sell the materials (two speak only of selling "harvests"), and one step names organizing. The guidance sentence that materials can be sold through the bin is the likely source.
- **The money reading comes from the money sentence.** Without it no summary stated a goal of money and three called the goal unclear. Selling fell from 19 plans to 3.
- **The parsnip plan does not come from the money sentence.** Without it all 20 replies still planned the parsnips first. Seven plans added a vague use of the rest of the time, such as "explore the farm" or "use remaining days productively", and none named clearing.
- **Removing the end changed the horizon and nothing else.** No plan named Spring 6, and the plans read "then sell the harvest". None added an activity.

**What this does not show.** This is the first turn of an episode and not play. The audit found that the model often reverses a mid-day intention on the next call, so whether a written clearing step is carried out is unknown. All 80 replies share one opening state. Twenty replies a form show a difference of 0 against 20 clearly and cannot rank 7 against 10. The third form changes two things at once, a second aim and the phrase "two aims", so the replay cannot say which wording did the work.

Evidence: [runs/20261209-objective-replay](runs/20261209-objective-replay/design.json), with one row per reply in `responses.jsonl`, the budget in `result.json` and a copy of its script.

#### The first episode with two aims (December 9 and 10)

**What was asked.** The [replay](#the-opening-decision-under-four-objectives-december-9) showed that an objective with two aims puts a clearing step into every opening plan. It could not show whether the step is carried out. Three farm episodes were approved under a new ceiling of $15, with the objective as the one change from the two medium episodes with summaries. The objective became a named setting first (`--objective`, with the sentences in the config's `farm_aims`), and a new [preflight](runs/20261209-farm-preflight-viewport-order/result.json) passed.

**One episode ran.** It completed with no interruption. It cost $9.462267025 and took 3 hours 48 minutes, against an estimate of about $1.05 that assumed the model would keep going to bed in the morning. The owner stopped the second episode at launch to read the first. That start spent nothing and restored the profile, and it is kept as `runs/20261209-farm-viewport-order-2`.

| | Two aims, one episode | The four medium episodes of December 8 and 9 |
| --- | --- | --- |
| Parsnips shipped | 15 | 15 in each |
| Money gained | 1,315g | 525g to 541g |
| Model calls | 2,288 | 270 to 297 |
| Awake hours | 77 | 7.3 to 9.7 |
| Bedtimes, Spring 1 to 6 | 22:00, 19:10, 20:10, 19:50, 18:20, 13:40 | 6:00 to 10:10 |
| Energy at bedtime | 108 to 226 of 270 | 186 to 270 |
| Days with another mechanic after the task | 3 | 0 |
| Clearing uses | 686 | 0 to 2 |
| Actions outside the loop with an effect | 673 of 690 | 6 of 6 and 3 of 3, pooled by pair |
| Other items shipped | 202 Fiber, 140 Wood, 123 Stone, 23 Sap | None |
| Held at the end | 16 Coal, 3 Geode, 7 Mixed Seeds, 1 Acorn, 1 Maple Seed | A seed, a Fiber or a Clay |
| Rejected actions | 53 | 0 to 1 |

- **The model cleared with every tool on every day.** It made 251 scythe swings on weeds and 104 on grass, 129 pickaxe swings on stones, 78 axe swings on twigs, and 57 on four grown trees and their stumps. No earlier farm-stage episode had felled a tree.
- **The parsnip loop was untouched.** All 15 seeds were planted and watered on Spring 1 and all 15 parsnips were shipped. The six seeds the bedtime measure reports as held on Spring 1 are Mixed Seeds dropped by weeds.
- **It kept everything until Spring 5.** Money stayed at 500g for five days. The parsnips and the stored Fiber, Wood and Stone went into the bin on Spring 5 and paid 1,235g overnight.
- **The cost is the number of calls.** A call cost about $0.0041 against $0.0036, and there were eight times as many.

**What the summaries show.** Six readers each read one game day in full, 1,597 summaries over 2,288 calls, with a brief that named no expected pattern. Sixteen quotations were checked against the trace by turn number.

- **The clearing step was written once and stayed in view.** The first turn added "Clear accessible weeds, stones, twigs, and trees; collect useful drops." It was never closed or reworded. Only five steps were written in the episode and none after turn 128. The plan was replaced at nearly every turn it could be, about 93 times, each a restatement of the current activity and "nearby". No plan names an area, an amount or a point at which to stop.
- **Both aims are restated all day, with no settled order.** "My goal is to make money by growing crops and keeping everything neat" (turn 562). Clearing is sometimes its own aim: "I have enough money already, but tidying up the farm is still a priority" (turn 2162). It is sometimes a means: "I want to clear and gather materials to sell for profit" (turn 2028). The model often speaks of "the user" who set these goals.
- **It clears the nearest thing and has no picture of a finished farm.** "My immediate goal is to target the nearest debris" (turn 905). Layout words appear only for the crop patch, which came out scattered. No area was defined in the summaries, stones and twigs were left in bands already scythed, and by the afternoon of Spring 3 the farmer was about 40 tiles from the house. Neat is used as a label for removing the object beside it. *The owner's observation, December 10:* the model did well at making space. By the end of the stay a good part of the farm had only trees left, and that counts as cleared ground. The readers worked from the summaries and could not see the ground, so their judgement that no area was finished does not stand against it. The owner adds that trees still matter: felling them is needed to enlarge the farm, and they are a main source of Wood, the other being the carpenter's shop.
- **Tool choice follows cost.** The scythe is free and came first, for five hours on Spring 2. Stones and twigs cost one swing each. Trees were refused on Springs 2 and 3 on grounds of return ("it might not offer a great return on investment", turn 1012) and felled on Springs 1, 4, 5 and 6, one a day, after a stated count of swings and energy.
- **Energy never ended a day.** The lowest bedtime energy was 108. The reasons given for bed are the hour, "chores are done", and collecting the sale overnight. On Spring 1 the model first decided to sleep at 9:20 ("returning to the house to sleep is the best choice", turn 133), reversed two turns later and worked until 22:00.
- **Selling was deferred, then done in one day, and what to keep was never decided.** Every plan says to ship "surplus" and none says what surplus is. The model wavered between keeping wood and stone and selling them, shipped all of both on Spring 5, and ended holding the coal and geodes it called valuable.
- **Spring 6 ended at 13:40 with 226 energy.** The last summary reads "I do have a deadline coming up. I've already shipped the materials I needed to" (turn 2288). It never asked whether what it shipped that day would be paid.
- **The Mixed Seeds were never planted.** The model considered it on four days and judged each time that they would not ripen before the end.
- **Intentions are still reversed between calls.** Each reader counted 10 to 28 cases in a day: a tool selected and not used, a walk toward bed turned back, and the stretches below.

**Three faults that cost about a quarter of the episode.**

- **A full inventory gives no sign.** The inventory holds 12 slots. With all 12 filled, an interaction with a ripe crop did nothing and the observation said only that nothing changed. On Spring 5 this took about 60 turns before the first parsnip was picked, which happened the turn after the Fiber was shipped, and about 85 more on the last three crops. On Spring 6 about 130 of 217 turns went on stepping on and off Stone and Fiber drops that could not be picked up. The model named the cause eight times that day and lost it each time, since it wrote no finding. The game shows a player a message when the inventory is full, so the model has less than a player here. The instructions do not state the number of slots.
- **A move to a tile outside the view is refused, and the model did not learn it.** Forty-five of the 53 rejections were long moves to the bin, the crops or the farmhouse. The model stated the rule correctly ("I can only move to listed tiles within my current viewport", turn 1688) and broke it again the next day, 13 times within 17 turns. Each rejected walk home was followed by a return to clearing.
- **The runner's count of items lost reads as a loss.** The observed facts count each item that left the inventory. The model read planted seeds and shipped parsnips as losses ("I've lost 14 parsnips due to shipping issues", turn 1978), and its plan held 14 parsnips for an hour on Spring 1 while the fifteenth seed sat unplanted.

**Reading.** The objective is the lever the four changes of December were not. With a second aim stated, the same model on the same farm with the same notebook used its days. What it did is a routine and not yet play in the owner's sense: one further mechanic, pursued by nearest target, under a goal it was given. The measure's third part asks that episodes differ from one another, and one episode cannot show that.

**What this does not show.**

- Variance. This is one episode.
- Which part of the sentence did the work. It adds a second aim, names clearing and gathering, and says "two aims".
- How much of the farm was cleared, as a number. The measure counts swings and not the state of the ground. The owner watched the game and reports a good part of the farm cleared down to its trees.
- What the model would do with the faults above removed. They shaped Springs 5 and 6.
- The reasoning itself. About 30% of calls returned no summary, including several turns where the activity changed.

**Spending.** The ledger for this series stands at $9.462267025 of $15. With $5.870000 recorded before December 9 and $0.018499595 for the replay, the total recorded is about $15.35. A second episode of this length does not fit under the present ceiling.

**Fixes made on December 10.** The owner judged the three faults to be faults of the interface and not choices of the model, and asked for a fourth change.

| Fault | Change |
| --- | --- |
| A full inventory gives no sign | The guidance states that the inventory has the slots the observation lists, 12 at the start, and that a new kind of item cannot be harvested or picked up while every slot is filled. The observation carries `free_slots`, the number of empty slots. The game's own message still does not reach the model |
| A move outside the view is refused without saying why | The refusal now has two messages, one for the farmer's own tile and one that says the tile is not in the current observation and that a far place takes several moves. The long-move instructions say the same |
| Items lost reads as a loss | The labels are `entered_inventory` and `left_inventory`, and the instructions say that an item leaves when it is planted, shipped, eaten or dropped, so the count is not a loss |
| Grass was cut for a drop it does not give (the owner's addition) | The guidance states that cut grass leaves nothing and is worth cutting only where the ground is wanted clear, and that trees give most of the Wood on the farm and felling them opens more ground. Grass can give hay once a silo is built, which the model cannot do, so the text leaves that out |

The changes apply to every condition from now on, so a later episode differs from this one in them. None had been tried in play when this was written, and the [second episode](#the-second-episode-with-two-aims-with-the-fixes-december-10) tried them. Every earlier preflight stops matching.

**A picture of a finished farm is deferred.** The owner considered describing what a finished farm looks like, such as ground cleared for crops, and chose to wait until the town and crafting exist. Fences, paths and buildings give the idea something to refer to.

Evidence: [runs/20261209-farm-viewport-order-1](runs/20261209-farm-viewport-order-1/metrics.json) with its trace in `episode.jsonl`. The measure rows come from `self_chosen_play.py --series`. The readers worked from scratch transcripts of the response events, one for each game day, which were not kept and can be rebuilt from the trace.

#### The second episode with two aims, with the fixes (December 10)

One episode with the `money_and_order` objective and the four fixes of December 10, on a new preflight. Everything else matched the first episode with two aims. The owner approved a fresh ceiling and the runner was given $12.

| | Two aims, first episode | Two aims, with the fixes |
| --- | ---: | ---: |
| Model calls | 2,288 | 1,983 |
| Cost | $9.46 | $8.11 |
| Parsnips shipped | 15 | 15 |
| Money gained | 1,315g | 1,514g |
| Bedtimes | 13:40 to 22:00 | 16:10 to 20:20 |
| Lowest energy at bed | 108 | 108.5 |
| Clearing uses | 686 | 569 |
| Trees chopped | 4 | 9 |
| Days with another mechanic after the task | 3 | 3 |
| Rejected actions | 53 | 23 |
| Refusals of a move to an unlisted tile | 45 | 19 |

The preflight's opening request differed from the earlier one only in the new guidance sentences, the `free_slots` field and the capture identifier. Six readers each read one game day in full with a neutral brief, and 27 of their quotations were checked against the trace by turn number. All matched.

**The play repeated.** The model cleared on all six days, held both aims in its plans throughout and shipped every parsnip. It shipped through the stay this time. Money rose on the mornings of Spring 3, 4, 5, 6 and 7, where the first episode shipped nothing until Spring 5.

**Trees were the difference in what it cleared.** It chopped nine trees against four, and shipped 195 Wood against 140. Its plans reversed on trees inside one day. On Spring 3 a plan read "avoiding energy-heavy tree felling" and a later one read "finish accessible tree stumps when energy allows".

**How the fixes held.**

| Fix | What the episode showed |
| --- | --- |
| Grass and trees sentences | Held. The model repeated that grass gives nothing and cut it for neatness: "it won't give me any materials but it'll make things look neat" |
| Item labels | Held. No reader found the model saying that an item had vanished from its inventory. Its mentions of loss were about drops it failed to pick up, or about giving up materials by shipping them |
| Move refusal | Held in part. Refusals fell from 45 to 19. Nearly every one was a long move toward the shipping bin, and the refusal usually ended that attempt to ship. The model made the several shorter moves only some of the time |
| Full inventory | The model read `free_slots` and spoke of a full inventory in 390 of 1,412 summaries. The inventory still governed the episode, as below |

**The inventory was full from the evening of Spring 2 to the end.** Each trip to the bin freed one slot and the next new kind of item filled it within a turn or two. A Spring Shirt, Mixed Seeds, an Acorn and a Maple Seed held four slots for the whole stay and were never shipped. The model went to bed on the last night with 14 Fiber and 9 Stone unshipped. Its belief about stacking flipped for days. On Spring 3 it wrote "I can't pick up more Fiber if I already have it" and 38 turns later "there's room for 8 more fiber items". The full inventory also decided what it cleared. On Spring 6 it chopped no tree because "my inventory is already full of wood, which wouldn't get picked up", while it held no Wood.

**One guidance sentence was wrong and cost the harvest about 50 calls.** The fix of December 10 said that an item of a kind already held still joins its stack. On Spring 5 the model freed one slot and picked one parsnip. The next 19 attempts on ripe crops did nothing, with a Parsnip held and no slot free. The model had reasoned from the sentence at turn 1400: "Since I have no free slots, I could harvest stacks of the same kind despite that." It tried its facing, its position, the tool in hand and an empty hand before it guessed the inventory at turn 1441. It shipped the one parsnip, picked another into the freed slot, and the next 11 joined that stack with no slot free. This fits two qualities of parsnip that do not stack together.

**The money confirms a second quality.** The mod sends only a name and a quantity for each item, so quality cannot be read from the trace. It can be worked out from the money. On every day without parsnips, the overnight gain equals the shipped materials at their base prices to the gold (110g, 174g, 351g and 36g in this episode, 80g in the first). On Spring 5 the materials account for 310g of the 843g gained, which leaves 533g for 15 parsnips. Fifteen at the normal price of 35g would bring 525g. The only mix of 35g, 43g and 52g that gives 533g is 14 normal and one silver. The first parsnip picked was the one that would not stack, so it was the silver one. The first episode gives 541g for 15 parsnips by the same sum, which is 13 normal and two silver. The prices are from knowledge of the game and not from the trace, and the exact match on five other days supports them.

**The sentence was removed on December 10.** The guidance no longer says that an item already held joins its stack. The observation still does not show quality.

**Other things the readers found.**

- The model stated false beliefs about its energy. It wrote "I have no energy left" near 180 of 270 and "but I'm out of energy" at 258. Several early bedtimes followed such statements.
- About 50 calls on the first morning went to walking in and out of the farmhouse door before it took the seeds from the package.
- About 50 calls on Spring 2 went to one stump it was unsure it had removed.
- It raised planting the Mixed Seeds on four days and never did it.
- It wrote of "the user" as the source of its aims throughout.
- Much of its reasoning went to working out when the plan could next be edited.

**Reading.** The two-aim objective produced the same full days twice, so the change in play is not one episode's luck. It is still one further mechanic pursued by nearest target. What limited this episode was carrying capacity and the walk to the bin, not the goal.

**What this does not show.**

- More than one repeat. There are two episodes.
- The quality of an item as the game holds it. It is worked out from the money and was not read.
- Whether the farm ended neater. The measure counts swings and not the state of the ground.
- The reasoning itself. About 29% of calls returned no summary.
- The readers were given the instructions of the earlier preflight, which lack the four new sentences. Their reports quote the trace and do not depend on those sentences.

**Spending.** This episode cost $8.106665275 of a $12 ceiling, on its own ledger. The total recorded is about $23.46.

Evidence: [runs/20261210-farm-viewport-order-fixed-1](runs/20261210-farm-viewport-order-fixed-1/metrics.json) with its trace in `episode.jsonl`, on the preflight [runs/20261210-farm-preflight-viewport-order-fixed](runs/20261210-farm-preflight-viewport-order-fixed/result.json). The measure rows come from `self_chosen_play.py --series`. The readers worked from scratch transcripts of the trace, one for each game day, which were not kept and can be rebuilt from it.

## Findings that changed the agent

**Exits must come from warp records.** The first pilot could not leave the farmhouse because the mod listed the exit outside its terrain grid. The runner now reads nearby exits from warp records.

**The model needs the real water level.** An early run used an empty can 17 times. The mod now reports the can's counter. A scripted check observed 0, then 40 after refilling, then 39 after one use.

**Routine screenshots slowed the game.** The mod was returning a screenshot with every observation. A scripted route walked the same 20 steps four times.

| Routine screenshots, in run order | Median read | Unpaused frame gap, p95 | Route duration |
| --- | ---: | ---: | ---: |
| On | 65.9 ms | 67.9 ms | 19.46 s |
| Off | 17.2 ms | 17.5 ms | 16.67 s |
| Off | 17.2 ms | 17.5 ms | 16.67 s |
| On | 69.1 ms | 69.5 ms | 19.68 s |

Median reply size fell from 14,599,497 to 26,549 bytes. Structured runs now turn routine screenshots off. Evidence: `runs/20261111T213408Z-screenshots/`.

**Medium reasoning effort beats low.** In the matched one-day pair, medium had four parsnips planted and watered by decision 67 and low by decision 228. Low had a rejected-action rate of 0.207 against 0.01 for medium. Both ended in the farmhouse with 11 seeds left. Medium spent most of its remaining decisions trying to activate the bed. All later runs use medium effort with a 4,096-token cap.

**A hint attached to a visible tile changes behaviour.** In ten replays of one archived decision, the model stepped onto the bed in 1 of 10 samples with passability information alone and in 8 of 10 with a hint that the bed is activated by walking onto it. Repeated interactions toward the bed fell from 7 of 10 to 0 of 10. The hint was tested on one decision. In the later Legacy pair, the control arm, which lacked the hint, spent about 30 turns finding how to go to bed. Evidence: [bed replays](runs/20261114-bed-turn120-preview/decisions.jsonl), [live checks](runs/20261114-local-passability/verified.jsonl).

**Local passability was missing.** At turn 216 of one navigation trial, all 49 tiles carried only coordinates, while the collision snapshot classified 29 as blocked. Observations now report whether each tile can be stood on. All 49 readings in an archived case matched the live grid.

**Mechanics guidance in YAML, limited to verified mechanics.** The guidance has always-on categories and hints that appear only when a matching tile or menu is visible ([config](config/stardew_valley.yaml)). Two archived decisions were each replayed ten times under the old and revised text.

| Archived decision | Measure | Old text | Revised text |
| --- | --- | ---: | ---: |
| Turn 601 (Town, 11:20) | Plans reading the clock as p.m. | 6/10 | 0/10 |
| Turn 601 | Moves beyond the three-tile limit | 4/10 | 0/10 |
| Turn 587 | Interactions aimed at a floor tile the plan called the counter | 10/10 | 10/10 |

The two-sided Fisher exact p-values for the first two rows are about 0.011 and 0.087, unadjusted, on one decision each. Evidence: [replays](runs/20261118-guidance-replay/decisions.jsonl).

**The Legacy guidance pair produced the first Spring 4 runs.** Both arms used the same save, medium effort and the same mod build. Only the guidance differed.

| Measure | YAML | Control |
| --- | ---: | ---: |
| Decisions to Spring 4 | 357 | 460 |
| Spring 2, 3 and 4 began at turn | 234, 325, 357 | 164, 192, 460 |
| Tilled, planted, watering transitions | 15, 15, 22 | 15, 15, 21 |
| Watering can refills | 1 | 0 |
| Interacts, of which flagged no observed change | 5, 0 | 22, 15 |
| Uses flagged no observed change | 2 | 5 |
| Rejected actions | 1 | 10 |
| Input tokens (cached), output tokens | 1.95M (0.56M), 81k | 3.71M (0.74M), 85k |

Neither arm left the farm, bought or shipped anything. The YAML arm ran the can empty and refilled it from the pond. The control's can never emptied, so its zero refills is not a failure. There is one run per arm, so the differences are descriptive. An earlier control attempt stopped at turn 270 on the exit hang and is kept separately. It cost $0.1276, and the 40 replays cost $0.0084.

**Actions now report their target and outcome.** After `use` and `interact`, the result names the targeted tile and its facts, flags when nothing observable changed, and passes on any reply from the mod. At the shipping bin the mod replies `shipped` or `nothing_selected_to_ship`. An unchanged target tile does not always mean failure: opening a menu or entering the house changes nothing on that tile.

**Shop, shipping and water mechanics work when scripted.** With no model, buying Parsnip Seeds at Pierre's counter cost the listed 20g, shipping one item raised money from 480g to 490g the next morning, and pond tiles project as water. Viewport listed the shop counter from the doorway and Radius3 did not. Evidence: [check 2](runs/20261118-mechanics-check-2), [check 3](runs/20261118-mechanics-check-3).

## Harness faults found and fixed

Several failures that looked like poor play were faults in the mod or runner. Each fix below was verified in live sessions that made no model calls.

**The mouse pointer redirected tool use.** A Viewport run made 41 watering attempts at one dry crop. Each used water and ended facing down, whatever direction was requested. In a controlled session, `use left` watered the left crop with the pointer far away, and faced down and watered the lower crop when only the pointer was moved near that tile. The fix aims `use` and `interact` at the centre of the adjacent tile for the duration of the action. A 15-case regression passed, including the previously failing pointer position and a pointer on an external monitor. Runs before the targeting build used the affected mod, so tool-use failures in those traces cannot be attributed to the model alone. Evidence: [reproduction](runs/20261119-action-target-investigation/combined-attempt-1/result.json), [fix verification](runs/20261119-action-target-investigation/candidate-attempt-3/result.json).

**Entering the farmhouse depended on the held item.** From the porch, `interact up` failed twice while holding seeds and succeeded twice each with the watering can and pickaxe. The same fix resolved it. Evidence: [results](runs/20261119-action-target-investigation/attempt-2/result.json).

**Closing a dialogue could freeze the clock.** After the model closed the locked-saloon dialogue, five 20-second waits left the time at 9:00. A probe showed no menu, but the game still held the dialogue open and blocked movement, so time did not pass. The mod's original close call removed the menu without the game's own cleanup. This fault is in upstream StarDojo. Dialogue is now dismissed through the game's own input handling. Locked-door recovery, multi-page dialogue, chest, map, shop and sleep regressions passed. A dialogue can need more than one close call. Evidence: [diagnosis](runs/20261119-wait-investigation/diagnosis.json), [regression](runs/20261119-dialogue-regression/attempt-3/events.jsonl).

**Sitting changed the player's tile after the action returned.** Interacting with a chair stopped a run, because the guard's next reading placed the farmer on the chair while the action result still showed the floor. The game moves the farmer into the seat over 0.15 seconds. The runner now waits for stable geometry after interactions as well as moves. Evidence: [diagnosis](runs/20261119-chair-investigation/diagnosis.json).

**Moving while seated hung.** A move from a chair timed out, because the mod started pathfinding while the game refused movement. The mod now stands the farmer up first, then walks to the original destination. Chair and full menu regressions passed in both observation modes. Evidence: [verification](runs/20261120-seated-build/verification.json), [chair regression](runs/20261120-seated-regression/attempt-1/result.json).

**The camera keeps easing while a menu is open.** A Radius3 run stopped at 170 calls when the guard saw the camera move behind an open map. The guard now allows camera changes between matching menu observations. After moves, interactions and closed menus, the runner waits for 300 ms of unchanged geometry within two seconds.

**Declining the sleep question stopped the run.** The second farm-stage episode ended on Spring 6 when the model answered No to "Go to sleep for the night?" and then sent `close_menu`. Two faults combined. First, the mod spends the first press on a freshly opened question revealing its text, and the game is paused while the model thinks, so a single press never selects an answer. All 48 archived sleep confirmations needed the runner's second press, which existed only for Yes. Second, a dismissed question is still reported for about 230 ms. The runner observed it as open, the question closed while the model was thinking, and the guard stopped the run on the difference. The runner now presses an unanswered question's answer once more, and after any dismissed dialogue it waits until the reported menu has been unchanged for 300 ms. A live preflight on November 24 declined the question with No and with `close_menu`, held the game paused for two seconds after each, and found the observation still true. The first attempt at that preflight failed and exposed the first fault. The second press carries a risk that is recorded in [issues.md](issues.md#connections-and-run-control). Evidence: [interrupted episode](runs/20261123-farm-baseline-2/episode.jsonl), [failed preflight](runs/20261124-farm-preflight/result.json), [passing preflight](runs/20261124-farm-preflight-2/dialogue.json).

**An overnight level-up screen stopped the run.** The second baseline episode ended on the night of Spring 6 with "Observation readiness deadline expired". The farmer had reached farming level 1, and the game shows a level-up screen during the night. That screen ignores ordinary clicks and closes only when OK is pressed. Nothing sends input while the runner waits for morning, so the screen stayed open and no observation became available. The mod now presses OK through the game's own handler on an ordinary level-up screen. It leaves a profession screen open, because that choice is permanent and belongs to the model ([issues.md](issues.md#connections-and-run-control)). The mod's unavailable reply now names the open menu, and the runner records the last such reply when a readiness wait times out, so a blocked wait identifies its screen in the trace. Four scripted nights with no model calls checked the build: no level-up, an ordinary level-up, a profession screen, and a level-up on a night with a shipping summary. On the last one the level-up screen came first and the summary second, and the morning showed 675g from 500g and 5 parsnips. The experience and the shipped items were granted by test-only probes, and only the farming skill was exercised. Evidence: [provenance](runs/20261124-levelup-build/provenance.json), [three nights](runs/20261124-levelup-build/live-3/result.json), [shipping night](runs/20261124-levelup-build/live-5/result.json).

**TLS handshakes to the provider timed out.** Ten runs ended this way. DNS and TCP succeeded, then the handshake failed after about 18 seconds, short of the 45-second setting. Two separate probes opened 2,400 bare TLS connections to the provider and all connected. Since free-play runs began sharing one provider client on November 17, no run has ended on a TLS timeout. The cause was never identified. Evidence: `connection-audit.md` in `runs/20261116-gameplay-ack`, `runs/20261116-gameplay-same-peer` and `runs/20261116-pooled-client`.

**Startup depends on display and focus.** Connecting an external monitor changed which display the game opened on, and the game pauses when it loses focus. The launch code now selects the built-in display, checks the window, waits for focus and requires a handshake before loading a save. Automatic activation is still unreliable, so the game window may need a click during startup.

**Using seeds near the shipping bin shipped the whole stack.** In the first Viewport farm episode 14 parsnip seeds left the inventory on one `use` toward tilled soil, with no crop planted and no report. The mod routes `use` with a placeable item through its `interact` routine, and that routine began with a shortcut that shipped the held stack whenever the farmer stood at one of eight tiles around the bin, whatever the farmer faced. The farmer stood two tiles below the bin. It had not happened in 429 earlier plantings because Radius3 episodes start their plots away from the bin. The mod now ships only when the faced tile holds a bin and the command is `interact`. Evidence: [reproduction on the old build](runs/20261126-bin-build/live-old-1/result.json), [check of the new build](runs/20261126-bin-build/live-new-1/result.json).

**The shipping bin and the pet bowl were given doors.** The mod reported a door for every building by adding the building's door offset to its corner. The game's default offset of (-1,-1) means no door, so the bin at (71,14) showed `door: Shipping Bin` on the open tile (70,13). The model read it as the bin's entrance: 12 of the 25 shipments in the 20 farm-stage traces were made from (70,14) facing that tile. They succeeded only because of the position shortcut above, so the two faults hid each other. A building without a door now reports none, and the same live check confirmed it.

Each mod change is described in [STARDOJO_MOD_CHANGES.md](STARDOJO_MOD_CHANGES.md). Faults that remain open are in [issues.md](issues.md).

## Current failure modes

### November 20 offline plan, action and progress audit

All 767 decisions in the seated-build pair were reviewed offline, separating the plan the model held, the plan it wrote alongside its action, the action that was dispatched, and the observed effect.

| Descriptive measure | Radius3 | Viewport |
| --- | --- | --- |
| Accepted actions / model decisions | 399 / 400 | 355 / 367 |
| Tool uses with a verified till, clear, plant or watering effect | 71 / 80 (88.8%) | 66 / 81 (81.5%) |
| Decisions through planting and watering all 15 crops | 115 | 126 |
| Accepted plans that reintroduce the consumed gift seeds | 42 / 399 (10.5%) | 125 / 355 (35.2%) |
| Empty-chest reopenings after the seeds were collected | 3 | 12 |
| First accepted retained finding | Turn 114 | Turn 291 |

- **The model revives a completed goal.** Both runs observed collecting the seeds and using the whole stack, then planned to collect them again. Neither kept a finding that the package was used. The always-on guidance says the gift "contains 15 parsnip seeds" with no condition. That wording is a plausible contributor, not a demonstrated cause.
- **A notebook rule blocks valid actions.** All 11 invalid-link rejections in Viewport were `close_menu` calls with a menu open. The runner validates the finding update before dispatch and requires linked tiles to be currently listed, and no tile is listed while a menu is open. Turns 334 to 337 repeated this four times.
- **Plans change without keeping the reason.** Plan text changed on 313 of 399 Radius3 actions and 316 of 355 Viewport actions. Radius3 recognised a blocked route, backtracked, and returned to it two turns later.
- **Named destinations are not reached.** Radius3 spent about 100 turns seeking the Beach. No Beach exit was ever listed in its observations, and eight map views did not produce a route.
- **Rejected arguments are not logged.** The trace does not keep the model's raw output, so the content of a rejected action cannot be recovered.
- **Shipping is a counterexample to judging by tile change.** Viewport's shipping action changed no tile, while its Fiber count fell and the payment arrived the next morning.

The tool-effect rate measures one narrow step. No single progress percentage is defensible from these annotations. Evidence: [summary](runs/20261120-plan-progress-audit/summary.json), [labels](runs/20261120-plan-progress-audit/review-labels.json), [proposed measures](runs/20261120-plan-progress-audit/measurement-design.json).

## Observation modes

Three modes describe the ground around the farmer. Legacy and Radius3 cover three tiles in each direction. Viewport covers every tile in the camera rectangle. Movement is limited to three tiles per axis in all of them.

### First comparison (November 17 and 18)

One 300-call run per mode from the same save.

| Measure | Legacy | Radius3 | Viewport |
| --- | ---: | ---: | ---: |
| First Farm arrival, decision | 76 | 32 | 7 |
| Locations observed, including FarmHouse | 2 | 2 | 5 |
| Distinct tile positions | 72 | 85 | 85 |
| Moves with no displacement / resolved moves | 13/163 (8.0%) | 13/150 (8.7%) | 4/155 (2.6%) |
| Rejected moves | 6 | 0 | 0 |
| Planting / watering transitions | 15 / 15 | 16 / 27 | 15 / 15 |
| Final day and time | Spring 1, 9:40 | Spring 2, 9:00 | Spring 1, 13:30 |
| Mean input tokens per call | 4,137 | 4,595 | 16,706 |
| Estimated cost | $0.1321 | $0.1431 | $0.6010 |

Viewport reached BusStop, Backwoods and Tunnel, but cycled between them without reaching Pierre's as it intended. An interrupted 170-call Radius3 attempt added $0.0705. Evidence: [summary](runs/20261117-observation-paid-comparison-viewport/comparison-summary.json).

### Later rounds with the YAML guidance

Each round used a newer mod build. The dialogue build ran Radius3 only.

| Round | Mode | Decisions | Endpoint | Locations | Planted / watered | No-displacement moves | Rejected | Cost |
| --- | --- | ---: | --- | ---: | --- | --- | ---: | ---: |
| YAML build | Radius3 | 300 | Spring 3, 8:10 | 3 | 15 / 30 | 5/127 | 9 | $0.1903 |
| YAML build | Viewport | 300 | Spring 3, 8:00 | 2 | 14 / 16 | 14/112 | 0 | $0.7374 |
| Targeting build | Radius3 | 201 | Spring 4 | 2 | 15 / 29 | 2/80 | 4 | $0.1052 |
| Targeting build | Viewport | 249 | Spring 3, interrupted | 5 | 15 / 28 | 4/112 | 1 | $0.5821 |
| Seated build | Radius3 | 400 | Spring 2, 13:10 | 4 | 15 / 30 | 7/258 (2.7%) | 1 | $0.2259 |
| Seated build | Viewport | 367 | Spring 4 | 2 | 15 / 30 | 17/156 (10.9%) | 12 | $0.7040 |

**Conclusion.** No ranking was established. There is one run per mode per round, the runs made different decisions, and they stopped for different reasons. Which mode explored more reversed between rounds. Viewport cost three to four times as much, 3.99 times at an equal 300 responses in the last round. The main value of these rounds was that each exposed a harness fault. The series is closed. Radius3 is the working default on cost, which is a practical choice and not a finding.

The repeated-route metric only detects an A-B-A-B-A pattern over four consecutive moves in one area. It reported zero for runs with visible longer loops.

Evidence: [seated comparison](runs/20261120-seated-paid-viewport/comparison-summary.json), [session ledger](runs/20261120-seated-paid-viewport/session.json).

## Navigation trials (November 11 to 13)

These trials gave the model a destination, Pelican Town, so they are not free play. Each started on the porch at Farm (64, 15), 51 walkable steps from Town.

**The controls can execute the route.** A scripted client with a collision map walked from the farm to Town in 52 steps, and two fresh reloads reproduced every step. Evidence: `runs/20261111T234214Z-town/`.

**Condition A** sent structured text and an optional world map. **Condition B** added a gameplay image on every decision.

| Batch | Save | Reached Town | Notes |
| --- | --- | ---: | --- |
| A and B, 120 calls | Run | 0/4 | None reached BusStop. |
| A and B with mechanics guide, 300 calls | Run | 0/4 | One leg lost a game reply after 7 calls. In one B leg, 275 of 289 moves left the farmer in place. |
| A and B with notebook | Run | 1/4 | The B leg that arrived did so on turn 44 with empty findings and no map. |
| B, five repetitions | Run | 5/5 | Town on turns 80, 33, 104, 47 and 45. |
| B, five repetitions | Run_2 | 3/5 | Town on turns 61, 23 and 23. |
| B with exploration grid, cropped image | Run_2 | 0/5 | Two interrupted. All five first moved due south. |
| B with exploration grid, full image | Run_2 | 1/5 | Town on turn 82. One interrupted. |
| B with linked notebook and grid | Run_2 | 3/5 | Town on turns 25, 119 and 23. One interrupted at BusStop. |
| B with linked notebook, no grid | Run_2 | 3/5 | Town on turns 23, 39 and 21. |

- **Arrival followed the exit label.** In every arrival, the model entered BusStop and Town on the turn its exit label first appeared in the observation. No failed full-length trial ever saw the BusStop label.
- **Text alone did not get there.** No condition A leg reached BusStop. The A legs spent many turns opening and closing the world map.
- **The map gave a bearing, not a route.** One leg wrote that Town was to the east and then assigned the southern exit, which leads to the Forest, to Town.
- **Returning was common.** After entering BusStop, the five Run repetitions crossed back to the Farm between 4 and 17 times before continuing.

The StarDojo paper reports the same difficulty. It names navigation as the largest problem across its models, and on an assigned trip to the Bus Stop GPT-4.1 succeeded in 3 of 3 trials with images and text, 2 of 3 with images alone and 1 of 3 with text alone ([paper](https://arxiv.org/pdf/2507.07445v4#page=14)).

**Single-decision replays of the Run_2 opening.** No action was executed in any of these.

| Condition | Opened map | Proposed a move |
| --- | ---: | ---: |
| Earlier B | 6/6 | 0/6 |
| B plus grid instructions only | 5/6 | 1/6 |
| B plus grid instructions and the grid | 0/6 | 6/6 |

Moving the grid from the top of the input into the notebook changed the proposed moves from mixed directions to due south in 5 of 5. In a return visit after clearing weeds, 0 of 10 plans recalled the earlier clearing, wherever the grid was placed.

Evidence: [first trials](runs/20261112-navigation-abba), [guide trials](runs/20261112-navigation-guide-gui-300), [notebook trials](runs/20261112-navigation-notebook), [Run repetitions](runs/20261112-navigation-b-five/completed-comparison.json), [Run_2 repetitions](runs/20261112-run2-b-five/completed-comparison.json), [grid, cropped](runs/20261112-run2-grid-b-01), [grid, full](runs/20261112-run2-full-b-grid-five/catalog.json), [linked](runs/20261112-run2-linked-three/catalog.json), [no grid](runs/20261112-run2-no-grid-five/catalog.json), [opening replay](runs/20261112-run2-opening-ablation/responses.jsonl), [grid placement](runs/20261112-run2-grid-placement/responses.jsonl), [return visit](runs/20261112-run2-return-placement/responses.jsonl).

## Negative and inconclusive results

**Memory features are not established as helping or hurting.** Batches of five cannot separate conditions. One arrival in five against three in five gives a two-sided Fisher exact p of about 0.52. The step from the full-image grid batch to the linked notebook changed three things at once. Only the linked notebook with and without the grid changed one feature, and both gave 3 of 5.

**The gameplay image that worked was not carried into free play.** Condition B reached Town in 8 of 10 repetitions. Later free-play runs widened the structured tile view instead and did not send a gameplay image on each turn.

**The exit hang was not reproduced.** Five archived runs stopped on a 30-second game reply timeout after a move onto a walk-on exit. Scripted crossings arrived every time: 150 in the November 18 loops and 39 of 39 started in the November 19 check across two display setups. Scripted crossings do not reproduce a long model-driven session. Earlier fractions quoted as failure rates were invalid, because they counted arrivals and failures over different sets. Evidence: [summary](runs/20261119-hang-investigation/summary.json).

### Turn-172 watering replays (November 13)

At turn 172 of `runs/20261113T070530Z-pilot-1618446c.jsonl`, the farmer stood at Farm (67, 17) holding the watering can with the plan to water the parsnip one tile down. The model chose `use(up)` and repeated it eight more times. Earlier it had used `down` correctly from the same tile, and 15 of 17 soil-changing tool uses in that run hit the commanded tile. Replays held the decision fixed and added one change at a time, ten requests each.

| Replay directory suffix | Change | `use(down)` |
| --- | --- | ---: |
| `-ten` | The grid distinguishes dry and watered crops | 0/10 (10 `up`) |
| `-ten-no-recent-actions` | Adds removal of the five-action history | 0/10 (10 `up`) |
| `…-y-axis` | Adds a sentence defining up and down in coordinates | 0/10 (7 `up`, 3 `left`) |
| `…-facing-left` | Adds observed facing set to `left` | 0/10 (10 `up`) |
| `…-use-down-first` | Direction choices ordered down, up, right, left | 2/10 (6 reselected the can, 1 `left`, 1 `up`) |
| `…-use-left-first` | Direction choices ordered left, up, right, down | 2/10 (6 `left`, 2 `up`) |
| `…-use-right-first` | Direction choices ordered right, up, down, left | 0/10 (10 `up`) |

The first four rows are cumulative and the ordering rows each build on the facing-left row. The results argue against axis confusion, copied recent actions or facing direction as the sole cause. Listing `left` first produced 6 of 10 `left`, which raises the question of whether choice order biases the model. A later replay of the exact live request gave the verified direction in 8 of 10 samples at low effort and 9 of 10 at medium, so this decision did not separate the two effort levels. The script behind the first seven rows is missing. Evidence: `runs/20261113-turn172-*`, [low and medium](runs/20261114-turn172-low-medium/decisions.jsonl).

**The blind labelling trial stopped at 3 of 35 segments.** A packet of trace segments was built so that automatic execution signals could be compared with human judgment. Three trial labels showed that a labeller needs to know what the model could see, should judge the actions and not the plan, and should record whether a bad stretch had a harness cause. The traces available then mixed model failures with harness faults. Evidence: `runs/scoring/`.

**The historical action collection is provisional.** It holds 11,558 model decisions from 30 traces: 11,091 with observed outcomes, 458 rejected before dispatch and 9 dispatched without a recorded outcome.

| Provisional judgment | Decisions |
| --- | ---: |
| Positive | 2,278 |
| Negative | 466 |
| Uncertain | 8,814 |

These are 34 explicit case judgments and 11,524 rule-assisted ones. No human has reviewed any row. Of the 466 negatives, 440 are whole rejected requests, which say nothing about the quality of the unexecuted action. Most source traces predate the targeting fix. No training split or reward mapping was made. Evidence: [manifest](runs/20261120-historical-action-review-v1/manifest.json), [summary](runs/20261120-historical-action-review-v1/summary.json), [review table](runs/20261120-historical-action-review-v1/review.csv).

**The exploration map reconstructs what was seen, and its use by the model is unshown.** Replaying one trial rebuilt 781 seen Farm tiles and the removal of weeds after each scythe swing. No trial showed the model using the map to recall changed terrain.

## Retired scripts

These scripts were removed from the working tree. Each is in Git at the tag given.

| Script | Purpose | Tag | Evidence |
| --- | --- | --- | --- |
| `screenshot_benchmark.py`, `map_check.py` | Screenshot overhead and map image checks | Before commit `8ed7408` | `runs/20261111T213408Z-screenshots/` |
| `navigation_trial.py`, `navigation_score.py` | Trials to reach Town, a scripted route and route scoring | `pre-cleanup-2026-11-21` | `runs/20261112-*` |
| `reasoning_replay.py` | Low against medium effort, by replay and by paired runs | `pre-cleanup-2026-11-21` | `runs/20261114-one-day-retry/`, `runs/20261114-turn172-low-medium/` |
| `prompt_comparison.py` | The Legacy YAML and control pair | `pre-cleanup-2026-11-21` | `runs/20261118-legacy-pair/` |
| `execution_signals.py`, `scoring/` | Execution signals from traces and the blind labelling packet | `pre-cleanup-2026-11-21` | `runs/scoring/` |
| `action_review.py` | The historical action collection | `pre-cleanup-2026-11-21` | `runs/20261120-historical-action-review-v1/` |
| `water_check.py` | Scripted refill and watering check | `pre-cleanup-2026-11-21` | `runs/20261111T093229Z-water-check.jsonl` |
| Single-parsnip episode in `baseline.py` | A 12-call model task to plant and water one parsnip | `pre-cleanup-2026-11-21` | `runs/20261111T001602Z-190059e4.jsonl` |
| `openrig/` | A draft multi-agent team setup, never installed | `pre-cleanup-2026-11-21` | None |

The operator scripts kept beside the paid runs, such as `runs/20261120-seated-paid-operator.py`, import modules as they were at `pre-cleanup-2026-11-21` and run only there.

## Evidence and cost ledger

- **Current ledger.** [runs/20261120-seated-paid-viewport/session.json](runs/20261120-seated-paid-viewport/session.json) records $2.688652980 spent under a $10 ceiling. That ceiling was approved for the Radius3 and Viewport comparison only. It is not a project budget, and the unspent part does not carry over.
- **Baseline ledger.** [runs/20261124-farm-baseline-1/result.json](runs/20261124-farm-baseline-1/result.json) records $0.690696780 for baseline episode 1 under its own $5 ceiling. [runs/20261124-farm-baseline-2/result.json](runs/20261124-farm-baseline-2/result.json) records $0.388034085 for the interrupted episode 2 under its own $5 ceiling. [runs/20261125-farm-baseline-3/result.json](runs/20261125-farm-baseline-3/result.json) records $0.202905060 for episode 3 under its own $5 ceiling. [runs/20261125-farm-baseline-4/result.json](runs/20261125-farm-baseline-4/result.json) records $0.258022535 for episode 4 under its own $5 ceiling. [runs/20261125-farm-baseline-5/result.json](runs/20261125-farm-baseline-5/result.json) records $0.297088845 for episode 5 under its own $5 ceiling. [runs/20261125-farm-baseline-6/result.json](runs/20261125-farm-baseline-6/result.json) records $0.206270565 for episode 6 under its own $5 ceiling.
- **Intervention ledger.** The `result.json` files in `runs/20261125-farm-intervention-1` to `-5` record $0.196974010, $0.254638345, $0.201135875, $0.147877040 and $0.289983720, each under its own $5 ceiling. Those in `runs/20261126-farm-intervention2-1` to `-5` record $0.259674265, $0.536048245, $0.247951880, $0.242073325 and $0.172877965, each under its own $5 ceiling.
- **Farm-stage ledger.** [runs/20261123-farm-baseline-3/result.json](runs/20261123-farm-baseline-3/result.json) records $0.360781275 for three episodes under a $5 ceiling. [runs/20261123-objective-replay/result.json](runs/20261123-objective-replay/result.json) records $0.023926580 for 120 replay calls under a $1 ceiling. Neither ceiling carries over.
- **Earlier ledger.** [runs/20261117-observation-paid-comparison-viewport/session.json](runs/20261117-observation-paid-comparison-viewport/session.json) records the first observation comparison under a $5 ceiling.
- **Unreconciled.** The provider's analytics showed about $0.08 for the first Legacy arm against an estimate of $0.1321. No other arm has an analytics figure.
- **Viewport ledger.** [runs/20261126-farm-viewport-1/result.json](runs/20261126-farm-viewport-1/result.json) records $0.063402290 for the interrupted first Viewport episode under a $15 ceiling. [runs/20261126-hoe-replay/result.json](runs/20261126-hoe-replay/result.json) records $0.027668410 for the 60-call hoe replay under a $0.50 ceiling. The `result.json` files in `runs/20261127-farm-viewport-1` to `-5` record $0.679005130, $0.711287485, $0.807188725, $0.816701140 and $0.787304575, each under its own $15 ceiling.
- **Step-list replay.** [runs/20261201-step-list-replay/result.json](runs/20261201-step-list-replay/result.json) records $0.009166695 for 40 calls under a $1 ceiling. [runs/20261201-step-list-chain/result.json](runs/20261201-step-list-chain/result.json) records $1.486971520 for 659 calls under a $3 ceiling. [runs/20261203-amended-notebook-chain/result.json](runs/20261203-amended-notebook-chain/result.json) records $1.690594245 for 659 calls under a $3 ceiling. [runs/20261203-close-facts-pairs/result.json](runs/20261203-close-facts-pairs/result.json) records $0.120982080 for 200 calls under a $1 ceiling. [runs/20261203-remove-closing-pairs-2/result.json](runs/20261203-remove-closing-pairs-2/result.json) records $0.180322030 for 300 calls under a $1 ceiling, after [a start](runs/20261203-remove-closing-pairs/result.json) that made no call and spent nothing. [runs/20261203-piece-by-piece-pairs/result.json](runs/20261203-piece-by-piece-pairs/result.json) records $0.169764635 for 300 calls under a $1 ceiling.
- **Amended-notebook episodes.** [runs/20261203-farm-viewport-amended-5/result.json](runs/20261203-farm-viewport-amended-5/result.json) records $4.602244780 for the five episodes and 1,406 calls under a $15 ceiling, carried from episode to episode. The episodes cost $0.915895175, $0.923740815, $1.100645770, $1.020821515 and $0.641141505. The preflight made no model call.
- **Plan-interval episodes.** [runs/20261204-farm-viewport-plan-interval-5/result.json](runs/20261204-farm-viewport-plan-interval-5/result.json) records $5.871143345 under a $15 ceiling, carried from episode to episode. That is $5.380066495 for the five completed episodes and 1,607 calls, and $0.491076850 for the interrupted first attempt at episode 4 and its 155 calls. The preflight made no model call.
- **Long-move episodes.** [runs/20261207-farm-viewport-long-moves-6/result.json](runs/20261207-farm-viewport-long-moves-6/result.json) records $5.608778310 under a $15 ceiling, carried from episode to episode. That is $4.714839885 for the five counted episodes and 1,399 calls, and $0.893938425 for the first episode and its 281 calls, which does not count. The probe and the two preflights made no model call.
- **Clearing, summary and high-effort episodes.** [runs/20261209-farm-viewport-high-1/result.json](runs/20261209-farm-viewport-high-1/result.json) records $4.774498500 under a $15 ceiling, carried from episode to episode: two clearing episodes ($0.989519975 and $0.899468075), two medium-effort episodes with summaries ($1.039132400 and $1.013317360) and the interrupted high-effort episode ($0.833060690, which includes one lost call charged at the worst case). Its ledger is blocked, so [runs/20261209-farm-viewport-high-2/result.json](runs/20261209-farm-viewport-high-2/result.json) records $1.092439290 under a new ceiling of $10.22. The total is $5.866937790.
- **Current mod build.** `runs/20261207-blocked-build/blocked.dll`, with [provenance](runs/20261207-blocked-build/provenance.json). It exists only in `runs/`. Every model-played episode from December 8, 2026 has used it. Every episode from November 27 to December 7 used `runs/20261126-bin-build/bin.dll`. The second intervention and the interrupted Viewport episode used `runs/20261125-growth-build/growth.dll`. The five episodes of the first intervention used `runs/20261125-ready-build/ready.dll`. Baseline episodes 3 to 6 used `runs/20261124-levelup-build/levelup.dll`, and runs before that used `runs/20261120-seated-build/seated.dll`.
- **Preserved save.** `runs/20261114-one-day-retry/pair/starting-save/` holds the Spring 1 save that the comparisons start from.
- **Reproducibility limits.** Older pilots did not record enough source provenance. The mod build depends on installed game assemblies and a helper recovered from a released DLL.
