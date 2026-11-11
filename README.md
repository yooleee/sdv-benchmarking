# Stardew Valley free-play benchmark

This project studies what a language model chooses to do in Stardew Valley when given a time horizon and ordinary game controls. The current pilot gives GPT-6 Luna three in-game days, from Spring 1 to the morning of Spring 4. Luna chooses its own goals. The runner records its actions, notes, and observed effects. Fine-tuning and reward-based training are future research questions.

## How it works

Stardew Valley runs locally with SMAPI and the StarDojo mod. The Python pilot reads structured game state from StarDojo on localhost, pauses the game clock for one model decision, then resumes, validates the action, executes it, and observes the result. Most turns use text. If Luna opens the world map, its next turn also includes an image with the player marker.

| Entry point | Purpose |
| --- | --- |
| [pilot.py](pilot.py) | Free play, with a 4,500-call ceiling and a calendar stop on Spring 4. |
| [baseline.py](baseline.py) | A separate 12-call task to plant and water one parsnip. |
| [parsnip.py](parsnip.py), [overnight.py](overnight.py) | Scripted planting and overnight control checks. |
| [water_check.py](water_check.py), [map_check.py](map_check.py) | Verify the water counter, map image, and movement after closing the map. |

## Local setup

The current setup uses macOS, Python 3.12, and a separate Stardew Valley installation. Install [SMAPI](https://smapi.io/) and the [StarDojo mod](https://weihaotan.github.io/StarDojo/docs/index.html) into the game. The Python client imports its control methods from a sibling checkout inside this project. For a fresh checkout, run these commands from the project root:

```sh
git clone https://github.com/WeihaoTan/StarDojo.git StarDojo
git -C StarDojo checkout f36b55a6be5678692daab14773554b46a31b90a3
git -C StarDojo apply ../patches/stardojo-observations.patch
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install cbor==1.0.0 msgpack==1.1.1 python-dotenv==1.1.1
python -m unittest discover -q
```

The [local mod patch](patches/stardojo-observations.patch) adds the live water counter and map image. The game must load a DLL built from the patched source to expose those features. The tested local build used the game’s installed assemblies and a helper bundled in the released StarDojo DLL but missing from the upstream source checkout. Applying the patch alone updates source only.

Start the game through SMAPI and load a Spring 1 farmhouse morning with menus closed. With the environment activated, `python pilot.py --check-start` verifies the game connection without calling a model. To start a paid episode, use `python pilot.py --env-file /path/to/.env` with an `OPENAI_API_KEY`. Use `--max-calls N` for a lower ceiling and Ctrl-C to interrupt. The pilot attempts to resume the clock on interruption.

Each episode writes a JSONL trace under the local `runs/` directory. For an interrupted episode, inspect the `interruption` events before the final `end` summary. Transport failures include the service, operation, stage, UTC timestamp, elapsed seconds and timeout setting. StarDojo failures also include reply bytes received and command outcome. The [progress report](PROGRESS.md) records the first pilot findings and the next experiment.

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
