"""Render the participant-facing portion of the Stardew free-play config."""

from dataclasses import dataclass
from pathlib import Path

import yaml


CONFIG = Path(__file__).resolve().parent / "config" / "stardew_valley.yaml"
# How far one move may go, as every episode before December 7, 2026 was told. The
# config holds a {move_reach} placeholder and the runner supplies the words.
RECORDED_MOVE_REACH = "at most 3 tiles away in each direction"
MOVE_REACH_FIELD = "{move_reach}"
# The name of the farm-stage sentence that says what the farm is for, as every
# farm-stage episode through December 9, 2026 was sent. The config's farm_aims
# key maps each name to its sentence.
RECORDED_FARM_AIM = "recorded"


@dataclass(frozen=True)
class StardewGuidance:
    """Only player-facing fields survive loading. Research notes stay outside the runner."""

    objective: str
    common: str
    rules: dict

    @classmethod
    def load(cls, path=CONFIG, *, end_day="Spring 3", farm_only=False, move_reach=RECORDED_MOVE_REACH,
             farm_aim=RECORDED_FARM_AIM):
        """
        Load the objective, common text and local predicates from path.

        Args:
            path: YAML config file. Defaults to the tracked config.
            end_day: Last day the player may use, as written into the objective. The
                default is the three-day protocol's wording.
            farm_only: Append the config's farm_only sentence to the objective. The
                caller must also enforce the restriction (pilot's allowed_areas).
            move_reach: Words that complete "to a different listed tile ..." in the
                navigation text. The caller must enforce the same limit (pilot's
                move_radius). The default is the recorded three-tile wording.
            farm_aim: Name of the config's farm_aims sentence that says what the farm
                is for. It is used only with farm_only, and placed before the area
                sentences. The default is the sentence recorded episodes were sent.

        Returns:
            StardewGuidance with the rendered objective, the joined common text and
            the validated local rules.

        Why:
            Validate selectors before play so a typo cannot silently broaden a hint.
            Each local rule names the common category it reminds the player of, so the
            always-on text and its situational hints stay organized together. The two
            protocol arguments keep one config serving both the three-day runs and the
            farm stage, with the defaults reproducing the archived three-day text.
            The move reach is supplied for the same reason the area limit is: on
            December 7, 2026 an episode allowed to move across the view was still
            told three tiles by this text, and never moved further.
            The farm aim is named and not passed as free text, so a run's protocol
            can state which wording it used and a typo cannot invent a new one. On
            December 9, 2026 a replay showed that this one sentence decides whether
            the model's opening plan holds anything beside the parsnips.
        """
        data = yaml.safe_load(path.read_bytes())
        rules = data["local"]
        for name, rule in rules.items():
            scopes = set(rule) - {"text", "category"}
            if scopes not in ({"tile"}, {"menu"}) or not isinstance(rule.get("text"), str):
                raise ValueError(f"Expected one tile or menu selector and text for {name}.")
            if rule.get("category") not in data["common"]:
                raise ValueError(f"Local rule {name} must name a common category.")
            selector = rule[next(iter(scopes))]
            if (not isinstance(selector, dict) or selector.keys() - {"equals", "nonempty"}
                    or not isinstance(selector.get("equals"), dict) or not selector["equals"]
                    or not isinstance(selector.get("nonempty", []), list)):
                raise ValueError(f"Invalid local selector for {name}.")
        objective = data["objective"].format(end_day=end_day)
        if farm_only:
            # An older frozen copy of the config has no such sentence. Fail instead of
            # running a restricted episode whose instructions never mention the restriction.
            if not isinstance(data.get("farm_only"), str) or not data["farm_only"].strip():
                raise ValueError("This config has no farm_only sentence.")
            aims = data.get("farm_aims")
            if aims is None:
                # A frozen copy from before December 9, 2026 keeps the recorded aim
                # inside farm_only itself, so only that aim can be asked of it.
                if farm_aim != RECORDED_FARM_AIM:
                    raise ValueError("This config has no farm_aims, so its farm aim cannot be changed.")
            else:
                if farm_aim not in aims or not isinstance(aims[farm_aim], str):
                    raise ValueError(f"Unknown farm aim {farm_aim!r}. The config offers {sorted(aims)}.")
                # An empty sentence is a deliberate choice (the aim left unstated), so it
                # adds nothing, and not a stray space.
                if aims[farm_aim].strip():
                    objective += " " + aims[farm_aim].strip()
            objective += " " + data["farm_only"].strip()
        elif farm_aim != RECORDED_FARM_AIM:
            # The aim sentences are written for the farm stage. Refuse instead of
            # silently dropping a wording the caller asked for.
            raise ValueError("A farm aim applies only with farm_only.")
        common = "\n\n".join(data["common"].values())
        if MOVE_REACH_FIELD in common:
            common = common.replace(MOVE_REACH_FIELD, move_reach)
        elif move_reach != RECORDED_MOVE_REACH:
            # An older frozen copy states three tiles in its own words. Fail instead of
            # sending text that contradicts the limit the runner will enforce.
            raise ValueError("This config has no move_reach field, so its move limit cannot be changed.")
        return cls(objective, common, rules)

    def match(self, world):
        """Return matching rule IDs and text in config order for one projected world.

        Match every condition on a single tile or on the active menu. A hint can
        appear only once per request, even when multiple tiles satisfy its rule.
        """
        menu = world["menu"]
        scope = "tile" if menu["type"] == "No Menu" else "menu"
        records = world["tiles"] if scope == "tile" else [menu]
        matched = {}
        for name, rule in self.rules.items():
            if scope not in rule:
                continue
            selector = rule[scope]
            for record in records:
                if (all(key in record and type(record[key]) is type(value) and record[key] == value
                        for key, value in selector["equals"].items())
                        and all(record.get(key) for key in selector.get("nonempty", []))):
                    matched[name] = rule["text"]
                    break
        return matched
