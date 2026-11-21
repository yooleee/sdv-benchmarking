# Stardew Valley benchmark roadmap

The research question is what a pretrained model chooses to do in Stardew Valley over a fixed stretch of game time, how well it carries out those choices, and how training might change its play. In free play the model chooses its own goals. Navigation trials and probe tasks give it a destination so a specific difficulty can be studied.

Known problems in the current harness are listed in [issues.md](issues.md). Results are in [PROGRESS.md](PROGRESS.md), setup in [README.md](README.md), and other Stardew agent projects and papers in [related_work.md](related_work.md).

## Direction

The first aim is one model playing reliably at a basic level: a free-play episode from a fresh Spring 1 morning to the first playable Spring 4 morning, with every action traced. Both arms of the November 18 Legacy guidance pair reached Spring 4, in 357 and 460 decisions ([PROGRESS.md](PROGRESS.md#november-1819-mechanics-guidance-and-legacy-pair)). Several early long pilots ended on connection failures: `850bcbff` on a request timeout at call 1,436, `69b4180a` on a connection timeout at call 1,484 on Spring 2, and `57e80d40`, `8781041a` and `1618446c` on TLS timeouts ([issues.md](issues.md#connections-and-run-control), [PROGRESS.md](PROGRESS.md#pilot-results)).

Further out, the project could become a benchmark where any model is plugged in and scored on how reliably and how well it plays when it chooses its own goals. One idea is to report two categories: the base model, and the base model after one fixed training recipe applied identically to every model. The recipe would fix the algorithm, reward, budget, hyperparameter rule, seeds and held-out evaluation saves in advance, as Orak did for fine-tuning ([related work](related_work.md#reinforcement-learning-and-training)). "The same training" needs care: a fixed hyperparameter setting can suit one model and not another, and rankings can differ between equal episodes, equal steps and equal compute. Only open-weight models could enter the second category, so if the first model will also be trained, it needs open weights. Training is separate from the benchmark and comes after one model plays reliably.

## Principles

- **Make live execution observable across displays.** The intended setup keeps Codex progress visible on one screen while gameplay runs on the other. The current fixed comparison setup keeps the game on the laptop and permits passive viewing of Codex on the external display. Interacting with another application during measured gameplay requires separately validated background operation.
- **The evaluator stays out of the model's inputs.** Route distances, collision snapshots and scores are for analysis only.
- **Reward execution, not outcomes.** A reward based on money or crops would teach the model what to want and end free play. A training reward would judge whether the model carried out what it chose. Outcome measures appear only in evaluation.
- **The action interface defines what is measured.** Primitive actions measure the model's own control. Macro tools and controllers measure the model together with the controller. Every result states which one it belongs to.
- **Move toward player-available controls.** The intended direction is for the model to act and pause only through mechanisms available to a human player, such as inventory, chest and shop menus. The current harness pauses during inference independently of the model's chosen action. Removing that assistance is a separate future change, not part of the current observation comparison or hang investigation. Diagnostic fixture warps remain evaluator-only.
- **Claims are checked against observed effects.** A note in the model's memory records intent. Inventory, tile, location and day changes establish what happened.
- **Change one thing at a time.** When a comparison changes several things at once, say so and treat the result as descriptive.

## Open questions

These are ideas worth testing, with the evidence that prompted them. None is a commitment.

### Does reasoning effort matter?

The early runners used `reasoning.effort` set to `low` with a 512-token output cap. In pilot `1618446c`, 1,684 of 1,743 responses used zero reasoning tokens. Later effort comparisons are recorded in the [November 14 checkpoint](PROGRESS.md#november-14-checkpoint). The completed observation-mode comparison used medium effort and a 4,096-token cap in all three arms. The replay discussion below records the earlier motivation, not the current settings of every runner.

The clearest example is turn 172 of `runs/20261113T070530Z-pilot-1618446c.jsonl` (line 679). The farmer stood at Farm (67, 17) holding the watering can, with the plan "Water remaining planted parsnip at [67,18]", one tile down. Luna chose `use(up)`, toward the farmhouse, and repeated it eight more times. At turns 141 and 143 it had correctly used `down` from the same tile to till and plant that crop, and across the run 15 of 17 soil-changing tool uses hit the commanded tile, so the harness maps directions correctly. Replays under `runs/20261113-turn172-*` held the decision fixed and added one change at a time, ten requests each:

| Replay directory suffix | Change | `use(down)` |
| --- | --- | ---: |
| `-ten` | The grid distinguishes dry and watered crops | 0/10 (10 `up`) |
| `-ten-no-recent-actions` | Adds removal of the five-action history | 0/10 (10 `up`) |
| `…-y-axis` | Adds "From (x, y), up targets (x, y−1) and down targets (x, y+1)." | 0/10 (7 `up`, 3 `left`) |
| `…-facing-left` | Adds observed facing set to `left` | 0/10 (10 `up`) |
| `…-use-down-first` | Direction choices ordered down, up, right, left | 2/10 (6 reselected the can, 1 `left`, 1 `up`) |
| `…-use-left-first` | Direction choices ordered left, up, right, down | 2/10 (6 `left`, 2 `up`) |
| `…-use-right-first` | Direction choices ordered right, up, down, left | 0/10 (10 `up`) |

The first four rows are cumulative, and the ordering rows each build on the facing-left row. The first row already used newer crop markers that the live run did not have, so the exact live input was sampled only once. The results argue against axis confusion, copied recent actions or facing direction as the sole cause, and are consistent with acting without deliberation.

A possible test, using about 20 model calls and no game: replay the exact live request at line 679, ten times at `low` and ten at `medium`, with `max_output_tokens` at 4,096 in both arms (low effort never exceeded 349 output tokens). Count the share of `use(down)`, and check that medium responses report nonzero reasoning tokens. Medium at 5/10 or better against low at 1/10 or worse would support effort as a lever (two-sided Fisher p about 0.03). Medium at 2/10 or worse would point instead to the missing target feedback in [issues.md](issues.md#observations-and-feedback). Build the requests from the trace rather than the changing runner code.

The ordering rows raise a second question: listing `left` first produced 6/10 `left`, while listing `right` first changed nothing. Whether the order of choices in the schema biases the model would need replays on several decisions.

### Does low effort inflate the number of decisions?

In the newest pilot Luna made 430 decisions between 6:00 and 9:00 a.m. on Spring 1. The clock is paused during inference (`paused_turn` in [pilot.py](pilot.py)), so game time advances only while actions run. A high count per game hour therefore means many actions that take little game time: moves that leave the farmer in place, single-tile steps, rejected actions and repeated tool uses. In the 8 p.m. hour, 78 of 144 moves left the farmer in place. If effort matters, a live comparison could report decisions per game hour, unchanged moves, rejections and runs of identical actions at each level. Medium effort adds latency per call, which lengthens runs and their exposure to the TLS failures.

### Would wider perception help?

Radius3 and Viewport are now implemented and each has one completed 300-call free-play comparison against Legacy. Both expose versioned player/camera guidance, coverage and exit information while keeping movement limited to three tiles per axis. Viewport exposes structured ground information across the camera rectangle, including partially visible tiles and tiles beneath sprites or the HUD. It is not a screenshot-only observation. Viewport reached five locations and had fewer moves with no displacement, but repeated routes between areas and did not complete its intended visit to Pierre's. Radius3 reached Spring 2. These findings support further testing, not a final observation policy. See the [results and limitations](PROGRESS.md#november-18-observation-comparison).

The agreed next sequence is:

1. Establish the new YAML guidance using the observed mechanics, furniture activation and route-selection failures. Done for mechanics supported by live checks: categories, counters, shipping, water, clock and move limit, plus explicit action feedback in both arms. A Legacy YAML-versus-control pair and single-decision replays describe its effects ([PROGRESS.md](PROGRESS.md#november-1819-mechanics-guidance-and-legacy-pair)). Route selection between areas is not addressed by the guidance.
2. Freeze that same guidance for a Radius3-versus-Viewport comparison. Review offline requests and expected cost before authorizing paid runs. Hold the model, effort, save, memory settings, call budget, 100% zoom, 100% UI scale and fixed window setup constant. Measure navigation and chosen-goal completion separately from mechanics errors, repetition and cost.
3. Use that evidence to decide the observation policy. Radius3 as a default with optional Viewport remains a hypothesis, not an adopted design. Viewport remains a strong candidate for the project's aim of competent free play, even though it costs more per decision.
4. Consider larger radii afterward as a separate coverage experiment with guidance held fixed. Arbitrary radius values are not currently implemented or approved for paid testing.

Legacy is retired from forthcoming experiments. Preserve its results and compatibility implementation as the historical baseline. The CLI still defaults to `legacy`, so future runs must select their mode explicitly. Neither a default change nor automatic mode switching has been implemented.

### Would model-chosen waypoints help?

Moves that leave the farmer in place are common in every long trace. A controller could walk toward a tile or landmark the model chooses and report arrival or the obstruction. That would measure the model together with a controller, so results would belong to an assisted category and should be compared with unaided play on the same observations and call budget. How far the controller may walk per call is open. Model decisions and controller movement should be reported separately.

### Do the navigation memory features help?

The plan, findings, action history, persistent exploration grid and linked findings are implemented and available as switches ([README.md](README.md#memory-switches)). On `Run_2`, Town arrivals per five starts were 0/5 with the cropped-view grid, 1/5 with full B plus grid, 3/5 with the linked notebook and 3/5 with the linked notebook without the grid ([PROGRESS.md](PROGRESS.md#five-live-run_2-trials-with-only-the-exploration-grid-disabled)). On the original save, condition B without these features reached Town 5/5. Single-decision replays showed that the grid changed Luna's opening choice from opening the map to moving. No feature is established as helping or hurting. A finer measure than arrival, such as an execution score, would make this testable.

### Can execution be scored automatically?

Execution would be judged against the model's own stated intent. Circling is bad when the intent is to reach Town and can be fine when the intent is to explore, but exploration has its own test: new information. Three layers are sketched:

- **Independent of intent:** rejected actions, moves that leave the farmer in place, tool uses with no effect, repeating an action that just failed, and shuttling between two areas. Penalties stay small, because a few are legitimate, such as checking an empty mailbox.
- **Conditioned on intent:** arrival for "go to", new tiles or exits for "explore", the item in the inventory for "collect", the named tile changing for "till, plant or water", and consistent money and inventory changes for trades. Information gain is what separates exploring from circling.
- **Over time:** intents completed or abandoned, and whether notebook claims match observed effects. Earlier pilots recorded a planting claim with no seed or crop observed, and called mixed seed 474 a parsnip.

A prototype exists. [execution_signals.py](execution_signals.py) computes the first layer plus information gain and navigation progress from traces. [scoring/build_packet.py](scoring/build_packet.py) builds a blind labelling packet so the signals can be compared with human judgment. Labels from the current traces mix model failures with harness failures (see [issues.md](issues.md)), so real validation should use traces from a fixed harness. The current segments serve as a trial of the labelling method. Three trial labels showed that the packet needs to say what the model could see, that judging should be of the actions and not the plan, and that a bad stretch can have a harness cause, a model cause or both. The packet and label sheet now carry all three.

If the score were later used as a training reward, it would need guards against gaming: weighting intents by difficulty, counting exploration only through new information, requiring intents to precede the actions, making intent changes costly, and scoring only observed state. Labels would also need refreshing during training, because a trained policy finds a reward's weak spots, and signals revised after a validation should be re-checked on labels not used for the revision. Training a reward model from labels, as in RLHF, would be a separate and larger project. Declaring intents in a small fixed vocabulary, with an "other" option, would make the second layer checkable exactly.

### Further out

- **Run-to-run variance.** Only single episodes exist per configuration. Between `8781041a` and `1618446c`, Luna collected the gift seeds only in the second, which one run each cannot attribute to the prompt change between them.
- **Reviewing self-chosen goals.** For a completed episode, a per-day account of the goals stated, plan changes and which goals were achieved according to observed state, noting whether the model refilled an empty can, found its way home from an unfamiliar position and reused something learned on an earlier day.
- **Evaluation-only outcome measures.** Money, crops, items, relationships and milestones, assessed in the ways the literature suggests: milestone progression as in BALROG, judged evaluation as in MCU, and long-run consistency as in Vending-Bench ([related work](related_work.md#open-ended-and-self-directed-agents)). None would enter a training reward. The existing route-distance score is evaluator-only, covers a limited corridor, and is undefined when the model clears debris or takes an unscored route.
- **A model adapter and a second model.** The model call is written for one provider's Responses API (`request_action` in [baseline.py](baseline.py)). A benchmark would need one interface and a decision on whether reasoning effort belongs to the model or the protocol. A frozen spec would then fix the saves, horizon, observation and action interface, memory features, budget, scoring and number of episodes, all of which are currently variables under study.
- **Probe tasks.** Short assigned tasks such as watering a named crop, refilling an empty can or returning home before night could explain a low free-play score.
- **Throughput.** One game day takes about an hour of real time. Evaluation across several models, or any training, would need parallel game instances, which StarDojo supports on Linux. Five models with ten three-day episodes each would take about 150 hours on one instance.
- **Training.** No public Stardew project or paper reports RL results ([related work](related_work.md#reinforcement-learning-and-training)). GPT-6 Luna is API-only, and provider fine-tuning runs the provider's own algorithm. Options include fine-tuning on well-executed trace segments (unfiltered traces would also teach the failures), RL on short tasks with an execution reward evaluated in full free play on held-out saves (task rewards, arrival or progress rewards for navigation, and RLHF are alternatives), and non-model policies (rules, decision trees, evolutionary search) used alone or as controllers. Any controller-assisted result should be compared with unaided play, and any model trained on controller demonstrations should be evaluated with the controller removed. The untrained free-play baseline should be preserved before any incentive is introduced.
- **Image and timing overhead.** The scripted comparison measured screenshot overhead under a fixed pause ([PROGRESS.md](PROGRESS.md#screenshot-overhead-on-spring-2)). A real pilot could report image capture and transfer time separately from decision time.
- **Live monitoring.** A read-only monitor that correlates the trace with the StarDojo and SMAPI logs could explain an interruption as it happens.

## Running comparisons

**Navigation trials.** Reload the same Spring 1 save for each repetition and start outdoors at Farm (64, 15), 6:20 a.m., with an empty notebook and history. Keep GPT-6 Luna, the 300-call ceiling, the mechanics guide, the notebook, the gameplay image on every decision and the on-demand map, and change only the feature under test. Reset any exploration map and waypoint state, and keep results separate by save. Scripted checks verify controls and instrumentation, while capability trials require Luna to choose the actions. Score confirmed Town arrival, and record turns to first Bus Stop sight and entry, exits into other areas and moves that leave the farmer in place. The distance evaluator covers only the Bus Stop corridor, so distance from Backwoods is unknown. Preserve interrupted attempts and mark their replacements. When several features are tested together, keep each feature's individual result as a reference. Five trials per condition on `Run_2` match its baseline, and the original `Run` save gives a second debris layout. ([navigation_trial.py](navigation_trial.py), [navigation_score.py](navigation_score.py))

**Free play.** Start on a fresh Spring 1 morning in the farmhouse and run until the first playable Spring 4 morning. Keep the mechanics guide descriptive and leave goals, including whether to visit Town, to the model. A successful assigned trip to Town answers a different question from a spontaneous decision to go there. ([pilot.py](pilot.py))

**Every run.** No model calls or game sessions without an approved budget. The single game instance and save are shared, so only one run may use them at a time.

**Reading results.** Batches of five cannot separate conditions. On `Run_2`, one Town arrival in five against three in five gives a two-sided Fisher exact p of about 0.52, so report such comparisons descriptively. The change from full B plus grid (1/5) to the linked notebook (3/5) altered three things at once: tile links, recent actions inside the notebook, and grid wording. Only the linked notebook with and without the grid changed a single feature.
