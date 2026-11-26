# SDV-run changes to the StarDojo mod

This document distinguishes the local SDV-run mod from the upstream StarDojo source at commit `f36b55a6be5678692daab14773554b46a31b90a3`. It describes the cumulative patch, not every release of StarDojo. The local checkout is under `StarDojo/`. The durable source changes are in [patches/stardojo-observations.patch](patches/stardojo-observations.patch).

The selected build is the November 25 growth-stage build, `runs/20261125-growth-build/growth.dll`, with SHA-256 `994e07d5b4a9d9b31776a9bed7aba7990be20728125d442e7494e81a34ae28fc`. Its [build provenance](runs/20261125-growth-build/provenance.json) records the 16 compiled source files. It replaced the November 25 crop-readiness build, `runs/20261125-ready-build/ready.dll` (`1a2c83cda6d8a5e7831baff4f1a1a76248de152727163db6e7e01f75c5af654a`, [provenance](runs/20261125-ready-build/provenance.json)), which the five episodes of the first intervention used. That build had replaced the November 24 level-up build, `runs/20261124-levelup-build/levelup.dll` (`217ae047be4d309b4339e3c6a22f60bd37fdbadf8a86aa65f6d1b66f0143c272`, [provenance](runs/20261124-levelup-build/provenance.json)), which baseline episodes 3 to 6 used. That build had replaced the November 20 seated-movement build, `runs/20261120-seated-build/seated.dll` (`e151072e107cce47d0abd285c4357a46b7bb193efdcdf94280047504c8265663`, [provenance](runs/20261120-seated-build/provenance.json)), which every run before November 25 used. The DLL name or existing mod manifest version alone does not identify these local changes. Use the artifact hash and provenance.

## Observation changes

| Change | Local behavior and purpose |
|---|---|
| Static passability | Adds collision information to measured tiles so the model can distinguish open ground from stationary obstacles. Mobile occupants and the route to a tile can still prevent movement. |
| Crop readiness | Adds `ready_for_harvest` to each record in the observation's `Crops` list, set from the game's own `HoeDirt.readyForHarvest()`. The Python projection marks the tile `ready_to_harvest: true` only when it is true. Before this, a mature crop looked the same as a seedling. |
| Crop growth stage | Adds `growth_phases` to each record in the `Crops` list: the count of growing phases, `Crop.phaseDays.Count - 1`. With the existing `current_phase`, the Python projection shows `growth_stage`, such as `2 of 4`, on a crop that is neither ready nor dead. Before this, a crop that had stopped advancing looked the same as one that was growing. |
| Water information | Reports water tiles and the watering can's remaining water. Python projection and YAML guidance make that information usable by the model. |
| Version-three observations | Adds `observe_v3` with `radius3` and `viewport` coverage modes. Both include player/camera geometry, coverage bounds, zoom, UI scale, framebuffer size, capture identity and readiness status. |
| Radius3 | Reports the clamped three-tile neighborhood around the player. Coverage is explicit rather than inferred from the number of listed tiles. |
| Viewport | Reports ground tiles intersecting the camera rectangle, including partial tiles and relevant boundary entrance anchors. This is structured game-state access, not visual recognition. Tiles can be beneath sprites or HUD elements. |
| Menus and transitions | Menu observations expose no fresh ground tiles. Transition status prevents the runner from treating an unavailable world snapshot as a normal observation. An unavailable reply also carries `menu`, the type name of the open menu or null, so the runner can record which screen blocked a wait. |

`ObservationGeometry.cs` owns the bounds calculations. `Actions.cs` constructs observations, and `ActionsAPI.cs` exposes the commands. Existing legacy observation entry points remain available. The Python pilot's default is still Legacy for compatibility, although current comparison experiments select Radius3 or Viewport explicitly.

## Control and readiness changes

**Directional targeting.** `DirectionalInput.cs` temporarily aligns the game's cached input coordinates with the adjacent tile in the requested facing direction for `use` and `interact`. It restores the saved mouse snapshots and visibility afterward and does not move the physical mouse pointer. If a tool animation is still active, its new `lastClick` target is deliberately retained for native completion rather than restored prematurely. This addresses observed actions that followed cursor-related state instead of the requested direction, including seed-held farmhouse door interaction. Directional use/action data remain subject to the game's native rules.

