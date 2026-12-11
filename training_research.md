# Training research: an open-weight track

Started December 9, 2026. This document belongs to a second track of SDV-run that runs beside the main one. The main track uses a closed model (GPT-6 Luna) through an API. This track asks what it would take to train an open-weight model to play. Neither track replaces the other.

This phase is research and a written comparison. Nothing was trained, no model weights were downloaded, nothing was bought, no game was launched and no paid call was made.

## How to read this document

**Status.** All eight sections are written, as of December 10, 2026. Each was written in its own unit and carries its own limits. The document is a research comparison. It reports no experiment.

**Labels on claims.** Each claim carries one of the labels below. The first three are the main ones.

- *(read)* means the statement was read in the cited source during this session.
- *(inferred)* means it is this document's reasoning from sources that are cited beside it.
- *(owner)* means it is the owner's statement or decision, as recorded in the project or given in this session.
- *(fetch)*, or *(read, through a fetch)*, means the page was read by a separate fetch that reported quotations, and not opened by this session directly. *(fetch summary)* marks the less reliable case where the fetch summarised a part it did not return word for word.
- *(read, local)* means a folder or file on this machine was listed or counted. *(search result)* means the statement was seen only in the text a web search returned.

A source inside the project is cited as a file and line. A source outside it is cited with a link.

**Which version of the project documents was read.** The main track's documents were changing while this was written. They were read in the main checkout's working tree on December 9, 2026, which held uncommitted changes on top of commit `bebb9cb`. Line numbers refer to that state and will drift. Each later section notes whether the documents were checked again. Line numbers refer to commit `834a18b`. In a final pass on December 10 every cited line was compared with that commit and seven citations that had drifted were corrected. An independent check then found two more that did not support their claims, which were also corrected. The main track has committed again since, so its working tree no longer matches these line numbers.

**The API track is a reference and not a template.** The open-weight track may reuse any part of the API track's structure, and does not have to use or match it *(owner, December 9)*. Some of that structure was chosen for a model that is paid for per call and cannot be changed. The aim is a track that ends up as well structured, by whatever structure fits an open-weight model.

## 1. Where the project stands

### What the project has already said about training

