# Stardew Valley benchmark roadmap

The research question is what a pretrained model chooses to do in Stardew Valley over a fixed stretch of game time, how well it carries out those choices, and how training might change its play. Navigation trials give Luna a destination so we can study a specific difficulty. In the free-play pilot, Luna chooses its own goals. Completed experiments, results and trace references belong in [PROGRESS.md](PROGRESS.md).

## Next comparison: navigation

Test the three changes **one at a time** against the existing condition B, then test them together. The recommended first experiment is the persistent exploration map on `Run_2`. Its baseline includes three Town arrivals, one trial that stayed on the Farm, and one that reached Backwoods. That gives us several behaviors to compare even if the Town arrival count stays the same. The original `Run` save provides a second debris layout. [Baseline results on both saves](PROGRESS.md#five-condition-b-repetitions-on-a-second-farm)

| Experiment | Proposed implementation | Question |
| --- | --- | --- |
| Persistent exploration map | Build a per-area map from observations in the current trial. Show the farmer, visited positions, terrain seen so far, previously encountered exits and the edge of explored space. Leave unseen terrain blank. Update debris when Luna observes a change. Record a failed move with its origin and requested destination, since a multi-tile failure does not identify the blocking tile. | After a stall, does Luna explore a different part of the farm or return to a useful landmark? |
| Wider local perception | Give Luna a larger local terrain view. Keep the movement range and the three-tile radius for revealing exit names fixed. Today the local tile list also validates movement targets, so widening perception requires keeping those two uses separate. | Does seeing more of the terrain ahead help Luna pick a passable approach or detour? |
| Model-chosen waypoints | Let Luna select a visible or previously discovered landmark or tile. A controller walks toward it through known terrain and reports the observed endpoint or obstruction. Luna chooses the next destination. Record the chosen waypoint and the underlying walk. | Can Luna choose where to go more reliably when it spends fewer model calls steering? How much of any gain comes from walking farther per call? |

For the combined comparison, keep the individual results as references. A gain with all three features together would otherwise be hard to attribute. The wider view size, waypoint movement allowance and repeat count remain open. Five fresh trials per condition on `Run_2` would match the size of its baseline.

### Common protocol and measures

- Reload the same Spring 1 save for each repetition. Use the established outdoor start at Farm (64, 15), 6:20 a.m., with an empty notebook and action history. Reset any exploration map and waypoint state too. Keep results separate by save.
- Keep GPT-6 Luna, the 300-call ceiling, mechanics guide, notebook, gameplay image on every decision, and on-demand regional map. Change only the feature under test. Keep the evaluator’s collision snapshot, route and distance out of Luna’s inputs. Scripted checks verify controls and instrumentation. Capability trials require Luna to choose the actions or waypoints. [Navigation trial](navigation_trial.py) · [Route evaluator](navigation_score.py)
- Score confirmed Town arrival as the primary outcome. Record turns to first sight of the Bus Stop label, first Bus Stop entry and first Town entry. Also record exits into other areas and returns from the Bus Stop to the Farm. The current distance evaluator covers the Bus Stop corridor. Distance from Backwoods is unknown.
- Track moves that leave the farmer in place, exploration of new terrain after a stall, and debris actually removed. For waypoints, report model decisions and controller movement separately. Preserve interrupted attempts and identify any fresh replacements when comparing outcomes.

## Return to free play

After the navigation comparisons, choose which changes to carry into the three-day pilot. Start on a fresh Spring 1 morning in the farmhouse and run until the first playable Spring 4 morning, with the existing 4,500-call ceiling. Keep the guide descriptive and leave goals, including whether to visit Town, to Luna. A successful assigned Town trial answers a different question from a spontaneous decision to visit Town or return home before nightfall. [Pilot](pilot.py)

Review what Luna chose each day, when it changed plans, and whether its actions achieved the stated goals. Use tile changes, inventory, water level, location and day transitions to check its notebook claims. Watch whether it can refill an empty can, find its way home from an unfamiliar position and reuse something it learned on an earlier day. Longer horizons, such as the whole first spring, remain a later option once multi-day play is reliable.

## Reliability and controls

- **Timeouts.** Continue investigating the underlying cause using the existing DNS, TCP, TLS and local StarDojo diagnostics. Keep failed-stage timings and whether a request or game action was sent. A TLS timeout identifies the stage, while responsibility for the failure remains open. [Connection diagnostics](README.md#navigation-and-connection-diagnostics)
- **Live performance.** During a future pilot, distinguish time spent capturing or transferring images from time the game clock is paused for a model decision. The scripted screenshot comparison measured the former under a fixed pause. Preserve on-demand map access in either routine screenshot mode. [Scripted timing comparison](PROGRESS.md#screenshot-overhead-on-spring-2)
- **Interface gaps.** Continue with the patched StarDojo setup. Revisit the general player menu and quest journal when a trial calls for those controls. Use observed difficulties to prioritize new actions or observations, as with the water counter. Replacing StarDojo and adding web search remain open options outside the current comparisons.

## Candidate approaches to game-playing policies

A policy chooses an action or waypoint from the available observations. The current baseline uses pretrained Luna with a mechanics guide and an episode-local notebook. The notebook can change Luna’s next decision within a run. Updating model weights across runs would be a separate experiment. The four approaches below are candidates that can also be combined. For example, a decision tree can represent a policy, and an evolutionary algorithm can search for a better version of that tree.

| Approach | What is specified or learned | Possible Stardew experiment |
| --- | --- | --- |
| Rule-based control | A person writes conditions and actions. The existing scripted checks already use explicit procedures, and the mechanics guide gives Luna descriptive rules. A rule-based policy would execute its rules directly. | Given a waypoint Luna chose, clear adjacent weeds with the scythe when they obstruct the next step, observe the tile again, and return control to Luna if movement still fails. Compare obstacle clearance and arrival with Luna handling the same decisions unaided. |
| Decision tree | Internal nodes test observed features and leaves select actions. A tree can be hand-authored or fitted to labeled examples. Fitting the tree learns a separate controller. | For stalled moves, collect examples labeled with the next useful action. Fit a small tree using the visible obstruction, available tool and recent movement outcome to choose between clearing debris, moving around it and backing out. Evaluate whether its choices actually restore movement on fresh farms. |
| Reinforcement learning | A trainable policy updates from the consequences of its actions over an episode. The route evaluator already supplies a candidate scoring signal. The current runner uses it for analysis only. | Train a navigation policy with a reward for confirmed arrival. Compare it with a variant that also rewards progress toward the destination. Evaluate both by actual arrivals on held-out saves. A direct fine-tuning experiment requires a model and training interface that support the chosen update. |
| Evolutionary algorithms | Evaluate a population of candidate policies over game episodes, select candidates by fitness, and generate variants through mutation or recombination. The object being optimized could be a waypoint policy or a few controller parameters. | Evolve the weights a waypoint selector gives to unexplored terrain, distance to a candidate and recently failed moves. Score each candidate on the same training saves, then freeze the selected policy and test it on fresh layouts. Record episodes consumed during search because each generation requires multiple evaluations. |

For each experiment, identify who chooses the goal, waypoint and individual moves, and what changes across episodes. If a controller helps Luna, compare assisted and unaided play with the same observations and action budget. If rules or a fitted tree generate demonstrations for later fine-tuning, evaluate the trained model with that controller removed. This distinguishes skill acquired by the model from skill supplied during play.

### Reward design and free-play evaluation

Preserve the pretrained free-play baseline before introducing incentives. For an assigned navigation task, one candidate reward is progress along a walkable route to the chosen destination. The existing distance score is evaluator-only, covers a limited corridor, and reflects the geometry at snapshot time. A training experiment would need to define what happens when Luna clears debris or takes an unscored route.

For open-ended play, decide what improvement means before choosing a training method. Better execution of a goal Luna chose and a training-induced preference for particular activities are different outcomes worth measuring separately. Task rewards, reinforcement learning from human preferences (RLHF), and other fine-tuning approaches remain candidates. The training model, feedback source and reward are undecided. Compare a trained policy with its pretrained baseline on fresh saves held out from training and reward design.
