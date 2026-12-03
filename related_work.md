# Related work

This document places SDV-run among published research and public open-source projects that connect language models to Stardew Valley. It also maps the designs those projects use onto SDV-run's open problems. The survey was carried out on November 13, 2026. Repositories in this space change weekly, so treat project details as a snapshot. Plans belong in [roadmap.md](roadmap.md), known problems in [issues.md](issues.md), and SDV-run's own results in [PROGRESS.md](PROGRESS.md).

## Positioning

No public Stardew project or paper found here measures open-ended, self-directed play under controlled conditions. That is the defensible claim. Broader claims do not hold:

- **Infrastructure is not the differentiator.** Several open-source projects are ahead of SDV-run on structured action feedback, transport reliability, wider perception and test coverage.
- **Self-directed play already exists as a feature.** BlindWhaleFarmer and duckxy166 ship built-in agent loops, Together runs the farm toward a player's broad goal, and StardewAutoPilot plans each day and reviews it at night. All of them scaffold heavily with strategy guides, hints and macro tools, and none measures the outcome.
- **The differentiator is method.** SDV-run checks the model's claims against observed effects, keeps the evaluator out of the model's inputs, fixes the protocol (save, horizon, call budget, fresh memory), repeats trials and changes one variable at a time.
- **The action interface defines what is measured.** Macro tools such as `water_all` or `clear_area` measure the model together with a controller. SDV-run's primitive actions measure the model's own moment-to-moment control. Both are legitimate benchmarks, but they answer different questions, so state which one a result belongs to.

## Academic literature

### Stardew Valley agent papers

A direct arXiv search for "Stardew Valley" returned three agent papers. The other two results were Syll, a personal automation system that uses Stardew as one environment, and StarCharM, a character-modding study.

