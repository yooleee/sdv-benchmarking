# SDV-run team culture

These rules apply to every seat on the SDV-run team. They come from the project owner's standing instructions and the project's own constraints.

## How work flows

- The project owner gives work either to the lead, who hands it to a worker, or directly to a worker. Either way, every piece of work is recorded as a task in OpenRig's queue, so the lead can track it.
- Workers report results to the lead as well as to the owner. The lead keeps the record of what is in progress and what is done.
- For non-trivial work, the owner approves a plan before implementation starts and confirms each checkpoint before the next unit begins.
- Make surgical changes. Every changed line should trace to the task. Mention unrelated improvements as suggestions without making them.

## Project documents

`roadmap.md` (direction and open questions), `issues.md` (known problems), `PROGRESS.md` (results) and `README.md` (setup) are edited only by the lead. Workers put proposed document changes in their reports. The lead shows the owner any change that records a finding or a decision before making it.

## Shared resources

- **The game is a single resource.** There is one Stardew Valley and SMAPI instance, one save set and one StarDojo port. Only a seat holding a task explicitly marked "game" may send commands to the port, load a save or start a run. Everyone else works offline.
- **Model calls cost money.** No seat makes a model API call through SDV-run scripts unless its task states a call budget approved by the owner. Stop at the budget.
- **The main working tree is shared with the owner's own sessions.** Workers write only in their own worktree. The lead edits only the project documents in the main tree.

## Git

- Workers commit only on their own worktree branch. Merging into `main` is the owner's decision.
- Never push, force-push, rewrite shared history, open pull requests or publish anything without explicit owner approval for that specific action.

## Evidence and honesty

- Distinguish what was verified from what was assumed. Cite trace paths with line numbers and code by file and symbol.
- A claim in a model's notebook records intent. Observed tile, inventory, location and day changes establish what happened.
- Never reveal, log or commit secret values. The API key lives in a gitignored `.env`.
- Results go into `PROGRESS.md` only after they have been checked, with date and run path.

## Writing

Prose for humans follows the project's style: no em dashes, no semicolons, "data" rather than "dataset" except for ML training data, and no filler. New code carries a file header, docstrings with Args, Returns and Why, and comments that explain why.
