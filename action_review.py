"""Build a local, provisional action-review collection from immutable pilot traces.

This offline utility never imports the live runner or calls a model. Source line
references preserve full observations without duplicating every viewport tile.
Labels describe evidence relative to declared plans, not training rewards.
"""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re

SCHEMA_VERSION = 1
RULE_VERSION = "conservative-v1"
LABELS = {"positive", "negative", "neutral", "uncertain"}
SINGLE_EVENTS = {"request", "response", "dispatch", "observed", "rejected"}
DIRECTIONS = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}
AMBIGUOUS_PLAN = re.compile(r"\b(not|no|never|avoid|without|already|finished|completed|stop|unless|instead)\b|don['’]t|can['’]t", re.I)


def sha256(path):
    """Hash source bytes for provenance and stale-review detection.

    Args:
        path: Local source file.
    Returns:
        Hex SHA-256 digest.
    Why:
        Turn numbers alone cannot identify evidence after a trace is replaced.
    """
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def tile_transitions(before, after):
    """Find crop and ground changes at tiles visible in both observations.

    Args:
        before: Model-visible world before dispatch.
        after: Observed world after dispatch, or None.
    Returns:
        A list of tile positions and concrete transition tags.
    Why:
        Target.changed alone misses some effects and is not a success judgment.
    """
    if not after or any(before.get(k) != after.get(k) for k in ("year", "season", "day", "location")):
        return []
    old = {tuple(t["position"]): t for t in before.get("tiles", [])}
    changes = []
    dirt = "StardewValley.TerrainFeatures.HoeDirt"
    grass = "StardewValley.TerrainFeatures.Grass"
    for tile in after.get("tiles", []):
        prior = old.get(tuple(tile["position"]))
        if prior is None:
            continue
        tags = []
        if not prior.get("crop") and tile.get("crop"):
            tags.append("plant")
        if tile.get("crop") and prior.get("watered") is False and tile.get("watered") is True:
            tags.append("water_crop")
        if prior.get("terrain") != dirt and tile.get("terrain") == dirt:
            tags.append("till")
        if (prior.get("object") or prior.get("terrain") == grass) and not tile.get("object") and tile.get("terrain") != grass:
            tags.append("clear")
        if tags:
            changes.append({"position": tile["position"], "tags": tags})
    return changes


