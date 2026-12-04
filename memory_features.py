"""Shared episode-memory settings for navigation comparisons and free-play pilots."""
import argparse
from dataclasses import dataclass, fields


@dataclass(frozen=True)
class MemoryFeatures:
    """Effective settings for one episode, independent of game controls and scoring."""
    current_plan: bool = True
    findings: bool = True
    recent_actions: bool = True
    exploration_grid: bool = False
    tile_links: bool = True
    # Off by default, and last, so every recorded condition and positional call is unchanged.
    steps: bool = False
    # A longer record of past actions that the runner writes, shown in place of recent_actions.
    step_log: bool = False
    # Counts for each day of what the runner saw change after the model's actions.
    observed_facts: bool = False
    # A closed step shows what the runner saw change while the step was open.
    close_facts: bool = False
    # The plan can be replaced on a day's first turn or a set number of turns after its last change.
    plan_interval: bool = False

    def __post_init__(self):
        if self.tile_links and not self.findings:
            raise ValueError("Tile links require findings.")
        # The step list is described to the model as what lies beyond the plan's step in hand.
        if self.steps and not self.current_plan:
            raise ValueError("Steps require current_plan.")
        if self.close_facts and not self.steps:
            raise ValueError("Close facts require steps.")
        if self.plan_interval and not self.current_plan:
            raise ValueError("The plan interval requires current_plan.")
        # One record of past actions at a time, so the same action is never described twice.
        if self.step_log and self.recent_actions:
            raise ValueError("The step log takes the place of recent_actions. Turn recent_actions off.")


# Memory settings shared by the paired free-play comparisons: every feature on, including
# the exploration grid that the standalone pilot leaves off by default.
FEATURES = MemoryFeatures(exploration_grid=True)


def add_memory_flags(parser):
    """Register symmetric CLI overrides; unspecified values inherit the run mode defaults."""
    group = parser.add_argument_group("episode memory")
    for field in fields(MemoryFeatures):
        group.add_argument("--" + field.name.replace("_", "-"), action=argparse.BooleanOptionalAction,
                           default=None, help="Include " + field.name.replace("_", " ") + " in episode memory.")


def resolve_memory(args, parser, *, grid_default=False):
    """Resolve parsed flags for a run mode, turning links off implicitly when findings are off."""
    defaults = MemoryFeatures(exploration_grid=grid_default)
    values = {f.name: getattr(defaults, f.name) if getattr(args, f.name) is None else getattr(args, f.name)
              for f in fields(defaults)}
    if not values["findings"] and args.tile_links is None:
        values["tile_links"] = False
    try:
        return MemoryFeatures(**values)
    except ValueError as exc:
        parser.error(str(exc))