**Dialogue dismissal.** `MenuDismissal.cs` uses native click/advance input for ordinary dialogue and native Escape handling for questions. One close request may reveal text or advance a page rather than finish the dialogue. Native callbacks, event restrictions and game-defined cancellation responses remain in control. Non-dialogue menu handling retains the existing route. This replaces generic dialogue removal that left movement and the clock blocked.

**Standing before pathfinding.** `SeatedMovement.cs` intercepts a movement request only when the farmer is seated. It calls native `StopSitting()` once, then checks completed game updates until seating ends and movement is enabled. The original absolute destination is retained while standing changes the starting tile. If standing itself reaches that destination, the request succeeds without starting an empty path. Otherwise, the existing pathfinder starts after standing finishes.

The helper fails without starting a path on a two-second elapsed deadline, a changed player/location, a menu or pause, or a native-standing exception. It removes its own event handlers on completion, cancellation and return to title. The deadline is checked on game updates. It cannot force a two-second wall-time reply if the game stops updating, and it is not a new timeout for the entire subsequent path. Existing outer movement APIs retain their success-on-warp behavior, so a warp can resolve the overall movement request as successful even though the helper cancels its pending path. This inherited behavior was not redesigned here.

The helper does not teleport the farmer or assign movement-control flags. Native standing owns seat-exit selection and animation. Requests from an already-standing farmer use the existing path directly. `StartAutoPathing` is shared by the absolute and relative movement APIs. The live regressions exercise the relative movement used by the model.