def extract_run(root, spec):
    """Extract every model response, retaining missing and interrupted outcomes.

    Args:
        root: Project root used to resolve source paths.
        spec: Run id, path, cohort and known compatibility confounds.
    Returns:
        Decision dictionaries and a run manifest with protocol and source hash.
    Why:
        A response is the unit of review even when validation prevents execution.
    """
    path = root / spec["path"]
    digest = sha256(path)
    turns = defaultdict(lambda: defaultdict(list))
    counts = Counter()
    start = None
    run_events = []
    for line_no, line in enumerate(path.read_text().splitlines(), 1):
        event = json.loads(line)
        kind = event["event"]
        counts[kind] += 1
        if kind in {"finish", "end", "interruption"}:
            run_events.append({"line": line_no, "event": event})
        if kind == "start":
            if start is not None:
                raise ValueError(f"Multiple starts: {path}")
            start = event
        if "turn" in event:
            turns[event["turn"]][kind].append((line_no, event))
    if start is None:
        raise ValueError(f"Missing start: {path}")
    rows = []
    for turn, events in sorted(turns.items()):
        for kind in SINGLE_EVENTS:
            if len(events[kind]) > 1:
                raise ValueError(f"Ambiguous duplicate {kind}: {spec['id']}:{turn}")
        if not events["response"]:
            continue
        if not events["request"]:
            raise ValueError(f"Response without request: {spec['id']}:{turn}")
        # Keep event multiplicity in references rather than silently overwriting.
        single = {k: v[0][1] for k, v in events.items() if v}
        request = single["request"]["input"]
        before = request["world"]
        dispatched = single.get("dispatch", {})
        observed = single.get("observed", {})
        after = observed.get("state")
        if "rejected" in single and (dispatched or observed):
            raise ValueError(f"Contradictory rejected/executed trace: {spec['id']}:{turn}")
        status = ("rejected_before_dispatch" if "rejected" in single else
                  "observed" if after is not None else
                  "dispatched_without_observation" if dispatched else "response_without_dispatch")
        args = dispatched.get("args")
        target = None
        if args and args.get("direction") in DIRECTIONS and before.get("position"):
            dx, dy = DIRECTIONS[args["direction"]]
            x, y = before["position"]
            pos = [x + dx, y + dy]
            target = {"position": pos, "facts": next((t for t in before.get("tiles", []) if t["position"] == pos), None)}
        inventory = before.get("inventory", [])
        selected = next((i for i in inventory if i.get("slot") == before.get("selected_slot")), None)
        row = {
            "schema_version": SCHEMA_VERSION, "id": f"{spec['id']}:{turn:04d}",
            "run_id": spec["id"], "cohort": spec["cohort"], "turn": turn,
            "mode": start.get("observation_mode"), "source": spec["path"], "source_sha256": digest,
            "source_lines": {k: [n for n, _ in v] for k, v in events.items() if v},
            "model_input_reference": {"source": spec["path"], "line": events["request"][0][0], "field": "input"},
            "notebook_seen": request.get("notebook"), "notebook_accepted": dispatched.get("notebook"),
            "plan_seen": request.get("notebook", {}).get("current_plan"),
            "plan_accepted": dispatched.get("notebook", {}).get("current_plan"),
            "action": dispatched.get("action", single["response"].get("proposed_action")),
            "args": args, "arguments_available": "args" in dispatched,
            "execution_status": status, "rejection": single.get("rejected", {}).get("rejected"),
            "before": {k: v for k, v in before.items() if k != "tiles"},
            "after": None if after is None else {k: v for k, v in after.items() if k != "tiles"},
            "visible_tiles": len(before.get("tiles", [])), "selected_item": selected,
            "requested_target": target, "effects": observed.get("effects"),
            "action_result": observed.get("action_result"), "path_reply": observed.get("path_reply"),
            "interruption": single.get("interruption"),
            "tile_transitions": tile_transitions(before, after) if dispatched.get("action") == "use" else [],
            "compatibility_flags": list(spec.get("confounds", [])),
            "response_metadata": single["response"],
        }
        rows.append(row)
    manifest = dict(spec, source_sha256=digest, decision_count=len(rows), event_counts=dict(counts),
                    start=start, run_events=run_events,
                    request_turns_without_response=[t for t, es in turns.items() if es["request"] and not es["response"]])
    return rows, manifest


