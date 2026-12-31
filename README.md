# Stardew Valley free play with a language model

Can a language model choose what to do in Stardew Valley and follow through over several in-game days? This project studies that question with GPT-6 Luna. A Python runner shows the model structured game observations, checks its proposed actions, sends them to a local game and records what happened.

**With farming guidance, the model planted, watered, harvested and shipped parsnips.** Whether it can set and pursue its own goals across the wider game remains open. The experiments cover one model with assistance from the runner. No model was trained.

## Farm results

Early runs ended on the morning of Spring 4, before parsnips could mature. The [farm protocol](roadmap.md#protocol) extended play through Spring 6, restricted movement to the farm and farmhouse, and started each episode with access to 15 gift seeds. The [criterion](roadmap.md#acceptance) was to complete at least four of five episodes without interruption and harvest and ship at least 12 parsnips in each of those episodes.

Selling was a bottleneck. In five counted baseline episodes the model harvested 62 parsnips but shipped only nine. The following series changed the guidance, observations and game controls.

| November 2026 series | Parsnips shipped across five episodes | Episodes meeting the threshold |
| --- | ---: | ---: |
| [Baseline](PROGRESS.md#farm-stage-baseline-from-november-24) | 9 | 0/5 |
| [Harvest and selling guidance, ready-crop labels](PROGRESS.md#first-intervention-results-november-25) | 43 | 2/5 |
| [Growth guidance and crop stages](PROGRESS.md#second-intervention-results-november-26) | 50 reported, 47 on replay | 2/5 reported, 1/5 on replay |
| [Viewport and corrected game controls](PROGRESS.md#viewport-series-results-november-27) | 66 | 4/5 |

The November 26 counts differ because [the replay scorer](self_chosen_play.py) counts items leaving inventory at a labeled shipping bin. In episode 4, three parsnips left inventory on turn 239 without that label. The experiment log counts 12 shipped in that episode and the scorer counts nine. The table excludes an interrupted baseline episode and an [earlier Viewport attempt](PROGRESS.md#viewport-series-first-episode-november-26-and-27) interrupted by a control fault.

On November 27 the five episodes shipped **10, 13, 15, 13 and 15** parsnips. This was the fourth configuration tried. The wider view coincided with changes to tile labels and shipping-bin behavior, so these runs cannot isolate the effect of the view. The model also spent 408 of 409 tool uses on the hoe, seeds or watering can. The [follow-up analysis](PROGRESS.md#what-the-farm-stage-has-and-has-not-shown-audit-of-november-28) explains why this leaves open the question of self-directed play.

## Current work

In [two December episodes](PROGRESS.md#the-second-episode-with-two-aims-with-the-fixes-december-10), the model had two explicit goals, earning money and clearing the farm. It shipped 15 parsnips in each and also cleared ground. The clearing measure counts tool uses, so it cannot establish how tidy the farm became. Work since then has focused on grouping inputs to reduce model calls and handling in-game events. The December 12 grouped-input trial was recorded as interrupted, so its efficiency benefit remains an open question.

See the [experiment log](PROGRESS.md), [known issues](issues.md), [roadmap](roadmap.md) and [related work](related_work.md). The log includes summary tables and failures. Its links into `runs/` refer to local evidence that is excluded from Git.

### Open-weight training research

A separate investigation considered what it would take to train an open-weight model to play Stardew Valley. It examines available gameplay data, training approaches, evaluation design, compute requirements and a proposed first experiment.

The investigation is a feasibility study. No model was trained or evaluated as part of this work.

See the [training research](training_research.md) for the analysis and its limitations.

## How it works

Stardew Valley runs locally with [SMAPI](https://smapi.io/) and a patched build of the [StarDojo mod](https://weihaotan.github.io/StarDojo/docs/index.html). The mod exposes game state and accepts commands over a local TCP socket. One loop in [pilot.py](pilot.py) repeats five steps:

1. **Observe.** Pause the game clock and read the state. The runner reduces it to nearby tiles, inventory, the open menu and status. The inventory comes with `free_slots`, the number of empty slots, because a full inventory blocks harvesting and picking up and the game's own message for it does not reach the runner.
2. **Build the request.** The request holds the current world, a notebook, and any guidance hints that match what is visible. Each request is independent, so the runner includes the notebook in each one. It holds a plan, four findings, the last five action results and an optional map of tiles seen so far.
3. **Decide.** The model must answer with exactly one of eight actions: `move`, `choose_item`, `use`, `interact`, `choose_option`, `open_map`, `close_menu` or `wait`. With `--input-list` a ninth action, `do_in_order`, holds up to four of `move`, `choose_item`, `use` and `interact` in one reply. The runner carries them out in order and checks each against the game just before sending it. It stops the list, and tells the model which inputs were not sent, when an input is refused, a move does not end on its target, a menu opens, the area or the day changes, or a use or interact changes nothing. The runner never corrects an input or chooses one. Each input is recorded as its own action under the reply's turn.
4. **Validate and execute.** The runner observes again and rejects the action if the state changed or the arguments are invalid. Otherwise it sends the command and waits for the game and camera to settle.
5. **Record.** Every request, response, action and observed effect is appended to a JSONL trace under `runs/`.

The model's control is direct but assisted. One `move` can cover up to three tiles per axis by default, or reach any listed tile with `--move-radius view`, and the mod finds the path. The runner turns the farmer before `use` and `interact`, pauses the clock while the model decides, and confirms the sleep question once chosen. With input lists enabled, the model specifies every step in the list. Results from this interface describe the model together with those assists.

### Files

| File | Responsibility |
| --- | --- |
| [pilot.py](pilot.py) | The play loop: observation, request, validation, execution and trace. |
| [farm_episode.py](farm_episode.py) | The farm-stage protocol and the command that checks, preflights and runs one episode of it. |
| [parsnip.py](parsnip.py), [overnight.py](overnight.py) | The game client, plus two scripted checks of the controls that use no model. |
| [baseline.py](baseline.py), [pooled_provider.py](pooled_provider.py) | Model settings, the request body and the provider client. |
| [provider_connection.py](provider_connection.py), [tls_ack.py](tls_ack.py), [tcp_ack.c](tcp_ack.c) | Connection timing diagnostics. |
| [memory_features.py](memory_features.py), [tile_findings.py](tile_findings.py), [exploration_map.py](exploration_map.py) | The notebook switches, tile-linked findings and the map of seen tiles. |
| [stardew_guidance.py](stardew_guidance.py), [config/stardew_valley.yaml](config/stardew_valley.yaml) | Mechanics guidance: always-on text and hints tied to visible tiles or menus. |
| [comparison_runtime.py](comparison_runtime.py) | Game launch, save and settings backup and restore, display and focus checks. |
| [comparison_budget.py](comparison_budget.py), [comparison_metrics.py](comparison_metrics.py) | Spending ledger and trace metrics. The metrics are for the evaluator and never reach the model. |
| [self_chosen_play.py](self_chosen_play.py) | The self-chosen-play measure over finished traces: what follows the farming task each day, how much episodes differ, and whether actions outside the loop did anything. Evaluator only. |
| [observation_comparison.py](observation_comparison.py), [viewport_check.py](viewport_check.py) | Offline request previews and viewport capture checks. |
| [mechanics_check.py](mechanics_check.py) | Live checks of shop, shipping and water mechanics that use no model. |
| [event_check.py](event_check.py) | Scripted scene checks. The earnings adjustment triggers a test event and is excluded from model play. |
| [common.py](common.py) | Shared helpers: the error type, file hashing, evidence files and save fingerprints. |
| [patches/stardojo-observations.patch](patches/stardojo-observations.patch) | The mod changes, described in [STARDOJO_MOD_CHANGES.md](STARDOJO_MOD_CHANGES.md). |

Earlier scripts are available at commit `48e2691`. See the [retired scripts](PROGRESS.md#retired-scripts) for what they tested.

## Offline setup and tests

The following commands target macOS with Python 3.12. Start in the project root. Setup downloads the pinned StarDojo source and Python dependencies. The tests below run without the game, API credentials or paid calls.

```sh
git clone https://github.com/WeihaoTan/StarDojo.git StarDojo
git -C StarDojo checkout f36b55a6be5678692daab14773554b46a31b90a3
git -C StarDojo apply ../patches/stardojo-observations.patch
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install cbor==1.0.0 msgpack==1.1.1 python-dotenv==1.1.1 Pillow==13.0.0 PyYAML==6.0.2 openai==3.19.2 httpx2==2.16.2 httpcore2==2.16.2
python -m unittest -q test_baseline test_pilot test_memory_features test_observation_comparison test_viewport test_event_check
```

This subset covers model requests, action validation, memory, observations and scripted event handling. Two replay tests skip when their archived episodes are absent. Full discovery with `python -m unittest discover -q` also runs checks that require local builds, saved game files and the compiled focus helper. Expect missing-file errors on a fresh checkout.

## Live gameplay requirements

The commands below describe the original research setup. A fresh checkout alone cannot reproduce the recorded episodes.

- The Mac runs a separate copy of Stardew Valley with SMAPI. The farm runner needs a preserved Spring 1 save and local mod builds under `runs/`, plus the compiled [focus helper](#connection-diagnostics) in `.venv/bin/`.
- Applying the patch updates source only. The current patch captures the December 22 naming changes. The farm protocol still checks the December 7 DLL, and the November 27 series used the November 26 build. Building the mod requires installed game assemblies and a helper missing from the pinned upstream checkout. See [mod changes and build history](STARDOJO_MOD_CHANGES.md#source-and-build-history).
- Paid farm episodes read `OPENAI_API_KEY` from the file at [`DEFAULT_ENV`](baseline.py), currently `../minimal_agent/.env` relative to the project root. This is a local setup assumption. Exporting the variable alone does not configure this command. Keep credentials out of Git.

## Running

The game launch commands can change the active save and settings. Back them up first. Agree on a budget before launching the game or making paid calls. Only one run can use the game and save at a time.

**Check the game connection.** Start the game through SMAPI and load a Spring 1 farmhouse morning with menus closed. `python pilot.py --check-start` verifies the connection without calling a model.

**Farm-stage episode.** [farm_episode.py](farm_episode.py) runs the [farm protocol](roadmap.md#protocol) from Spring 1 to the morning of Spring 7 on the farm and in the farmhouse. The defaults are Radius3 observations, medium reasoning effort, a 4,096-token output cap, YAML guidance and at most 7,200 decisions. It launches the game itself, so start with the game closed. It has three subcommands, used in this order.

1. `python farm_episode.py check` is offline and free. It verifies that the pinned mod build is in place and prints the settings. Add `--preflight DIR` to confirm that an earlier preflight still matches the code.
2. `python farm_episode.py preflight runs/NEW_PREFLIGHT` launches the game for about a minute and makes no model call. It saves the opening request, declines the sleep question twice to check that a dismissed dialogue is reported correctly, walks to the east edge of the farm, requires the exits to BusStop to be refused, re-enters the farmhouse and restores the profile and save.
3. `python farm_episode.py run runs/NEW_EPISODE --preflight runs/NEW_PREFLIGHT --ceiling-usd X` plays one paid episode using `OPENAI_API_KEY`. The ceiling has no default. For a later episode under the same approved ceiling, add `--carry-in runs/PREVIOUS_EPISODE/result.json` so that earlier spending counts against it.

All three subcommands take `--mode` and the memory flags listed under [Memory switches](#memory-switches) below. With no memory flag the episode uses the recorded setting, which has the exploration grid on. The memory settings are part of the protocol a preflight saves, so a run needs a preflight made with the same flags, and `check` lists the memory that is on.

All three also take `--move-radius`, which is a whole number of tiles per axis or the word `view`. The default is 3, the limit of every episode before December 7, 2026. With `view` a move can target any listed tile, so under Viewport the reach is what is on screen. The limit is stated in the instructions and recorded in the protocol and in the trace's start event, so a run needs a preflight made with the same value.

All three also take `--reasoning-effort` (`low`, `medium` or `high`, default `medium`, the effort used in the November farm series) and `--reasoning-summary` (`auto`, `concise` or `detailed`, off by default). With a summary setting, the request asks the provider for a summary of the model's reasoning, and each summary is saved in the trace's `response` event. The model is never shown it. A summary is the provider's account of the reasoning, not the reasoning itself. Both settings are recorded in the protocol, so a run needs a preflight made with the same values.

All three also take `--objective`, which names the sentence of the objective that says what the farm is for. `recorded` is the default and uses the sentence introduced on November 25, “The farm earns money by selling what it grows.” `money_and_order` states two aims, earning money and a farm that is cleared, neat and organized. `none` leaves the sentence out. The sentences are in the `farm_aims` key of [config/stardew_valley.yaml](config/stardew_valley.yaml). The choice is recorded in the protocol as `farm_aim`, so a run needs a preflight made with the same value.

All three take `--input-list`, which offers `do_in_order` (see step 3 above). It is off by default, as in every episode through December 10, 2026. It was added on December 11 because 61% of the calls in the two episodes with two aims were a move or an item selection made directly before a tool use. It is recorded in the protocol as `input_list`, so a run needs a preflight made with the same value. The December 12 trial recorded a `KeyError`. Commit `99616f7` fixed a problem summarizing actions in a list.

A paid run refuses to start unless the preflight passed under exactly the current code, guidance, save and mod build. Any change to a source file therefore needs a new preflight. The run also refuses an output directory that already exists. It writes `episode.jsonl`, `metrics.json` and `result.json`, including when it is interrupted. The game must stay in the foreground on the built-in display for the whole episode, which can last up to 9.5 hours.

**Free play with the early defaults.** `python pilot.py --env-file /path/to/.env` starts a paid episode against a game that is already running. Use `--max-calls N` for a lower ceiling and Ctrl-C to interrupt. This command uses Legacy observations, low reasoning effort, a 512-token output cap and the built-in mechanics guide. It is kept for compatibility. The results from November 18 to 20 were driven by one-off operator scripts kept beside their runs, which depend on the earlier code at commit `48e2691`.

**Live checks without a model.** With the game closed, `python mechanics_check.py runs/NEW_CHECK` backs up the profile and save, launches the reviewed mod build, checks shop, shipping and water mechanics, and restores the original files. `python parsnip.py` and `python overnight.py` check planting, watering and sleeping against a game that is already running.

**Preview requests offline.** `python observation_comparison.py preview runs/NEW_PREVIEW` writes the requests that Radius3 and Viewport would send for archived scenes, without contacting the game or the provider. `python comparison_runtime.py prepare runs/NEW_PREFLIGHT --reviewed-preview runs/NEW_PREVIEW` then launches the game and checks startup, the opening request, a move and an interaction in each mode, with no model call.

**Inspect a run.** `python exploration_map.py runs/TRACE.jsonl out.html` builds a viewer that replays what the model observed. `python self_chosen_play.py --condition NAME runs/EPISODE_1 runs/EPISODE_2` prints the self-chosen-play measure for a series, and `--series` adds clearing, shipped items, crops lost to weeds and bedtimes for each episode. `python viewport_check.py capture runs/NEW_CAPTURE` saves a paused frame with a tile overlay, and `render` rebuilds the overlay offline.

### Observation modes

`--observation-mode` selects what the model sees of the ground around it.

| Mode | Coverage | Notes |
| --- | --- | --- |
| `legacy` | Three tiles in each direction | The CLI default, kept for compatibility. Retired from new experiments. |
| `radius3` | Three tiles in each direction | Adds player and camera geometry, coverage and exit information. |
| `viewport` | Every ground tile in the camera rectangle | In the November farm series, mean estimated cost per episode was $0.76 with Viewport and $0.29 in the preceding Radius3 series. Other settings also changed. |

`radius3` and `viewport` need the rebuilt mod. In both, the runner waits for 300 ms of unchanged player and camera geometry after a move, an interaction or a closed menu, within a two-second limit. A timeout stops the run. Keep the game in the foreground. The farm runner stops the episode if its focus check fails. The validated display is 100% zoom, 100% UI scale and a 2056×1329 framebuffer.

### Memory switches

`pilot.py` accepts these flag pairs. Each run records the effective values under `memory_features` in the trace's start event.

| Flags | Controls | Default |
| --- | --- | --- |
| `--current-plan` / `--no-current-plan` | Read and write a persistent plan | On |
| `--findings` / `--no-findings` | Read and write retained finding slots | On |
| `--recent-actions` / `--no-recent-actions` | Receive the last five action results, including rejections | On |
| `--exploration-grid` / `--no-exploration-grid` | Receive the accumulated map of seen tiles for the current area | Off |
| `--tile-links` / `--no-tile-links` | Attach observed tiles and their later changes to findings | On when findings are enabled |
| `--steps` / `--no-steps` | Keep a list of steps apart from the plan. A step can be added or closed, not reworded | Off |
| `--step-log` / `--no-step-log` | Receive the runner's record of the last 100 actions, in place of the last five results | Off |
| `--observed-facts` / `--no-observed-facts` | Receive the runner's count for each day of what changed after the model's actions. Items are counted as `entered_inventory` and `left_inventory` (named `gained` and `lost` before December 10, 2026) | Off |
| `--close-facts` / `--no-close-facts` | Show on each closed step the runner's count of what changed while it was open | Off |
| `--plan-interval` / `--no-plan-interval` | Let the plan be replaced only on a day's first turn or 25 turns after it was last replaced | Off |

Disabling findings also disables their tile links. The step list needs the plan to be enabled, and close facts need the step list. The step log needs `--no-recent-actions`, because it takes that field's place. The step list, the step log and the observed facts were used in five episodes on December 3. Close facts have been used only in replays. The plan interval needs the plan to be enabled and was used in five episodes on December 4. Each disabled field is omitted from model inputs and its writing controls are removed.

## Traces

Each episode writes one JSONL trace under `runs/`. For an interrupted episode, read the `interruption` events before the final `end` summary. Transport failures record the service, operation, stage, time, elapsed seconds and timeout. The runner records the proposed action and decoded arguments on rejection when it can recover them. Earlier traces may omit these fields. Raw model output is not stored.

## Connection diagnostics

Free-play runs share one provider client across decisions. A new TLS handshake writes a `connection_attempt` event and a reused connection writes `connection_reused`. One fresh attempt is allowed after a DNS, TCP or TLS failure, because nothing has been sent yet. A failure after sending ends the run with the command outcome unresolved.

Two macOS helpers support these checks. Build the ACK observer with `clang -O2 -dynamiclib tcp_ack.c -o .venv/lib/sdv_tcp_ack.dylib`. Build the foreground observer with `swiftc -swift-version 6 focus_audit.swift -o .venv/bin/focus_audit`. The game launch code in `comparison_runtime.py` requires the foreground observer.

## License

The original code and documentation in this repository are available under the [MIT License](LICENSE).

### Third-party license: StarDojo

The [observation patch](patches/stardojo-observations.patch) contains code from [StarDojo](https://github.com/WeihaoTan/StarDojo). The following notice applies to the StarDojo portions.

```text
MIT License

Copyright (c) 2025 Weihao Tan

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
