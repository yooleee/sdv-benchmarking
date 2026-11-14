# SDV-run on OpenRig

This directory describes an [OpenRig](https://github.com/mvschwarz/openrig) team that lets Claude Code and Codex work on SDV-run in parallel. A lead seat is the project owner's central point of contact: it hands out work when asked, tracks what every seat is doing, and keeps the project documents current. Two worker seats, one per runtime, work in separate git worktrees and review each other's changes.

**Status: draft.** OpenRig is not installed on this machine, so these files have only been checked by hand against OpenRig's RigSpec 0.2 and AgentSpec 1.0 references. Run `rig specs preview` on them before any launch. Nothing here has been installed or started.

## Team

| Seat | Runtime | Working directory | Role |
| --- | --- | --- | --- |
| `orch.lead` | Claude Code | repository root | Takes requests, records every task in OpenRig's queue, tracks progress, routes review, summarizes, and is the only seat that edits `roadmap.md`, `issues.md`, `PROGRESS.md` and `README.md` |
| `dev.claude` | Claude Code | own worktree | Code, analysis and reviews of Codex's changes |
| `dev.codex` | Codex | own worktree | Code, analysis and reviews of Claude Code's changes |

A change is always reviewed by the worker on the other runtime, so each runtime's blind spots are checked by the other. A dedicated reviewer or verifier seat can be added later if it proves useful.

Role instructions are in `agents/<role>/guidance/role.md`. Shared rules are in [culture.md](culture.md). The spec is [rig.yaml](rig.yaml).

## Workflow

1. The owner gives work to the lead, or directly to a worker. Either way the lead records it as a queue task, so the queue is the complete record of what is in progress and what is done.
2. For non-trivial work, the lead writes a short plan and the owner approves it.
3. The worker does the work on its branch in its own worktree and reports to the lead and the owner.
4. The other worker reviews the diff.
5. The lead summarizes the checkpoint, and the owner decides what happens next.
6. When work lands, the lead proposes the document updates, makes them once the owner agrees, and the owner merges.

The task record lives in OpenRig's queue rather than in a tracked file, because the daemon already keeps tasks and their history across restarts. A second copy in the repository would drift from it.

## Guardrails

The full list is in [culture.md](culture.md). The main points:
- One game instance, save set and port. Only a seat holding a task marked "game" may use them.
- No model calls through SDV-run scripts without a budget the human approved.
- Workers write only in their own worktrees. The lead edits only the project documents.
- No push, force-push, pull request, merge or publishing without the human's explicit approval for that action.

## Permissions

The team uses a custom policy, [policies/sdv-supervised.policy.md](policies/sdv-supervised.policy.md), based on OpenRig's cautious example.
- Local development runs freely.
- Pushing, pull requests, publishing, merging, force-pushing and network access ask the human first. Network access includes model API calls.
- OpenRig's built-in `standard` policy was not used because it allows `git push` without asking.

The trade-off is that an `ask` pauses a seat until the human answers. That suits this supervised stage.

Two limits remain:
- The split between the lead editing documents and workers editing code comes from the seats' instructions, not from the policy. OpenRig's floor lets every seat edit files.
- Without a policy, OpenRig's own defaults are permissive: Codex seats run with `-s danger-full-access -a never`. Keep the policy attached.

## Before launch

1. **Commit the current work.** Worktrees branch from a commit. The main tree has uncommitted changes, including `memory_features.py` and `tile_findings.py`, that a worktree made from `dc6639f` would not contain.
2. **Create the worker worktrees** beside the repository, where `rig.yaml` expects them:
   ```sh
   git worktree add ../SDV-run-worktrees/claude -b seat/claude
   git worktree add ../SDV-run-worktrees/codex -b seat/codex
   ```
   Each worktree needs its own `.venv` and the `StarDojo` checkout described in the repository README to run tests.
3. **Install OpenRig, if approved.** Installation and the first start write outside this repository:
   - `~/.tmux.conf`
   - Codex hooks and settings in `~/.codex/config.toml`
   - Claude Code workspace trust in `~/.claude.json`
   - discovery skills in `~/.claude/skills` and `~/.agents/skills`
   - setup may also install tmux and Herdr

   Launching a team writes inside the repository: a managed block in `CLAUDE.md` and `AGENTS.md` (neither exists yet, so both would be created), activity hooks and a status line in `.claude/settings.local.json`, and the team's skills.
4. **Validate the spec** with `rig specs preview openrig/rig.yaml --kind rig` and fix anything it reports.

## Launch outline

Each step needs its own approval from the human. Check the exact syntax with `rig <command> --help` for the installed version.

1. Register the team without starting anything: `rig import openrig/rig.yaml --materialize-only`.
2. Start the seats one by one with `rig launch <rig-id> <seat>`: `orch.lead`, then `dev.claude` and `dev.codex`.
3. Give the lead a first, offline-only task, for example recording code provenance with every run ([issues.md](../issues.md#connections-and-run-control)).

## Open questions

- How OpenRig delivers `culture_file` and whether it merges it into `CLAUDE.md` or `AGENTS.md` (to confirm with `rig specs preview`).
- Whether a seat's `cwd` outside the rig directory needs any extra trust step for Claude Code or Codex.
- Whether `can_observe` edges grant the lead anything it needs to track work started directly with a worker, such as reading that worker's queue or screen, or are only descriptive.
- Which models and reasoning settings each seat should use. The spec leaves them at each runtime's default.
