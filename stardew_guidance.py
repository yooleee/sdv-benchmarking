"""Render the participant-facing portion of the Stardew free-play config."""

from dataclasses import dataclass
from pathlib import Path

import yaml


CONFIG = Path(__file__).resolve().parent / "config" / "stardew_valley.yaml"


@dataclass(frozen=True)
class StardewGuidance:
    """Only player-facing fields survive loading. Research notes stay outside the runner."""

    objective: str
    common: str
    rules: dict

    @classmethod
    def load(cls, path=CONFIG, *, end_day="Spring 3", farm_only=False):
        """
        Load the objective, common text and local predicates from path.

        Args:
            path: YAML config file. Defaults to the tracked config.
            end_day: Last day the player may use, as written into the objective. The
                default is the three-day protocol's wording.
            farm_only: Append the config's farm_only sentence to the objective. The
                caller must also enforce the restriction (pilot's allowed_areas).

        Returns:
            StardewGuidance with the rendered objective, the joined common text and
            the validated local rules.

        Why:
            Validate selectors before play so a typo cannot silently broaden a hint.
            Each local rule names the common category it reminds the player of, so the
            always-on text and its situational hints stay organized together. The two
            protocol arguments keep one config serving both the three-day runs and the
            farm stage, with the defaults reproducing the archived three-day text.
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
            objective += " " + data["farm_only"].strip()
        return cls(objective, "\n\n".join(data["common"].values()), rules)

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
