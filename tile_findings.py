"""Ground model-authored findings in local tile observations, independent of map memory."""

TILE_REFERENCE = {
    "type": "object",
    "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}},
    "required": ["x", "y"],
    "additionalProperties": False,
}


def link_tiles(references, world):
    """Ground a finding's coordinates in the current pre-action observation.

    Args:
        references: Model-selected absolute x/y pairs in the farmer's current area.
        world: Projected local observation available to the model.

    Returns:
        Area-qualified snapshots of the tiles at the time of writing. An unlisted
        coordinate raises ValueError so invented terrain cannot enter memory.
    """
    visible = {tuple(tile["position"]): tile for tile in world["tiles"]}
    linked = []
    seen = set()
    for ref in references:
        if (not isinstance(ref, dict) or ref.keys() != {"x", "y"}
                or any(type(value) is not int for value in ref.values())):
            raise ValueError("Each finding tile requires integer x and y.")
        point = (ref["x"], ref["y"])
        if point not in visible:
            raise ValueError("A linked finding tile must be listed in the current area.")
        if point in seen:
            continue
        seen.add(point)
        facts = {k: v for k, v in visible[point].items() if k != "position"}
        linked.append({"area": world["location"], "position": list(point), "at_write": facts,
                       "latest": facts})
    return linked


def observe_findings(notebook, world, turn, *, before=None, action=None):
    """Refresh evidence on linked findings while preserving earlier request snapshots.

    Args:
        notebook: Accepted plan and finding slots.
        world: New projected observation. Only listed tiles in this area are evidence.
        turn: Decision number of this observation.
        before, action: Optional pre-action world and dispatched action name. A change
            is labeled as observed after that action only for a tile visible on both sides.

    Returns:
        A notebook with updated last-seen facts. Each link keeps its original facts and
        most recent observed transition so evidence outlives the five-action history.
    """
    if not any(f and f.get("tiles") for f in notebook["findings"]):
        return notebook
    visible = {tuple(t["position"]): t for t in world["tiles"]}
    prior_positions = set()
    if before is not None and before["location"] == world["location"]:
        prior_positions = {tuple(t["position"]) for t in before["tiles"]}
    slots = notebook["findings"].copy()
    for index, finding in enumerate(slots):
        if not finding or not finding.get("tiles"):
            continue
        links = []
        for link in finding["tiles"]:
            point = tuple(link["position"])
            if link["area"] == world["location"] and point in visible:
                facts = {k: v for k, v in visible[point].items() if k != "position"}
                if facts != link["latest"]:
                    change = {"turn": turn, "from": link["latest"], "to": facts}
                    if action and point in prior_positions:
                        change["observed_after"] = action
                        if action == "use":
                            held = next((item for item in before["inventory"]
                                         if item["slot"] == before["selected_slot"]), None)
                            if held and held.get("name"):
                                change["selected_item"] = held["name"]
                    link = {**link, "last_change": change}
                link = {**link, "latest": facts, "last_seen_turn": turn}
            links.append(link)
        slots[index] = {**finding, "tiles": links}
    return {**notebook, "findings": slots}