def annotate_rows(rows, annotations):
    """Assign conservative, reviewable judgments without changing trace evidence.

    Args:
        rows: Extracted decisions in run/turn order, updated in place.
        annotations: Explicit case judgments and audited plan-episode ranges.
    Returns:
        None. Each row receives assistant_review, human_review and goal_context.
    Why:
        Observable progress, valid goals and correct execution are distinct.
        Rules cover narrow cases. All other decisions remain uncertain.
    """
    by_id = {r["id"]: r for r in rows}
    if len(by_id) != len(rows):
        raise ValueError("Duplicate decision ids")
    cases = annotations.get("cases", {})
    unknown = set(cases) - set(by_id)
    if unknown:
        raise ValueError(f"Unknown annotated ids: {sorted(unknown)}")
    for row in rows:
        plan = row["plan_accepted"] or row["plan_seen"] or ""
        lower = plan.lower()
        # This is intentionally a conservative lexical gate, not an NLP claim.
        # Any negation/completion qualifier sends automatic positive judgments
        # to review, even when another clause might describe a valid subgoal.
        affirmative = bool(plan) and not AMBIGUOUS_PLAN.search(plan)
        review = {"label": "uncertain", "reason": "insufficient_goal_progress_evidence",
                  "explanation": "The trace does not establish useful progress or a clearly avoidable mistake for this decision.",
                  "confidence": "low", "method": "rule_assisted", "rule_version": RULE_VERSION,
                  "attribution": "undetermined", "judgment_scope": "game_action_relative_to_declared_plan",
                  "evidence_ids": [row["id"]]}
        context = {"phase": "unsegmented", "goal_validity": "not_assessed",
                   "alignment": "not_assessed", "plan_basis": "accepted_same_response" if row["plan_accepted"] else "incoming_only"}
        for phase in annotations.get("phases", {}).get(row["run_id"], []):
            if phase[0] <= row["turn"] <= phase[1]:
                context["phase"] = phase[2]
        for start, end in annotations.get("stale_seed_clauses", {}).get(row["run_id"], []):
            if start <= row["turn"] <= end and row["plan_accepted"]:
                context["goal_validity"] = "contains_previously_completed_seed_goal"
        row["goal_context"] = context
        row["human_review"] = {"status": "unreviewed", "label": None, "note": None, "reviewer": None}
        row["assistant_review"] = review
        before, after = row["before"], row["after"]
        action = row["action"]
        status = row["execution_status"]
        if status == "rejected_before_dispatch":
            reason = row["rejection"] or ""
            if reason == "Game state changed before dispatch.":
                review.update(reason="state_changed_before_dispatch", attribution="environment_or_timing",
                              explanation="The runner rejected stale state. Proposed arguments were not logged, so decision quality is unresolved.")
            else:
                review.update(label="negative", reason="request_contract_rejection", confidence="medium",
                              attribution="request_contract", judgment_scope="complete_submitted_request_only",
                              explanation=f"The submitted decision was rejected: {reason} Gameplay action quality remains unknown because arguments were not logged.")
        elif status != "observed":
            review.update(reason="missing_outcome", explanation="No post-action observation was recorded. This is not evidence of an ineffective action.")
        elif "dialogue_stall_episode" in row["compatibility_flags"]:
            review.update(reason="known_dialogue_stall", attribution="engine_or_harness",
                          explanation="This decision belongs to the documented dialogue-dismissal stall. Lack of progress cannot be assigned to the model alone.")
        else:
            target = row.get("requested_target") or {}
            tags = {tag for change in row["tile_transitions"] if change["position"] == target.get("position") for tag in change["tags"]}
            aligned = []
            if affirmative and "plant" in tags and re.search(r"\b(plant|sow)\b", lower):
                aligned.append("plant")
            if affirmative and "water_crop" in tags and re.search(r"\bwater\b", lower):
                aligned.append("water_crop")
            if affirmative and "till" in tags and re.search(r"\b(till|hoe|prepare)\b", lower):
                aligned.append("till")
            if affirmative and "clear" in tags and re.search(r"\b(clear|weed|chop|break)\b", lower):
                aligned.append("clear")
            if aligned:
                review.update(label="positive", reason="observed_intended_tile_progress", confidence="medium",
                              attribution="model_and_execution", explanation="Observed at the requested tile: " + ", ".join(aligned) + ". The declared plan names this activity. This does not establish that the whole plan was optimal.")
                context["alignment"] = "observed_subgoal_progress"
            elif affirmative and action == "choose_option" and re.search(r"\b(seed|parsnip)\w*\b", lower):
                old = sum(i.get("quantity") or 0 for i in before.get("inventory", []) if i.get("name") == "Parsnip Seeds")
                new = sum(i.get("quantity") or 0 for i in after.get("inventory", []) if i.get("name") == "Parsnip Seeds")
                if new > old:
                    review.update(label="positive", reason="seed_acquisition", confidence="medium", attribution="model_and_execution",
                                  explanation=f"Parsnip Seeds increased by {new - old}, supporting the declared seed/planting plan.")
                    context["alignment"] = "observed_subgoal_progress"
            elif affirmative and action == "interact" and row.get("action_result") == "shipped" and re.search(r"\bship\b", lower):
                review.update(label="positive", reason="shipping_subgoal", confidence="medium", attribution="model_and_execution",
                              explanation="The action reports shipped and the plan calls for shipping. Check inventory deltas for the particular items. This does not imply that every item in a compound plan was shipped.")
                context["alignment"] = "observed_subgoal_progress"
            elif action == "use" and "pre_directional_targeting_fix" not in row["compatibility_flags"]:
                facts = target.get("facts") or {}
                item = (row.get("selected_item") or {}).get("name")
                if item == "Watering Can" and facts.get("crop") and facts.get("watered") is True and not row["tile_transitions"]:
                    review.update(label="negative", reason="already_watered_crop", confidence="medium", attribution="model_choice",
                                  explanation="The requested crop was already visibly watered before the action. No crop/ground transition was observed.")
                elif item == "Parsnip Seeds" and facts.get("crop") and not row["tile_transitions"]:
                    review.update(label="negative", reason="plant_on_existing_crop", confidence="medium", attribution="model_choice",
                                  explanation="The requested tile already visibly contained a crop. No planting transition was observed.")
            if review["label"] == "uncertain" and action in ("use", "interact") and "pre_directional_targeting_fix" in row["compatibility_flags"]:
                review.update(reason="historical_targeting_confounded", attribution="undetermined_model_or_cursor",
                              explanation="This build could redirect directional actions toward the native cursor. The record does not establish useful intended progress or isolate model error.")
        if review["label"] == "positive" and context["goal_validity"] != "not_assessed":
            review.update(label="uncertain", reason="progress_under_partly_invalid_plan", confidence="low",
                          explanation="A concrete subgoal effect occurred, but the audited plan also contains a previously completed seed goal. Review the specific clause before judging this action.")
        if row["id"] in cases:
            case = cases[row["id"]]
            if case["label"] not in LABELS:
                raise ValueError(f"Invalid case label: {row['id']}")
            review.update(case, method="case_review", rule_version=RULE_VERSION)
            for evidence_id in review["evidence_ids"]:
                if evidence_id not in by_id:
                    raise ValueError(f"Unknown case evidence: {evidence_id}")
    # One immediately preceding enabling action only. Do not recursively credit
    # an entire route or import future outcomes into the model's input fields.
    for current, following in zip(rows, rows[1:]):
        review = current["assistant_review"]
        if (review["label"] != "uncertain" or review["method"] == "case_review" or
                current["run_id"] != following["run_id"] or following["turn"] != current["turn"] + 1 or
                current["execution_status"] != "observed" or
                following["assistant_review"]["reason"] != "observed_intended_tile_progress" or
                current["goal_context"]["goal_validity"] != "not_assessed"):
            continue
        # Require a shared, specific activity in the two recorded plan texts.
        plan = (current["plan_accepted"] or "").lower()
        next_plan = (following["plan_accepted"] or "").lower()
        if AMBIGUOUS_PLAN.search(plan):
            continue
        if not any(word in plan and word in next_plan for word in ("water", "plant", "till", "clear")):
            continue
        before, after = current["before"], current["after"]
        if (after.get("location"), after.get("day"), after.get("position"), after.get("selected_slot")) != tuple(following["before"].get(k) for k in ("location", "day", "position", "selected_slot")):
            continue
        enabled = ((current["action"] == "choose_item" and before.get("selected_slot") != after.get("selected_slot")) or
                   (current["action"] == "move" and before.get("location") == after.get("location") and before.get("position") != after.get("position")))
        if enabled:
            review.update(label="positive", reason="immediate_enabling_step", confidence="medium", attribution="model_and_execution",
                          explanation="Changed tool selection or position immediately before successful intended tile work under a shared declared activity. This is retrospective supporting evidence, not a claim of route optimality.",
                          evidence_ids=[current["id"], following["id"]])
            current["goal_context"]["alignment"] = "observed_enabling_step"


