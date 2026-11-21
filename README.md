# Stardew Valley free-play benchmark

This project studies what a language model chooses to do in Stardew Valley when given a time horizon and ordinary game controls. The current pilot gives GPT-6 Luna three in-game days, from Spring 1 to the morning of Spring 4. Luna chooses its own goals. The runner records its actions, notes, and observed effects. Fine-tuning and reward-based training are future research questions.

## How it works

Stardew Valley runs locally with SMAPI and the StarDojo mod. The Python pilot reads structured game state from StarDojo on localhost, pauses the game clock for one model decision, then resumes, validates the action, executes it, and observes the result. Most turns use text. If Luna opens the world map, its next turn also includes an image with the player marker.

| Entry point | Purpose |
| --- | --- |
| [pilot.py](pilot.py) | Free play, with a 4,500-call ceiling and a calendar stop on Spring 4. |
| [baseline.py](baseline.py) | A separate 12-call task to plant and water one parsnip. |
| [parsnip.py](parsnip.py), [overnight.py](overnight.py) | Scripted planting and overnight control checks. |
| [water_check.py](water_check.py) | Verify the water counter, refilling, and watering a crop. |
| [navigation_trial.py](navigation_trial.py) | Run four Luna-controlled trials to reach Pelican Town, with and without a current gameplay image. |
| [navigation_score.py](navigation_score.py) | Capture a collision snapshot, walk a reference route to town, or score an existing pilot trace offline. |
| [observation_comparison.py](observation_comparison.py) | Prepare offline Legacy, Radius3 and Viewport request previews and frozen comparison inputs. |
| [comparison_runtime.py](comparison_runtime.py) | Supply native preflight checks and bounded paid-run functions to the comparison operator. |
| [action_review.py](action_review.py) | Build provisional historical action judgments offline and import separate human corrections. See the [stage-1 collection and review instructions](PROGRESS.md#november-20-historical-action-collection-stage-1). |

## Local setup

The current setup uses macOS, Python 3.12, and a separate Stardew Valley installation. Install [SMAPI](https://smapi.io/) and the [StarDojo mod](https://weihaotan.github.io/StarDojo/docs/index.html) into the game. The Python client imports its control methods from a sibling checkout inside this project. For a fresh checkout, run these commands from the project root:

```sh
git clone https://github.com/WeihaoTan/StarDojo.git StarDojo
git -C StarDojo checkout f36b55a6be5678692daab14773554b46a31b90a3
git -C StarDojo apply ../patches/stardojo-observations.patch
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install cbor==1.0.0 msgpack==1.1.1 python-dotenv==1.1.1 Pillow==13.0.0 PyYAML==6.0.2 openai==3.19.2 httpx2==2.16.2 httpcore2==2.16.2
python -m unittest discover -q
```

The [local mod patch](patches/stardojo-observations.patch) adds local tile passability, the live water counter, on-demand map and gameplay images, routine screenshot toggle, frame timing probe and a separate navigation snapshot for the evaluator. It also makes `interact` reply `shipped` or `nothing_selected_to_ship` at the shipping bin, and reports exceptions caught during action invocation as `error:<action>:<type>`. Readiness or transport failures can still prevent a reply. The pilot passes non-default replies to the model as `action_result`. The game must load a DLL built from the patched source to expose those features. The tested local build used the game’s installed assemblies and a helper bundled in the released StarDojo DLL but missing from the upstream source checkout. Applying the patch alone updates source only.

For structured-state pilots, pass `--no-routine-screenshots` when launching the patched game through SMAPI. The default is on. The map action requests its own PNG in either mode. The standalone screenshot benchmark and map-check scripts were retired on November 18, 2026. The [historical timing and map results](PROGRESS.md#screenshot-overhead-on-spring-2) and raw evidence under `runs/20261111T213408Z-screenshots/` remain preserved. The retired scripts remain available in Git history.

The experimental `--observation-mode viewport` pilot option includes ground tiles intersecting the camera rectangle. `--observation-mode radius3` uses the same versioned protocol with the smaller control area. Both require a rebuilt mod. The CLI default remains `legacy` for compatibility, but Legacy is retired from forthcoming experiments. Select Radius3 or Viewport explicitly for those experiments. No replacement default or automatic switching policy has been chosen. Camera coverage includes partially visible tiles and ground beneath sprites or the HUD, so it is not a pixel-only perception model. Movement remains limited to offsets of three tiles per axis. Menus provide no fresh ground tiles, and transitions must finish before another observation can be used.

After movement, interaction and menu closing, both versioned modes wait for 300 ms of unchanged sampled player/camera geometry before returning the action result. This adds unpaused game time and allows the game's normal camera easing to finish. The settling budget is two seconds after action readiness, with existing transport timeouts handled separately. A timeout stops the run instead of accepting an unsettled result. Settling diagnostics are recorded in the trace, outside model-facing action history. Keep the game in the foreground when pause-on-focus-loss is enabled, since frozen geometry cannot establish that camera easing has finished. The current validated display baseline is 100% world zoom, 100% UI scale, and a 2056×1329 framebuffer. The standalone pilot does not force these settings. The comparison operator stages the display preferences, verifies the live geometry, and restores the original profile files afterward.

The current comparison build is `runs/20261120-seated-build/seated.dll`. The cumulative differences from pinned upstream are documented in [STARDOJO_MOD_CHANGES.md](STARDOJO_MOD_CHANGES.md). It retains the verified directional targeting fix and adds native dialogue dismissal. `close_menu` reveals or advances ordinary dialogue one native input at a time, so text may require another call before the menu closes. Questions use native Escape semantics, including game-defined cancellation responses and event restrictions. Non-dialogue menu handling is unchanged. Live checks verified restored movement and clock progression after the locked-door dialogue, multi-page object/NPC callbacks, chest/map/shop behavior, sleep cancellation and explicit overnight progression at 100% zoom/UI scale. Historical DLLs and results remain preserved. The [unsent previews](runs/20261120-seated-observation-preview/preview.json) and [both live preflight arms](runs/20261120-seated-live-preflight/result.json) have been refreshed for this DLL, retaining the 400-request cap. All 18 preview request bodies are unchanged. Both live openings match the previous requests apart from capture IDs, and laptop placement, startup, map delivery, movement, interaction settling and profile restoration passed with zero model calls. The authorized Radius3 repeat stopped at 304 responses after a chair interaction caused a fresh-state guard mismatch. It planted and watered 15 parsnips, then repeatedly searched for the already-used seed gift. The runner now waits for settled player/camera geometry after interactions. Both observation modes passed sitting, standing by interaction, moving away and time recovery, and the dialogue/menu regressions passed. A subsequent mod fix now performs native standing before pathfinding toward the original destination. Both modes passed direct seated movement, standing-only destinations, blocked-target recovery and time progression. The full dialogue/menu regression also passed on this DLL. The subsequent Radius3 retry completed all 400 requests without interruption, reached Town on Spring 2, and planted 15 parsnips with 30 watering changes across two days. It still repeated a seed search and failed to find the beach despite map observations. Radius3 cost $0.225913235. The separately authorized Viewport run completed at Spring 4 after 367 responses without interruption, also planting 15 crops and recording 30 watering changes. It stayed within Farm/FarmHouse, repeated the consumed-seed search, and had 12 rejected actions, mostly invalid notebook tile links. Viewport cost $0.703952455, with a first-300 cost about four times Radius3. This single pair does not demonstrate a benefit from the premium or establish a firm mode ranking. No further paid run is active. The [latest session ledger](runs/20261120-seated-paid-viewport/session.json) retains $7.311347020 under the shared $10 ceiling. See the [completed comparison](PROGRESS.md#november-20-seated-build-viewport-result-and-comparison). See the [latest fix and verification](PROGRESS.md#november-20-native-standing-before-movement) and [interrupted paid result](PROGRESS.md#november-19-dialogue-build-radius3-repeat-400-request-cap).

The completed 300-call observation comparison and its cost estimates are in [PROGRESS.md](PROGRESS.md#november-18-observation-comparison). The revised [YAML configuration](config/stardew_valley.yaml) and its Legacy pair results are in [PROGRESS.md](PROGRESS.md#november-1819-mechanics-guidance-and-legacy-pair). The observation-comparison tools now select Radius3 and Viewport with the same frozen YAML and the selected verified DLL. Run `python observation_comparison.py preview runs/NEW_PREVIEW` to generate unsent requests, readable differences and artifact fingerprints. Local hints are matched against each mode's own tiles or menu. Archived and synthetic scenes are labeled and do not verify a new-build live opening. Run `python comparison_runtime.py prepare runs/NEW_PREFLIGHT --reviewed-preview runs/NEW_PREVIEW` for no-model preflight. It rejects changed protocol, YAML, DLL or native-helper inputs. The lifecycle selects the built-in laptop display, verifies native window placement, waits for SMAPI readiness and a v3 handshake, then loads the preserved save. Each startup focus checkpoint allows at most three activation attempts, spaced at least five seconds apart, within a 120-second allowance. Later attempts require a visible game window. If needed, click the laptop game window during that allowance. It must remain foreground for five continuous seconds with a visible window. Startup logs include the foreground application’s process and bundle identifiers, without window titles or document contents. Failure stops the owned game and restores the profile. Opening/map requests, a settled adjacent move and empty-floor interaction are checked in each mode. Startup focus recovery is separate from the strict audit during a measured arm. Paid execution is disabled in this protocol. Review the previews, bounded hang investigation, live checks and revised cost estimate before authorizing paid runs, as described in the [roadmap](roadmap.md#would-wider-perception-help).

To inspect this geometry without model calls, run `python viewport_check.py capture runs/NEW_CAPTURE` with a save loaded. It pauses the game, pairs unchanged state across a draw with the final composed frame, and writes the original PNG, a labeled tile overlay, raw and projected observations, and a coverage report. It resumes on completion or failure. `--keep-paused` retains a successful pause for a separate native-window comparison. Use `python viewport_check.py render runs/NEW_CAPTURE` to validate the saved pair and rebuild its overlay offline. Integrity checks do not establish visual alignment automatically. The overlay still needs inspection against the image, and native-window correspondence needs a separate check.

Start the game through SMAPI and load a Spring 1 farmhouse morning with menus closed. With the environment activated, `python pilot.py --check-start` verifies the game connection without calling a model. To start a paid episode, use `python pilot.py --env-file /path/to/.env` with an `OPENAI_API_KEY`. Use `--max-calls N` for a lower ceiling and Ctrl-C to interrupt. The pilot attempts to resume the clock on interruption.

For the Legacy YAML-versus-control guidance pair, run `python prompt_comparison.py preview runs/NEW_PAIR` with the November 14 archives present. This writes the paired example requests and a readable prompt diff, not the forthcoming Radius3-versus-Viewport comparison. The live command (`python prompt_comparison.py run --help`) runs one leg at a time from the title screen, YAML first and control second, stopping each leg after 850 decisions or on Spring 4. Restore the preserved Spring 1 main save and SaveGameInfo into the game's working slot before each leg. Both legs verify those files before loading the slot. `runs/20261118-legacy-pair/save_slot.py` shows the backup, install and restore steps used on November 18.

To check shop, shipping and water mechanics without model calls, close the game and run `python mechanics_check.py runs/NEW_CHECK`. It backs up the profile and save, launches the reviewed isolated mod build (or `--mods` and `--build` for another), positions fixtures with debug warps, and restores the original files afterwards.

Each episode writes a JSONL trace under the local `runs/` directory. For an interrupted episode, inspect the `interruption` events before the final `end` summary. Transport failures include the service, operation, stage, UTC timestamp, elapsed seconds and timeout setting. StarDojo failures also include reply bytes received and command outcome. The [progress report](PROGRESS.md) records the first pilot findings and the screenshot comparison. Open questions are in the [roadmap](roadmap.md), and known problems in [issues.md](issues.md).

## Navigation and connection diagnostics

With a save loaded, run `python navigation_score.py snapshot runs/reference.json` to capture the reference geometry without moving the farmer. To verify the route in-game, start in the farmhouse or on the farm with menus closed and run `python navigation_score.py walk`. This writes a snapshot and a log of commanded and observed steps. Score a pilot trace with `python navigation_score.py score runs/reference.json runs/PILOT.jsonl`. Each output line gives the change in remaining tile steps for one dispatched, observed move. Positive values indicate progress toward first entry into Town.

The graph covers Farm, FarmCave and the BusStop approach to Town. It uses stationary obstacles and directed warps from the selected save. Mobile characters and routes through other locations fall outside this reference. Collect a snapshot from the run being evaluated. Later terrain changes can make an earlier snapshot inaccurate. The evaluator runs independently of Luna.

For the model-controlled comparison, focus the game on its title screen and use a saved standard farm spring morning. With the environment activated, run `python navigation_trial.py preview --save SAVE_FOLDER --output runs/preview.png` to inspect the current outdoor image without an API call. Then run `python navigation_trial.py compare --save SAVE_FOLDER --output runs/NEW_TRIAL_DIRECTORY`. The four legs reload the same save and begin outside at (64, 15), 6:20 a.m. Luna receives the goal of reaching Pelican Town and chooses every subsequent action. The A legs use the pilot's structured state and optional map. B also supplies an on-demand gameplay frame on each decision. Both prompts include the same mechanics guide. Luna can edit a 300-character plan and four 160-character findings, which persist across turns and reset between legs. The notebook also carries the last five action results and, in grid trials, the current area’s exploration grid. A finding can link absolute coordinates from the current local observation. Each link preserves the facts at writing and the latest observed change, even after the action leaves recent history. On map turns, each request trace links its attached PNGs to exact files in the run’s map image directory. The comparison stops each leg on confirmed arrival or after 300 decisions. Traces and the summary record the first observed entry to BusStop and Town.

For a single 300-call B trial with episode-local spatial memory, use `python navigation_trial.py grid --save SAVE_FOLDER --output runs/NEW_DIRECTORY` with the updated mod. The current area's text grid accumulates projected observations during this episode. Each decision includes the same full gameplay frame as earlier B. Opening the in-game map supplies its regional PNG. Only locally observed structured tiles populate the exploration grid. Full-area artwork is for replay. `--port` selects a separate mod instance and `--reference-snapshot` optionally verifies the starting geometry offline from the model. The trace stores the input grid and a hash and local file for each image.

### Memory switches

Both `pilot.py` and `navigation_trial.py` accept the following flag pairs. Each run records the effective booleans under `memory_features` in the trace's start event.

| Flags | Controls | Default |
| --- | --- | --- |
| `--current-plan` / `--no-current-plan` | Read and write a persistent plan | On |
| `--findings` / `--no-findings` | Read and write retained finding slots | On |
| `--recent-actions` / `--no-recent-actions` | Receive the last five action results, including rejections | On |
| `--exploration-grid` / `--no-exploration-grid` | Receive the accumulated local grid for the current area | On in navigation `grid` mode, off in the pilot and navigation `compare` |
| `--tile-links` / `--no-tile-links` | Attach observed tiles and their later changes to findings | On when findings are enabled |

Disabling findings also disables their tile links. Explicitly requesting `--tile-links --no-findings` reports an error before the game or API is contacted. Each disabled field is omitted from model inputs and its writing controls are removed. With all fields off, requests omit the notebook entirely. The regional map remains available via `open_map`.

For example, a single B trial with linked findings and no exploration grid uses `python navigation_trial.py grid --save Run2_454153681 --output runs/NEW_DIRECTORY --no-exploration-grid`. Add `--port 10784` for an instance listening on that port. To test plain findings with a grid in free play, use `python pilot.py --exploration-grid --no-tile-links`. The navigation mode still determines the leg order and gameplay screenshots.

Free-play pilots share one OpenAI SDK client across decisions and close it at episode end. On this path, a new TLS handshake produces a `connection_attempt` with a `tls` timing. A keep-alive request produces `connection_reused`. Count TLS handshakes per 100 model decisions as 100 times the number of attempts with a TLS timing divided by the number of `request` events, including decisions that failed. The pooled client reports DNS and TCP connect time together as `dns_tcp`. Other runners use the direct HTTPS client.

The model client permits one fresh connection attempt on a transient DNS, TCP or TLS failure before sending the HTTP request. A retry writes two connection-attempt events. Failures during send or response handling terminate the run with the command outcome still unresolved where applicable. The direct client records DNS, TCP and TLS durations in milliseconds for successful model calls. If setup fails, the interruption includes the failing stage, timings through that stage, and the OS error number when available. DNS uses the OS resolver. The configured socket timeout applies to each TCP candidate and to the TLS handshake.

On macOS, build the optional ACK observer for the project virtual environment with `clang -O2 -dynamiclib tcp_ack.c -o .venv/lib/sdv_tcp_ack.dylib`. For traced provider handshakes, `client_hello_ack` records the size of the initial ClientHello on the wire and the cumulative bytes acknowledged. A null count means unmeasured. If the socket disappears at timeout, `at_handshake_end` is false and `sample_age_ms` dates the last valid reading.

For audited macOS pilots, start the passive foreground observer once SMAPI is listening and before loading the save. Build it with `swiftc -swift-version 6 focus_audit.swift -o .venv/bin/focus_audit`. Get the game PID with `lsof -t -iTCP:10783 -sTCP:LISTEN`, using the actual StarDojo port. In a separate terminal run `.venv/bin/focus_audit GAME_PID MAX_SECONDS > runs/NEW_RUN/yaml-focus.jsonl`, substituting the PID, a wall-time limit in seconds, and a fresh output path for that leg. Confirm the first record has `event=start`. The helper exits when the game exits, the limit expires, or you press Ctrl-C. Leave it running through any post-timeout observation.

The connection auditor reads the focus JSONL alongside the pilot trace and SMAPI log. It records the game's foreground status at startup, on observed changes, and at five-second heartbeats. Compare these UTC samples with the first readiness wait, client deadline, and eventual completion. Anchor SMAPI's local clock to its UTC session-start header and allow for its one-second precision. Report missing coverage and unavailable readings as unknown. The foreground PID measures macOS application focus. Provider TLS and ACK measurements come from the pilot trace.

## Third-party license: StarDojo

The [observation patch](patches/stardojo-observations.patch) contains code from [StarDojo](https://github.com/WeihaoTan/StarDojo). The following notice applies to the StarDojo portions. This project has not yet selected a license for its original benchmark code.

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