| Paper | Who sets the goal | Interface | Horizon and measure |
| --- | --- | --- | --- |
| [Cradle](https://arxiv.org/abs/2403.03186) (Tan et al., ICML 2025) | Assigned case-study tasks, such as farming parsnips | Screenshots in, keyboard and mouse out, no game API | Task completion in four commercial games |
| [StarDojo](https://arxiv.org/abs/2507.07445) (Tan et al., 2025) | Assigned: 1,000 tasks across farming, crafting, exploration, combat and social, with a 100-task Lite subset | SMAPI mod with text and image observations and a pause during inference | Automatic per-task evaluator. "Open-ended" in the title refers to the domain, not to self-chosen goals |
| [Orak](https://arxiv.org/abs/2506.03610) (Park et al., ICLR 2026) | Maximize crop profit through Spring 13 | Eight farming and household commands implemented with simulated inputs. Text, image and combined conditions | Net gold by the morning of Spring 14, capped at 150 steps |

SDV-run builds on StarDojo's mod and client. None of the three studies lets the model choose its own goals.

**How Orak explains Stardew Valley.** Figure 19 gives the zero-shot agent a crop budget, purchase and sale prices, growth times, energy costs and exhaustion penalties. It directs the agent to leave the farmhouse, avoid repeating a suspected failed action and select crops that can mature before scoring. Each turn includes the previous action and a farm summary with crop counts, days to harvest, watering status and available tilled soil. Orak also modified the game, starting the player with 200 gold and capping maximum energy at 50 instead of 200 (p. 40). [Published prompt, p. 42](https://arxiv.org/pdf/2506.03610v3#page=42)

**What one decision buys.** Orak's agent can water every dry crop with one command or invoke a scripted return home and sleep sequence. SDV-run gives Luna one local action per decision and lets it choose its activities. Its mechanics guide explains tools, terrain and menus. Its bed replay tested a description attached to a visible tile while leaving the walk and confirmation to the player. Comparing raw step budgets across the projects would therefore obscure how much work each command performs. [Orak's released skills](https://github.com/krafton-ai/Orak/blob/c14e5a01f998c222c76e09da2564aa8b72ebc75e/src/mcp_game_servers/stardew_valley/game/skills.py#L210-L325) · [SDV-run pilot](pilot.py)

### Open-ended and self-directed agents

These works come from other environments but address SDV-run's central questions: what a model does without an assigned goal, how to evaluate that, and how behaviour holds up over long horizons.

- **[Voyager](https://arxiv.org/abs/2305.16291)** (Wang et al., 2023). In Minecraft, GPT-4 proposes its own next tasks through an automatic curriculum aimed at discovering as many things as possible. It reports unique items found and tech-tree milestones reached. Its self-proposed curriculum is the nearest precedent for model-chosen goals, though exploration is the stated objective rather than free choice.
- **[MCU](https://arxiv.org/abs/2310.08367)** (Zheng et al., 2023). An evaluation framework for open-ended Minecraft agents with 3,452 composable atomic tasks and an evaluation method reporting 91.5% agreement with human ratings. Relevant to scoring free-play episodes without a single target.
- **[BALROG](https://arxiv.org/abs/2411.13543)** (Paglieri et al., ICLR 2025). Six games, including Crafter and NetHack, scored on progression through milestones rather than raw points. Its finding that several models do worse with visual input bears on the image comparisons in PROGRESS.md.
- **[Vending-Bench](https://arxiv.org/abs/2502.15840)** (Backlund and Petersson, 2025). Each sub-task is simple, but agent performance decays over long horizons with high variance. This is the closest analogue to SDV-run's multi-day free play.
- **[GameWorld](https://arxiv.org/abs/2604.07429)** (Ouyang et al., 2026). Standardized, state-verifiable evaluation that compares agents emitting raw keyboard and mouse input with agents using a semantic action space. This mirrors SDV-run's question of primitive versus macro actions.
- **[What Do LLM Agents Do When Left Alone?](https://arxiv.org/abs/2509.21224)** (Szeider, 2025). Eighteen runs across six frontier models with no assigned task. Behaviour fell into a few patterns and was strongly model-specific.
- **[LLM Agents Beyond Utility](https://arxiv.org/abs/2510.14548)** (Nachkov et al., 2025). An agent that generates its own tasks could propose and solve them but tended to repeat itself. Compare Luna's repeated actions at stalls.
- **[Language Model Goal Selection Differs from Humans'](https://arxiv.org/abs/2603.03295)** (Molinaro et al., 2026). In a self-directed learning task, most models exploited a single solution where people explored. Useful when interpreting what Luna chooses to pursue.
- **[Read and Ignore](https://arxiv.org/abs/2611.15460)** (Kozachek and one coauthor, 2026). Open-ended agents read the available records in 96.9% of runs but produced an artifact or self-chosen task in only 18.7%, against 86.0% with an explicit task. A measured baseline for how often unassigned agents act at all.

Generative Agents and Altera's Project Sid were not reviewed, because only press coverage was examined.

## Reinforcement learning and training

Few projects in either group train a model, and RL is close to absent.

| Source | Training | Status |
| --- | --- | --- |
| Cradle, StarDojo | None. Both evaluate prompted models | StarDojo's paper says its mod supports "the interaction between the LLM agent, RL agent, and the game", runs parallel instances for "training and testing" and gives per-step reward from its evaluator. It reports no RL training. Its code has no Gym interface |
| Orak | Supervised fine-tuning of Llama-3.2-1B and 3B on about 11,000 expert trajectories from GPT-4o and o3-mini | The fine-tuning results table has no Stardew column. RL is left to future work, with an appendix titled as a discussion of multi-turn RL frameworks, which was not fully read |
| [Pluto0508/StardewAgent](https://github.com/Pluto0508/StardewAgent) | A PPO trainer (`trainer/method/ppo.py`) for a small policy-value network on a vector state, with a hand-shaped weed-removal reward (`trainer/reward.py`), plus LoRA SFT of Qwen2.5-VL-3B for action planning (`trainer/sft/sft_trainer.py`) | Built on StarDojo. The commit history shows the PPO code added in January 2026 and no published results. Whether it was ever trained end to end is unknown |
| All other repositories in this survey | None | A scan of READMEs and file trees for RL, PPO, GRPO, DPO, fine-tuning, LoRA, gymnasium and the Chinese terms for RL and fine-tuning found only in-game rewards (museum, bundles, quests) |
| Voyager, MCU, BALROG, Vending-Bench, GameWorld and the self-directed agent studies | None. All use prompted models | |

Several projects improve play within an episode or across days without changing weights: StardewAutoPilot rewrites its strategy each night, BlindWhaleFarmer keeps persistent notes, star stores memory and goals. This in-context adaptation is comparable to SDV-run's notebook, not to training. The training ideas in the roadmap therefore has no Stardew precedent to build on, beyond StarDojo's untested RL hooks and Pluto0508's unevaluated reward design.

### Memory designs (surveyed November 25, 2026)

SDV-run's notebook holds one plan of at most 300 characters that the model replaces whole, and four finding slots. In the six baseline episodes the model replaced the plan on 84% to 93% of turns and later steps were dropped ([review](PROGRESS.md#review-of-the-six-episodes-november-25)). This survey read how other projects store goals and progress. Nothing was executed. Rows were read in each project's source or paper unless marked.

| Work | What is stored | How it is written | Goals and completion |
| --- | --- | --- | --- |
| [Voyager](https://github.com/MineDojo/Voyager/blob/main/voyager/agents/curriculum.py) | Completed tasks, failed tasks, a skill library | The harness appends. The model cannot edit | Both lists are shown in every task proposal. A separate critic decides completion |
| [Generative Agents](https://arxiv.org/abs/2304.03442) | An append-only stream of observations, reflections and plans | Appended, then retrieved by recency, importance and relevance | A day plan is broken down from day to hour to minutes. The current action is held apart. No completion record |
| [Cradle](https://arxiv.org/abs/2403.03186) | Five steps stored per field, of which the Stardew prompts read one. One running summary and a skill store | The model rewrites the summary on every step, inside its task-inference call | The assigned task is a fixed prompt field. The model judges whether its own subtask finished |
| [StarDojo](https://github.com/WeihaoTan/StarDojo/blob/main/agent/stardojo/memory/local_memory.py) | As published and by default: the action and image of the previous step only. Rolling buckets, a summary and a subtask exist behind flags that default to off | With the flags on, the model replaces the summary | The environment's evaluator decides task completion. With task inference on, the model must first judge whether the previous subtask finished, and reuse it if not |
| [StardewAutoPilot](https://github.com/578287897/StardewAutoPilot/blob/main/agent/autopilot.py) | A strategy file, the last 30 lessons, a daily plan and an action script for the whole day | The strategy is rewritten only at night. Its 1,500-character limit is stated in the prompt and not enforced. Lessons are appended. The plan and script are written the night before and rewritten after a failed action, at most three times a day | Milestones are evaluated from game state, not from the model's memory. The names of finished milestones are shown in the nightly prompts |
| [BlindWhaleFarmer](https://github.com/Darianliu23/dsh-stardew-blind-whale-farmer/blob/main/BlindWhaleFarmer/Agent.cs) | One notes string of 1,200 characters | Replaced whole through a tool | None. This is SDV-run's design at four times the size |
| [CSXizhang/star](https://github.com/CSXizhang/star/blob/main/runtime/src/stardew_ai_runtime/companion_memory.py) | Typed entries with ids, and goals with a status | Appended, superseded or revoked, with history kept on disk | Events are written only by the system on a real success, and the three most recent are shown. Superseded entries, completed goals and cancelled goals are not shown. The model sees only a count of archived tasks |
| [Vending-Bench](https://arxiv.org/abs/2502.15840) | A scratchpad, a key-value store, a vector store | The model reads, writes and deletes | None |
| barebones-ai-village (a separate local project by this author) | Per-agent reflections and shared decisions across sessions, and a newer store of records the model creates, revises and discards | Appended at session end by the environment, or edited one record at a time | The goal is a prompt section the model cannot edit |

Reported evidence is thin. Voyager lost 73% of its items without its completion check. Generative Agents scored lower without reflection and lower again without planning. Vending-Bench found that a larger history performed worse and that using memory tools made no difference. StarDojo's paper attributes 21% of GPT-4.1's blocking errors to long-term planning, where the model "often abandons plans prematurely and switches strategies inconsistently". It files "hallucinates task progress" under multimodal reasoning, also 21%. The Stardew open-source projects report no measurements. barebones-ai-village found that a chronological log did not show which commitment was current, and that a stored belief of completion suppressed later work. It established no causal benefit from memory.

Four patterns recur and could transfer to the notebook.

- **Keep standing goals apart from the current step** (StarDojo, StardewAutoPilot, Generative Agents). A rewrite of the step can then no longer erase a later goal. The cost is more prompt text and one more field the model can neglect.
- **Let goals change slowly** (StardewAutoPilot nightly, StarDojo on a finished subtask). Goals are edited at the start of a day or when a step is judged finished. A plan can go stale after a surprise, so this needs a repair trigger.
- **Have the harness record completion from observed effects** (Voyager, star, StardewAutoPilot). This fits SDV-run's checking of claims against effects. Two cautions apply. A recurring task such as daily watering needs a different state from a task done once. The record must state facts the model could observe, not progress against the evaluator's criterion.
- **Edit one item at a time** (star, Voyager). This costs a larger action schema and more ways for an action to be rejected.

A larger free-text note alone has no supporting evidence. The papers were read through a summarising fetch of their opening part. Five statements in this section were corrected on December 2 after the re-reading below: the Cradle, StarDojo, StardewAutoPilot and star rows, and the placement of StarDojo's "hallucinates task progress". Orak's memory and StarDojo's published configuration, both unverified here before, are settled below.

### Step history and the fate of old text (surveyed December 2, 2026)

SDV-run's two step-list replays showed the model rewriting its steps on 73% of turns and treating the list as a strong anchor whether it was right or wrong ([results](PROGRESS.md#the-notebooks-step-list-and-a-measure-of-dropped-steps-december-1)). That raised a narrower question than the survey above: what does the model see of its own past steps, and what happens to a goal or note once it is finished or replaced? Every work above was read again in source and in its paper, and the search was widened to public harnesses for Pokémon. Nothing was executed.

**Stardew Valley and general agents.** SDV-run shows the results of its last five actions.

| Work | Past steps the model sees | Finished or replaced text |
| --- | --- | --- |
| [Voyager](https://github.com/MineDojo/Voyager/blob/main/voyager/agents/curriculum.py) | The previous round only, for at most four rounds per task | Code appends each task name to a completed or failed list. Both lists are shown in full, without a cap, in every task proposal. The acting call and the critic never see them |
| [Generative Agents](https://github.com/joonspk-research/generative_agents) | No transcript. Up to 30 retrieved memories | Schedules are overwritten in place. Past actions stay in the stream and return only if retrieved |
| [Cradle](https://github.com/BAAI-Agents/Cradle) | One previous action and reflection, two screenshots, and the running summary | A replaced subtask is shown once more as the previous subtask and then dropped. Finished work survives only if the model carries it into the next summary |
| StarDojo | One previous action and image, in the paper and in the default code | Nothing is kept for the model |
| [Orak](https://github.com/krafton-ai/Orak), Stardew | One previous action, one reflection on it, the current subtask and the current state | Everything older is stored and never shown. A vector store exists and is unused for Stardew |
| StardewAutoPilot | The last 8 step lines when acting, 15 when writing the next day's script, 40 in the nightly review. Code writes each line | Earlier plans, scripts and reviews are never shown again. Old strategies are filed and not read back |
| BlindWhaleFarmer | The last 25 to 36 lines of thoughts and tool results, written by code | Notes are replaced whole. Lines fall out of the window |
| [duckxy166](https://github.com/duckxy166/stardew-ai-agent) | A growing transcript of the whole in-game day, reset each morning or past 240,000 characters | A rewritten plan section replaces the old text. Lessons and notes are append-only, and the last 60 lines are shown |
| star | Kept by the external agent program's own session and its compaction | See the table above |
| Vending-Bench | The last 30,000 tokens of history, verbatim | Older history falls out. Notes return only if the model reads them |

**Pokémon harnesses.** Each row says whether it rests on code that was read (C), on the harness author or model maker (P), or on third-party write-ups (S). Web pages were read through a summarising fetch, so quoted wording is close and not exact.

| Harness | Step history | Persistent memory | Who checks progress |
| --- | --- | --- | --- |
| [Claude Plays Pokémon, starter repository](https://github.com/davidhershey/ClaudePlaysPokemonStarter) (C) | A growing conversation. At 30 messages the same model writes a summary, which replaces all of it | None beyond the summary | Nobody. Badges, location and inventory are read from game memory and shown on every step |
| Claude Plays Pokémon, the stream (P, S) | The same | A knowledge base the model writes, always in the prompt. Later one file of 32,000 tokens edited by string replacement, then several files ([changelog](https://docs.google.com/document/u/1/d/e/2PACX-1vRIsu2pLI21W4KjfYbN13or8E-8cvJYw570wGMEp4UQU63ZhEh9FPGgj2ark8Yk7Vyrtt9MWq3jnn4h/pub)) | A second "critic" instance reviewed the notes in one run (S). The changelog records the removal of the tooling that told the model it was stuck |
| Gemini Plays Pokémon ([about page](https://rentry.co/gpp-about-20250612), [Google's report](https://arxiv.org/abs/2507.06261)) (P) | A summary about every 100 turns, compressed again every 1,000 | Map memory kept by the harness, later a notepad the model writes | A second instance critiques every 25 turns |
| [GPT Plays Pokémon, FireRed](https://github.com/Clad3815/gpt-play-pokemon-firered) (C) | A summary at 120 steps or 250,000 tokens. After ten summaries they are merged into one | A key-value memory the model writes and deletes, always in the prompt | The same model criticises itself every 55 steps. The harness also marks progress from game memory, and whether the model sees that list was not confirmed |
| Orak, Pokémon (C) | The last 20 steps, summarised again by a model call on every step | A vector store written automatically, with no edit or delete | A reflection call on every step |
| [PokéAgent Challenge](https://arxiv.org/abs/2603.15563) (P) | Compacted past about 20 turns | A retrieved knowledge base | A separate agent that "independently checks whether objectives are truly complete" |

**What the two tables show.**

- **Old text is lost almost everywhere.** Only Voyager keeps finished and failed task names in view, and code writes that list, not the model. No harness keeps a rewritten note visible. They rely on a longer verbatim window and on facts read from game state.
- **No other work lets the acting model rewrite its memory on every action.** Cradle and Orak rewrite a summary or subtask each step in a separate call. The Pokémon harnesses summarise every 30 to 120 steps. SDV-run's notebook invites an edit with every action, and the model takes it.
- **SDV-run's window of past steps is short.** Five action results compare with 8 to 40 lines in StardewAutoPilot, 25 to 36 in BlindWhaleFarmer, a whole day in duckxy166 and 30 to 120 steps in the Pokémon harnesses.
- **The failures match SDV-run's.** Write-ups of one Claude run describe it deleting its Mt. Moon notes, recording the area as cleared and then losing battles on purpose at least eight times (S). Google's report says goals and summaries become "poisoned" with misinformation that takes a very long time to undo (P). The PokéAgent paper lists "memory corruption cascades" and "excessive plan commitment" (P). These are the wrong anchors seen in episodes 2 and 5 of the chained replay.
- **A critic is not a reliable guard.** The Gemini developer writes that its guidance "can often be incorrect" (P), one comparison found a critic repeating the main model's hallucinations (S), and the Claude harness removed its stuck detection (P).
- **Game state is the common guard.** The GPT harness tells its summary to treat game memory as authoritative and to mark each claim as confirmed, inferred or unknown (C). PokéAgent verifies objectives separately. StardewAutoPilot, Voyager and star record completion from results. None of these guards was measured in isolation.
- **Notes held in the prompt were used more than notes the model had to load.** The Claude harness author reports this, and that one always-visible file worked better than a dictionary (P).

**Measurements.** Orak's Stardew scores with GPT-4o were 34.5 zero-shot, 15.6 with reflection, 54.9 with planning and 81.4 with both (Table 4). Its Pokémon scores moved far less, from 33.3 to 38.9. Cradle's ablation changes several modules at once. No work here measured memory alone, and none compared a visible completed list with its absence.

**Hosted API or open weights.** Every memory design found here is text placed in the prompt by client code. None depends on log probabilities, hidden states or state kept by the provider. The Claude starter uses tool calling, image input and prompt caching, and caching only lowers cost. A hosted model therefore does not limit which of these designs SDV-run can use. It limits cost per call and rules out training. Open weights would add fine-tuning, constrained decoding and cache reuse, but the evidence on small models is poor. LLaMA-3.2-3B scored 0.0 on Orak's Stardew task in every configuration, every model of 8B or less scored 0 on its Pokémon task, and the PokéAgent paper states that "No open-source model has completed a Pokémon RPG with harness support."

**Three ingredients SDV-run lacks.** They recur in the harnesses that got furthest in both games. All three were built on December 3, 2026, with the second applied to the step list and not to the plan ([results](PROGRESS.md#the-amended-notebook-add-or-close-steps-a-step-log-and-observed-facts-december-3)).

1. A longer log of past steps that the runner writes and the model cannot rewrite.
2. Memory that changes at intervals, not with every action.
3. Completion taken from game state, not from the model's claim.

**Limits of this reading.** No public source for the Gemini harness was found, so its notepad limits are unverified. The Claude stream after the starter repository is known from the author's changelog, interviews read through write-ups, and observers. The source of the GPT harness for Red and Crystal was not found, and the related FireRed repository was read in its place. The Vending-Bench agent was read in the paper only. StarDojo's Figure 5 and Orak's figure-only prompts were not read.

## Open-source projects

### Designs relevant to SDV-run's open problems

The open problems come from the November 13 review, now recorded in [roadmap.md](roadmap.md) and [issues.md](issues.md). File paths are relative to each repository. Line numbers were approximate and are omitted.

| Open problem | Designs found | Where to read |
| --- | --- | --- |
| Perception beyond a 3-tile radius | A screen-sized character map centred on the farmer with a legend limited to symbols in view, plus a nearest-first object list. BlindWhaleFarmer defaults to 29 × 19 tiles and a 16-tile object scan. duckxy166 adds kind filters and a diff mode that returns only tiles changed since the last look. No project reads the game's actual viewport | [BlindWhaleFarmer](https://github.com/Darianliu23/dsh-stardew-blind-whale-farmer) `BlindWhaleFarmer/Observer.cs`, [duckxy166](https://github.com/duckxy166/stardew-ai-agent) `Observation.cs` and `WorldText.cs`, [luy-0](https://github.com/luy-0/StardewValley-MCP) `QueryWorldHandler.cs` (area queries with truncation flags) |
| Waypoints and macro movement | `move_to(x, y)` backed by A* or breadth-first search in the mod. luy-0 adds exact or adjacent arrival and facing on arrival. NagiBridge offers a numbered menu of currently feasible actions instead of coordinates | [Hunter-Thompson](https://github.com/Hunter-Thompson/stardew-mcp) `Pathfinder.cs` and `CommandExecutor.cs`, luy-0 `NavigateHandler.cs`, [NagiBridge](https://github.com/pendel001/NagiBridge-Remix) `INTENT-MENU.md` |
| Action feedback that names targets and reasons | Structured results with a reason code (`no_path`, `low_energy`), done, skipped and failed counts, and the failed tiles with reasons. amarisaster is a counter-example: it teleports on a path failure and still reports success | duckxy166 `docs/api.md`, [Junimo-MCP](https://github.com/mlkgrnt/Junimo-MCP) `lib/intents.ml`, [star](https://github.com/CSXizhang/star) `job_feedback.py` |
| Pausing the clock during inference | Freeze the clock between calls, as SDV-run does. BlindWhaleFarmer and ValleyWhale also pause the whole game after 120 idle seconds. star holds the pause as a lease that it releases on disconnect, day end or player takeover | star `PlayerMode/DecisionPauseController.cs`, duckxy166 `WorldClock.cs` |
| Transport reliability | Game access marshalled onto the update tick, operation timeouts that abort, no retry of a command that may have executed, status recovery after a lost reply, and an explicit unknown outcome. amarisaster uses an exactly-once file queue | luy-0 `transport.py` and `command_runtime.py`, star `IdempotencyManager.cs`, Junimo-MCP `http_client.ml` |

### Game-control projects read in source

| Project | Stack | Character |
| --- | --- | --- |
| [duckxy166/stardew-ai-agent](https://github.com/duckxy166/stardew-ai-agent) | C# mod hosting MCP over HTTP | About 100 macro tools, freezes the clock while the model thinks, structured reasons, optional built-in agent for several providers, xUnit tests. MIT |
| [Darianliu23/dsh-stardew-blind-whale-farmer](https://github.com/Darianliu23/dsh-stardew-blind-whale-farmer) | C# mod hosting MCP, DeepSeek Harness plugin | Text-only play from one Markdown world document, about 70 macros, built-in DeepSeek loop with persistent notes. MIT |
| [luy-0/StardewValley-MCP](https://github.com/luy-0/StardewValley-MCP) | Python MCP, C# mod over authenticated protobuf TCP | Read-only unless writes are enabled, typed errors, 22 capabilities, about 68 test files. Does not pause. Apache-2.0 |
| [CSXizhang/star](https://github.com/CSXizhang/star) | Python MCP, C# mod over WebSocket | Eight model-facing tools over about 100 operations, receipts, idempotency, a pause lease, memory, 124 pytest files. Apache-2.0 |
| [mlkgrnt/Junimo-MCP](https://github.com/mlkgrnt/Junimo-MCP), [junimo-bridge](https://github.com/mlkgrnt/junimo-bridge), [dsh-junimo](https://github.com/mlkgrnt/dsh-junimo) | OCaml MCP, F# HTTP mod | About 41 intent-level tools with per-tile failure lists. Pausing is a tool the model must call. MIT |
| [pendel001/NagiBridge-Remix](https://github.com/pendel001/NagiBridge-Remix) | Python MCP, C# HTTP mod | The AI plays as a second farmhand process joined over local multiplayer. Numbered action menu, 153 tools. PolyForm Noncommercial |
| [Hunter-Thompson/stardew-mcp](https://github.com/Hunter-Thompson/stardew-mcp) | Go MCP, C# mod over WebSocket | Observes ±10 tiles, 11 tools with A* movement, no pause, no agent loop in the current code, no tests or license |
| [amarisaster/StardewValley-MCP](https://github.com/amarisaster/StardewValley-MCP) | Node MCP, C# mod over a file queue | AI companions driven by scripted state machines, fire-and-forget replies. Apache-2.0 |
| [krafton-ai/Orak](https://github.com/krafton-ai/Orak) | Python MCP, closed-source state mod | The agent chooses macros backed by keyboard and mouse inputs. The game pauses during inference. The prompt shows the one previous action and a refreshed state. MIT |
| [Lixeer/ValleyServer](https://github.com/Lixeer/ValleyServer) | C# dedicated server with a ValleyWhale MCP mod | Its MCP configuration matches BlindWhaleFarmer word for word. Which came first is unknown. Apache-2.0 |
| [vehemont/sdv-mcp](https://github.com/vehemont/sdv-mcp) | Python | Reads save files only, 58 tools. Each result carries a freshness stamp so the model can detect stale data. MIT |

### Other projects

- **Game control, triaged from READMEs and file trees only:**
  - [Zsh123456-BOOP/stardew-together](https://github.com/Zsh123456-BOOP/stardew-together): an executor where the model sets goals and a program handles pathfinding and repeated farm work.
  - [578287897/StardewAutoPilot](https://github.com/578287897/StardewAutoPilot): daily planning, nightly review and per-day play logs. It has not yet met its own target of 24 unattended hours and 30 game days.
  - [amy2022525-sketch/stardew-agent-bridge](https://github.com/amy2022525-sketch/stardew-agent-bridge): one writer at a time, no debug shortcuts, a shared action log.
  - [fintanislost/frobby](https://github.com/fintanislost/frobby): a mod-testing framework with an MCP runner.
  - Smaller MCP servers: [convexwf/stardew-agent](https://github.com/convexwf/stardew-agent), [zhaoyan42/stardew-valley-agent](https://github.com/zhaoyan42/stardew-valley-agent), [shylux/StardewMCP](https://github.com/shylux/StardewMCP), and the cortico-world-stardew plugins by [Kpect10086](https://github.com/Kpect10086/cortico-world-stardew) and [GreedyShark592](https://github.com/GreedyShark592/cortico-world-stardew).
  - No MCP tool layer found: [NguyenHuynhPhuVinh/StardewValleyMCPMod](https://github.com/NguyenHuynhPhuVinh/StardewValleyMCPMod), [montage0921/stardew-claude-companion](https://github.com/montage0921/stardew-claude-companion), [Edgar1115/StardewAgent](https://github.com/Edgar1115/StardewAgent).
- **Data-only MCP servers:**
  - [HeptaneL/stardew-mcp-server](https://github.com/HeptaneL/stardew-mcp-server) with [HelloStardew](https://github.com/HeptaneL/HelloStardew) (calendar).
  - [HeptaneL/stardew-agent](https://github.com/HeptaneL/stardew-agent) and [OmniStormX/SmartNPC](https://github.com/OmniStormX/SmartNPC) (NPC dialogue and behaviour).
  - [missymessa/mcp-stardewvalley](https://github.com/missymessa/mcp-stardewvalley) (wiki and SMAPI documentation search).
  - [Zhang-986/Stardew-Sage](https://github.com/Zhang-986/Stardew-Sage) (assistant).
  - [ValorJL/stardew-valley-ilspy-mcp](https://github.com/ValorJL/stardew-valley-ilspy-mcp) (decompilation help for modders).
  - `stardew-wiki-mcp` on npm.
- **No usable code:** [gnuWatchesU/stardew-mcp](https://github.com/gnuWatchesU/stardew-mcp) is empty. [olssonandrew/stardew-mcp](https://github.com/olssonandrew/stardew-mcp) has one file. "Stardew Hybrid" is described only in a [blog post](https://github.com/Sky-Ultra/Firefly) as a local combination of star and Together.
- **Adjacent, not MCP:**
  - [WeihaoTan/StarDojo](https://github.com/WeihaoTan/StarDojo), SDV-run's base.
  - [Pluto0508/StardewAgent](https://github.com/Pluto0508/StardewAgent), see the training section above.
  - [kogazz/stardew-llm-agent](https://github.com/kogazz/stardew-llm-agent) and the StardewGPT mods, for NPC chat.
  - [pandapanda135/stardew-bot-framework](https://github.com/pandapanda135/stardew-bot-framework) and [utmittal/stardew-botplay](https://github.com/utmittal/stardew-botplay), scripted bots.

### Lineage

- `niabchan/stardew-ai-agent` is a GitHub fork of duckxy166. The two `KovacBro` projects build on duckxy166.
- ValleyWhale's MCP configuration duplicates BlindWhaleFarmer's.
- Junimo-MCP still supports NagiBridge's HTTP backend.

## Method and limits

- **Projects searched:**
  - GitHub repository and code search
  - PyPI and npm
  - MCPMarket
  - the awesome-dsh-plugins directory
  - a coding-agent game-control survey in `st22nestrel/VLM-Gameplay-Framework`
  - English and Chinese web search
  - Glama was unavailable.
- **Papers searched:** the arXiv API and web search. No other databases were searched.
- **How code was read:** through `gh api`, without cloning, installing or running anything. The eleven projects in the source table were read by three parallel agents. Claims seen only in a README are marked as such or left out.
- **Claims checked directly in source:**
  - Hunter-Thompson's scan radius
  - BlindWhaleFarmer's map size and pause settings
  - duckxy166's clock freeze
  - star's pause controller
  - the ValleyWhale duplication
  - Pluto0508's PPO trainer and reward
- **Paper claims:** checked against arXiv abstracts. Orak's fine-tuning details and StarDojo's RL statements were read from the papers' HTML. Orak's RL appendix was not reached in full.
- **Re-reading of December 2:** six parallel readers covered the memory and step history of every work in the two memory sections, in source through `gh api` and in each paper's HTML. StarDojo was also read in the local checkout. Two more readers covered the Pokémon harnesses through web search and public repositories.
- **RL scan:** keyword-based. A project could train a model without naming it in its README or file names.