**Overnight level-up screen.** The game shows a level-up screen during the night, and it closes only when OK is pressed. Nothing sends input while the runner waits for morning. `ModEntry.OnUpdateTicked` now reads the screen's flags on each tick and asks `LevelUpDismissal.cs` what to do. On an ordinary level-up it calls the screen's own `okButtonClicked()`, once the screen's opening delay has passed, which applies the level as a player's press would. On a profession screen (levels 5 and 10) it does nothing except log one warning, because the choice is permanent and is not the mod's to make. The run then stops on a readiness timeout that names `LevelUpMenu`. `exitThisMenu()` is deliberately not used: on a profession screen it would apply the level with no profession. The upstream mod already closes the shipping summary with `exitThisMenu()`, which bypasses the game's closing sequence. Both automatic dismissals are to be removed after the farm stage ([issues.md](issues.md#connections-and-run-control)).

**Interaction results.** Shipping interactions report `shipped` or `nothing_selected_to_ship` when applicable. Exceptions caught during action invocation return an explicit `error:<action>:<type>` reply instead of silently appearing to succeed. Readiness and transport failures can still prevent a reply entirely.

## Images and evaluator-only diagnostics

- Routine screenshots can be disabled with `--no-routine-screenshots` or the local toggle command. Their default remains enabled. Structured comparison runs disable routine capture.
- Map, full-gameplay and local-gameplay PNGs can be requested separately. An on-demand map image remains available to the model even when routine screenshots are disabled.
- `capture_viewport` and `ViewportCapturePatch.cs` pair a versioned observation with the composed rendered frame, checking that the relevant state did not change across the capture. Ordinary `observe_v3` remains an update-time snapshot, not a synchronized screenshot.
- A navigation snapshot command supplies reference geometry to the evaluator. Movement-frame probes measure rendering cadence during controlled checks. These diagnostics are not added to the model's action tools or normal observation memory.

The temporary `ChairProbe` and `MenuProbe` companions are separate test instruments. The `XpProbe` and `ShipProbe` companions of November 24 grant experience and fill the shipping bin for the level-up checks. The `GrowProbe` companion of November 25 grants one seed and grows crops on request for the readiness and growth-stage checks. None of these is included in the ordinary mod directory at `runs/20261125-growth-build/mods/`.

## Changes outside the DLL

These are SDV-run harness features and should not be attributed to the upstream mod or the DLL patch:

- `pilot.py` projects raw observations, validates model actions, applies YAML guidance and manages model memory. The three-tile-per-axis movement limit is enforced by this model interface.
- Version-three movement, interaction and menu closing use a bounded player/camera settling wait in Python. It requires 300 ms of stable sampled geometry within a two-second settling acceptance window. Menu observations return without a ground-geometry wait. Transport and ordinary action-readiness waits have separate bounds.
- `comparison_runtime.py` selects the laptop display, verifies foreground status and fixed geometry, manages startup, and restores the preserved save/settings. Guard failures retain exact mismatching fields.
- Budgets, request limits, cost accounting, preflight fingerprints and paid-run approval belong to the comparison runner.

The mod still includes upstream debug/fixture capabilities. The controlled tests use fixtures such as warps and time changes, but those commands are not exposed as model tools. The harness also still pauses the game during model decisions. A fully player-equivalent restriction on pausing has not been implemented.

## Verification and limits

The [cumulative patch verification](runs/20261125-growth-build/patch-verification.json) applied the patch to a clean copy of the pinned upstream source and compared all nine affected source files byte for byte with the local checkout.

Compiled checks exercise the real native-standing helper against simulated game/event boundaries, including refusal, timeout, context changes, completion and handler cleanup. They do not substitute for native gameplay checks. The earlier directional-input and dialogue-dismissal compiled checks also pass with this source.

The [candidate chair regressions](runs/20261120-seated-regression/attempt-1/result.json) passed in both Radius3 and Viewport. Each covered sitting, explicit standing, movement away, clock progression, direct movement while seated, a destination reached by standing alone, a blocked table destination, and subsequent recovery. The checks use the laptop at 100% zoom, 100% UI scale and a 2056×1329 framebuffer. They cover this chair/save and do not establish every furniture, event, seat-exit layout or operating system.

The level-up decision is checked offline against all eight combinations of the screen's flags (`test_level_up_dismissal.py`). Four scripted nights on the level-up build covered no level-up, an ordinary level-up, a profession screen and a level-up together with a shipping summary ([three nights](runs/20261124-levelup-build/live-3/result.json), [shipping night](runs/20261124-levelup-build/live-5/result.json)). Experience and shipped items came from the probes, and only the farming skill was exercised. The crop-readiness build differs from the level-up build only by the new field and the line that sets it, checked by decompiling both. One scripted check planted a parsnip, saw no mark on the seedling, saw the mark after a test-only probe grew the crop, and harvested one Parsnip by interacting toward it ([result](runs/20261125-ready-build/live-1/result.json)). Growth was forced by the probe, and one crop on one tile was checked. The growth-stage build differs from the crop-readiness build only by its new field and the line that sets it, checked the same way. One scripted check planted and watered a parsnip and slept two nights: the stage read `0 of 4`, then `1 of 4` after the watered day, then still `1 of 4` after a day without watering, and it gave way to the ready mark once the probe grew the crop ([result](runs/20261125-growth-build/live-1/result.json)). One crop was checked, and one dry day. The chair and menu regressions below were run on the November 20 build and were not repeated on any later build. An unchanged-source rebuild decompiled identically to the November 20 DLL, and the level-up build differs from it only by the changes described here.

The full 59-action menu/dialogue regression passed on the November 20 DLL, including overnight recovery. An independent reviewer accepted the bounded evidence and this document. Results and limitations are recorded in the existing [project progress report](PROGRESS.md#harness-faults-found-and-fixed). Paid runs remain separate from these checks and require refreshed matching previews/preflight and approval.

## Build and maintenance

The patch changes nine files: `ModEntry.cs`, `Actions.cs`, `ActionsAPI.cs`, `DirectionalInput.cs`, `LevelUpDismissal.cs`, `MenuDismissal.cs`, `ObservationGeometry.cs`, `SeatedMovement.cs` and `ViewportCapturePatch.cs`.

From a clean StarDojo checkout at the pinned commit, `git apply --check` followed by `git apply` with the path to `patches/stardojo-observations.patch` applies the source changes. Do not apply it again to an already-patched checkout. Applying source does not build or install a DLL.

Current local builds use the installed game's assemblies, a .NET 8 compiler/runtime, and recovered `TestUtils` support that is missing from the pinned source checkout. Build response files, source snapshots and hashes are retained with each artifact. This is provenance for the tested local build, not a fully portable or reproducible build recipe. Keep historical DLLs and results so observations from different builds are not silently mixed.

The `.dll` is a managed .NET assembly used by SMAPI on this Mac. The suffix does not make it a Windows-only native library. These local artifacts have been tested on macOS, not certified across every supported platform.