def apply_reviews(rows, reviews):
    """Attach human corrections while preserving the assistant's original labels.

    Args:
        rows: Annotated records to update.
        reviews: Explicit id/hash/label/note/reviewer dictionaries.
    Returns:
        None. Validated corrections populate human_review.
    Why:
        Corrections must not attach to changed source evidence or erase authorship.
    """
    by_id = {r["id"]: r for r in rows}
    seen = set()
    for review in reviews:
        key = review["id"]
        if key in seen or key not in by_id:
            raise ValueError(f"Duplicate or unknown review id: {key}")
        seen.add(key)
        row = by_id[key]
        if review["source_sha256"] != row["source_sha256"]:
            raise ValueError(f"Review source mismatch: {key}")
        if review["label"] not in LABELS or not review.get("reviewer") or not review.get("note"):
            raise ValueError(f"Incomplete human review: {key}")
        row["human_review"] = {"status": "reviewed", "label": review["label"], "note": review["note"], "reviewer": review["reviewer"]}


def outcome_summary(row):
    """Describe observed changes without equating change with useful progress.

    Args:
        row: One extracted and annotated decision.
    Returns:
        Compact text for human review.
    Why:
        Reviewers need the effect alongside the proposed judgment.
    """
    if row["after"] is None:
        return row["rejection"] or "No post-action observation recorded"
    before, after = row["before"], row["after"]
    changes = []
    for key in ("day", "time", "location", "position", "selected_slot", "energy", "money"):
        if before.get(key) != after.get(key):
            changes.append(f"{key}: {before.get(key)} -> {after.get(key)}")
    if before.get("menu") != after.get("menu"):
        changes.append("menu: " + json.dumps(after.get("menu"), ensure_ascii=False))
    old, new = Counter(), Counter()
    for items, counter in ((before.get("inventory", []), old), (after.get("inventory", []), new)):
        for item in items:
            if item.get("name"):
                counter[item["name"]] += item.get("quantity") or 0
    for name in sorted(set(old) | set(new)):
        if new[name] != old[name]:
            changes.append(f"{name}: {old[name]} -> {new[name]}")
    for tile in row["tile_transitions"]:
        changes.append(f"{tile['position']}: {', '.join(tile['tags'])}")
    if row["action_result"] is not None:
        changes.append("action_result: " + str(row["action_result"]))
    return " | ".join(changes) or "No change in summarized fields. Full effects remain in the record."


