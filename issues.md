# Known issues

Open problems in the current harness. Each entry gives the evidence and, where one is known, a possible fix. Faults that were found and fixed are recorded in [PROGRESS.md](PROGRESS.md#harness-faults-found-and-fixed). The current plan is in [roadmap.md](roadmap.md).

This file was trimmed to open problems on November 21, 2026. The earlier text, including the full diagnosis of each fixed fault, is in Git at tag `pre-cleanup-2026-11-21`.

## Connections and run control

**The farm-stage entry point has not yet played a paid episode.** [farm_episode.py](farm_episode.py) replaced the one-off operator scripts on November 23. Its offline tests pass, and a live preflight with no model call passed on the same day ([evidence](runs/20261123-farm-preflight/result.json)). The following remain untested.

- No episode has run past 400 decisions or one hour. The 7,200-decision cap, the 9.5-hour deadline and the matching lifetime of the foreground audit have been exercised only with a fake clock. The cost estimate assumes the November 20 cost per decision stays flat over a longer episode.
- The area boundary refuses a move onto a tile whose exit label names another area. The live preflight confirmed this for the four BusStop exits. The exits to Forest, Backwoods and FarmCave carry the same kind of label in archived observations but were not visited live. If the farmer leaves the two areas by any other route, the runner stops the episode and records where the farmer was.
- The preflight walks a fixed route on the fixed Spring 1 save. It fails, naming the step, if the save or the map changes.
- `python pilot.py` still uses Legacy observations, low reasoning effort, a 512-token cap and the built-in guide. It is kept for compatibility and is not the stage's protocol.

**A walk-on exit can precede a readiness timeout.** Five archived runs stopped on a 30-second `get_tile_info` timeout after a move onto a walk-on exit: `20261114-fresh-effort-pair/low.jsonl` turn 49, `20261116-gameplay-ack/yaml.jsonl` turn 501, `20261116-gameplay-same-peer-2/yaml.jsonl` turn 171, `20261117-three-day-pooled-pair/yaml.jsonl` turn 841, and `20261118-legacy-pair/interrupted-1-current.jsonl` turn 270. Four moves targeted BusStop and one targeted Farm. The latest interrupted run's game log repeatedly reports `fading True` during the wait. The five share a signature, which does not establish that they share a cause.

Scripted crossings did not reproduce it. The November 18 loops recorded 150 completed BusStop arrivals, and the November 19 check recorded 39 arrivals from 39 started crossings across a windowed 2056×1329 setup and a larger fullscreen one. Those crossings placed the farmer with fixture warps, so they do not reproduce a long model-driven session. No failure probability can be stated. Fractions quoted earlier as failure rates were invalid, because they counted arrivals and failures over different sets.

The farm stage still crosses between Farm and FarmHouse, so this can recur. On the next occurrence with the game in the foreground, capture fade progress, the pause and activation state, and the pending transition. ([Latest interrupted trace](runs/20261118-legacy-pair/interrupted-1-current.jsonl), [its game log](runs/20261118-legacy-pair/interrupted-1-current-console.log), [November 19 check](runs/20261119-hang-investigation/summary.json), [loop 4](runs/20261118-busstop-loop-4/attempts.jsonl))

**A lost game reply ends the run.** Five runs ended when `move_relative` returned no bytes within 30 seconds: `20261113T070352Z-pilot-34462036` on turn 1, one leg in `runs/20261112-navigation-guide-gui-300/`, one trial in `runs/20261112-run2-linked-three/`, `three-day-medium-guidance-seeds/current.jsonl` after 77 decisions and `three-day-medium-guidance-reviewed/yaml.jsonl` after 123. The runner correctly never sends an action twice, but it stops with the outcome unknown. Another project, luy-0/StardewValley-MCP, queries the game state after a lost reply and records the outcome as resolved or explicitly unknown ([related work](related_work.md#designs-relevant-to-sdv-runs-open-problems)). A fake client that drops a reply would let this be tested offline.

**TLS handshake timeouts have an unknown cause.** Ten runs ended when the handshake to the model API failed after about 18 seconds, with DNS and TCP having succeeded. None has occurred since free-play runs began sharing one provider client on November 17, and two probes opened 2,400 bare TLS connections without a failure. The cause was never identified, so it may return. The older client that opens a connection per request, `request_action` in [baseline.py](baseline.py), is now used only by tests. That client and the ACK observer in [tls_ack.py](tls_ack.py) can be removed if the farm stage completes without a TLS timeout.

**Startup focus is unreliable.** The game pauses when it loses focus, and automatic activation does not always bring it to the foreground on this desktop. The launch code waits for focus and stops if it does not arrive. Click the game window during startup if needed. Measured gameplay never refocuses automatically. A run needs the game in the foreground on the built-in display for its whole length, which rules out using the laptop for anything else during a run.

**Builds and runs are not fully reproducible.** The mod DLL depends on installed game assemblies and on a helper recovered from a released DLL, because it is missing from the upstream source. The only copy of the current build is under `runs/`. Older pilots did not record enough source provenance, and the script behind the first turn-172 replays is missing. Some tests read files from `runs/` and fail on a fresh checkout.

**The fixes have tested limits.** The targeting fix was verified at one display setup with the watering can, hoe, seeds and pickaxe. Other tools, layouts and zoom levels are unverified. A dialogue can need more than one `close_menu`. Event dialogue, other question types and remapped controls are untested. Seated movement was verified on one chair. See [STARDOJO_MOD_CHANGES.md](STARDOJO_MOD_CHANGES.md).

**Calendar progress is not useful play.** A run can reach Spring 4 quickly by sleeping early. Report calendar progress, awake game time, completed goals and the decision ceiling separately.

## Observations and feedback

**Rejected actions lose their arguments.** The trace records the name of the proposed action but not the model's raw output. When validation rejects an action, its arguments, finding text and plan revision cannot be recovered. Logging the proposal before validation would fix this. It matters for diagnosis now and for any later training data.

**The model revives goals it has completed.** In both seated-build runs the model collected and planted all 15 gift seeds, then planned to collect them again, in 10.5% and 35.2% of accepted plans. The notebook has no record of completion, and the always-on guidance says the gift "contains 15 parsnip seeds" without a condition. Neither is a demonstrated cause. ([Audit](PROGRESS.md#november-20-offline-plan-action-and-progress-audit))

**A notebook rule rejects valid actions while a menu is open.** The runner validates a finding update before dispatching the action and requires linked tiles to be currently listed. No tile is listed while a menu is open, so a `close_menu` that carries a tile-linked finding is rejected whole. This accounted for 11 of 12 rejections in the seated-build Viewport run.

**The reported target is the requested tile, not an observed hit.** `pilot.describe_target` derives the adjacent tile from the requested direction. Using a resource or passing time also prevents the no-change flag even when the intended effect failed. Neither the target label nor the absence of that flag proves the requested tile was acted on.

**Travel to a named area needs a search for its exit.** In the November 17 control run the model reached Town on turn 285 and searched for the Beach for 571 more requests. The only Town exit its observations had labelled was BusStop. The seated-build Radius3 run repeated this for about 100 turns. Wider coverage exposes more exits but has not produced reliable arrival. This is deferred with travel between areas. ([Control trace](runs/20261117-three-day-pooled-pair/current.jsonl))

**Furniture does not explain how it is activated.** The starter bed is entered by walking onto it, while the television is used from an adjacent tile. A hint for the bed raised bed-entry choices from 1 in 10 to 8 in 10 on one archived decision, and the YAML guidance now carries it. That is limited evidence, not proof of reliable sleeping. ([Live checks](runs/20261114-local-passability/verified.jsonl))

**Passability describes standing space only.** Mobile characters and the route to a tile can still block a move. Tiles known only from a warp record have no collision reading, and older traces have none at all.

**The repeated-route metric misses longer loops.** It detects an A-B-A-B-A pattern over four consecutive resolved moves within one area and day. It scored zero for runs that visibly cycled between areas. Read the location sequence and stated destinations alongside it. Distinct positions are not a measure of useful progress either.

**Some controls are missing.** The general player menu and the quest journal have no action. Add them when a trial shows them blocking play.
