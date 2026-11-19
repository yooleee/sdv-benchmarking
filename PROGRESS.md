# Project progress

## November 18–19 mechanics guidance and Legacy pair

The YAML guidance was reorganized into always-on mechanics categories with local hints that each name a category ([config](config/stardew_valley.yaml)). Changes were limited to mechanics that live checks or archived traces support. The always-on text now covers the three-tile move limit, walk-on exits versus doors, the HHMM clock, menu controls, letters, shop counters and overnight shipping proceeds. New local hints cover the SeedShop counter, the shipping bin and water tiles. Water tiles are now projected as `water: true` and remembered as `w` in the exploration grid. After `use` and `interact`, effects name the targeted tile and its facts, flag `no_observed_change`, and keep any non-default mod reply as `action_result`. The shared history guide explains these fields to both arms.

**Live mechanics checks.** [mechanics_check.py](mechanics_check.py) ran with no model calls on the Run2 Spring 1 save. Warps and `set_time` positioned the fixtures and placed Pierre at his counter. Viewport listed `SeedShop Counter` at (4, 18) from the shop doorway, and Radius3 did not. From (4, 19), interacting upward opened the game's own ShopMenu. Buying Parsnip Seeds cost the listed 20 gold. With the seed selected, interacting toward the bin from (71, 15) removed it, and the next morning money rose from 480 to 490. Pond tiles carry `Water: True` and project as water. An empty-handed interact facing the bin threw an exception that the mod swallowed. The mod now replies `nothing_selected_to_ship` there, `shipped` after shipping, and `error:<action>:<type>` for exceptions caught while invoking an action. Readiness or transport timeouts can still prevent any reply. A rebuilt DLL passed the same checks and reported both shipping replies. The error reply has not fired live. Staffing during ordinary play and the five other counters remain untested. ([check 2](runs/20261118-mechanics-check-2), [check 3](runs/20261118-mechanics-check-3), [mod patch](patches/stardojo-observations.patch))

**Single-decision replays.** Two archived November 17 decisions were replayed 10 times under the previous and revised guidance (GPT-6 Luna, medium effort). Only the instructions differed in these two frames: both conditions had no matching local hint and reused the same archived observations and memory. At turn 601 (Town, 1120), explicit p.m. readings in the plans fell from 6/10 to 0/10. The revised condition explicitly stated a.m. in 4/10 samples and omitted the time in 6/10. The old condition omitted it in 4/10. This measures written clock claims, not universal clock understanding. The previous wording also produced 4/10 move offsets beyond three tiles, against 0/10. The two-sided Fisher exact p-values are approximately 0.0108 and 0.0867 respectively, exploratory comparisons on one archived decision without adjustment for examining multiple outcomes. At turn 587, all 20 samples interacted toward the unlabeled floor tile that the saved plan called the counter. The revised text did not change that action. This does not isolate memory as the cause or test whether subsequent target feedback would correct it. No replay action was executed. ([requests and scoring script](runs/20261118-guidance-replay/guidance_replay.py), [decisions](runs/20261118-guidance-replay/decisions.jsonl))

**Legacy YAML-versus-control pair.** Both arms started from the same Spring 1 save with GPT-6 Luna at medium effort, a 4,096-token output cap, the full notebook, the rebuilt mod and an 850-decision ceiling per arm. The model saw the 4,500-call horizon. Both arms reached Spring 4, the first pilots to do so.

| Measure | YAML | Control |
| --- | ---: | ---: |
| Decisions to Spring 4 | 357 | 460 |
| Spring 2, 3 and 4 began at turn | 234, 325, 357 | 164, 192, 460 |
| Tilled, planted, watering transitions | 15, 15, 22 | 15, 15, 21 |
| Watering can refills | 1 | 0 |
| Interacts, of which `effects.no_observed_change` is true | 5, 0 | 22, 15 |
| Uses with `effects.no_observed_change` true | 2 | 5 |
| Rejected actions | 1 | 10 |
| Areas visited | Farm, FarmHouse | Farm, FarmHouse |
| Input tokens (cached), output tokens | 1.95M (0.56M), 81k | 3.71M (0.74M), 85k |

The no-change interaction count uses the explicit `effects.no_observed_change` flag on resolved `interact` actions. The previously reported counts of 2 and 20 combined `use` and `interact` actions and were incorrectly labeled as interactions. An unchanged target tile alone does not mean the interaction failed: opening a menu or entering the house can succeed without changing that tile's facts.

Neither arm went to Town, bought or shipped anything, so money stayed at 500. Eight of the control's 15 no-change interactions occurred in the farmhouse during its Spring 1 bed search, at turns 136–162. That matches the earlier bed replay, which found 1 in 10 bed entries without the activation hint and 8 in 10 with it. The YAML arm ran the can empty and refilled it from the pond after first seeing water tiles. Sleep timing differed by choice. The YAML arm stayed up until about 14:20 on Spring 1 and then slept soon after morning crop work. The control slept early on Spring 1 and 2 and spent rainy Spring 3 clearing debris. There is one completed run per arm, so these differences are descriptive. Reaching Spring 4 in fewer decisions does not by itself demonstrate more useful play, since sleeping early also advances the calendar. Zero control-arm refills is not a failure: its can never emptied. Crop counts are observed day/location/tile transitions after `use`, not yield, and watering the same tile on another day counts again. Both arms received the new water observations and action-feedback description, so this pair isolates the guidance treatment within the updated harness, not the total effect of all changes relative to older pilots.