def build_collection(root, config_path, output, reviews_path=None):
    """Extract, annotate and export a new immutable review snapshot.

    Args:
        root: Project root for source resolution.
        config_path: JSON specification listing runs and annotation file.
        output: Destination directory. Existing deliverables are never overwritten.
        reviews_path: Optional review CSV with separate human correction columns.
    Returns:
        Summary counts for the exported snapshot.
    Why:
        Rebuilding in a new directory preserves reviewed files and provenance.
    """
    output = Path(output)
    outputs = ("actions.jsonl", "manifest.json", "summary.json", "review.csv", "episodes.json")
    if any((output / name).exists() for name in outputs):
        raise ValueError("Output already contains a collection. Choose a new directory to preserve reviews.")
    config = json.loads(config_path.read_text())
    annotation_path = root / config["annotations"]
    annotations = json.loads(annotation_path.read_text())
    rows, manifests = [], []
    ids = [s["id"] for s in config["runs"]]
    if len(ids) != len(set(ids)) or len({s["path"] for s in config["runs"]}) != len(ids):
        raise ValueError("Duplicate run id or source path")
    for spec in config["runs"]:
        extracted, manifest = extract_run(root, spec)
        if len(extracted) != spec["expected_responses"]:
            raise ValueError(f"Response count mismatch for {spec['id']}")
        for row in extracted:
            for flag in spec.get("episode_confounds", []):
                if flag["first"] <= row["turn"] <= flag["last"]:
                    row["compatibility_flags"].append(flag["flag"])
        rows.extend(extracted)
        manifests.append(manifest)
    annotate_rows(rows, annotations)
    if reviews_path:
        with open(reviews_path, newline="", encoding="utf-8-sig") as stream:
            reviews = []
            for entry in csv.DictReader(stream):
                if not any(entry.get(k) for k in ("human_label", "human_note", "human_reviewer")):
                    continue
                reviews.append({"id": entry["id"], "source_sha256": entry["source_sha256"],
                                "label": entry.get("human_label"), "note": entry.get("human_note"), "reviewer": entry.get("human_reviewer")})
        apply_reviews(rows, reviews)
    # Episodes are navigation aids, not claims of independently inferred intent.
    # Only the two previously audited runs have manually reviewed phase ranges.
    episodes = []
    for row in rows:
        key = (row["run_id"], row["goal_context"]["phase"], row["before"].get("day"), row["before"].get("location"))
        if not episodes or tuple(episodes[-1]["grouping_key"]) != key:
            episodes.append({"id": f"{row['run_id']}:segment-{row['turn']:04d}", "grouping_key": key,
                             "grouping_method": "audited_phase_day_location" if key[1] != "unsegmented" else "day_location_only",
                             "decision_ids": [], "labels": Counter()})
        episode = episodes[-1]
        row["episode_id"] = episode["id"]
        episode["decision_ids"].append(row["id"])
        episode["labels"][row["assistant_review"]["label"]] += 1
        row["outcome_summary"] = outcome_summary(row)
    summary = {"decisions": len(rows), "runs": len(manifests),
               "assistant_labels": dict(Counter(r["assistant_review"]["label"] for r in rows)),
               "label_methods": dict(Counter(r["assistant_review"]["method"] for r in rows)),
               "execution_status": dict(Counter(r["execution_status"] for r in rows)),
               "human_reviewed": sum(r["human_review"]["status"] == "reviewed" for r in rows),
               "by_run": {}, "by_reason": dict(Counter(r["assistant_review"]["reason"] for r in rows)),
               "by_action": {}, "by_mode": {}, "paid_calls": 0}
    for field, destination in (("run_id", "by_run"), ("action", "by_action"), ("mode", "by_mode")):
        for value in sorted({r[field] for r in rows}, key=lambda value: "" if value is None else value):
            subset = [r for r in rows if r[field] == value]
            summary[destination][value if value is not None else "not_recorded"] = {"decisions": len(subset), "labels": dict(Counter(r["assistant_review"]["label"] for r in subset))}
    # Check trace bytes again after extraction so a concurrently modified trace
    # cannot silently become the source for an inconsistent snapshot.
    for manifest in manifests:
        if sha256(root / manifest["path"]) != manifest["source_sha256"]:
            raise ValueError(f"Source changed while extracting: {manifest['path']}")
    manifest = {"schema_version": SCHEMA_VERSION, "rule_version": RULE_VERSION,
                "config": config, "config_sha256": sha256(config_path), "annotations_sha256": sha256(annotation_path),
                "utility_sha256": sha256(Path(__file__)), "runs": manifests,
                "human_reviews_source": None if reviews_path is None else {"path": str(reviews_path), "sha256": sha256(reviews_path)},
                "limitations": ["All assistant labels are provisional, not calibrated reward targets.",
                                "Rejected arguments and unaccepted plan edits were not logged.",
                                "Accepted plans were generated with the action, not independent evidence of prior intent.",
                                "Full request input and observed tiles are referenced by source line rather than duplicated.",
                                "No train/test split or RL reward mapping has been created.",
                                "Historical and current run label counts do not establish comparative model quality.",
                                "Most labels are narrow deterministic rules, not individual manual judgments.",
                                "Confidence categories describe evidence strength, not calibrated probabilities."]}
    output.mkdir(parents=True, exist_ok=True)
    for name, data in (("manifest.json", manifest), ("summary.json", summary), ("episodes.json", episodes)):
        (output / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    with (output / "actions.jsonl").open("w") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    fields = ["id", "assistant_label", "human_label", "human_note", "human_reviewer", "plan_accepted", "action", "args",
              "outcome", "explanation", "plan_seen", "execution_status", "goal_validity", "reason", "confidence", "method",
              "attribution", "judgment_scope", "mode", "cohort", "episode_id", "compatibility_flags", "evidence_ids", "source", "source_lines", "source_sha256"]
    with (output / "review.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            review, human = row["assistant_review"], row["human_review"]
            flat = {k: row.get(k) for k in fields if k in row}
            flat.update(assistant_label=review["label"], human_label=human["label"], human_note=human["note"], human_reviewer=human["reviewer"],
                        outcome=row["outcome_summary"], goal_validity=row["goal_context"]["goal_validity"],
                        **{k: review[k] for k in ("explanation", "reason", "confidence", "method", "attribution", "judgment_scope", "evidence_ids")})
            for key, value in flat.items():
                if isinstance(value, (dict, list)):
                    flat[key] = json.dumps(value, ensure_ascii=False)
                elif value is None and key not in ("human_label", "human_note", "human_reviewer"):
                    flat[key] = "[not recorded]"
                # Keep source text literal if opened directly in a spreadsheet.
                elif isinstance(value, str) and value.startswith(("=", "+", "-", "@")):
                    flat[key] = "'" + value
            writer.writerow(flat)
    return summary


def main():
    """Run the offline collection CLI.

    Args:
        None. Arguments specify config, destination and optional human reviews.
    Returns:
        None. Writes local artifacts and prints a compact count summary.
    Why:
        Extraction can be repeated without importing any live game components.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--reviews-csv", type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    summary = build_collection(root, args.config, args.output, args.reviews_csv)
    print(json.dumps({k: summary[k] for k in ("runs", "decisions", "assistant_labels", "execution_status", "human_reviewed")}))


if __name__ == "__main__":
    main()