- Training was the second of the project's two parts from the start: "improving its play through training, such as fine-tuning or reinforcement learning" (`roadmap.md:5`) *(read)*. No training has been done (`roadmap.md:7`) *(read)*.
- The roadmap's position on feasibility is one paragraph (`roadmap.md:146`, "What training would need") *(read)*. Reinforcement learning in the live game "is not feasible yet", for three stated reasons: the game runs in real time on one instance at about 4.6 seconds per decision, the current model cannot be trained, and no reward has been validated. It names two routes as feasible sooner. One is carrying written lessons between episodes without changing weights. The other is "fine-tuning an open-weight model on filtered traces".
- The owner expects training to use an open-weight model, because a training loop through a paid API is not feasible (`roadmap.md:85`, owner's note of November 29) *(read)*.
- The same passage names two pressures that an open-weight model inherits (`roadmap.md:85`) *(read)*. A Viewport observation lists about 730 tiles that a smaller model must read on every decision. The traces of the present phase are the likely training data, "and their value depends on the action set staying stable".
- The Deferred table holds three rows this track touches (`roadmap.md:141-144`) *(read)*. Learning across episodes, fine-tuning and reinforcement learning were to reopen once the farm criterion was met, which happened on November 29. Decision trees or scripted policies reopen when "a reference player or a low-level controller is needed", with the note that they "would not choose goals, so they would not replace the model". Human labelling of past actions reopens when "a training method that needs labels has been chosen".
- An earlier attempt at labelling left three lessons (`roadmap.md:166`) *(read)*. A labeller needs to know what the model could see, should judge actions and not plans, and should record whether a bad stretch had a harness cause.

### What the project's survey found on training

- "Few projects in either group train a model, and RL is close to absent" (`related_work.md:89`) *(read)*.
- Orak fine-tuned Llama-3.2-1B and 3B on about 11,000 expert trajectories from GPT-4o and o3-mini. Its fine-tuning results table has no Stardew column (`related_work.md:94`) *(read)*.
- StarDojo's paper describes support for an RL agent, parallel instances and a per-step reward, and reports no RL training (`related_work.md:93`) *(read)*.
- Pluto0508/StardewAgent holds a PPO trainer with a hand-shaped weed-removal reward and a LoRA fine-tuning script for Qwen2.5-VL-3B. It has no published results (`related_work.md:95`) *(read)*.
- The evidence on small open models is poor. LLaMA-3.2-3B scored 0.0 on Orak's Stardew task in every configuration, and every model of 8B or less scored 0 on its Pokémon task (`related_work.md:170`) *(read)*.
- The survey of December 9 leaves weight training out "because a parallel survey covers it" (`related_work.md:50`) *(read)*. That parallel survey is section 3 of this document. Works that the December 9 survey already covers for goal-finding (Voyager, OMNI, ELLM, Motif, Reflexion and others) are taken up here only for how they train.

These statements are the main track's reading of those sources. Section 3 reads the training-related sources again and does not rely on them.

### What the current model does, and why

The setup: GPT-6 Luna plays a six-day stay on the farm and in the farmhouse, starting from a fresh Spring 1 save with 15 gift parsnip seeds (`README.md:9`). The roadmap's protocol names Radius3 observations (`roadmap.md:27-33`). The episodes of December 8 and 9 used Viewport, in which the model sees the whole screen as a list of labelled tiles (`PROGRESS.md:968-1001`). It acts through eight actions with one action per call, and keeps a notebook *(read)*.

- **It closes the farming loop.** Three series of five episodes shipped 66, 66 and 74 of 75 parsnips (`roadmap.md:95`), and the series with long moves that followed shipped 71 (`PROGRESS.md:1074`) *(read)*.
- **It does almost nothing else.** In the five completed episodes of December 8 and 9, no day had another mechanic between the last farming action and bed. Bedtimes ran from 6:00 to 10:20 in the morning with 186 to 270 of 270 energy left (`PROGRESS.md:1041`) *(read)*.
- **It supplies its own goal, and the goal is money by a deadline.** "Although there's no explicit goal mentioned, I aim to maximize revenue from selling my crops" (`PROGRESS.md:1045`) *(read)*.
- **Under that goal most of its choices are correct.** Sleeping does bring the harvest sooner, Fiber is worth about 1g, and seeds planted late cannot mature in time (`PROGRESS.md:1046`) *(read)*.
- **Wording moves the opening plan.** In a replay of the opening decision, an objective that stated a second aim (a cleared, organized farm) put a clearing step into 20 of 20 opening plans, against 0 of 20 as recorded. Whether such a step is carried out in play is unknown (`PROGRESS.md:1078-1109`) *(read)*.
- **Intentions are reversed between calls.** Each completed episode has a stretch of five to ten trips in and out of the farmhouse door (`PROGRESS.md:1048`) *(read)*.
- **More reasoning changed little.** High effort gave about 75% more reasoning per call for about 7% more cost, and Springs 1 to 5 read the same (`PROGRESS.md:1011`) *(read)*.

### The main track's direction as of December 9

- Building on the farm-only stage stops (`roadmap.md:118`) *(read, owner's decision)*.
- A stated motivation in the objective is now acceptable where evidence supports it (`roadmap.md:119`) *(read, owner's decision)*.
- What follows is not decided. The audit recommends the town and shop with a longer stay (`roadmap.md:124`) *(read)*.

### Added on December 10: the first episode with two aims

The main track ran one farm episode whose objective states two aims, earning money and a cleared, organized farm. This was read after the rest of this section was written (`PROGRESS.md:1113-1166`) *(read)*.

- The same model on the same farm used its days. It made 2,288 model calls against 270 to 297, stayed up until evening on five of six days, made 686 clearing uses, shipped 15 parsnips and 488 other items, and earned 1,315g against 525g to 541g.
- It took 3 hours 48 minutes and cost $9.46.
- The main track's reading is that the objective is the lever the four earlier changes were not, and that what the model did "is a routine and not yet play in the owner's sense" (`PROGRESS.md:1157`).
- About a quarter of the episode went on three faults, the largest being that a full inventory gives the model no sign (`PROGRESS.md:1153`).
- It is one episode.

Two consequences for this track, both *(inferred)*. First, what a prompted model does with its day turns on the stated objective, so a training signal and the objective have to be designed together. Second, a six-day episode in which the model works through each day is about eight times longer than a six-day parsnip-loop episode, which makes the pace limit in section 2 bind harder.

### What this means for the training track

Each point below is *(inferred)* from the passages cited above.

1. **A reward of money or parsnips shipped would train toward what the API model already does.** The model already adopts that target without being asked, and plays close to the best available under it. A training signal has to say something about the rest of the day, or it reproduces the parsnip loop followed by sleep. Section 6 takes this up.
2. **The task to train on is about to change.** The farm-only stage has stopped and the town is the likely next step. Traces from the six-day parsnip protocol describe a task the main track is leaving. The roadmap's own caution applies: the value of traces depends on a stable action set. This limits how much should be built on the existing traces now.
3. **The ceiling of the farm task is low for training as well.** An episode ships at most 15 parsnips and most ship 13 to 15. A trained model could match the API model on this task and show nothing more. A first experiment on this task can test whether training works at all. It cannot show better play.
4. **The known failures are not ones that more examples of the same play would fix.** Reversed intentions and an unvalued day appear in the traces themselves. Supervised training on those traces would copy them unless the traces are filtered or relabelled.
5. **Open-weight models start from a weak position on this kind of task.** The project's survey records a score of 0.0 for a 3B model on Orak's Stardew task. StarDojo's paper adds three larger open models as prompted agents: Llama 4 Maverick at 7.7%, Qwen2.5-VL-72B at 6.7% and Gemma 3 27B at 4.0% task success, against 12.7% for GPT-4.1 ([Table 3](https://arxiv.org/html/2507.07445v2)) *(read, through a fetch)*. Those tasks and that interface differ from this project's. Section 7 takes up the models available now.

### Pace, in the project's own figures

- About 4.6 seconds per decision on one instance (`roadmap.md:85`, `roadmap.md:146`) *(read)*.
- 400 decisions in 31 minutes for $0.2259 in the November 20 run (`roadmap.md:69`) *(read)*. That is about 13 decisions a minute *(inferred)*.
- Recent episodes take 270 to 305 model requests each and cost about $1.01 to $1.09 with the whole screen in view (`PROGRESS.md:980`, `PROGRESS.md:994-1001`) *(read)*.
- A finished day has taken about 100 decisions because the model goes to bed early. A day in which the model stays awake would take 600 to 1,200 (`roadmap.md:31`) *(read)*.

Section 2 measures the pace from the traces and sets each training approach against it.

## 2. The feasibility limit, and what could raise the rate

Written December 10, 2026. The main documents were checked again before writing, and the two-aims episode above is included in the counts.

### The measured rate

A read-only pass over every farm-stage trace in the main checkout (`runs/*/episode.jsonl`) gave these figures *(read, counted in this session)*. The count was made on December 10 and covers the 49 episodes recorded up to `20261209-farm-viewport-order-2`. Episodes recorded later are not in it. Elapsed time runs from an episode's first request to its last event. The token column is the median over episodes of each episode's own median.

| | Episodes | Decisions | Minutes | Decisions a minute | Median input tokens per decision |
| --- | ---: | ---: | ---: | ---: | ---: |
| All farm-stage traces | 49 | 17,581 | 1,420 | 12.4 | |
| Whole screen in view (Viewport) | 30 | 10,137 | 891 | 11.4 | about 30,400 |
| Three tiles in view (Radius3) | 19 | 7,444 | 529 | 14.1 | about 6,100 |

- The owner's figure of about 300 decisions in 30 minutes *(owner, from the brief for this track)* is 10 a minute. The traces give 11 to 14.
- The median model reply took about 2.3 seconds in both views at medium effort, and about 3.6 seconds when reasoning summaries were requested. The median action took 0.9 to 1.0 seconds in the game.
- Under Viewport a decision takes about 5.3 seconds in all on average, with a median of 4.7. In the two-aims episode the median was 5.5 seconds.
- The game clock is paused while the model thinks (`pilot.py:1656-1665`), so a slow model costs wall time and not game time.
- The slow rate is a concern for both tracks *(owner, December 10)*. The API track is bound by the speed of the API call. A local model could turn out slower or faster than that.

**Where the time goes** *(inferred from the figures above)*. Of about 5.3 seconds, the model accounts for 2.3 to 3.6. The remaining 1.7 to 3 seconds are the action itself, the wait for the camera and the player to settle (300 ms of unchanged geometry, `README.md:106`), and observing the state. A model that answered instantly would therefore reach roughly 20 to 30 decisions a minute on one instance, and no more. The rest of the gain has to come from the game side.

**A local model could be slower, not faster** *(inferred, not measured)*. A Viewport decision sends about 30,000 tokens. Whether a model on this laptop reads that in less than the API's 2.3 seconds is unknown, and section 7 takes it up. If it does not, the rate falls below the present one. A smaller observation helps twice, in reading time and in what a small model can attend to.

### What the rate means in wall-clock time

At 12.4 decisions a minute on one instance, running without a break *(inferred)*:

| Live decisions | Time |
| ---: | --- |
| 10,000 | 13 hours |
| 100,000 | 5.6 days |
| 1,000,000 | 56 days |
| 200,000,000 | 31 years |

An outcome such as money earned or items shipped arrives once per episode or once per game day, not once per decision.

- A parsnip-loop episode is 270 to 305 decisions and about 25 minutes, and gives one outcome.
- The two-aims episode was 2,288 decisions and 3 hours 48 minutes. Both episodes cover the same six game days and end on the morning of the seventh. In the two-aims episode that is about 380 decisions and 38 minutes for each game day, below the 600 to 1,200 the roadmap allows for a day in which the model stays awake.
- One hundred six-day episodes of that kind would take about 16 days of unbroken play on one instance *(inferred)*.

Everything recorded so far in the farm stage, 17,581 decisions, is about one day of unbroken play.

### What each approach needs against that

The amounts of experience below are orders of magnitude. Section 3 gives the sources.

| Approach | Live decisions it needs | Against 12.4 a minute |
| --- | --- | --- |
| Reinforcement learning of a small network from game-state rewards | Millions to hundreds of millions. A PPO agent for the Junimo Kart minigame trained for about 200 million steps, and an exploration experiment plans to start at about 1 million *(read, through a fetch, see below)* | Not feasible at this rate. It needs a gain of a hundred times or more, which only a faster game or a simulator could give |
| Reinforcement learning that updates a language model from episode outcomes | 5,000 to 1.5 million steps in published work, all in small fast worlds (section 3) | 15,000 decisions take about 20 hours and 500,000 about 28 days. Feasible only at the low end, or with several instances |
| Supervised fine-tuning on trajectories | None to train. Orak used about 11,000 expert trajectories (`related_work.md:94`). The live game is needed only to evaluate a trained model | The rate limits evaluation and not training. Five six-day parsnip-loop episodes take about 2 hours, and five six-day episodes with full days about 19 hours |
| Offline and model-based methods | None to train, if recorded traces are enough. Section 3 found offline data alone trailing methods that also played live, and section 5 weighs it | As above. The limit is how much recorded experience exists and how varied it is |
| Human feedback or preference labels | None, when the labels are put on recorded decisions | The limit is the labeller's time and not the game |
| A decision tree or scripted player | None to build. As a source of traces it has no model latency | Roughly 20 to 30 decisions a minute, so about 30,000 to 40,000 a day on one instance *(inferred)* |
| Retrieval or fine-tuning on game knowledge | None to train | Evaluation only |

The pattern *(inferred)*: methods that learn from recorded experience are limited by evaluation, which the present rate can carry. Methods that learn by acting in the game are not feasible on one real-time instance, and their feasibility depends on the options below.

### What could raise the rate

In the table below a cell with no label is *(inferred)*.

| Option | What is known | Status |
| --- | --- | --- |
| Learning from recorded traces | 17,581 farm-stage decisions exist, each with the state before, the action, the state after and the observed effects. Replaying a recorded decision needs no game: the main track sent one opening request 80 times for $0.018 (`PROGRESS.md:1078-1109`) | Available now at no cost. The traces carry no reward, come from one model, and mostly repeat one routine. Only the two-aims episode shows the model working through each day |
| A smaller observation and a fast local model | Removes up to the 2.3 to 3.6 seconds of model time | Raises one instance to at most 20 to 30 a minute. Not measured |
| A scripted player in place of the model | No model time at all | Same ceiling. It produces only the behaviour that was scripted |
| More done per decision | A low-level controller that carries out a chosen task turns one model decision into many game actions. Orak's agent waters every dry crop with one command (`related_work.md:30`) | Raises useful work per decision and does not raise the game's rate. The main track gives the model no compound action a player lacks, so whether the training track may differ is the owner's decision |
| Several instances at once | StarDojo's paper says its mod "Allows multiple headless environment instances to run concurrently", gives each game "a unique port number", and "supports headless operation through the X Virtual Framebuffer (Xvfb)" for "Linux systems without graphical interfaces" ([StarDojo, sections 1 and 3.2 and appendix C](https://arxiv.org/html/2507.07445v2)) *(read, through a fetch)*. Its README lists the parallel script as "Linux only" (`StarDojo/README.md:88`) and the mod accepts a `--port-id` argument (`StarDojo/StardojoMod/ModEntry.cs:69`) *(read)* | Documented by others, on Linux. Not available here: this project allows one run at a time (`README.md:68`), refuses to start if a game process exists (`comparison_runtime.py:193`), uses one fixed port and needs the window in the foreground. The gain is linear in instances, so ten instances give about 120 to 300 decisions a minute |
| Running the real game faster than real time | The Junimo Kart project patches the game's tick so that one drawn frame runs many simulated frames, which its author calls the speed-up ([repository](https://github.com/wwqcleverghost/junimo-kart-ppo)). An exploration project plans a mod that "uncaps the frame rate and skips drawing" and marks this "Unproven" ([issue](https://github.com/buurdrengen/SDV-ML-experiments/issues/1)) *(both read, through a fetch)* | Shown for one minigame. Unproven for the whole game. Neither source states the multiple reached. This project's settle waits are in wall-clock time and would have to be counted in game ticks instead |
| A simplified simulator | A fishing project built a simulator of that minigame from the decompiled game code and reports about 8,000 steps a second. It has not tested the trained policy in the real game ([repository](https://github.com/TanmayLimje/Stardew-Valley-Fisher)) *(read, through a fetch)*. No simulator of farming was found in two searches | Would have to be built. The gain is thousands of times. The cost is that a policy learns the simulator and not the game, and nothing found shows transfer to the real game |

Two things that look like speed-ups and are not *(inferred)*:

- **Mods that speed the clock.** No Wait Valley runs the in-game clock at 200% to 300% ([mod page](https://www.curseforge.com/stardewvalley/mods/no-wait-valley)) *(read, through a fetch)*. A faster clock shortens the day and leaves each action as slow as before, so it lowers what fits in a day.
- **Dedicated-server projects.** JunimoServer runs the game in Docker as an always-on multiplayer host and needs a Steam account that owns the game ([repository](https://github.com/stardew-valley-dedicated-server/server)) *(read, through a fetch)*. It shows the game running unattended on Linux. Its pages do not say whether it draws, how much a copy uses, or whether several copies can share a machine.

### What several instances or a Linux machine would need here

Each point is *(inferred)* unless a source is cited.

- A build of the patched mod that runs away from this Mac. The roadmap already lists "a portable mod build" among what a benchmark would need (`roadmap.md:148`).
- A runner that takes a port and a save per instance, in place of one fixed port and one profile.
- A runner that does not depend on a focused window. The focus helper is a macOS program (`README.md:135`).
- A copy of the game on the Linux machine. Whether one purchase may run several copies at once was not checked.
- A machine to run it. Cost is taken up in section 7.

**An inconsistency worth settling first.** The README says the game "pauses when it loses focus" (`README.md:106`), and `issues.md:36` says the same. The mod sets `Game1.options.pauseWhenOutOfFocus = false` (`StarDojo/StardojoMod/ModEntry.cs:52`) *(all read)*. Both cannot be the whole story. The owner confirms that on the API track an episode shuts down when the game leaves the foreground, and has not checked whether that can be changed *(owner, December 10)*. The runner has its own focus check that ends a run (`comparison_runtime.py:343`), so the shutdown may be the runner's guard and not the game pausing *(inferred, not tested)*. What the game itself does when unfocused with the mod's setting in place decides whether two instances can run on this Mac at all. It is listed under "Proposed for the main documents".

### Reading

Each point is *(inferred)*.

1. **The present rate rules out learning by trial in the live game on one instance.** This agrees with the roadmap (`roadmap.md:146`), now with a count behind it.
2. **It does not rule out training.** Training on recorded experience needs the game only for evaluation, and five episodes per checkpoint is within reach.
3. **The cheapest gains come first.** Recorded traces cost nothing. A smaller observation and a local model need no change to the game. Several instances on Linux is the only large gain that others have documented for this game, and it needs a portable mod build. A faster game loop and a simulator are the only routes to the millions of steps that reinforcement learning from scratch needs, and both are unproven for farming.
4. **Evaluation should be designed to be short.** A six-day episode with full days takes almost four hours. A training track that needs many evaluations will want a shorter test, such as a single game day from a saved state, alongside full episodes.

### Limits of this section

- External pages were read through a fetch that returns quotations and summaries. The quoted words are the fetch's report of the page. The pages were not opened a second time to check them.
- A mod named Turbo that is said to change the game's execution speed appeared in a search result. Its pages could not be read (the two addresses tried returned errors), so nothing here rests on it.
- No instance was launched, so every statement about several instances, Linux or speed is from documents.
- The split of the 5.3 seconds between the action, settling and observing was not measured separately.
- Searches for a farming simulator and for running two copies on macOS were few (two and one). Absence here is weak evidence.

## 3. How others have trained or adapted models to play games

Written December 10, 2026. The main documents showed no further change when this section was started.

**How these sources were read.** Twenty-six sources were read through a fetch that returns quotations and summaries. Long pages were returned only in part. A statement marked *(fetch)* was reported as a quotation or a direct reading of the page. A statement marked *(fetch summary)* comes from the fetch's own summary of a part it did not return word for word, and is the less reliable kind. Nothing in this section was recalled from memory. Where a source disagrees with itself, the disagreement is stated.

**Spot-check after writing.** Seventeen of the twenty-six sources were read a second time by separate fetches that were asked open questions and were not told the figures already written here. Each paged through the paper's HTML until the text was returned word for word, appendices included. The seventeen are Orak, LLaMA Rider, diff history, GLAM, TWOSOME, RL4VLM, Pokémon Red, DreamerV3, Crafter, Metamon, the PokéAgent Challenge, VPT, STEVE-1, Dungeons and Data, Deep RL from human preferences, PEBBLE and Motif. Three were not returned whole: Orak's appendices from Q onward, the last third of the PokéAgent Challenge paper, and DreamerV3's supplementary sections. For these, every figure in the tables below matched the paper's text unless the cell says otherwise, and the corrections the check produced are already applied. Figures that sit only in plots were not seen.

**Second read of the other nine.** Before the document was committed, the nine sources left out of that check were read a second time in the same way: StardewAgent, Junimo Kart, the NetHack Learning Environment, Decision Transformer, SIMA, BASALT, Eureka, ELLM and Reflexion. Their figures matched, with four changes that are applied below: a missing term in Junimo Kart's reward, a weaker statement on StardewAgent's trainer, no step count for ELLM in Crafter, and the size of Decision Transformer's Atari sample. Parts not reached: the later appendices of Eureka and ELLM, and the table holding the NetHack environment's speed, which stays a *(fetch summary)*.

**StardewAgent, read directly.** At the owner's request this session then opened the repository's own files, without a fetch in between: the trainer folder (training entry, pipeline, PPO, buffer, reward, configuration), the fine-tuning script with its data and loader, the model provider and the run script. The row below is rewritten from that reading. The two earlier passes had each described parts of it, and neither had shown that the training code cannot run as written. The arXiv HTML prints some numbers twice in a row ("1888018880"), and those were read as the single number. The other nine sources were read a second time later, as the next paragraph says.

A cell with no label was reported by the fetch without a quotation and has the standing of *(fetch summary)*.

Each row answers the five questions set for this survey: the model, where the training signal came from, how much experience it needed, how it dealt with a slow game, and what it cost.

### Language models adapted to play

| Work | Model | Training signal | Experience | Slow game | Cost |
| --- | --- | --- | --- | --- | --- |
| [Orak](https://arxiv.org/abs/2506.03610) | Llama-3.2-1B and 3B, supervised fine-tuning. LoRA or full is not stated *(fetch summary)* | Trajectories written by larger models, "e.g., GPT-4o and o3-mini", keeping the runs with the highest game score *(fetch)* | "approximately 11k samples" selected (section 4), each then rewritten into 10 more, which "expands the dataset by a factor of 11" (appendix O). Table 8 gives 110K and appendix P.2 gives "105,502 data points" used after dropping those that were too long *(fetch)*. The paper does not join these figures itself. Reading 11k as the count before augmentation is *(inferred)* | Offline data. Section 5.7 names three games that need pausing (Street Fighter III, Super Mario, StarCraft II). Appendix J.4 says of Stardew Valley that "the game is paused to prevent in-game time from progressing" during inference, which section 5.7 does not list *(fetch)* | 4 A100 GPUs with 80 GB each, one epoch. Elapsed GPU time of 1.7 hours for the 1B model and 4.2 hours for the 3B model. The table does not say whether that is for each GPU or in total *(fetch)* |
| [Pluto0508/StardewAgent](https://github.com/Pluto0508/StardewAgent) | Training code that is scaffolding and was not run as written. A LoRA script names Qwen2.5-VL-3B at rank 16. A PPO class is written for a small network on a numeric state *(read, files opened by this session at commit `c959ec7`)* | A hand-written reward for one task, removing a weed: +20 for a removed weed, +0.3 a step for the right tool, -0.01 a step. No other file imports it. The fine-tuning data is 50 examples about everyday decisions, none about the game, and the prepared file holds 50 identical rows with the placeholders unfilled *(read)* | None | Not applicable | None. The actor's training step and its entry point are empty, the fine-tuning script calls methods it does not define, and the PPO class is never instantiated. The only path that runs drives a prompted Qwen2.5-VL-72B through StarDojo by API *(read)* |
| [LLaMA Rider](https://arxiv.org/abs/2310.08922) | LLaMA-2-70B-chat with QLoRA *(fetch)* | The model's own successful trajectories, collected by exploring with error messages from the environment as feedback. No teacher and no human | "merely 1.3k instances of collected data" *(fetch)* | The MineDojo simulator with scripted skills as actions. No speed figure | 4 A100 GPUs *(fetch summary)*. Hours not stated |
| [diff history](https://arxiv.org/abs/2312.07540) | GPT-2 at about 127M parameters (120M in one appendix). The paper names no adapter method, so full fine-tuning is likely and is not stated *(fetch)* | Imitation of a scripted bot, AutoAscend, the "leading symbolic bot" for NetHack *(fetch)* | The bot was run on 10,000 seeds and sampled to 500,000 chunks of 64 steps *(fetch)* | Offline data from a fast text game | Two A100 GPUs with a budget of 48 hours a run. The time actually used is not stated *(fetch)* |
| [GLAM](https://arxiv.org/abs/2302.02662) | Flan-T5 at 780M parameters, updated in full by PPO *(fetch)* | The environment's reward in BabyAI-Text, a small text grid world | 1.5 million steps *(fetch)* | 32 environments in parallel on CPUs and four copies of the model. The paper says online reinforcement learning of a language model "easily became intractable" on one copy *(fetch)* | 8 A100 GPUs an experiment, and 18,880 A100 GPU-hours in all for experiments and ablations *(fetch)* |
| [TWOSOME](https://arxiv.org/abs/2401.14151) | LLaMA-7B with LoRA (4.2M trained parameters), by PPO *(fetch)* | The environment's reward in Overcooked and VirtualHome | 50,000 to 500,000 steps configured. Convergence reported at 10,000 and 80,000 samples on two tasks *(fetch summary)* | Small simulated worlds, four in parallel *(fetch summary)* | One A100 40GB GPU *(fetch summary)*. The paper notes that "training a PPO agent from scratch is far faster and cheaper than finetuning an LLM" *(fetch summary)* |
| [RL4VLM](https://arxiv.org/abs/2405.10292) | LLaVA-1.6 on Mistral-7B, by PPO after a supervised stage. One appendix says LoRA and another says all components are trained directly *(fetch)* | Task reward in card games and ALFWorld. The supervised stage used data from GPT-4V | Results are reported over the first 15,000 steps for the card games and 5,000 for ALFWorld. A total budget is not stated *(fetch)* | The model is the slow part: "roughly 30 hours to run 15k environment steps", and "roughly half a year to run 2 million environment steps" *(fetch)* | One machine with 8 A100 GPUs, of which a run used one or four. At most 36 hours a curve *(fetch)*. Removing the model's written reasoning "results in a significant decrease" in performance *(fetch)* |

### Small networks trained from reward

| Work | Model | Training signal | Experience | Slow game | Cost |
| --- | --- | --- | --- | --- | --- |
| [Pokémon Red by reinforcement learning](https://arxiv.org/abs/2502.19920) | An actor-critic network of 2M parameters, or 4M for the recurrent variant *(fetch)* | A shaped game reward with terms for events, navigation, healing and levels. No human data | Total steps per run are not stated. 32 workers of 2,048 steps each make one batch | An emulator at "≈9403 steps per second" on one desktop CPU, which is about 392 decisions a second since one decision spans 24 frames. 32 parallel workers, fast text and battle animations turned off *(fetch)* | About 36 hours a run. A recurrent variant on CPU took 24 days *(fetch)* |
| [Junimo Kart PPO](https://github.com/wwqcleverghost/junimo-kart-ppo) | A two-layer network of 256 units *(fetch)* | A shaped reward: +0.1 a new tile or coin, -5 a life lost, a further -20 when the game is over, +10 for finishing *(fetch)* | About 200 million steps *(fetch)* | The real game, with the tick patched so that one drawn frame runs many simulated frames, and one decision every three frames. The multiple is not stated *(fetch)* | Hardware and time not stated. After about 200 million steps it finished 29 to 88 percent of runs, depending on the level *(fetch)* |
| [DreamerV3](https://arxiv.org/abs/2301.04104) | A learned world model with an actor and a critic, in sizes from 12M to 400M parameters *(fetch)* | Sparse game reward in Minecraft, no human data | 100 million environment steps to find diamonds *(fetch)* | The policy is trained inside the learned model. Episodes run at 20 steps a second, so 100 million steps is about 1,400 hours of game time *(inferred from the paper's figures)* | One A100 GPU for 9 days *(fetch)* |
| [NetHack Learning Environment](https://arxiv.org/abs/2006.13760) | A recurrent network *(fetch)* | Game score | 1 billion steps *(fetch)* | A fast text game, about 14,400 steps a second on a laptop *(fetch summary)* | Not stated |
| [Crafter](https://arxiv.org/abs/2109.06780) | DreamerV2, PPO and Rainbow baselines | +1 for each achievement unlocked for the first time in an episode | A budget of 1 million steps *(fetch)* | A small survival game built for research. "under 24 hours on a single GPU" for the budget *(fetch)* | One GPU-day. Human experts score 50.5 against 10.0 for the best baseline *(fetch)* |
| [Metamon](https://arxiv.org/abs/2504.04395), used as the trained baseline of the [PokéAgent Challenge](https://arxiv.org/abs/2603.15563) | Transformers of 15M to 200M parameters trained from scratch *(fetch summary)* | Offline reinforcement learning on human ranked battles rebuilt from public logs, with a reward "dominated by binary win/loss", plus self-play battles *(fetch)* | About 475,000 human battles, 950,000 trajectories and 38 million timesteps. The challenge paper gives "4M human demonstrations and 18M synthetic battles" for its released data *(fetch)* | Offline training. Battles are turn-based | One machine with 8 A5000 GPUs *(fetch summary)*. The challenge reports that "specialist RL and search methods dominated LLM approaches" in battling *(fetch)* |
| [Decision Transformer](https://arxiv.org/abs/2106.01345) | A GPT-style transformer over returns, states and actions *(fetch)* | Recorded trajectories with their rewards. The model is told the return to aim for | 1% of an Atari replay set, which is 500,000 transitions, or 1 million steps from a medium policy *(fetch)* | Offline training | Not stated |

### Trained on human play

| Work | Model | Training signal | Experience | Slow game | Cost |
| --- | --- | --- | --- | --- | --- |
| [VPT](https://arxiv.org/abs/2206.11795) | 0.5 billion parameters *(fetch)* | About 2,000 hours of play recorded by paid contractors train a model that labels the actions in unlabelled video. The policy imitates those labels | "~70k hours" of filtered web video *(fetch)* | Human video replaces live play. Later reinforcement learning ran for about 6 days on 80 GPUs and 56,719 CPUs *(fetch)* | "~9 days on 720 V100 GPUs". Contractors at $20 an hour, about $160,000 in all *(fetch, fetch summary)* |
| [STEVE-1](https://arxiv.org/abs/2306.00937) | VPT's 248M-parameter policy, fine-tuned | Relabelling recorded play with the goal it reached, so no text labels are needed | 54 million frames, "≈1 month at 20FPS" *(fetch)* | Builds on VPT's pretrained policy | "only $60 of compute" *(fetch)*. The paper's two descriptions of the hardware disagree: four A40 GPUs in one place, and one rented node of eight A10G GPUs for 12 hours in another |
| [SIMA](https://arxiv.org/abs/2404.10179) | Transformers over pretrained vision encoders | Imitation of human play with language instructions, across more than 10 games | Hours not stated | Runs in real time on commercial games, which "need to run on a GPU" *(fetch)* | Not stated. Humans completed 60% of one set of tasks and the agent 34% *(fetch)* |
| [Dungeons and Data](https://arxiv.org/abs/2211.00539) | Shared baseline network | 1.5 million human games (states only) and 100,000 games by the AutoAscend bot (states, actions and scores) *(fetch)* | 10 billion and 3.5 billion transitions *(fetch)* | Offline | About a day on one GPU with 20 CPUs *(fetch)*. "The top online algorithm, APPO, outperforms the top offline approach, BC", and methods using both "outperform all others by a wide margin" in the table's caption. The body text is milder: they "outperform or match online-only methods" *(fetch)* |

### Training signals that are not a game score

| Work | Where the signal comes from | How many labels | What it needed besides | Result and failure |
| --- | --- | --- | --- | --- |
| [Deep RL from human preferences](https://arxiv.org/abs/1706.03741) | A person compares two clips of 1 to 2 seconds and says which is better, that they are equal, or that they cannot be compared *(fetch)* | 700 comparisons for simulated robots, 5,500 for Atari, "between 30 minutes and 5 hours of human time" *(fetch)* | Online reinforcement learning in a fast simulator. Atari runs used 50 million steps *(fetch)* | With 700 labels the agent nearly matches learning from the true reward. A reward model trained once and not updated led to "bizarre behavior" *(fetch)* |
| [PEBBLE](https://arxiv.org/abs/2106.05091) | The same kind of comparison, with an unsupervised warm-up | With real people, who were the authors, 50 to 200 comparisons a task and at most an hour *(fetch)* | Online learning in a simulator | Cites agents that exploit a misspecified reward as the reason for the method *(fetch)* |
| [MineRL BASALT](https://arxiv.org/abs/2107.01969) | Tasks with no reward function. People judge "which of two agents performed the task better" *(fetch)* | The proposal suggests about 5 hours of human feedback a task *(fetch summary)* | Human demonstrations for each task | A competition proposal. It reports no trained agents |
| [Motif](https://arxiv.org/abs/2310.00166) | A language model (Llama 2, 70B) compares two game messages and says which is better. A small reward model is trained on its answers *(fetch)* | 500,000 pairs *(fetch)*. No human labels. The pairs come from recorded play, "without requiring them to interact with the environment". That play was recorded from an agent already trained on the game score for 1 billion steps *(fetch)* | Online reinforcement learning in NetHack. The training code it uses runs at about 20,000 frames a second. The total steps are not stated in the text *(fetch)* | Scores higher than an agent trained on the game score. On one task, reaching the oracle, the agent learned to hallucinate the goal "instead of actually going there" *(fetch)* |
| [Eureka](https://arxiv.org/abs/2310.12931) | GPT-4 writes the reward as code, and candidates are kept by how well the trained policy does | No labels. 16 candidate rewards an iteration *(fetch)* | A simulator that is fast by "up to three orders of magnitude", since every candidate needs a full training run *(fetch)* | Better than expert-written rewards on 83% of tasks *(fetch)* |
| [ELLM](https://arxiv.org/abs/2302.06692) | A language model suggests goals. The agent is rewarded when a description of what it just did matches one | No labels for the goals. 847 and 900 labels, human and synthetic, to train the describer *(fetch)* | Online learning in Crafter. The number of steps was not found in the part read | 64.9% of suggested goals were judged good and 5.0% impossible *(fetch)* |
| [Reflexion](https://arxiv.org/abs/2303.11366) | Written lessons from failed trials | None | Repeated trials of the same task, 12 in one experiment *(fetch)* | Changes no weights: it reinforces "not by updating weights, but instead through linguistic feedback" *(fetch)* |

### What the survey shows

Each point is *(inferred)* from the rows above.

1. **No work found here learned by trial in a slow game on one instance.** Every agent trained from reward had a fast environment: an emulator at thousands of steps a second, a text game, a research game, a patched tick, or a learned model of the game. The works that played commercial games in real time (VPT, SIMA) replaced live trial with human play at a scale of thousands to tens of thousands of hours.
2. **Reinforcement learning from scratch costs millions to a billion steps.** One million for Crafter, 100 million for Minecraft diamonds, 200 million for one Stardew minigame, a billion for NetHack. This confirms the orders of magnitude used in section 2.
3. **Reinforcement learning of a language model has been done at 5,000 to 1.5 million steps, in small worlds.** At that scale the model becomes the slow part. RL4VLM needed about 30 hours for 15,000 steps with a 7B model, and its authors put 2 million steps at half a year. Fifteen thousand live decisions in this game take about 20 hours at the measured rate, so for a model of that size the game and the training would be about equally slow. Half a million steps would take about 28 days on one instance.
4. **Supervised fine-tuning on trajectories is the cheapest route and the most common for language models.** It used 1,300 examples (LLaMA Rider), 500,000 chunks (diff history) and about 100,000 data points (Orak), on two to four GPUs for hours to two days. The project's 17,581 recorded decisions sit inside that range by count.
5. **The teacher was never a human in those cases.** It was a larger model (Orak), a scripted bot (diff history, Dungeons and Data) or the model's own successes (LLaMA Rider). A scripted reference player as a source of training data has precedent.
6. **Preference labels are cheap in number and expensive in what surrounds them.** A few hundred to a few thousand comparisons and under five hours of a person's time were enough. Every such method then trained by acting in a fast environment for millions of steps. The labels were not the bottleneck there, and the environment would be here.
7. **A language model can stand in for the human labeller, on recorded play.** Motif shows this needs no live game for the labelling, given recorded play that covers both weak and strong behaviour. It also shows the risk: a preference that reads well can reward the wrong behaviour.
8. **Recorded data alone did worse than recorded data with live play.** In NetHack the best online method beat the best offline one, and methods that used both beat the offline ones and matched or beat the online ones.
9. **How the history is written matters a great deal for a small model.** In diff history the same 127M model scored 1,885 with a history written as differences and 31 with full text. This bears on the tile list of about 30,000 tokens that the project sends on each decision.
10. **Small open models start near zero and fine-tuning moved them.** All six of Orak's models under 8B scored 0.0 on its Stardew task without training *(fetch)*. Its fine-tuned 1B model went from 0.0 to 42.0 on Street Fighter III and from 0.0 to 93.4 on Darkest Dungeon *(fetch)*. Stardew trajectories were in the training data, and no Stardew score after fine-tuning is reported, as the project's survey already found.
11. **Cost spans several orders of magnitude.** From $60 for STEVE-1, which built on a pretrained policy, to 720 GPUs for nine days for that policy, which is about 155,000 GPU-hours. Fine-tuning a small language model on trajectories sits near the low end.

### How each dealt with a slow game, in one list

- **Made the game fast:** emulator speed-up with animations off (Pokémon Red), a patched tick (Junimo Kart), a GPU simulator (Eureka).
- **Ran many copies:** 32 workers (Pokémon Red), 32 environments (GLAM), tens of thousands of CPUs (VPT's later stage).
- **Did not play while learning:** recorded data from a bot, a larger model, or people (Orak, diff history, Metamon, VPT, SIMA, Decision Transformer).
- **Learned a model of the game and trained inside it:** DreamerV3, at 100 million real steps to learn that model.
- **Paused the game while the model thinks:** Orak, StarDojo and this project. This keeps game time from being lost and does not raise the rate.
- **Chose a small or fast game to begin with:** BabyAI-Text, Overcooked, Crafter, NetHack.

### Limits of this section

- Every source came through a fetch and none was opened directly by this session. All twenty-six were read a second time as described at the top of this section, some not in full. Figures still marked *(fetch summary)* should be checked against the source before anything is built on them.
- The fetch reported contradictions inside several papers (VPT's frame counts, STEVE-1's hardware, Crafter's budget in steps or frames, RL4VLM's LoRA or full training, Metamon's data sizes, Orak's list of paused games). They are reported and not resolved.
- The list of works was chosen by this session from what it expected to be relevant. It is not a systematic search, and it is weighted toward well-known work. Work from 2026 is thin apart from the PokéAgent Challenge and the small Stardew projects.
- Orak's appendix on its Stardew task was read in the spot-check. Its later appendices (Q onward) were not.
- No code was run and no result was reproduced.

## 4. Existing Stardew Valley data

Written December 10, 2026. Since section 3 the main track made one more commit, which added a count of free inventory slots to the observation and renamed two fields of the observed facts (`README.md`, commit 834a18b) *(read)*. Nothing in it changes this section.

**How these sources were read.** Listing details for the Kaggle and Hugging Face entries were read by this session from each site's public listing interface and are marked *(read)*. Local folders were listed in the main checkout and in the installed game and are marked *(read, local)*. Other pages came through a fetch and are marked *(fetch)*. One licence is known only from the text a web search returned and is marked *(search result)*. No file of data was downloaded from any source.

**Second read.** Before the document was committed, the pages behind this section were read again by a separate fetch that was not told what was written here, apart from the wiki, which refuses automated fetches, and stardewvalley.tools, which this session chose not to request again. Every licence, source and count matched. One detail was added, the two sizes given for the set of recorded human play.

**The distinction this section rests on.** The owner's brief states it: game information is knowledge, and it is not a record of good and bad decisions. A table of crop prices says what a parsnip sells for. It does not say that a player stood on a tile at 2 pm with 40 energy and chose to water. Every source below is sorted by which of the two it holds.

### The two sources named in the brief

| | [Kaggle "Stardew Valley FULL Catalog"](https://www.kaggle.com/datasets/jessicaebrown/stardew-valley-full-catelog) | [stardewvalley.tools](https://stardewvalley.tools/) |
| --- | --- | --- |
| What it is | Eight CSV files, 17,879 bytes in all, last updated March 23, 2022 *(read)* | "a fan-made Stardew Valley database run by one person", with planning tools *(fetch)* |
| Contents | Six files on fish (details, prices, legendary fish, night market fish), one on crab pot catches, one on villagers (1,060 bytes). The subtitle promises "villagers, crops and items", and no crop or item file is in the list *(read)* | 50 crops and trees, 74 fish, 48 villagers and about 806 items, each with its own page. A crop page gives seasons, days to grow, regrowth, sell price at each quality, and what it becomes in a keg or jar *(fetch)* |
| Where its data came from | "compiled from the Official Stardew Valley Wiki", as the wiki stood on March 3, 2022 *(read)* | Not stated. The home page says the data is "from 1.6" *(fetch)* |
| Game version | Not stated. The date places it before version 1.6 *(inferred)* | 1.6 *(fetch)* |
| Licence and terms | Listed as "CC0: Public Domain" *(read)*. The wiki it was copied from is under a non-commercial share-alike licence (below), so the public-domain label is the uploader's and may not hold *(inferred)* | No licence and no terms page. The privacy page says game assets "belong to their owners". The robots file sets "ai-train=no" for all visitors, calls its restrictions "express reservations of rights" under the European copyright directive, and refuses named model crawlers by name *(fetch)* |
| Structured download | Yes, CSV | None found. Pages only *(fetch)* |
| Holds decisions? | No. Reference tables only *(read, from the file list)* | No records of play. Two tools compute a recommended choice: a crop profit calculator (season, days left, farming level and fertiliser in, crops ranked by gold a day out) and a planner that fills a farm with a sprinkler grid *(fetch)* |
| Could be used for | Little. It is small, fish-heavy, four years old and has no crops. At most a check of a few fish or villager facts | A person looking things up while designing a reward, a scripted player or a knowledge test. The calculator's inputs and outputs show what a ready-made judgement of one decision (which crop to plant) looks like |
| Could not be used for | Training on decisions. Anything about farming, which is the project's current stage. Anything that needs version 1.6 facts | Training data, by the site's own stated reservation. Bulk collection, since there is no download and automated collection for model training is what the robots file refuses. Any record of play |

**A note on how the second site was read.** The fetch read nine of its pages to describe it before the robots file was assessed. The file allows general access ("Allow: /") and reference use, and refuses model training and named model crawlers. This session made no further requests to the site once that was read, and this document recommends none.

### What those two are derived from

| Source | Contents | Licence and terms | Role |
| --- | --- | --- | --- |
| [Stardew Valley Wiki](https://stardewvalleywiki.com/) | The reference most other sources copy from, including pages that document the game's data files | Creative Commons Attribution-NonCommercial-ShareAlike 3.0, with developer-owned images, art and lore excluded *(search result)*. The licence pages themselves refused the fetch. The robots file refuses several model crawlers by name across the whole site, and sets no rule against ordinary visitors *(fetch)* | A person's reference. Not a source to collect by program for training. Text copied from it carries the non-commercial and share-alike terms into whatever is built from it |
| The game's own data files | 69 base data files and three folders in the installed game's `Content/Data` folder, among them `Crops`, `Objects`, `Fish`, `FruitTrees`, `Shops`, `Machines`, `Tools`, `Locations` and `NPCGiftTastes`, in the game's packed format *(read, local)*. They are the ground truth for the version installed | Owned by the developer. The Steam page links no licence specific to the game. The official FAQ grants permission for videos and says nothing on data. A staff moderator on the official forum answered that fan tools may use game assets and "generally people will credit the game assets to ConcernedApe" *(fetch)*. That is an informal answer and not a licence | The best source of facts for private use, since it matches the running game exactly and needs nothing from a third party. Sharing the files, or weights trained on their text, is the unclear part |
| Game data shipped with StarDojo | `Objects.json` (813 KB), `Shops.json` (1.4 MB) and `CraftingRecipes.json` in `StarDojo/env/game_data`, already in the main checkout *(read, local)* | The repository is under the MIT licence *(fetch)*. The game data inside it still belongs to the developer *(inferred)* | Readable today with no download. No crop growth table among the three |

### Other sources found

| Source | What it holds | Size | Licence | Knowledge or decisions |
| --- | --- | --- | --- | --- |
| [stardew-valley-data](https://github.com/chiefpansancolt/stardew-valley-data) (npm) | Typed JSON for crops (46), fish (77), villagers (34), bundles, recipes, shops and more, with a save-file parser *(fetch)* | Not stated | MIT for the code, 2026. Its site says all data "was sourced from" the Stardew Valley Wiki, as the owner also pointed out, and states no separate terms for the data. Game version not stated *(fetch, owner)* | Knowledge. The most complete structured set found. Section 5 weighs it as an addition to the guidance file and as a lookup during play |
| [rdew](https://github.com/aftonsteps/rdew) (R) | Crops, big craftables, furniture, hats, weapons. Its README says to use it "with caution" *(fetch)* | Small | None stated *(fetch)* | Knowledge |
| [Egrigor/stardewbot](https://huggingface.co/datasets/Egrigor/stardewbot) | 7,118 rows of topic, fact and tags *(read)* | 1.4 MB | None stated. Source not stated *(read)* | Knowledge, as short facts |
| [Jim423/SV](https://huggingface.co/datasets/Jim423/SV) and [SVI](https://huggingface.co/datasets/Jim423/SVI) | 81 and 300 question and answer rows on villagers and gifts, with many repeats *(fetch)* | Under 50 KB | None stated *(fetch)* | Knowledge, in a fine-tuning format. Too small and too narrow to matter |
| [xiaoluo11/stardew-valley-gameplay-data](https://huggingface.co/datasets/xiaoluo11/stardew-valley-gameplay-data) | 34 recorded sessions of a person playing: video, keyboard and mouse event logs, frame timing *(read)* | 514 GB by its card, 552 GB by the listing *(fetch)* | "other". Its own card says to "review game footage, audio, and asset rights before reuse" *(read)* | **Decisions**, as raw input over video. No game state, no outcome labels, and no statement of how well the person played. The only record of play found |
| [StarDojo](https://github.com/WeihaoTan/StarDojo) | Task definitions with automatic checks: 974 in the full files and 95 in the lite files across farming, crafting, exploration, combat and social, counted as distinct task names. The files' own numbering runs to 1,000 and 100, and repeated names account for the difference. Three starting saves *(read, local)* | Small | MIT *(fetch)* | Neither. It holds goals and success checks. No recorded play was found in it |
| [Orak](https://github.com/krafton-ai/Orak) | Its paper fine-tuned on trajectories that include Stardew (section 3). The repository's README shows no release of those trajectories or of the tuned models *(fetch)* | | MIT for the code *(fetch)* | Decisions exist and were not found published |
| [upload.farm](https://upload.farm/) | Summaries made from save files that players upload *(fetch)* | Count not stated | No data licence. No bulk download found. It "does not support anything added in the v1.5 patch" *(fetch)* | Outcomes without the decisions that led to them |
| [exnil/crop_planner](https://github.com/exnil/crop_planner) | A stated formula for crop profit per day: yield times price, less seed cost, over the days to the last harvest *(fetch)* | Small | MIT for the code *(fetch)* | A computed judgement of one decision |
| [stardew-predictor](https://github.com/MouseyPounds/stardew-predictor) | Reproduces the game's random events from a save's seed *(fetch)* | Small | MIT *(fetch)* | Neither. Useful only if a simulator is ever built |

A search of Hugging Face for the game's name also returned image sets for detecting chickens and ducks, a translation model, and two small language-model entries with empty or draft cards. None holds play *(fetch, from the listing only)*.

### What role game knowledge can play

Each point is *(inferred)*.

1. **As context at decision time, with no training.** This is what the main track already does: its guidance file states mechanics as always-on text and as hints tied to what is visible (`README.md:35`, `config/stardew_valley.yaml`) *(read)*. An open-weight model can be given the same text. Retrieval over a larger body of facts is the same idea at a larger size.
2. **As the arithmetic behind a judgement.** Prices, growth days and seed costs are enough to compute what an action is worth: the value of what is held, the return on a seed, the cost of a crop that died. The mod does not report total earnings *(read by an exploration pass over the mod's source at the start of this session, not checked again)*, and a price table would let the runner compute them. Section 6 builds on this.
3. **As the specification of a scripted reference player or a simulator.** A scripted player needs to know that a parsnip takes four days and must be watered daily. The data files state that. This is the role where exact agreement with the installed version matters most, so the game's own files are the right source.
4. **As a test with no game running.** Questions with known answers ("how many days does a parsnip take") can measure what an open model knows about the game before and after any training, at no cost in game time. Orak's small models scored 0.0 on Stardew (section 3), and such a test would help say whether missing knowledge is part of the reason.
5. **As fine-tuning text.** Possible, and the weakest of the five. It teaches the model to recite facts that could be handed to it in context instead. The question and answer sets found are tiny. Text taken from the wiki carries its non-commercial share-alike terms.

**What it cannot do.** No knowledge source holds a state, an action taken in it and what followed. None can say when to stop watering and go to bed, or that clearing is worth doing. The project's own finding is that the model's gap lies there: it farms well and cannot name a payoff for anything but sleep (section 1). Knowledge narrows that gap only where the missing piece is a fact. The main track's last commit, which "stated what grass and trees give", is a case where it judged the missing piece to be a fact *(read, commit subject)*.

### Reading

Each point is *(inferred)*.

1. **Almost everything public is knowledge, and it is plentiful.** Crops, prices, fish, gifts and recipes exist in several structured forms, and the installed game holds the authoritative copy.
2. **Public records of play are close to absent.** One set of raw human play was found, at 514 GB of video with input logs and no game state. Using it would mean the video-pretraining route of section 3, at a scale that route needed tens of thousands of hours for, and with rights its own card flags. It is not a practical start. Orak's Stardew trajectories would be the closest match to this project and were not found published.
3. **So decision data has to come from the project itself.** The candidates are the traces already recorded (17,581 decisions, section 2), a scripted player, or new play. The owner has ruled out building a large set from past episodes. A small labelled sample is a different thing and is taken up in section 6.
4. **Neither source named in the brief should be a training source.** The Kaggle set is too small and has no crops. The tools site reserves its content against model training. Both remain useful to a person as references, and the tools site's calculator is a worked example of scoring one decision.
5. **For facts, prefer the game's own files read on this machine, then the MIT-licensed JSON package.** The first matches the running game. The second is convenient and readable as plain JSON. Its code licence is clear, and its data comes from the wiki, whose terms then matter if anything is published.
6. **Licence matters most at the point of sharing.** Reading the owner's copy of the game to compute a reward or script a player keeps everything private. Publishing data or weights that contain game or wiki text is where the developer's ownership and the wiki's terms would apply. This is a reading of the terms found and not legal advice.

### Limits of this section

- The wiki's licence was not read at its source. The wiki refused the fetch, and the licence name comes from a search result.
- The Kaggle files were not opened. Their names and sizes were read, and their columns and row counts were not.
- The game's data files were listed and not unpacked. That they contain growth days and prices is taken from the modding community's common description and was not confirmed here.
- No file from the 514 GB set was opened. Its description comes from its card and file list.
- The search for other sources used one web search and one listing search on Hugging Face. GitHub, Zenodo and academic data sites were not searched in a systematic way.
- Whether Orak's trajectories are published somewhere other than its README was not checked further.
- Nothing here is legal advice. Terms were read and summarised by a model.

## 5. The approaches compared

Written December 10, 2026. The main documents showed no change since section 4 was started.

This section draws on sections 1 to 4 and adds little new reading. Unless a line carries another label, its judgement is *(inferred)* from those sections. Figures repeated from them keep the labels they have there.

### What any approach has to work with

- **Rate.** About 12.4 decisions a minute on one instance, so 10,000 decisions take about 13 hours and a million take 56 days (section 2).
- **Recorded play.** 17,581 decisions in 49 episodes, with the state before, the action and the state after. No reward, no raw model output, and summaries of the model's reasoning in five episodes only (four when section 1 was written).
- **Public play.** Close to none (section 4).
- **The gap to close.** The API model farms well and adopts a money goal unprompted. What it lacks is a reason to do anything else, and a stated second aim changed that in one episode (section 1). A training signal built on money alone would teach what the API model already does.
- **Scope set by the owner.** No large set built from past episodes. Start small and grow slowly *(owner, from the brief for this track)*.

### The six approaches side by side

| Approach | Learns from | Live decisions for training | Has to be built | Main benefit | Main cost or risk |
| --- | --- | --- | --- | --- | --- |
| 1. Reinforcement learning from game-state rewards | Money, items shipped, crops alive, read from the game after each action | 15,000 to 1.5 million for a language model, 1 million to 1 billion from scratch (section 3). 15,000 is about 20 hours here | A reward function, several instances or a faster game, a training loop that updates a model between episodes | The only approach that can exceed its teacher, and it needs no labels | The rate. Also the reward: money is what the model already pursues, and a shaped reward invites the kind of exploit Motif and PEBBLE report |
| 2. Human feedback or preference labels | The owner's judgement of which of two stretches of play was better | None for the labels. The published methods then needed millions of live steps | A way to show a stretch of play with what the model could see, and a use for the labels that does not need live trial | Captures what a score cannot, such as whether a day was played sensibly | The owner's time, and the project's own finding that labelling is harder than it looks (`roadmap.md:166`) |
| 3. Supervised fine-tuning on trajectories | Recorded decisions of a teacher: the API model, a scripted player, or the model's own better episodes | None. Evaluation needs live episodes | A converter from traces to training examples, a filter for which decisions to keep, a training run | Cheapest and best evidenced. 1,300 to about 100,000 examples sufficed elsewhere (section 3) | Copies the teacher, faults included. The traces hold no reasoning text for most episodes, and RL4VLM lost much of its performance without it |
| 4. Offline reinforcement learning or a learned model of the game | Recorded play with rewards attached, or a model trained to predict the next state | None in principle | Rewards for the recorded play (section 6), and for the model-based route a simulator or a learned predictor | Uses the recorded play for more than imitation | The recorded play comes from one competent policy and covers little bad play, which offline methods need. In NetHack, offline alone trailed methods that also played live (section 3). A learned world model took 100 million steps in Minecraft |
| 5. Scripted policies or decision trees | Rules written by hand from the game's mechanics | None | The script | No training. Gives a yardstick, a source of clean trajectories and a test of the pipeline | Narrow. A model trained to copy a script learns the script, which is the opposite of play by its own decisions |
| 6. Retrieval of, or fine-tuning on, game knowledge | Facts: prices, growth days, what things are for | None | A store of facts and a way to look them up | Cheap, and it helps both tracks | Facts are not decisions (section 4). It cannot teach when to act |

### Each approach against this project

**1. Reinforcement learning from game-state rewards.** Not a first step, and not ruled out for later. At the low end of what has been published for language models, 15,000 steps, the game costs about 20 hours on one instance, which is workable. But those results came from small worlds with short tasks, and RL4VLM's authors put 2 million steps at half a year. A six-day farm episode is 270 to 2,288 decisions, so 15,000 steps is between 7 and 56 episodes, too few to learn a six-day strategy by trial. It becomes reasonable only after the rate is raised (several instances, or a scripted simulator) and after a reward exists that is not money alone. Its place is as a later stage that refines a model already trained by imitation, which is the order RL4VLM and the NetHack work used.

**2. Human feedback or preference labels.** See "Human labels" below. In short: limited in scale and not ruled out, as long as the labels are used on recorded play and not inside a live training loop.

**3. Supervised fine-tuning on trajectories.** The natural first training step. It needs no live play to train and the survey shows it working at the scale this project could reach. Three things need care.

- *Which teacher.* The API model's traces teach its habits, including treating sleep as progress. The service's terms on using its outputs to train another model were not read in this session and should be read before any such training, even in private. A scripted player teaches a narrow routine. The model's own filtered episodes are the cleanest source in principle and need a model that already plays.
- *Which decisions.* Imitating everything copies the faults. Keeping only decisions a judge marks as good (section 6) is the filter Orak and LLaMA Rider used in their own ways: Orak kept the highest-scoring runs and LLaMA Rider kept successes.
- *What the example contains.* The recorded observation is about 30,000 tokens in Viewport and about 6,100 in Radius3 (section 2). Training on 30,000-token examples is slow and memory-hungry on any hardware. The diff history result (1,885 against 31) says the encoding of history is worth more than model size for a small model. This is where the open track is free to differ from the API track, and section 7 takes it up.

**4. Offline or model-based methods.** Not a first step. A cheap variant sits close to approach 3: attach an outcome to each recorded decision and tell the model the outcome to aim for, as Decision Transformer does. That costs only the labels of section 6 and could be tried once approach 3 works. A hand-written simulator of the farm (tiles, crops, water, energy, the clock) is the one model-based idea worth keeping in view, since the game's own data files state the rules and it would run thousands of times faster than the game. It would cover only the mechanics written into it, and nothing here shows that what is learned in it carries over. It is a large build and belongs after a first result.

**5. Scripted policies.** Worth building early, as a tool and not as the player. A scripted farm routine gives four things at once: a fixed yardstick for the score (what does plain competent farming ship and earn in six days), clean trajectories with known intent, a check that the training and evaluation pipeline works before any model is involved, and a measure of how fast the game can be driven when no model is in the loop. The low-level controller is the other use of a script and is a separate decision, explained next.

**6. Game knowledge.** Use it as context and as arithmetic, not as training text (section 4). The owner's suggestion on this is taken up under "A structured knowledge source" below.

### The low-level controller decision

This is the owner's decision. What follows explains it and gives a recommendation.

**What it is.** Today the model issues one input at a time: a move, an item selection, a tool use. With a low-level controller the model would name a task ("water the dry crops", "clear the tile at 68, 17") and a script would issue the inputs to carry it out, walking and selecting tools as needed.

**What it would buy.** In the six-day episode with two aims, 1,075 of 2,288 decisions were moves and 292 were item selections *(read, trace count)*. Sixty percent of the model's decisions were getting into position and choosing a tool. A controller that walks and selects would cut the decisions for the same work to somewhere near half or less. That raises the work done per minute without touching the game's speed, shortens the chain between a choice and its outcome (which makes judging and training easier), and shrinks what the model has to read. Skill-level actions are also what the surveyed language-model agents used: LLaMA Rider chose among 55 scripted skills (section 3), and one of the surveyed Stardew projects moves by A* pathfinding (`related_work.md:204`) *(read)*.

**A working example of each level.** The main track's survey already covers [duckxy166/stardew-ai-agent](https://github.com/duckxy166/stardew-ai-agent) as an interface (`related_work.md:198`). It trains nothing, and it was read again here for what it shows this track *(read, its documentation opened by this session)*. It is MIT-licensed and ships both controller levels defined below: `walk_to` finds a path to a tile, and `water_all`, `harvest_all`, `clear_area` and `till_area` carry out a task over many tiles. Its documents say a running action is stopped by an event and that the batch tools "stop with a reason", which is the hand-back rule this section asks for. Three more things in it bear on this document. It offers game knowledge as tools the model calls (`crops`, `item_info`), which is the on-demand lookup discussed later in this section, and its `crops` tool returns gold per tile per day, a judgement and not only a fact. It puts up to three models on one farm in the game's split-screen mode, each with its own endpoint, which is a way to run several agents on one instance that section 2 did not consider. And it writes JSONL logs, diaries and daily statistics for every day. Its recording notes give about 1.5 to 2 hours of real time for one game day with three models, and set `SDL_VIDEO_MINIMIZE_ON_FOCUS_LOSS` to 0 so that the game keeps drawing without focus, which may bear on the focus question of section 2. None of this was run here.

**What it would cost.** It goes against a rule the owner set on December 7: the model should not have more help than a player has. A command that names a tile and has the runner walk there was set aside on that basis *(owner, December 7, as recorded in this session's notes of the project and not in a project document)*. It also changes what is being tested. With a controller the model decides what to do and no longer how, and the project has spent much of its effort on the how (navigation, tool use, menus). Results would not be comparable with the API track's. And a controller has its own bugs, which would show up as the model's failures.

**Three ways to settle it.**

| Option | The trained model emits | Rule kept | Comparable with the API track | Rate |
| --- | --- | --- | --- | --- |
| A. No controller | Single inputs, as now | Yes | Yes | As now |
| B. Controller in the open track's interface | Tasks | No. It would be a declared difference between the tracks | No | Perhaps two to three times the work per decision, unmeasured |
| C. Controller inside the scripted player only | Single inputs, as now | Yes | Yes | As now for the model. The scripted player itself runs fast |

**Recommendation: C to begin with.** The scripted reference player of approach 5 needs path-finding and tool selection inside it anyway, so the controller gets built and tested without becoming part of what the model is given. The model under training still plays by single inputs and stays comparable with the API track. Option B stays open. The time to revisit it is when a trained model plays acceptably by single inputs and the decision rate, not the model, is what limits further training. The memory of the December 7 rule also records that the owner said the view might change, so this is a position to confirm and not one to assume.

**The owner's answer, December 10.** The owner agrees with building a low-level controller, and is not against this track becoming incomparable with the API track if that turns out to make sense *(owner)*. So option B is allowed and not only held in reserve. Whether to take it is left to section 7, which sets out how the two tracks differ and whether keeping them comparable is worth its cost. The December 7 rule stands for the API track.

### Time for each decision, a concern for both tracks

The owner added on December 10 that the time the pipeline takes for each decision has to come down in both tracks, and that this is a condition for running past the present window of Spring 1 to 7 *(owner)*. The owner's picture of a controller is that the model keeps control of movement and item selection and no longer issues those inputs itself.

**Where the time goes now.** The six-day episode with two aims took 227.6 minutes for 2,288 decisions, a median of 5.5 seconds each. Its timestamps split as follows *(read, one episode, parts overlap slightly at rejected turns)*.

| Part of a decision | Median | Total | Share |
| --- | --- | --- | --- |
| Waiting for the model's reply | 3.6 s | 149 min | about 65 percent |
| From the reply to sending the action | 0.3 s | 12 min | about 5 percent |
| The action in the game | 0.75 s | 39 min | about 17 percent |
| From the action's result to the next request | 0.74 s | 28 min | about 12 percent |

Within the game's share, moves took 27 minutes (a median of 1.2 seconds each), tool uses 9 minutes, and item selections 1 minute.

**What this says.** Two thirds of the wall-clock time is the model thinking, and it thinks once for every input, including the 60 percent of inputs that are moves and item selections. The game itself accounts for about a sixth. So the main lever is the number of times the model is asked, and the second is how long each answer takes. Making the game faster would help least.

**At this rate, beyond six days** *(inferred)*. One game day cost about 38 minutes. A 28-day season would take about 18 hours and a year of four seasons about 71 hours, on one instance, if days stay as busy as these six.

**The levers, by what they act on.**

| Lever | Acts on | Applies to | Rough size |
| --- | --- | --- | --- |
| A controller that carries out the walk and the item selection | Number of model calls | Both tracks | Up to about half the episode's time, see below |
| Several inputs in one reply, carried out in order until something unexpected happens | Number of model calls | Both tracks | Similar in kind, with no path-finding to build |
| Less reasoning on routine steps | Time for each reply | Both tracks | Unmeasured. The reply is 65 percent of the time |
| A shorter observation, or one that sends only changes | Time for each reply | Mostly the open track, where reading speed dominates (section 7) | Large for a local model |
| Trimming the 0.74 seconds between a result and the next request | Runner overhead | Both tracks | At most 12 percent |
| Shorter animations or camera settling | The action in the game | Both tracks | At most 17 percent, and it changes the game as played |
| Several instances | Episodes in parallel, not the length of one | Both tracks | Does not shorten a single long run |

**What a controller would save on this episode** *(inferred)*. Removing the model call from each move and item selection would remove about 1,367 calls. Each carries about 3.9 seconds of model time and about 1.0 second of runner time around it, while the walking itself still has to happen. That is roughly 110 to 115 of the 228 minutes. Some moves are decisions in their own right (going to the door, to bed, to look at something) and would remain, so a fair expectation is a saving of 40 to 50 percent. It was not measured.

**Three levels of controller, and where control sits.**

| Level | The model says | The controller does | What the controller decides |
| --- | --- | --- | --- |
| 0. None (today) | One input | Nothing | Nothing |
| 1. Act on a target | "Use the watering can on tile 64, 15" | Finds a path, walks, selects the item, faces the tile, uses it | The path only |
| 2. Carry out a task | "Water the dry crops" | Repeats level 1 over a set of tiles | The order, and when the task is finished |

Level 1 is the one that matches the owner's description. Every choice of what to do, where and with what stays with the model, and only the execution passes to the controller. For that to hold, the controller has to hand control back whenever something happens that the model did not ask for: the path is blocked, the target is no longer what it was, energy runs low, a menu or a message opens, or a set time passes. With that rule a level 1 controller issues inputs and makes no decisions about play. Level 2 delegates real choices and is a larger step.

**Bearing on the API track.** Level 1 is the target-tile command that was set aside on December 7 under the rule that the model should have no more help than a player. On the PC game a player moves with bound keys, and clicking a tile does not walk the character there *(owner, December 10)*. So level 1 gives the model help a player does not have, and the rule and the saving in time pull in opposite directions. The case for level 1 rests on time alone. The owner's statement that the time for each decision must come down in both tracks reopens that question for the main track, and it is carried to "Proposed for the main documents" for the owner and the main track to settle.

### Human labels: ruled out, or only limited in scale?

**Only limited in scale.** The reasoning:

- **The labels themselves are few.** Published work used 50 to 5,500 comparisons and at most five hours of a person's time (section 3). That is within reach of one owner.
- **What rules itself out is the loop those methods ran afterwards.** They trained by acting in a fast environment for millions of steps while the reward model was updated. That part is the feasibility limit of section 2 again, and labels do not change it.
- **So the labels need a use that stays on recorded play.** Three exist. They can check an automatic judge against the owner's opinion (section 6). They can train a small model that scores stretches of recorded play, which is what Motif did with a language model's labels. They can select which recorded decisions go into supervised fine-tuning.
- **Labelling here is slower than in the published work.** A contractor there answered in 3 to 5 seconds on a clip of one to two seconds *(fetch, from the second reading of the preferences paper)*. Here the labeller has to know what the model could see, and the project's three trial labels showed that this takes care (`roadmap.md:166`) *(read)*. A guess of one to two minutes a comparison puts 100 comparisons at two to three hours. That figure is unmeasured.
- **A language model can do the bulk and the owner the checking.** Motif shows a model's comparisons can stand in for a person's on recorded play, with a known risk of rewarding the wrong thing. The owner's labels then become the test of the model judge, a few dozen to a few hundred, and not the training signal itself. This is the arrangement proposed in section 6.

### A structured knowledge source: replace the guidance file, add to it, or offer it on demand?

The owner raised this on December 10 after section 4: the MIT-licensed `stardew-valley-data` package, whose data comes from the official wiki *(owner)*, might replace or strengthen the main track's guidance file, or be something the model can consult during play. The package's own site confirms the source: "All game data in this package was sourced from the" Stardew Valley Wiki *(fetch)*.

**What the package holds.** 68 data modules. A crop record gives seasons, days to grow, regrowth, seed price by shop, sell price, harvest quantity, energy and health when eaten, farming experience and what it can be made into. There are modules for tools (21), forageables (48), trees (14), skills, cooking and each shop's stock, and a parser that reads a save file into money, total earnings, skills, items shipped and inventory. The data can be read as plain JSON files by any language. No module for weeds, fibre or the shipping bin was found. The game version it describes is not stated *(fetch)*.

**Replace the guidance file: no.** The two hold different things. The guidance file holds the objective, how this project's actions behave, hints tied to what is on screen, and the project's own measurements of mechanics (`config/stardew_valley.yaml`, sections `common`, `local` and `research`) *(read, section names only)*. None of that is in a table of game facts. The package holds facts about items that the guidance file does not try to list.

**Add to it: yes, with two checks.** The package could supply the item facts the guidance states by hand, and supply them for crops and items the farm-only stage never met, which matters as the main track moves toward the town. The checks are that its figures agree with the installed game (the version is unstated, and the game's own files on this machine are the authority), and that its licence is understood. The code is MIT. The data is taken from a wiki under a non-commercial share-alike licence (section 4, from a search result), and the package states no separate terms for the data. For private use inside the project this is a small matter. It would need settling before anything containing that data were published.

**On demand during play: promising, and it fits the player rule.** A player can stop and open the wiki. A lookup the model can call ("what does a parsnip sell for", "what is wood used for") is the same help *(inferred, for the owner to confirm)*. The game is already paused while the model thinks, so a lookup costs wall-clock time and no game time. It also addresses the gap section 1 describes from the other side: a model that cannot name a payoff for clearing could look one up. Four cautions.

- A lookup must return facts and not judgements. The main track keeps the evaluator out of the model's inputs (`roadmap.md:152`) *(read)*. "A parsnip takes four days" is a fact. "The best crop this season is" is a judgement.
- With one required tool call a turn, a lookup is a turn in which nothing happens in the game. The stray actions the project already counts (waiting, repeat looks) would gain a new member, and lookups need counting the same way.
- Whether the model asks useful questions is itself the experiment. The clearing episodes showed a model that did not know what it did not know.
- It adds a ninth tool to the API track's eight. For the open track it depends on tool calling, which section 7 assesses.

This suggestion concerns the main track's guidance as much as this track. It is carried to "Proposed for the main documents".

### Order of work that follows from the comparison

1. Knowledge as context, and a knowledge test, since both need no game time (approach 6).
2. A judge for recorded decisions, checked against a small number of the owner's labels (approach 2, section 6).
3. A scripted reference player (approach 5, option C).
4. Supervised fine-tuning on a small, filtered set of decisions (approach 3).
5. Return-conditioned training, a simulator, and reinforcement learning, in that order and only if the steps before them work (approaches 4 and 1).

Section 8 turns the first of these into a concrete experiment.

### Limits of this section

- The comparison is a judgement from the survey and the project's own figures. No approach was tried.
- The saving from a low-level controller is estimated from the action counts of one episode and was not measured.
- The time for a human label is a guess.
- The terms that govern training on the API model's outputs were not read.
- The knowledge package was read through a fetch of its site and one module's documentation. Its data files were not opened, and its agreement with the installed game was not checked.

## 6. Judging decisions as positive or negative

Written December 10, 2026.

The brief asks for a way to judge decisions as positive or negative, and for what in the game state or the project's measures could supply it. The proposal is a judge in three levels, most of it computed from fields the traces already hold. Statements about the project's code and traces are *(read)* from the main checkout. The proposal itself is *(inferred)*. Nothing in it was run.

### What the project has already learned about judging

- **Judge actions and not plans, know what the model could see, and record harness causes.** These came out of three trial labels (`roadmap.md:166`).
- **Completion of a chosen goal needs manual evidence.** The metrics file says so in its own definitions (`comparison_metrics.py:24`, entry `goals`).
- **Money is not the missing signal.** The model pursues it unprompted (section 1). A judge that rewards only money and parsnips would call the present behaviour good and stop there.
- **The evaluator stays out of the model's inputs** (`roadmap.md:152`). Training on a judge's labels puts the evaluator into the weights, which is a different channel and is the purpose of this track. It is named here so that the difference between the tracks is a stated one.

### Level 1: each decision, from the trace alone

Each recorded decision has the state before, the action, the state after and a list of effects. That supports a sign for some decisions with no model and no person.

| Sign | Rule | Where it comes from |
| --- | --- | --- |
| Negative | The action was rejected | `rejected` events in `episode.jsonl` |
| Negative | A use or interaction that changed nothing | `effects.no_observed_change` |
| Negative | The same action repeated after it had done nothing that day | `repeats_after_nothing` in `self_chosen_play.py` |
| Negative | A move that went nowhere, or a route walked back and forth | `no_displacement` and `repeated_route` in `comparison_metrics.py` |
| Negative | A repeat look at the map, television, mailbox or gift box | `repeat_looks` in `self_chosen_play.py` |
| Positive | A tile changed in the way the tool is for: soil tilled, seed planted, dry crop watered, debris removed | `effects.changed_tiles`, and `crop_effects` in `comparison_metrics.py` |
| Positive | Produce entered the inventory, or items were shipped | `gained_produce` and `shipped` in `self_chosen_play.py` |
| Excluded | The decision fell in a stretch with a known harness fault | The fault list in `issues.md` and `PROGRESS.md`, applied by date and build |
| No sign | Moves, item selections, menu steps | |

**How much this covers.** In the six-day episode with two aims, of 2,288 decisions: 53 were rejected and 62 changed nothing (5 percent, negative), 751 were tool uses with an effect (33 percent, candidates for positive), and 1,367 were moves or item selections (60 percent, no sign at this level) *(read, trace count for one episode)*. So level 1 signs about four decisions in ten, and it catches waste much better than it recognises merit. A tool use with an effect is not always good: chopping a tree the model had no use for has an effect too.

### Level 2: each stretch and each day

Most decisions get their meaning from where they lead. Two additions give them a sign.

- **Credit passed back along a stretch.** A move or an item selection inherits the sign of the action it led to, within a short run of decisions that ends in a signed action. A walk that ends in watering a dry crop is positive. A walk that ends in a rejected action, or in nothing, is not. *(inferred, a standard device, untested here)*
- **A day's outcome attached to the day's decisions.** The project already computes, for each day: work left undone at bedtime (`left_at_bedtime`: crops still dry, crops ready and not harvested), the bedtime, the hours between the last farming action and bed and what was done in them (`day_summary`), and crops lost to weeds (`crops_lost_to_weeds`). A day that ends at 2 pm with dry crops is a poor day whatever its single actions looked like. Each decision of a day can carry that day's outcome as the result it contributed to, which is the form return-conditioned training needs (section 5, approach 4).

### Level 3: each episode, and the arithmetic of value

- **Episode outcomes that exist today:** `shipped`, `money_change`, `held_at_end`, the count of other mechanics used, and the variety score between episodes (`self_chosen_play.py`, `comparison_metrics.py`).
- **A value for the farm's state, computed from a price table.** The mod does not report total earnings. With prices and growth days (section 4) the runner can compute, at any decision, money plus the sale value of what is held plus the expected sale value of crops in the ground. The change in that number across a decision is a signed quantity for every decision, including clearing, since wood, stone and fibre have prices and uses.
- **The caution on that number.** It is the money objective in finer grain. On its own it would train the behaviour the model already has. It needs at least one term for the second aim the main track has started to state (the `money_and_order` aim in `config/stardew_valley.yaml`), for example the count of debris tiles cleared, and it should be reported next to the money term and not folded into one score.

### What no rule can see, and who judges it

Whether a goal was worth choosing is outside every rule above. For that the proposal is comparison and not scoring, on recorded play.

1. **Unit of comparison: a day, shown as its summary.** Two day summaries from the same game day of different episodes, each with what was done, what was left, the bedtime, and what the model could see. A day is long enough to show judgement and short enough to read.
2. **The owner labels a small set.** Which day was better played, equal, or cannot say, the three answers the preference work used (section 3). A few dozen pairs to start.
3. **A language model labels a larger set,** with the same display and the same question, as Motif did.
4. **Agreement between the two is measured before the model's labels are used for anything.** If they disagree, the model judge is not used, and the owner's small set still serves to check the rules of levels 1 and 2.

**Known risks.** A model judge may share the fault it is meant to detect: the API model treats sleep as progress, and a judge of the same family may too. Motif's agent learned to satisfy the judge's wording in place of the task. Both are reasons the owner's labels are the test and not the model's.

### What would make this judge trustworthy

Stated as checks, before any training uses it:

- **Against the owner:** on a sample the owner has labelled, the level 1 and level 2 signs agree with the owner more often than a trivial rule does. The trivial rule to beat is "any action with an effect is positive".
- **Against known cases:** it ranks the six-day episode with two aims above the episodes that farm and sleep early, and it marks the documented harness stretches as excluded and not as negative.
- **Coverage:** the share of decisions that receive a sign is reported, by level. A judge that signs few decisions is honest about it.

### Limits of this section

- Nothing here was run. The coverage figures come from one episode, which is also the least typical one.
- The rules are written for the farm-only stage. The main track is moving toward the town, where shops, people and paths would need rules of their own.
- Passing credit back along a stretch is the weakest part. A move toward a good action that was the wrong thing to do at that hour still receives a positive sign.
- The value arithmetic depends on prices and growth days agreeing with the installed game, which was not checked.
- How long the owner needs for one day comparison is unknown.

## 7. Models, compute and structure

Written December 10, 2026. The main documents showed no change since section 4.

**How this section was read.** This session's own knowledge of models ends in mid 2026, so nothing here is recalled. Model facts were read today from each model's public card and listing and are marked *(read)*. Tool documentation, hardware reports and price pages came through a fetch and are marked *(fetch)*. Two rankings are known only from the text a web search returned and are marked *(search result)*. Speed figures for this laptop are other people's reports, many from a single run, and none was measured on the owner's machine. No model was downloaded and nothing was rented.

**Second read.** Before the document was committed, the tool documentation, the price pages and the speed reports were read again by separate fetches that were not told what was written here. Every price matched. The speed figures were copied correctly, which says nothing about whether they are right for the owner's machine. The tool documentation matched and added one finding, recorded in the table: MLX's own servers document no way to constrain output.

### The owner's assumption, checked

The brief assumed that an open-weight model arrives with less ready-made structure than the API model, and asked for that to be checked. **The assumption is mostly out of date. The structure exists. What is less certain is how well a small model uses it.**

| Structure | The API track has | Available off the shelf for open weights | Gap |
| --- | --- | --- | --- |
| Chat format | The provider's message format | Every candidate model ships a chat template, and the local servers apply it *(read, fetch)* | None |
| An HTTP interface | The Responses interface | llama.cpp's server lists "OpenAI API compatible chat completions, responses, and embeddings routes". Ollama added a Responses route that supports "only the non-stateful flavor". vLLM supports strict tools on "Chat Completion, Responses, and Anthropic Messages" *(fetch)* | The runner's provider code would need pointing at a local address, and each server's Responses route covers a subset. Untested |
| Tool calling | Eight function tools | llama.cpp: "Function calling is supported for all models", with handlers for named families and a generic one otherwise. vLLM: a parser chosen per model. Ollama: supported. The Qwen, Gemma and gpt-oss cards each state native function calling *(fetch, read)*. MLX's two servers do not document tool handling beyond the training format | The parsing depends on the model's template, so each model and server pair has to be tried. For a model tuned in MLX this is an open point |
| One required call a turn | `tool_choice: required` | vLLM supports "`auto`, `required`" and named tools. Ollama lists `tool_choice` as unsupported. Not found in llama.cpp's documents *(fetch)* | Depends on the server. A grammar (next row) gives the same guarantee by another route |
| Output that must fit a schema | Strict tools | llama.cpp takes a JSON schema or a grammar "for grammar-based sampling". vLLM takes JSON, regular expressions, a fixed list of choices or a grammar, and pins a tool's arguments when the tool is marked strict. Ollama takes a JSON schema. No page of MLX's own servers describes a schema or a grammar *(fetch)* | None in kind on llama.cpp and vLLM, which offer more than the API does, because the grammar can be written for this game's actions. For MLX it would need a separate library, and which one works was not established |
| Reasoning settings | An effort setting, with summaries of the reasoning in five episodes | Thinking can be switched on or off in each candidate. The newer Qwen models take a `reasoning_effort` level. The reasoning text itself is returned in full *(read)* | None. The open track sees the whole of the model's reasoning, which the API track does not |
| Reuse of a long prompt | Whatever the provider caches | llama.cpp reuses "KV cache from a previous request if possible", on by default, and can save it to disk. MLX can save a prompt cache to a file and load it as a prefix *(fetch)* | The prompt has to be laid out so that its start stays the same from turn to turn |
| Token probabilities | Not used | MLX's server returns the top 1 to 10 log probabilities. llama.cpp's native route returns them. Ollama's compatible routes do not *(fetch)* | None. This allows scoring each possible action, which the methods of section 3 that trained language models by reward relied on |
| Fine-tuning | Not available | MLX trains by LoRA, DoRA or in full, and by QLoRA when the model is quantised. It accepts chat data and a `tools` format with tool calls in the messages *(fetch)* | The examples have to be made from the traces. Export to the GGUF format "is limited to Mistral, Mixtral, and Llama style models", so a model tuned in MLX is best served by MLX |
| Following instructions | Strong | Varies with size. Orak's models under 8B scored 0.0 on Stardew (section 3) | This is the real gap, and it is a matter of capability and not of tooling |

**What would have to be built** is specific to this project and not general structure: a provider that talks to a local server, a converter from recorded traces to training examples, the encoding of the observation, a grammar for the action set, and an evaluation loop that reports the same outcome measures as the main track.

### The laptop, and what it can run

The machine is a MacBook Pro with an M5 Pro and 64 GB *(owner)*. Reports give the chip 307 GB/s of memory bandwidth, and say macOS by default allows the graphics processor about 75 percent of memory, which a setting can raise *(fetch)*. That is 48 GB of 64. The source's own figure of about 52 GB does not match its percentage.

| Model class | Size on disk at 4 bits | Writing speed | Reading speed | Source and standing |
| --- | --- | --- | --- | --- |
| 9B dense (Qwen3.5-9B) | about 6 GB of weights by parameter count, with 13.8 GB of memory given as needed | 25 tokens a second | Not reported | An aggregator citing an outside test *(fetch)* |
| 20B with 3.6B active (gpt-oss-20b) | about 12 GB | 66 to 80 | 1,500 to 2,200 | Labelled measured, from a community database *(fetch)* |
| 27B dense (Qwen3.6-27B) | about 16 GB | 17.8 | 470 | Labelled measured, same database *(fetch)* |
| 35B with 3B active (Qwen3.5 and 3.6 35B-A3B) | about 22 to 27 GB | 41.9 in one outside test, 55 to 70 in an estimate | "High" | Mixed *(fetch)* |
| 35B with 3B active, newest (Qwen4-35B-A3B) | Not stated | 55 to 289 across user reports | About 2,300, from a 42,000-token prompt read in 17 to 19 seconds. Another report gives 1,177 on a 4,000-token prompt | Single-run user reports *(fetch)* |
| 70B dense | 40 to 49 GB | 7 to 12 | "Moderate" | Estimated by the source *(fetch)* |

"Reading speed" is how fast the model takes in its prompt, and it matters more here than writing speed, because this project's prompts are long and its replies are short.

**What that means for one decision** *(inferred from the figures above)*. The API model answers in a median of 2.3 seconds (section 2). A local model sent the same Viewport observation of about 30,400 tokens would need about 65 seconds to read it at 470 tokens a second, and 13 to 20 seconds at 1,500 to 2,300. With the Radius3 observation of about 6,100 tokens the same figures are 13 seconds and 3 to 4 seconds. So a local model given the API track's prompt as it stands would be several times slower than the API, and a six-day episode of 2,288 decisions at 15 seconds each would take over nine hours. The owner's point that a local model could be slower or faster is right, and on the present prompt it would be slower. The prompt is the thing to change, and the last part of this section says how.

### What the laptop can train

| | Fits in 64 GB | Speed | Standing |
| --- | --- | --- | --- |
| LoRA on an 8B or 9B model | Yes. About 14 GB with a full-precision base and about 7 GB with a 4-bit base | 250 to 400 tokens a second on other Apple chips. Not reported for the M5 Pro | Unlabelled figures from a guide *(fetch)* |
| LoRA on a 14B model | Yes. About 24 GB, or about 12 GB at 4 bits | Not given | Same guide *(fetch)* |
| QLoRA on a model near 30B | Said to fit. "32B-70B (tight)" at 64 GB | Not given | Same guide, unverified *(fetch)* |
| Any of these on long examples | Doubtful. The guide advises examples "under 3,500 tokens each", since long sequences "slow training and eat memory" | | *(fetch)* |

**What that means for one training run** *(inferred)*. Two thousand examples of 1,500 tokens are 3 million tokens, about three hours for one pass on a 9B model at 300 tokens a second. The same two thousand examples at 6,100 tokens are 12 million tokens and about eleven hours, with memory use that the guide warns against. At 30,400 tokens they are out of reach on the laptop. The conclusion is the same as for inference: the encoding of the observation decides what is feasible, more than the choice of model does.

### What a rented GPU adds

Prices are from the providers' own pages on December 10, 2026 *(fetch)*.

| Option | Price | What it is for |
| --- | --- | --- |
| RTX 5090, 32 GB | $0.69 to $1.39 an hour (Runpod) | LoRA on a model up to about 14B |
| L40S or RTX 6000 Ada, 48 GB | $0.74 to $1.09 an hour (Runpod) | QLoRA on a model near 30B |
| A100, 80 GB | $1.19 to $2.19 an hour (Runpod), $3.19 (Lambda) | Long examples, larger batches |
| H100, 80 GB | $1.99 to $4.39 an hour (Runpod), $3.79 to $4.89 (Lambda) | The same, faster |
| Managed fine-tuning, Together | $0.34 per million tokens for Qwen3.5 9B, $1.05 for Qwen3.5 27B, minimum charge $4 | A training run with no machine to set up |
| Managed fine-tuning, Fireworks | $2.14 per million training tokens for Qwen 3.6 35B A3B | The same. Whether the tuned adapter can be downloaded was not found on either page |

One guide puts NVIDIA cards at two to four times the training speed of a Mac when the model fits *(fetch, unlabelled)*. A paper measured 1,045 tokens a second for fine-tuning a 9B model on one H100 at a sequence length of 2,048 *(fetch summary)*.

**Rough cost of one run** *(inferred)*. Twelve million training tokens on a 9B model is about $4 on the managed service, or three to four hours of an H100 at $2 to $4.39 an hour, so $6 to $18. A rented GPU makes sense for two things the laptop does badly: long examples, and models near 30B. It is not needed for a first experiment on a 9B model with short examples. Any rental needs the owner's approval for that specific action.

### Recommended models

**First choice, the model to train: [Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B).**

- Apache 2.0, not gated, 9.65 billion parameters, a context of 262,144 tokens, released February 2026 *(read)*.
- A base version without chat tuning is published beside it, and 4-bit conversions for Apple silicon exist *(read)*.
- Its card documents thinking mode, function calling, and serving with a tool-call parser *(read)*.
- LoRA on it fits the laptop with room to spare, and the managed services price it at their lowest tier *(fetch)*.
- It is small enough to iterate on in hours. If even that is slow, Qwen3.5-4B is the same family at half the size.
- The risk: it sits just above the sizes that scored 0.0 on Orak's Stardew task without training, so it will probably play badly before training. For an experiment whose question is "does training move it", a low starting point is acceptable and even useful. For a model that plays well soon, it is the wrong pick.

**Second choice, the stronger local player: [Qwen3.6-35B-A3B](https://huggingface.co/Qwen/Qwen3.6-35B-A3B).**

- Apache 2.0, 36 billion parameters of which about 3 billion are active for each token, released April 2026 *(read)*.
- That design is why, in others' reports for this laptop model, it writes faster than a 9B dense model does (41.9 against 25 tokens a second in the same aggregator) while being much larger *(fetch)*. One guide names its 4-bit form, about 22 GB, "the sweet spot on M5 Pro 64GB" *(fetch)*.
- Its roles: the open track's untrained baseline, a candidate for the local judge of section 6, and the second model to train if the 9B result is encouraging. Training it on the laptop is the "tight" case above and would more likely be rented.

**Why this family.** In the two tool-calling comparisons a search returned, Qwen models led the open ones *(search result, not read at source)*. The small and the large model share a template and tooling, so work on one carries to the other. Both are also able to take images, which leaves the door open to screenshots without committing to them.

**Alternatives looked at and not chosen.**

- [Qwen4-35B-A3B](https://huggingface.co/Qwen/Qwen4-35B-A3B), released December 3, 2026. Its card describes an architecture built for long sequences and a context of over a million tokens, which is exactly this project's problem *(read)*. It is one week old, its weights total 57 billion parameters with an embedding table of 20 billion, and nothing was found on fine-tuning it locally. Worth a second look in a few months, and not a base to start on.
- [Gemma 4 26B-A4B](https://huggingface.co/google/gemma-4-26B-A4B-it) and [gpt-oss-20b](https://huggingface.co/openai/gpt-oss-20b). Both Apache 2.0, both with a small active part and native function calling *(read)*. Either would serve as the second choice. gpt-oss has the best-attested speed figures for this laptop model, all from other people's machines.
- 70B models. They fit and write at 7 to 12 tokens a second, too slow for thousands of decisions.

### The API track's design choices, sorted

The owner set the rule that the API track is a reference and not a template. Each of its choices falls into one of three groups *(inferred, from the project's code and documents as read in sections 1 and 2)*.

**Group 1. Choices that exist because the model is behind a paid API.** These have no reason to carry over.

- Reserving and accounting a budget for every call, and frozen price rates.
- Connection pooling, retries and timeouts toward a remote service.
- An output cap of 4,096 tokens on each paid call. That cost is the reason for the cap is this session's reading and is not recorded where it read.
- Reasoning as an effort setting whose text is hidden or summarised.
- Strict function tools as the only way to guarantee the shape of the output, because decoding cannot be controlled.
- Sending the whole observation again on every turn, because the service holds no state the runner controls.

**Group 2. Choices that come from the game or from what makes the test fair.** These carry over whatever the model.

- The game clock is paused while the model thinks.
- The model sees what is on the screen and not the whole map.
- The evaluator stays out of the model's inputs during play.
- The episode protocol (Spring 1 to the morning of Spring 7) and the outcome measures.
- The same mod and the same build of the game.

**Group 3. Choices an open-weight model could make differently.** Each is weighed on its merits.

| Choice | API track | What an open-weight model could do | Verdict |
| --- | --- | --- | --- |
| Observation | A list of about 700 to 730 tiles as JSON, about 30,400 tokens, sent whole each turn | Send the full view once, then only what changed. Keep the conversation append-only so the server's cache holds everything already read, and each turn costs a few hundred new tokens | The largest gain available. It attacks reading time, training length and the small-model weakness that the diff history result exposed (1,885 against 31, section 3). It needs a rule for when to resend the full view |
| Output | A JSON tool call | A grammar over the legal actions, so that an illegal output cannot be produced. The grammar can be narrowed each turn to what is possible, for example only inventory slots that hold something | Worth doing. Shorter outputs and no rejected turns. It hides one kind of mistake the main track counts, so rejected-action figures would not compare |
| Choosing among actions | The model writes one | Score every action by its probability and take the best, as the reward-trained language models of section 3 did | Keep in reserve. Useful for training by reward later, unnecessary for a first step |
| Reasoning | Medium effort, hidden | Visible and of chosen length, or none | Keep reasoning on and record it. RL4VLM lost much of its performance without it, and visible reasoning gives the judge and the training data what the API traces lack |
| Memory | Notebook fields rewritten by the model | A longer raw history, since an append-only context is cheap once cached | Try both. The notebook is a response to a short affordable context |
| Actions | Single inputs a player has | Tasks carried out by a low-level controller | Allowed by the owner for this track. See below |
| Input kind | Text | Screenshots, since every candidate reads images | Not now. It adds a second unknown, and the open models StarDojo tested as prompted agents scored low (section 1) |

### Should the two tracks stay comparable?

The owner asked that this section inform the answer. **Recommendation: keep them comparable on what happens on the farm, and stop trying to keep them comparable on the interface.**

- **The interface will differ whether or not a controller is added.** Group 3 shows that the sensible observation, output format and memory for a local model are all different from the API track's. A model given the API track's prompt unchanged would take 13 to 65 seconds a decision. Matching the interface would cost the open track its main advantages and would still not produce a fair comparison, since the two models differ in everything else.
- **What can be held equal is the game side.** The same mod and build, the same six game days, the same starting save, and the same outcome measures: parsnips shipped, money, bedtime each day, work left undone, tiles cleared. Two players that differ in how they see and act can still be compared on what their farm looks like on the morning of Spring 7.
- **What cannot be compared should be said so.** Decisions per episode, rejected actions, moves that went nowhere and cost per decision are properties of an interface. They should be reported for each track and not set side by side.
- **On the controller.** With the interface no longer held equal, the main argument against a controller in the open track falls away, and the case for it is strong: sixty percent of decisions in the reference episode were moves and item selections, and each decision is the expensive unit for a local model. The recommendation is to build it once, inside the scripted player where it is needed anyway, and expose it to the trained model as a switchable action set. Then both forms can be run and the difference measured, and the choice does not have to be made on a guess. The first experiment (section 8) does not depend on it.
- **One thing is lost.** The API track's question is whether a model can play by its own decisions at the level of single inputs. With a controller the open track answers a different question, whether a model can decide what to do. The owner has said that is acceptable. It should be stated wherever the two tracks' results appear together.

### Limits of this section

- No figure was measured on the owner's machine. Speed reports for the M5 Pro come from aggregators and user posts, several from a single run, and they disagree by a factor of two or more for the same model.
- No training speed or memory figure for the M5 Pro was found. The figures used are from other Apple chips and from a guide that does not say how it measured.
- The per-decision times are arithmetic on those reports. Cache reuse and a shorter observation would change them, and neither was tested.
- Model facts come from the publishers' own cards. No independent test of any candidate on a game was read, and the tool-calling rankings were seen only in search results.
- Whether the runner's provider code works against a local server's Responses route was not tried. Neither of MLX's two servers documents tool handling or constrained output in the pages read. Step B of section 8 asks for a grammar over legal actions from a model that MLX would tune, so which server or library provides that is the first thing step B has to settle.
- Prices are from one day. Marketplace prices move daily.
- The sort of the API track's choices into three groups is a reading of the code and documents, and the main track's owner may place some differently.

## 8. A minimal first experiment

Written December 10, 2026. Everything in this section is a proposal and is *(inferred)* from the sections before it. Nothing in it has been run, and each step that downloads, launches or spends needs the owner's approval for that specific action.

### The question, and why it is the smallest useful one

**Can a small open-weight model, shown a recorded moment of play in a compact form, choose a sensible action, and does a little training make it choose better?**

This is the smallest question whose answer changes what comes next. It needs no live game, because the recorded traces already hold the state, the action and the result (section 2). It tests the three things the whole track depends on: an observation short enough for a small model (section 7), a judge that can tell good recorded decisions from bad ones (section 6), and supervised fine-tuning, the approach the survey supports best (sections 3 and 5). If it fails, it fails cheaply and says where.

### Step A. Build the pieces on recorded play

No download, no launch, no cost.

- **An encoder.** Turn a recorded observation into a compact text: a small grid or a short list of what matters near the farmer, the inventory, the clock and energy, and what changed since the last decision. The target is under 1,500 tokens against the present 6,100 to 30,400.
- **The level 1 and level 2 judge of section 6,** run over the 49 recorded episodes.
- **A split by episode, fixed before anything is trained.** Whole episodes are held out, so that no day of a test episode is seen in training. A split by decision would leak, since neighbouring decisions are near copies.

**Checks for step A.**

- The encoded observation is measured in tokens and meets the target on at least nine decisions in ten.
- The judge ranks the six-day episode with two aims above the episodes that farm and go to bed in the morning, and reports the share of decisions it signs.
- The owner looks at about thirty decisions and the judge's sign for each. This is the first use of the owner's labels, and it takes perhaps an hour.

**If it fails here,** the judge or the encoding is the problem, and no model has been involved yet.

### Step B. Measure an untrained model on held-out decisions

Needs approval to download one model, Qwen3.5-9B in its 4-bit form, about 6 GB by its parameter count.

For each held-out decision the judge marked positive, the model is shown the encoded state and asked for an action under a grammar that allows only legal actions.

| Measure | What it shows | Baseline to beat |
| --- | --- | --- |
| Agreement with the recorded action, by kind of action and exactly | Whether the model picks what the teacher picked in a good moment | Always answering with the most common action, and a random legal action |
| Seconds for each decision on this laptop | The first measured speed for this project's prompts on this machine | The API track's 5.5 seconds for a whole decision in the reference episode, of which 3.6 is the model's reply |
| A short quiz of game facts with known answers | Whether missing knowledge is part of a low score | None. It is descriptive |

**What this does and does not measure.** It measures imitation of recorded good decisions on states the model did not choose. It does not measure play. A model can agree with the teacher often and still play badly, because in play its own mistakes change what it sees next.

### Step C. A small fine-tune, and the same measurement again

Local, about three hours of training by the estimate in section 7, no cost.

- **Data.** About 1,500 to 2,000 decisions the judge marked positive, from the training episodes only. This is a small sample of the 17,581 recorded and is not the large set the owner ruled out. The owner should confirm that a sample of this size is within scope.
- **A check before the real run.** Train on twenty examples until the model reproduces them. If it cannot, the pipeline is broken and a longer run would say nothing.
- **Recorded for every run:** the seed, the settings, the exact list of training and held-out episodes, and the encoder's version.

**The result that counts.** Held-out agreement after training is above the untrained model's and above both trivial baselines, by a margin larger than the difference between two seeds.

**Two things to settle before step C.**

- **The teacher.** Every recorded decision came from the API model. Its provider's terms on using outputs to train another model were not read in this session (section 5). The owner's standing assumption, from reading the provider's policies, is that this use is probably acceptable, because the aim is not a model that would be an alternative to or a clone of the provider's product, nor one that could rival it. The owner will take the question up again after step B *(owner, December 10)*. If the answer turns out to be no, the teacher has to be a scripted player, which moves step 1 of the growth path below ahead of step C.
- **Reasoning text.** Five of the 49 episodes hold summaries of the model's reasoning. The rest hold actions only. The first run trains on actions alone and says so. Section 3 gives reason to expect that this costs something.

### What the first experiment costs

| | Cost |
| --- | --- |
| Money | None. No API call, no rental |
| Downloads | One model of about 6 GB, with approval |
| Game launches | None |
| The owner's time | About an hour of looking at judged decisions, and the approvals |
| Building | An encoder, the judge, a converter and a small evaluation script. This is the real cost, measured in days of work and not in dollars |
| Compute | A few hours of the laptop |

### How to read the outcome

| Outcome | Reading | Next |
| --- | --- | --- |
| The tuned model beats the untrained one and the baselines | Imitation from this encoding works at this size | Step 1 below, live play |
| The untrained model already scores high | The task as encoded is easy, or the test set leaks | Check the split, then go live sooner |
| Neither beats the trivial baseline | The encoding hides what the decision depends on, or 9B is too small | Compare against the second model, Qwen3.6-35B-A3B, untrained, before changing anything else |
| Training does not reproduce twenty examples | A pipeline fault | Fix it. No conclusion about the approach |

### Growing from there, one step at a time

Each step is taken only if the one before it gave a result worth building on, and each has its own approval.

| Step | Adds | New cost | The owner approves |
| --- | --- | --- | --- |
| 0. The first experiment above | Encoder, judge, offline measurement, a small fine-tune | Building time | One model download |
| 1. A scripted reference player with a level 1 controller inside it | A yardstick for outcomes, clean trajectories with known intent, a measured ceiling for how fast the game can be driven | Building time. Game time for its episodes | Game launches |
| 2. One live six-day episode each for the untrained and the tuned model | The first evidence about play, on the main track's outcome measures | Hours of the laptop and the game. A decision cap keeps it bounded | Game launches |
| 3. The controller as a switchable action set for the trained model | A measured answer to how much it saves and what it changes (sections 5 and 7) | Small, once step 1 exists | The change of interface |
| 4. A loop: play, judge, keep the better days, train again | Improvement beyond the teacher, in the manner of LLaMA Rider | Each round is several episodes, so tens of hours on one instance | Each round |
| 5. The larger model, with a rented GPU for training | A stronger player | About $6 to $18 a run by section 7 | Each rental |
| 6. Several instances on Linux, then return-conditioned training or reinforcement learning | The rate that learning by trial needs | A machine to run them, and the port of the mod (section 2) | A separate plan |

The labelled day comparisons of section 6 enter at step 4, where a judge of whole days is first needed. The knowledge lookup of section 5 can be tried at step 2 or later, in either track.

### Limits of this section

- The times and sizes are estimates from sections 2 and 7 and none was measured.
- The target of 1,500 tokens for the encoded observation is a guess at what is achievable. Step A exists to find out.
- Agreement with recorded actions is a weak stand-in for play, as stated above. It was chosen because it is the only measure available without the game.
- The plan assumes the recorded traces are a usable teacher. They come from a model whose main fault is known (it sleeps early), and the two-aim episode that shows better play is a single episode, held out or not.

## Proposed for the main documents

The main track owns `PROGRESS.md`, `roadmap.md`, `issues.md`, `README.md` and `related_work.md`. Nothing here has been applied to them. Each item says where it would go and how firm it is.

**For the owner to decide.**

1. **The time for each decision, in both tracks** (`roadmap.md`, step 4 "More done per decision"). The owner said on December 10 that this time must come down in both tracks before runs can go past Spring 7. In the six-day episode with two aims, about 65 percent of the wall-clock time was the model's reply, and 60 percent of decisions were moves and item selections (section 5) *(read, one episode)*. Two changes would cut the number of model calls: a level 1 controller that carries out the walk and the item selection for a target the model names, and several inputs in one reply. Level 1 is the target-tile command set aside on December 7, and a PC player has no such input, so this asks the main track to weigh that rule against the time saved *(owner, for the need and the rule)*.
2. **A structured knowledge source** (`roadmap.md`, and the guidance file). The MIT-licensed `stardew-valley-data` package could add item facts to the guidance, and could back a lookup the model calls during play (section 5). It would not replace the guidance file. Its figures need checking against the installed game, and its data comes from the wiki, whose terms matter if anything is published.
3. **Whether human labelling reopens** (`roadmap.md:144`). The Deferred table reopens it when "a training method that needs labels has been chosen". This document proposes a small number of labels, used to check an automatic judge on recorded play and not to train directly (sections 5 and 6).
4. **The API provider's terms on training another model with its outputs.** Not read in this session. They decide whether the recorded traces can teach an open-weight model. The owner's standing assumption is that the use is probably acceptable and the question returns after step B of section 8 *(owner, December 10)*.

**Inconsistencies found.**

5. **Focus and pausing** (`README.md:106`, `issues.md:36`). Both say the game pauses when it loses focus. The mod sets `pauseWhenOutOfFocus = false` (`StarDojo/StardojoMod/ModEntry.cs:52`) *(read)*. The owner confirms that an episode shuts down when the game leaves the foreground. The runner's own focus check (`comparison_runtime.py:343`) may be what ends the run, and not the game pausing *(inferred, untested)*. Which it is decides whether two instances could run on this Mac, and it needs a test with the game.
6. **The README's opening status** (`README.md:9`). It says no run has harvested a crop and that the most money earned is 8g. `roadmap.md:95` records series that shipped 66 to 74 of 75 parsnips *(read)*. The line looks stale, and the main track should check it in context.

**Facts for `related_work.md`.**

7. **Orak's fine-tuning data** (`related_work.md:94`). The "about 11,000" is the count selected before augmentation. Each sample was rewritten into ten more, and 105,502 data points were used after filtering (section 3) *(fetch, with the join inferred)*. The teachers were GPT-4o and o3-mini, as already recorded.
8. **Orak pauses Stardew Valley during inference.** Its appendix on the Stardew task says so, though the paper's own list of paused games omits it (section 3) *(fetch)*.
9. **A pointer.** The December 9 survey leaves weight training out "because a parallel survey covers it" (`related_work.md:50`). Section 3 of this document is that survey.
10. **Public data.** No public record of Stardew play with game state was found. One set of raw human play with input logs exists at 514 GB (section 4) *(read, from its listing)*.

13. **StardewAgent** (`related_work.md:95`). The row says whether it was ever trained end to end is unknown. Read directly, its training code cannot run as written: the actor's training step and entry point are empty, the fine-tuning script calls methods it does not define, its data is 50 examples unrelated to the game, and the reward is imported nowhere (section 3) *(read)*. The row could say so. The repository's public configuration file also contains what looks like a committed API key, which is not reproduced here.
14. **duckxy166 for the controller and lookup questions** (`related_work.md:198`). It is a working, MIT-licensed example of walk-to-tile and whole-task tools that stop with a reason, of knowledge tools called during play, and of three models sharing one game instance by split screen (section 5) *(read)*.

**For the trace format, if traces are to serve training later.**

11. **Reasoning text.** The model's raw output is not stored, and five of 49 farm-stage episodes hold reasoning summaries (four when section 1 was written) *(read, trace count)*. Section 3 gives reason to think reasoning text matters for training. Storing it from now on is cheap. The roadmap already notes that the traces' value "depends on the action set staying stable" (`roadmap.md:85`) *(read)*.
12. **A mark for harness faults.** A judge needs to exclude stretches affected by a known fault (section 6). A field naming the mod build and any known fault for the episode would make that mechanical.

## Method and limits

- **Project sources.** `roadmap.md` was read in full. `related_work.md` was read from its Stardew papers through the step-history survey, with the December 9 survey read as a diff. `PROGRESS.md` was read from the December 7 and 8 section to its end. Earlier sections of `PROGRESS.md` were not read.
- **Line numbers.** The cited lines were located after the main track's edits of December 9. Each was checked by search against that working tree after section 1 was written. The final pass on December 10 printed each cited line beside the claim citing it and corrected those that had moved.
- **Independent check.** A separate checker with no access to this session's reasoning tested the document against the project files and the traces. It confirmed the trace counts of section 2 and the reference episode, and found errors that are now corrected: one row of the time table in section 5, two citations, an arithmetic slip on memory, and several figures that differed between sections. It had no web access, so claims about outside sources were not part of its check.
- **Outside sources.** No outside page was opened by this session directly. Pages were read by fetches, and listing details for Kaggle and Hugging Face were read from those sites' public listing interfaces. All twenty-six sources of section 3 were read a second time by fetches that were not told the figures written here, seventeen after the section was written and nine before the commit. The pages behind sections 4 and 7 were read a second time in the same way before the commit, except the wiki and stardewvalley.tools. The second reads confirm that figures were copied correctly from their sources. They do not make a third party's figure more reliable than it was.
- **What was not done.** Nothing was trained, no model was downloaded, nothing was rented or bought, no game was launched and no paid call was made. No figure for the owner's laptop was measured. Counts over recorded traces were read-only.
- **Requests to outside services** carried no project name, owner name or email.
