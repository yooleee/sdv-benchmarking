# Project progress

As of November 11, 2026, the project has a working free-play runner and a partial first-day baseline. The evaluation asks whether the model can choose goals and carry them out over several days. A claim in the model’s memory counts as evidence of its intent. Game observations establish whether an action succeeded.

## Pilot results

| Episode | Observed result |
| --- | --- |
| Initial 120-call run | Spring 1, 6:10 to 8:10 a.m. The farmer stayed inside. The pilot had hidden the farmhouse exit because StarDojo reported the warp outside its terrain grid. The fix exposes nearby exits directly from warp records. |
| Free play after the exit fix | Luna left the farmhouse on turn 49, tilled soil, entered the farm cave, and finished with six additional fiber and five stone. It never reached town. No seed or planted crop appeared in the recorded observations, although Luna wrote that it had planted and watered a crop. |
| End of the second run | At 9:50 p.m. on Spring 1, the farmer was still outside. Request 1,436 timed out before the 4,500-call ceiling. SMAPI later recorded Spring 2, but Luna received no observation of that day. The old trace cannot identify which operation timed out. |

Luna spent much of the evening trying to get home. From 5:20 p.m. onward, 610 dispatched actions ended on just 17 distinct tiles. A scripted farmhouse and bed round trip had already succeeded. The open question is whether Luna can navigate home during free play.

The agent received five recent action records and a persistent note of up to 300 characters. The note preserved goals across hundreds of turns, but it also preserved the unverified planting claim. Its median length was 60 characters and its maximum was 106. The character cap never bound in this run.

## Changes verified after the pilot

- **Water level.** StarDojo now exposes the actual watering can counter to Luna. On Spring 2, a scripted test observed 0, 40 after refilling, and 39 after watering once. The parsnip on the specified tile changed from dry to watered.
- **Map access.** The scripted client opened the map and extracted the 1200 × 720 image from the same request format used for Luna. The image showed the world map and player marker. After closing the menu, the farmer moved from (9, 9) to (8, 9). Whether Luna chooses to consult the map and finds town remains untested.
- **Interruptions.** Offline tests now distinguish OpenAI timeouts from StarDojo command failures, including a partial observation, a lost movement acknowledgment, and a model failure followed by a clock-resume failure. A lost acknowledgment leaves the command outcome unknown. The runner issues the move only once.

## Next measurement

During a one-minute sample, StarDojo returned about 1.80 GB of local observation replies, roughly 14.6 MB each. Ordinary structured reads still carry screenshot data between the mod and Python. The pilot also deliberately paused for model decisions. The proposed next experiment is to hold the action sequence and pause schedule constant, compare frame times with screenshot capture and export enabled versus disabled, and preserve on-demand map access. That comparison has not yet been run.

The local evidence is under `runs/`: the pilot traces begin with `20261111T074245Z` and `20261111T080320Z`, the water check with `20261111T093229Z`, and the verified map image with `20261111T093921Z`.