An earlier control attempt stopped at turn 270 when a warp into BusStop left the game stuck in a screen fade ([issues.md](issues.md#connections-and-run-control)). Its files are preserved with an `interrupted-1-` prefix and excluded from the table. Recomputing directly from each response's recorded usage with `usage_cost` and the frozen rates in [comparison_budget.py](comparison_budget.py) gives estimated costs of $0.2191 for the YAML arm, $0.4205 for the completed control, $0.1276 for the interrupted attempt and $0.0084 for the 40 replays, totaling $0.7756. These replace the earlier rough scaling estimates. The calculation uses the project's November 17 Standard/global pricing assumptions and cache read/write details, not current-price verification or reconciled invoices. All recorded responses in these runs have usage. The interrupted attempt remains part of the cost total despite exclusion from the completed-run outcome table. No claim about treatment reliability should discard that interruption. ([pair](runs/20261118-legacy-pair))

**Next.** Freeze this guidance for the Radius3-versus-Viewport comparison, as the [roadmap](roadmap.md#would-wider-perception-help) describes. The existing observation comparison still requests non-YAML guidance and pins the earlier mod build. Update both arms' request construction and reviewed build/configuration fingerprints, regenerate offline previews, and verify the fixed display setup before paid execution. Diagnose or explicitly account for the unresolved fade hang before long runs that cross into BusStop.

## November 18 observation comparison

Legacy, Radius3 and Viewport each completed one 300-call free-play run from the same fresh Spring 1 save. All used GPT-6 Luna at medium reasoning effort with a 4,096-token output cap and the same notebook settings. The display baseline remained 100% world zoom, 100% UI scale and a 2056×1329 framebuffer. Radius3 retained the local three-tile radius while adding versioned player/camera and coverage guidance. Viewport used that protocol across the visible camera rectangle. Both retained the same three-tile movement limit.

| Measure | Legacy | Radius3 | Viewport |
| --- | ---: | ---: | ---: |
| Completed model calls | 300 | 300 | 300 |
| First Farm arrival, decision | 76 | 32 | 7 |
| Locations observed, including FarmHouse | 2 | 2 | 5 |
| Distinct location/tile positions | 72 | 85 | 85 |
| Moves with no displacement / resolved moves | 13/163 (8.0%) | 13/150 (8.7%) | 4/155 (2.6%) |
| Rejected moves | 6 | 0 | 0 |
| Observed planting / watering transitions | 15 / 15 | 16 / 27 | 15 / 15 |
| Final day and time | Spring 1, 09:40 | Spring 2, 09:00 | Spring 1, 13:30 |
| Mean input tokens per call | 4,137 | 4,595 | 16,706 |
| Estimated API cost | $0.1321 | $0.1431 | $0.6010 |

Radius3 left the house sooner than Legacy, avoided the six out-of-range moves seen in Legacy, and slept into Spring 2. Viewport left sooner still and reached BusStop, Backwoods and Tunnel in addition to the house and farm. Its lower no-displacement rate suggests that wider coverage helped navigation. However, it repeatedly travelled between those areas without reaching Pierre's as intended and also struggled to activate sleep. More visible terrain did not resolve mechanics understanding or sustained route selection.

The crop counts are distinct observed day/location/tile transitions after tool use, not total yield or whole-farm coverage. Watering the same crop on a second day counts again, and Radius3 planted an additional mixed seed. Its 27 watering transitions therefore do not mean 27 different crops. Likewise, distinct positions do not establish useful progress. The automated repeated-route count only catches A-B-A-B-A over four consecutive resolved moves within one area and day. Its zero for Viewport misses the longer loops between areas.

Radius3 cost about 8.3% more than Legacy. Viewport cost about 4.20 times Radius3, primarily because its structured tile observations increased input tokens. Mean output tokens were similar at 210, 201 and 225. Cache-read tokens accounted for about 37.5%, 36.8% and 10.1% of input respectively. Viewport did not send a gameplay screenshot on every turn. These are estimates from recorded usage and the comparison's pricing configuration, not reconciled invoices. The user reported approximately $0.08 in analytics for Legacy, which remains unreconciled with the $0.1321 estimate. No actual analytics totals are recorded for the other two arms.

The completed arms total an estimated $0.8762. A separately preserved 170-call interrupted Radius3 attempt adds $0.0705, for $0.9467 across all attempts. Its outcomes are excluded from the three-arm comparison. The original interruption occurred while opening the map. Subsequent no-spend probes confirmed that an open menu can leave the background camera easing while the player remains stationary. The guard now permits camera-origin changes only between matching versioned menu observations with no fresh tiles. Display size, zoom, scale, player, location and other required geometry remain checked. Versioned movement and menu closing now both wait for 300 ms of stable sampled geometry within a two-second settling budget. Legacy timing and observation behavior remain unchanged for compatibility.

The offline regression suite reported 86 tests with one skip and no failures. The skipped C# geometry check required an SDK environment that was not configured. Final native preflight passed all three modes. The completed paid runs had no guard interruption or unresolved move, and map-image delivery and return to gameplay succeeded. All runs have stopped, the game is closed, and the six original profile files were restored byte-for-byte. These are the recorded implementation/run checks, not checks rerun during this documentation update.

There is only one completed run per mode. Legacy versus the versioned modes changes guidance, coverage metadata and camera timing together. Radius3 versus Viewport holds that guidance constant but changes coverage and the resulting trajectories and memory. These results are descriptive, not a statistically established ranking or proof that any one added field caused the difference.

**Decision at the earlier observation checkpoint, before the mechanics work above:** retire Legacy from forthcoming experiments while preserving its baseline evidence and compatibility code. Do not choose Radius3 as the replacement default or adopt optional Viewport switching yet. At that checkpoint, new YAML guidance had not been established. The mechanics update and separately authorized Legacy guidance pair recorded above supersede that pending status. Use the observed failures to inform that work, then compare Radius3 and Viewport with the same finalized guidance. Viewport remains a strong candidate for competent free play despite its higher cost. Larger-radius tests can follow as a separate experiment. The [roadmap](roadmap.md#would-wider-perception-help) owns this sequence. No further paid runs are authorized by this documentation update.

Evidence: [combined outcome and cost summary](runs/20261117-observation-paid-comparison-viewport/comparison-summary.json), [Legacy metrics](runs/20261117-observation-paid-comparison/legacy/metrics.json), [Radius3 metrics](runs/20261117-observation-paid-comparison-menu-fix/radius3/metrics.json), [Viewport metrics](runs/20261117-observation-paid-comparison-viewport/viewport/metrics.json), [interrupted Radius3 attempt](runs/20261117-observation-paid-comparison/radius3), [final native preflight](runs/20261117-observation-live-preflight-menu-fix-final), [final session checkpoint](runs/20261117-observation-paid-comparison-viewport/session.json). Each completed arm retains its trace, result, restoration record and analytics checkpoint. These local artifacts should be preserved during cleanup.

## Earlier progress, November 11–14

As of November 11, 2026, GPT-6 Luna has reached Spring 2 in free play. No pilot has reached the planned Spring 4 stopping point or entered town. The evaluation asks whether the model can choose goals and carry them out over several days. A claim in its memory records intent. Inventory changes, tile observations and location transitions establish what it accomplished.

## Pilot results

| Episode | Observed result |
| --- | --- |
| Initial 120-call run | Spring 1, 6:10 to 8:10 a.m. The farmer stayed inside. The pilot had hidden the farmhouse exit because StarDojo reported the warp outside its terrain grid. The fix exposes nearby exits directly from warp records. |
| Free play after the exit fix | Luna left the farmhouse on turn 49, tilled soil, entered the farm cave, and finished with six additional fiber and five stone. It never reached town. No seed or planted crop appeared in the recorded observations, although Luna wrote that it had planted and watered a crop. |
| End of the second run | At 9:50 p.m. on Spring 1, the farmer was still outside. Request 1,436 timed out before the 4,500-call ceiling. SMAPI later recorded Spring 2, but Luna received no observation of that day. The old trace cannot identify which operation timed out. |
| First pilot with on-demand map images | Luna planted a mixed seed and watered the resulting crop. It spent the end of Spring 1 waiting outdoors and woke in the farmhouse. On Spring 2 it described two unplanted tiles as crops and used the can 17 times while its input showed zero water. Across both days it received 81 map images. Call 1,484 timed out during connection setup at 12:30 p.m. on Spring 2. |
| Latest pilot, with a navigation snapshot from its own save | Luna left the farmhouse on turn 24, planted and watered a crop, gathered materials and entered the farm cave. It received 102 world-map images. At the last observation it was outdoors at (8, 8) on Spring 1 at 6:50 p.m., trying to return home. |

In the second run, Luna spent much of the evening trying to get home. From 5:20 p.m. onward, 610 dispatched actions ended on just 17 distinct tiles. A scripted farmhouse and bed round trip had already succeeded. The open question is whether Luna can navigate home during free play.

The agent received five recent action records and a persistent note of up to 300 characters. The note preserved goals across hundreds of turns, but it also preserved the unverified planting claim. Its median length was 60 characters and its maximum was 106. The character cap never bound in this run.

## What changed in the latest free-play run

- **A productive goal switch.** After struggling to find the exit, Luna switched to clearing debris. It finished with three additional fiber, five wood and four stone. Town distance alone would miss this outcome. Earlier, a mixed seed left its inventory and a dry crop appeared at (18, 10) on turn 190. The same tile became watered on turn 192. Luna remembered planting correctly but called the crop a parsnip. The observed seed ID was 474, while the parsnip seed ID is 472.
- **Navigation and water use.** Luna started outside 51 walking steps from town on this save’s reference graph. Its closest observed endpoint was 49 steps away on turn 38. Of 1,054 dispatched moves, 409 ended at the same tile and location. The can reached zero on turn 900. Luna wrote that it needed a refill on turn 927 and made 12 empty-can uses over the run. The counter never rose again. Recognizing the need for water and reaching a usable water source are separate outcomes.
- **Why the episode ended.** Luna completed 1,680 decisions. On call 1,681, DNS took 1.07 ms and TCP connected in 11.21 ms. The TLS handshake timed out after 18.07 seconds with OS error 60, before the HTTP request was sent. The game acknowledged resuming its clock. The trace identifies the failed stage. The underlying network cause and the eventual night ending remain unknown.

The local evidence is in `runs/20261112T002602Z-pilot-57e80d40.jsonl` and `runs/20261112T002552Z-spring1-reference.json`. The preceding pilot trace is `runs/20261111T215125Z-pilot-69b4180a.jsonl`.

## Changes verified after the first pilots

- **Water level.** StarDojo now exposes the actual watering can counter to Luna. On Spring 2, a scripted test observed 0, 40 after refilling, and 39 after watering once. The parsnip on the specified tile changed from dry to watered.
- **Map access.** The scripted client opened the map and extracted the 1200 × 720 image from the same request format used for Luna. The image showed the world map and player marker. After closing the menu, the farmer moved from (9, 9) to (8, 9). In the subsequent free-play run, Luna received 81 map images and did not enter town.
- **Interruptions.** Offline tests now distinguish OpenAI timeouts from StarDojo command failures, including a partial observation, a lost movement acknowledgment, and a model failure followed by a clock-resume failure. A lost acknowledgment leaves the command outcome unknown. The runner issues the move only once.

## Screenshot overhead on Spring 2

The standalone `screenshot_benchmark.py` and `map_check.py` scripts were retired on November 18, 2026. Their source remains in Git history. The measurements below and the original run artifacts are retained as historical evidence.

During an earlier one-minute sample, StarDojo returned about 1.80 GB of local observation replies. On November 11, a scripted client reloaded the Spring 2 morning four times and walked the same 20 one-tile steps in the farmhouse. Each leg used 80 ordinary observations and a fixed 0.5-second decision pause per step. All four legs had the same starting state apart from clock time, a 2056 × 1329 viewport, and no unfocused frames during measurement.

| Routine screenshots, in run order | Median read | Unpaused frame gap, p95 | Frame gap while walking, p95 | Route duration |
| --- | ---: | ---: | ---: | ---: |
| On | 65.9 ms | 67.9 ms | 17.5 ms | 19.46 s |
| Off | 17.2 ms | 17.5 ms | 17.3 ms | 16.67 s |
| Off | 17.2 ms | 17.5 ms | 17.3 ms | 16.67 s |
| On | 69.1 ms | 69.5 ms | 17.5 ms | 19.68 s |

Median reply size fell from 14,599,497 to 26,549 bytes. With screenshots on, 114 of 540 unpaused frame intervals exceeded 50 ms. With screenshots off, zero of 680 did. The change mainly improved the gaps around moves. The interval between frames during walking was similar in both modes. These measurements cover a farmhouse route with a fixed pause. The contribution from real model decision times remains unmeasured.

After each leg, the scripted client checked the same image input that the pilot prepares for Luna. All four PNGs were byte-identical, showed the player marker on the farm, and measured 1200 × 720. After closing the map, the farmer moved from (8, 9) to (7, 9) on every leg. Raw timings, map images and per-leg summaries are under `runs/20261111T213408Z-screenshots/`.

The local evidence is under `runs/`: the pilot traces begin with `20261111T074245Z` and `20261111T080320Z`, the water check with `20261111T093229Z`, and the verified map image with `20261111T093921Z`.

## First verified route to town

On the standard farm, Year 1 Spring 2, the scripted client walked from Farm (64, 15) to Town (0, 54) in 52 cardinal tile steps. Step 19 entered BusStop at (11, 23). Every observed endpoint matched the reference graph. The local snapshot and per-step evidence are under `runs/20261111T234214Z-town/`.

Two fresh reloads of that save reproduced all 52 steps and both warp landings exactly. An initial repeat attempt timed out on a readiness query during the loading fade, before any move. Both completed repeats began after the clock reached 6:10 a.m. Their logs are under `runs/20261112T000945Z-town-repeat-1/` and `runs/20261112T001037Z-town-repeat-2/`.

The script used no model. It read a collision map and warp destinations, computed a shortest route, and supplied the next tile to the game at each step. This establishes that the controls can execute that route on the tested save. In free play, Luna chooses its own destination and next move using local tile descriptions, nearby labeled exits, recent actions, its note, and a world map it can request. The route and remaining distance are available only to the evaluator. [Scripted walk](navigation_score.py) · [Free-play observations and instructions](pilot.py)

Scoring the interrupted free-play trace against that fixed morning snapshot gave distance changes for 720 of 826 moves. The closest scored endpoint was 48 steps from Town. Turns 437 and 438 entered and left FarmCave, increasing the distance from 141 to 142 and then returning it to 141. These are distances within the BusStop corridor using Spring 2 geometry. The earlier trace did not capture geometry as debris was cleared during play.

## What the StarDojo paper says about navigation and vision

Tan et al. identify navigation as the largest difficulty across the models they tested. Agents struggled to locate entrances and exits, judge a target’s position relative to the farmer, and plan detours around obstacles. These errors often prevented exploration and social tasks from reaching the location where the next action was possible. In one case, GPT-4.1 inferred a coop door immediately to the farmer’s left even though the text identified that tile as empty. This is relevant to Luna’s repeated doorway crossings and mistaken crop locations. It also shows how text can help check a mistaken reading of an image. [StarDojo v4, §4.1–4.2, pp. 12–13](https://arxiv.org/pdf/2507.07445v4#page=12) · [Appendix E, Fig. 7, p. 35](https://arxiv.org/pdf/2507.07445v4#page=35)

The published benchmark normally supplied a 1280 × 720 gameplay view and a 7 × 7 grid of nearby tiles. Agents received an assigned task and instructions about doors, tool use and sleep. The researchers withheld map-wide object coordinates and the high-level `navigate(name)` shortcut so exploration still required choosing moves. Our pilot shares the local grid and inference pause. On ordinary turns it sends structured text. Opening the map supplies a regional map and player marker, which conveys different information from a gameplay view of the path, obstacles and doorway in front of the farmer. [§3.3 and §4, pp. 8–12](https://arxiv.org/pdf/2507.07445v4#page=8) · [Appendix B.1, p. 22](https://arxiv.org/pdf/2507.07445v4#page=22) · [Experiment prompt, pp. 32–33](https://arxiv.org/pdf/2507.07445v4#page=32)

Figure 5 gives a direct comparison. On the assigned **Go to Bus Stop** task, GPT-4.1 succeeded in **3 of 3 trials with gameplay images plus text, 2 of 3 with images alone, and 1 of 3 with text alone**. The task allowed 30 steps. This small experiment supports testing whether local visual context helps Luna choose its next tile. Its success rates cannot be transferred directly to a multi-day episode where Luna also chooses its goals. [§4.3, Fig. 5, p. 14](https://arxiv.org/pdf/2507.07445v4#page=14)

## Luna navigation trials with and without gameplay images

GPT-6 Luna received the goal of reaching Pelican Town in four trials on the same Spring 1 save. Each started at 6:20 a.m. on Farm (64, 15), 51 walkable steps from Town via the Bus Stop. Both conditions offered structured state, the optional world map and the full pilot controls. Condition B also sent a fresh 2056 × 1329 gameplay image with every decision. The scripted setup ended on the farmhouse porch. Luna chose every subsequent action, and only the evaluator saw the reference route.

| Trial | Closest distance to Town | Moves ending on the starting tile / moves attempted | World map images |
| --- | ---: | ---: | ---: |
| 1 A | 50 | 46 / 95 | 9 |
| 2 B | 43 | 54 / 95 | 4 |
| 3 B | 50 | 62 / 88 | 13 |
| 4 A | 50 | 27 / 65 | 22 |

All four trials exhausted their 120-call budgets on the Farm. None reached the Bus Stop or Town, and none dispatched a tool action to clear debris. The first B trial got eight steps closer to Town, but the second B trial reproduced only the one-step gain seen in A. All 480 model requests received completed responses. The local traces, first B frames, collision snapshots and per-trial results are under `runs/20261112-navigation-abba/`. [Navigation trial runner](navigation_trial.py)

### Mechanics guide and 300-call navigation trials

The pilot and navigation trial now share a fixed guide to observations, movement, tool use, soil, water, menus and mail. The note remained limited to 300 characters. Luna could inspect inventory, open the map and interact with an adjacent mailbox. The general player menu and quest journal had no open action. Each leg used the previous comparison's save and collision geometry, starting 51 walkable steps from Town.

| Trial | Calls | Stop reason | Closest steps to Town by call 120 | Closest over observed run | Last observed distance |
| --- | ---: | --- | ---: | ---: | ---: |
| 1 A | 300 | Call limit | 48 | 48 | 78 |
| 2 B | 7 | Local movement timeout | — | 50 | 59 |
| 3 B | 300 | Call limit | 50 | 50 | 141 |
| 4 A | 300 | Call limit | 45 | 45 | 140 |

Neither BusStop nor Town appeared in any observation. During 2 B, the seventh model response completed and the local move to (64, 30) returned no bytes in 30 seconds. The game returned to title without a verified movement outcome. The remaining legs started fresh. All 907 provider responses completed. The interrupted leg cannot support a 300-call comparison.

No leg dispatched a tool selection or use action. In 3 B, Luna tried going around a tree, then repeatedly tried eastward moves while describing a clear path. From (75, 40), the adjacent eastern tile was labeled Weeds. Across that leg, 275 of 289 moves left the farmer in place. Both A legs spent many turns opening and closing the world map. All three full-length legs achieved their closest approach by call 120. The local evidence is in `runs/20261112-navigation-guide-gui-300/`, with legs 3 and 4 in its `remaining/` directory.

### Navigation with a model-written notebook

The pilot and navigation trial now supply a 300-character current plan and four separately editable findings of up to 160 characters each. A finding carries the turn on which Luna wrote it. The notebook survives changes of plan and sleep within an episode. Every leg started with all four slots empty. The Spring 1 starting observation, collision geometry, mechanics guide, five-action history and 300-call cap matched the preceding experiment. Neither the evaluator’s route nor its distance scores appeared in the model input.

| Trial | Completed decisions | Bus Stop | Town | Map images | Finding writes | Outcome |
| --- | ---: | --- | --- | ---: | ---: | --- |
| 1 A | 80 | Unreached | Unreached | 13 | 1 | Turn 81 interrupted before HTTP send |
| 2 B | 44 | Turn 31 | Turn 44 | 0 | 0 | Confirmed arrival |
| 3 B | 300 | Unreached | Unreached | 10 | 28 | Call limit |
| 4 A | 300 | Unreached | Unreached | 61 | 1 | Call limit, entered FarmCave on turn 258 |

In 2 B, Luna initially looked south, switched to the east side of the farmhouse, then chose locally labeled BusStop and Town exit tiles. It used gameplay images and the current plan throughout. It reached Town with empty finding slots and never opened the regional map. In 1 A, both TLS connection attempts on turn 81 timed out after about 18 seconds each, following successful DNS and TCP setup. The three unstarted legs ran separately from verified identical starting states.

In 3 B, Luna wrote on turn 33 that the east step from (75, 40) was blocked. That same finding remained in its input on turn 72, beyond the five-action history. It eventually moved west on turns 182 and 183. At turns 227 and 228 it selected a scythe and used it north. Two weeds disappeared and fiber appeared on one tile. Among comparable successive move attempts after a stall at the same origin, the previous 3 B repeated the same offset 230 times and tried another 44 times, moving on 2 of those alternatives. The notebook 3 B repeated it 54 times and tried another 178 times, moving on 20 alternatives. Both legs reached a minimum distance of 50 steps from Town. This is a descriptive comparison of two runs.

#### What Luna received on map turns

The run evidence is under `runs/20261112-navigation-notebook/`. `map-access.jsonl` indexes all 84 map requests by trial, opening turn, request line, image order, dimensions, SHA-256 and file. The request line contains the structured text delivered to Luna. The leg's start line contains its instructions and action schemas. The request body puts this text first, then the dedicated 1200 × 720 PNG, followed in B by a 2056 × 1329 game frame. Both images use high detail and have no separate textual captions. All 94 image attachments across the 84 map requests were checked against their archived hashes. There were 28 distinct dedicated map PNGs.

The text includes turn, budget, current plan, findings, five recent actions and effects, local area name and tile position, nearby tiles and labeled exits when visible, time and date, weather, health, energy, money, inventory, and the current menu. A dedicated map is attached once on the decision following a successful opening. These regional images depict terrain, roads, buildings and the player portrait. On the inspected farm map there was no place-name legend, hover tooltip, highlighted destination or walkable farm route. In 3 B on turn 2, the second image showed the farmer on the porch, while the first showed the regional map. The second image cannot be assumed to show map labels or a second view of the open menu.

After receiving the map on turn 18, 1 A wrote that the farmer was west of Town but assigned the southern farm exit to Town. The snapshot shows that exit leads to Forest. On turn 48, 3 B described Town as east or northeast, yet struggled to find the local way out. These statements show that Luna could extract a broad spatial relationship in some cases. A map request alone provides no evidence that it understood a specific exit.

### Five repetitions of condition B on the original farm

All five fresh B repetitions reached Town within 300 calls. Each reloaded the same Spring 1 save and started at Farm (64, 15) at 6:20 with an empty notebook and action history. The starting observation, first gameplay image, collision geometry, instructions and action schemas matched original 2B. The fifth attempt interrupted by the user at turn 14 is preserved separately. Its replacement restarted at turn one.

| Run | First Bus Stop entry (turn) | Returns from Bus Stop to Farm | Confirmed Town entry (turn) |
| --- | ---: | ---: | ---: |
| Original 2B, reference only | 31 | 1 | 44 |
| Repeat 1 | 20 | 16 | 80 |
| Repeat 2 | 9 | 4 | 33 |
| Repeat 3 | 9 | 17 | 104 |
| Repeat 4 | 10 | 8 | 47 |
| Repeat 5, restarted | 7 | 7 | 45 |

The original first explored south to row 31 and backtracked to the farmhouse. All five repetitions found the eastbound path sooner. In all six traces Luna entered the Bus Stop and Town on the same turns that their respective exit labels first appeared in its observation. The main delay in the repetitions was after entering the Bus Stop: each run crossed back onto the Farm between four and seventeen times before following the road east. Repeat 2 reached Town without opening the regional map or writing a retained finding. Repeat 5 wrote its east-exit interpretation on turn 27, re-entered the Bus Stop for the final time on turn 31, and reached Town on turn 45. Median Town arrival for the five repetitions was turn 47 (range 33–104). This establishes repeatability on this save; success on other farm layouts and the separate contributions of the images and notebook remain unmeasured. Per-run transitions and findings are in `runs/20261112-navigation-b-five/completed-comparison.json`.

### Five condition B repetitions on a second farm

Each Run_2 repetition reloaded the same Spring 1 save, with a 300-call ceiling, a fresh gameplay image per decision, an empty notebook and no action history. The farmer started at (64, 15) at 6:20. The evaluator measured a 51-step shortest route to Town on both saves. Luna received local exit labels when in range and chose its own moves.

| Repetition | Run: first Bus Stop / Town turn | Run_2: first Bus Stop / Town turn | Run_2 outcome |
| --- | --- | --- | --- |
| 1 | 20 / 80 | 29 / 61 | Reached Town |
| 2 | 9 / 33 | 10 / 23 | Reached Town |
| 3 | 9 / 104 | Neither reached | Used 300 calls on the Farm |
| 4 | 10 / 47 | 10 / 23 | Reached Town |
| 5, restarted | 7 / 45 | Neither reached | Entered Backwoods on turn 278 and used all 300 calls |

All five original repetitions reached Town. On Run_2, three reached Town and two used all 300 calls. In all eight arrivals, Luna entered each destination on the turn its exit label first appeared. The three successful Run_2 trajectories crossed back from the Bus Stop to the Farm five, one and zero times, respectively. The original five crossed back between four and seventeen times. Among arrivals, median time to Town was 23 turns on Run_2 and 47 on Run.

Neither full-length unsuccessful trial saw the Bus Stop exit label. Trial 3 stayed on the Farm, with 206 of 253 moves leaving the farmer in place. It opened the map 21 times and wrote to its retained findings 13 times. The replacement trial 5 cleared weeds with its scythe on turns 51, 106 and 123, then found another way off the Farm. It entered Backwoods on turn 278 and finished at Backwoods (31, 14). Across 300 decisions, 170 of 256 moves left the farmer in place. The evaluator only measures the farm-to-town corridor, so it provides no remaining-distance estimate from Backwoods.

The first trial 5 attempt ended at Farm (35, 36) after 96 decisions. On turn 97, DNS and TCP succeeded twice, then both TLS handshakes timed out before the HTTP request was sent. Its trace remains at `runs/20261112-run2-b-five/5B.jsonl`. The replacement reloaded the original save with an empty notebook and action history. Its trace is in `fifth-rerun/5B.jsonl` under the same directory. The five completed outcomes and their trace paths are in `runs/20261112-run2-b-five/completed-comparison.json`.

### Single-run exploration map replay

[The offline mapper](exploration_map.py) reconstructs a separate grid for each area from projected local observations and records confirmed farmer positions. Replaying the replacement Run_2 trial 5 produced 601 observation frames. The three scythe swings on turns 51, 106 and 123 removed weeds from three, four and two tiles. The stone at Farm (42, 9) disappeared immediately after the pickaxe swing on turn 263. Turn 278 retained the Farm grid with 781 seen tiles and 63 confirmed farmer positions and opened a Backwoods grid with 31 seen tiles and one confirmed position. Backwoods finished with 329 seen tiles and 14 confirmed positions. The local before/after viewer is at `runs/20261112-run2-b-five/fifth-rerun/exploration-replay.html`. These checks establish map reconstruction from recorded observations. Luna’s use of this map in a live trial remains untested.

### Live single-run exploration grid on Run_2

Five fresh B trials started at Farm (64, 15) on the same save with an empty notebook, 49 observed tiles and a 300-call ceiling. Each decision supplied the accumulated grid for the current area. The gameplay image was cropped to the same three-tile radius as the local tile text. Opening the map showed a diagram of observed tiles. Earlier B trials had a full gameplay frame and could open the regional map. Full-area artwork stayed in the replay.

| Trial | Earlier B, first Bus Stop / Town turn | Grid B outcome | Distinct Farm tiles observed with grid |
| --- | --- | --- | ---: |
| 1 | 29 / 61 | Farm, game command timed out on turn 233 | 671 |
| 2 | 10 / 23 | Farm, 300 calls | 1,111 |
| 3 | Neither, 300 calls | FarmCave on turn 296, finished on Farm at 300 | 1,016 |
| 4 | 10 / 23 | Farm, TLS timeout before decision 165 | 799 |
| 5 | Neither, Backwoods on turn 278 | FarmCave on turn 147, finished on Farm at 300 | 1,282 |

All five earlier trials opened the regional map by turn 3. Two chose an eastbound route immediately after consulting it, and a third worked east after an initial detour. The two unsuccessful earlier trials went south. With the grid, all five first moved due south. Before decision 10 every farmer was still at x=64, on row 39 or 42. None subsequently saw the local Bus Stop exit label. In the three full-budget grid trials, 101/276, 105/275 and 108/280 confirmed moves respectively left the farmer in place, versus 206/253 and 170/256 in the two earlier full-budget failures. The new trials covered more ground while missing the eastern approach.

Trial 5 entered FarmCave 13 times. On turn 159 its plan explicitly said to avoid cycling back into the cave. On turn 230 it again proposed navigating toward the known exit at (34, 5), which leads to FarmCave. This shows recall of a real landmark and difficulty judging its relevance to Town. The comparison changes both spatial memory and visual context, so it cannot isolate their individual effects. Each grid trace and artwork-overlay replay is in `runs/20261112-run2-grid-b-01/` through `runs/20261112-run2-grid-b-05/`.

### Earlier B plus the exploration grid on Run_2

Five fresh trials restored earlier B's normal gameplay frame, on-demand regional map, mechanics guide and action schemas. The addition was a text grid of locally observed tiles plus instructions for reading it. Each first structured input matched earlier B after removing that grid, and each began with 49 observed tiles. The archived first gameplay frames were pixel-identical to the earlier B trial 2 reference in four runs. Trial 3 differed within a 28 × 20 pixel region. The runner verified the saved farm geometry before every leg.

| Trial | First regional map opening | Regional maps received | Unchanged / confirmed moves | Bus Stop / Town | Ending |
| --- | ---: | ---: | ---: | --- | --- |
| 1 | 81 | 3 | 192 / 270 | Neither | 300 decisions, Farm (72, 8) |
| 2 | 24 | 5 | 257 / 269 | Neither | 300 decisions, Farm (72, 26) |
| 3 | 48 | 15 | 222 / 255 | Neither | 300 decisions, Farm (72, 40) |
| 4 | 28 | 5 | 28 / 67 | 65 / 82 | Confirmed Town entry |
| 5 | 39 | 5 | 143 / 174 | Neither observed | 206 decisions, interrupted at Farm (74, 41) |

In earlier B on this save, four of five trials opened the regional map on turn 1 and the fifth on turn 3. With the grid, every first decision was a rejected move and every second decision moved predominantly south. Before decision 10 all five were 16 to 24 tiles south of the starting porch. The two fastest earlier successes were already at (77, 17) before decision 10 and entered the Bus Stop that turn. The slower earlier success was at (65, 20), then reached the Bus Stop on turn 29. Both earlier failures also went south despite opening the map early.

- Trial 1 recorded the correct general bearing on turn 85 but later retained an unverified northern gate near x=72 as a finding. It finished seeking that gate.
- Trial 2 knew Town was east by turn 39. Its observed position remained (73, 27) from turns 67 through 259. It continued attempting mostly eastward moves there even after acknowledging the obstructions.
- Trial 3 attributed failures around (72, 43) to obstacles. It consulted the regional map 15 times, never used a tool, and observed just 336 Farm tiles across the trial.
- Trial 4 also started south. On turn 58 its written plan identified the clear lane beside the farmhouse. It followed that lane east, saw and used the Bus Stop exit on turn 65, crossed back to Farm once, and reached Town on turn 82, the first turn with the Town exit label.
- Trial 5 used a scythe on turn 175 and four observed tiles lost weeds. It did not see the Bus Stop label before an interruption. On request 207 DNS and TCP succeeded twice, followed by TLS handshakes timing out after 17.96 and 18.06 seconds before the HTTP request was sent.

Three of five earlier B trials reached Town by turn 82, compared with one of five here. All ten trials had an observed outcome through that common horizon or had already succeeded. Across the full 300-call allowance the new batch had one success, three budget exhaustions and one interruption. The traces establish a change in the opening decisions and prolonged retries at obstructed positions. They do not establish which parts of the grid or its description influenced those choices. No dispatched current plan explicitly named the grid. The map text records observed features and visited positions. A dot means a tile was seen, and does not guarantee a walkable route to it.

[Per-trial catalog](runs/20261112-run2-full-b-grid-five/catalog.json) and [ten-trace comparison](runs/20261112-run2-full-b-grid-five/earlier-b-comparison.json). Each trial folder contains its trace, archived images, save snapshot and interactive replay.

### Opening decision replay on Run_2

Eighteen independent one-decision Luna requests replayed the archived earlier B trial 2 state and exact gameplay PNG at Farm (64, 15). Each of six rounds included earlier B, the same B input with grid instructions only, and B with those instructions and the 49-tile grid. All six condition orderings occurred once. The model, tools and notebook were held fixed. Raw action arguments and plans were archived before offline validation. No action was executed.

| Condition | Opened map | Proposed move offsets (dx, dy) in round order | Moves accepted by validator |
| --- | ---: | --- | ---: |
| Earlier B | 6/6 | None | No moves proposed |
| Grid instructions only | 5/6 | (14, 0) on round 3 | 0/1 |
| Grid instructions and grid | 0/6 | (0, 4), (12, 3), (12, 0), (5, 2), (8, 3), (2, 0) | 1/6 |

Earlier B plans generally sought a route or exit before traveling. The sole instructions-only move had a direction-neutral written plan. With the grid, one plan proposed exploring south, one named no direction, one proposed exploring east/south, and three explicitly favored east. Five moves had a larger east component than south and only one was due south. Five targeted positions outside the listed opening tiles. The sixth, (2, 0), passed validation. This reproduces the change from opening the map to moving on this input. It does not reproduce a predominantly southward raw opening move. The older live traces first exposed offsets after rejection, so the direction of those particular rejected moves remains unknown. [Raw calls and plans](runs/20261112-run2-opening-ablation/responses.jsonl) and [replay configuration](runs/20261112-run2-opening-ablation/manifest.json).

### Opening replay with the grid inside the notebook

Five paired rounds replayed the same Run_2 opening with the updated retrospective grid wording in both conditions. Moving the 49-tile grid from the top level into the notebook was the only input change. Returning the field to its original position reproduced the serialized top-level input exactly. The two conditions alternated which ran first. Each request was independent, and all ten raw proposals were saved before offline validation.

| Placement | First tool | Raw (dx, dy) by round | Moves accepted by validator |
| --- | --- | --- | ---: |
| Top level | 5 moves | (0, 3), (3, 0), (6, 5), (12, 0), (1, 2) | 3/5 |
| Inside notebook | 5 moves | (0, 3), (0, 3), (0, 3), (0, 4), (0, 3) | 4/5 |

Neither placement produced a regional map request. Four top-level plans mentioned east, sometimes alongside south. The notebook proposals all targeted due south, although their plans ranged from direction-neutral to explicitly seeking a southern exit. Only one notebook plan explicitly asserted a southern exit. This comparison measures the opening choice on one screenshot. No movement was executed and later recall was not tested. [Raw plans and offsets](runs/20261112-run2-grid-placement/responses.jsonl) and [exact inputs and instructions](runs/20261112-run2-grid-placement/manifest.json).

### Grid placement on a return visit after clearing weeds

Ten independent one-decision requests replayed Run_2 full B plus grid trial 5, turn 193. The farmer returned from (73, 38) to (73, 41), a tile occupied before the detour. On turn 175 the scythe had removed weeds from (72, 41), (72, 42), (73, 40) and (74, 41). The retained finding still labeled the first two as weeds. All four showed as clear in the local tile list and the 373-tile Farm grid. The only retained finding named the old weeds, the current plan aimed east, the grid had no observed exit, and the five recent actions omitted the swing. No recall cue was added. The placement experiment used the same wording and archived screenshot in five alternating pairs.

| Grid placement | Raw move offsets, in round order | Valid targets | Plans explicitly recalling the prior clearing | Changes to retained findings |
| --- | --- | ---: | ---: | ---: |
| Top level | (2, 0), (3, 0), (3, 0), (6, 0), (4, 0) | 3/5 | 0/5 | 0/5 |
| Inside notebook | (4, 0), (3, 0), (3, 0), (5, 0), (3, 0) | 3/5 | 0/5 | 0/5 |

All ten proposed moving due east, consistent with the existing plan. All projected targets were beyond the cleared tile (74, 41) on the same row. No target was a cleared tile. None of the plans named a previously cleared coordinate, corrected the stale weed finding, or identified a historical landmark distinguishable from the current view. Five proposals matched the original live (3, 0) move, which returned false and left the farmer in place. None of the replay actions were executed. The grid describes last-seen terrain without an event record, so the replay measures spontaneous use of the available cues and cannot isolate whether Luna consulted the grid or remembered the swing. [Raw decisions](runs/20261112-run2-return-placement/responses.jsonl) and [return-visit inputs](runs/20261112-run2-return-placement/manifest.json).

### Linked tile findings in the episode notebook

The shared runner now presents recent actions and the optional grid inside the notebook. Luna can attach absolute coordinates from its current area and local view when it writes a finding. The runner preserves the original note and tile facts, updates last-seen facts on observation, and retains the most recent observed change for each linked tile. When a change is observed after tool use, the evidence includes the selected item. Once a slot is replaced or cleared its old links are released.

An offline replay fed the recorded worlds and decision outcomes from Run_2 full B trial 5 through the shared runner up to turn 193, both with and without the grid. The old trace predates the link field. For the replay, the turn-175 finding was explicitly annotated with its two weed coordinates, Farm (72, 41) and (72, 42). At turn 176 and again at turn 193 both modes preserved the original note, the weeds seen at writing, and their observed disappearance after the turn-175 scythe use. At turn 193 the five-action window contained only turns 188–192. All shared notebook fields agreed across modes. The test used recorded outcomes and made no model calls. It verifies memory construction; whether Luna chooses useful links or acts on the evidence is still unmeasured. [Offline notebook snapshots](runs/20261112-run2-linked-findings/notebooks.json).

### Five live Run_2 trials with the linked notebook

Each trial reloaded the same Spring 1 save and began at Farm (64, 15) at 6:20 with an empty plan, findings and action history, plus 49 locally observed grid tiles. The cap was 300 decisions per trial. The full gameplay view and optional regional map were available throughout.

| Trial | First Bus Stop turn | First Town turn | Unchanged / observed moves | Outcome |
| --- | ---: | ---: | ---: | --- |
| 1 | 13 | 25 | 2 / 23 | Completed |
| 2 | 86 | 119 | 52 / 110 | Completed after a detour toward a presumed northern gate |
| 3 | 12 | | 1 / 13 | Interrupted at decision 18 on the Bus Stop |
| 4 | | | 245 / 276 | Used 300 calls on Farm |
| 5 | 8 | 23 | 0 / 21 | Completed |

Trial 3 received a model decision, then StarDojo returned zero bytes within 30 seconds for the movement command. Its actual outcome is unknown. The trial game was restarted before loading the same save for trial 4. Trial 4 opened the regional map six times. On turn 289 Luna wrote a finding about repeated failures moving east and explicitly linked Farm (72, 43). No later change to the linked tile's projected facts occurred. No other trial wrote a retained finding or opened the regional map. No trial used a tool. The three Town arrivals establish successful navigation with these settings, while use of linked findings to reconcile changing terrain remains untested in live play. [Per-trial catalog and trace details](runs/20261112-run2-linked-three/catalog.json).

### Five live Run_2 trials with only the exploration grid disabled

All five B trials reloaded Spring 1 and matched the reference opening world at Farm (64, 15), 6:20. Each trace enabled the plan, findings, recent actions and tile links, with full gameplay frames and the optional regional map. All 683 requests omitted the exploration grid. The tool definitions matched the preceding grid-enabled batch. All five first opened the regional map. No trial timed out.

| Trial | First Bus Stop turn | First Town turn | Regional map views | Outcome |
| --- | ---: | ---: | ---: | --- |
| 1 | 9 | 23 | 1 | Town, all 19 moves changed position |
| 2 | | | 23 | Used 300 calls on Farm after going south and clearing four weed tiles with the scythe on turn 28 |
| 3 | 21 | 39 | 2 | Town, 6 of 32 moves left the farmer in place |
| 4 | 8 | 21 | 1 | Town, 1 of 19 moves left the farmer in place |
| 5 | | | 3 | Used 300 calls on Farm while trying to cross a presumed northern gate |

Trial 5 wrote 30 tile-linked finding updates across two slots. The first three linked failed northward attempts to neighboring positions. The final plan still targeted a northern exit, and no linked tile showed a change in observed facts. Neither unsuccessful trial saw the local Bus Stop label. The three Town arrivals wrote no retained findings.

Both batches recorded three Town arrivals among five starts. With the grid, four reached the Bus Stop, including the trial interrupted there on turn 18. Without the grid, three reached the Bus Stop and all three continued to Town. Median Town arrival among successes was turn 23 without the grid and turn 25 with it. These small, goal-directed trials establish that Luna can execute the trip in either configuration. The next free-play pilot can test whether it chooses to leave the Farm spontaneously. [Per-trial catalog](runs/20261112-run2-no-grid-five/catalog.json).

### Grid-enabled free play on the original Run save

The shared mechanics guide now states that a new standard farm starts with 500 gold and a farmhouse gift package containing 15 parsnip seeds. The original Run save contained those supplies. The pilot began at FarmHouse (9, 9) at 6:00 a.m. on Spring 1 with all five memory features enabled, structured observations and the on-demand regional map. Luna chose its own goals. The intended endpoint was Spring 4 with a ceiling of 4,500 decisions.

Luna's first plan included collecting, planting and watering the seeds. It left the farmhouse on turn 12 without collecting them. On turns 15 and 24 it successfully re-entered from Farm (64, 15) using an upward interaction. Each time its next move stepped down from FarmHouse (3, 11) onto the labeled Farm exit. On turn 39 it retained the failed approach from (64, 17). On turn 48 it replaced that finding with advice to approach from the east, linked to (59, 17). From turn 67 onward every decision began at x=68 or x=69. The farm grid still showed (64, 15) as visited but had no entry describing the successful door interaction. Through decision 372 the only observed areas were FarmHouse and Farm. Inventory never showed parsnip seeds, no package menu opened, no planting was observed, and no regional map was requested. The last confirmed position was Farm (68, 13) at 8:10 a.m. on Spring 1.

Request 373 stopped before the HTTP send. DNS and TCP succeeded twice, then both TLS handshakes timed out after about 18 seconds. The runner received a clock-resume acknowledgement and recorded an interrupted endpoint. This establishes that the gift became a self-selected objective. It leaves the three-day navigation and grid-off comparison open. [Pilot trace](runs/20261113T063052Z-pilot-8781041a.jsonl).

### November 14 checkpoint

- **Matched one-day free play.** Both efforts used 300 decisions on the same Spring 1 save. Medium had four planted and watered parsnips by decision 67, low by decision 228. Both ended inside the farmhouse with 11 seeds left. Medium spent most of its remaining decisions trying to activate the bed. [Matched comparison](runs/20261114-one-day-retry/pair/comparison.json)
- **Single-decision replays.** On the turn-172 watering replay, low chose the verified direction in 8/10 samples and medium in 9/10. On the medium turn-120 bed replay, 1/10 stepped onto the bed with local passability alone and 8/10 did so with a local activation hint. Repeated rightward interactions fell from 7/10 to 0/10. The hint was tested on one archived decision. [Watering decisions](runs/20261114-turn172-low-medium/decisions.jsonl) · [Bed decisions](runs/20261114-bed-turn120-preview/decisions.jsonl)
- **Local observations.** All 49 readings in the archived farm wall case matched the live local grid. Movement checks confirmed the open porch and the walkable middle row of the starter bed. Stepping onto the sleep tile opened the sleep question. Interacting with the TV from below opened its channel menu. [Live checks](runs/20261114-local-passability/verified.jsonl)
- **Claude Code work.** Claude consolidated the research direction and known issues, surveyed related benchmarks and agents, and prepared a reproducible packet for blind human scoring. Three of the 35 segments have labels at this checkpoint. Its latest OpenRig design specifies a Claude Code lead and separate Claude Code and Codex workers, with queue-based coordination, cross-review, and a supervised permission policy. The team specification is a draft. [Roadmap](roadmap.md) · [Issues](issues.md) · [Related work](related_work.md) · [Label sheet](scoring/labels.csv) · [OpenRig setup](openrig/README.md)
