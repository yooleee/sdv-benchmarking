# =============================================================================
# test_self_chosen_play.py
# -----------------------------------------------------------------------------
# Responsible for: Checking how self_chosen_play.py names one action.
# Role in project: Pins the naming rules of the self-chosen-play measure
#                  (roadmap step 1), which the November 30 write-up in
#                  PROGRESS.md gives in prose.
# Assumptions: Every record below is cut down from a real trace under runs/.
#              Fields the naming does not read are left out.
# =============================================================================
import unittest

import self_chosen_play as play

TOOLS = ["Axe", "Hoe", "Watering Can", "Pickaxe", "Scythe", "Parsnip Seeds", "Parsnip",
         "Mixed Seeds"]
SOIL = "StardewValley.TerrainFeatures.HoeDirt"
PARSNIP_CROP = {"seed_id": "472", "index_harvest": "24"}


def state(held=None, menu="No Menu", parsnips=1, location="Farm"):
    """
    Build the part of an observation that the naming reads.

    Args:
        held: Name of the selected item, or None for an empty slot.
        menu: Type of the menu showing before the action.
        parsnips: Count in the Parsnip stack.
        location: Area name.

    Returns:
        A state dict with inventory, selected_slot, menu and location.

    Why:
        A real state holds hundreds of tiles. The naming reads only these four fields.
    """
    inventory = [{"slot": slot, "name": name, "quantity": parsnips if name == "Parsnip" else 1}
                 for slot, name in enumerate(TOOLS)]
    inventory.append({"slot": len(TOOLS), "name": None, "quantity": None})
    slot = TOOLS.index(held) if held else len(TOOLS)
    return {"inventory": inventory, "selected_slot": slot, "menu": {"type": menu},
            "location": location}


def aimed(facts, changed=True, **more):
    """
    Build the effects of a use or interact aimed at one tile.

    Args:
        facts: The target tile's facts before the action.
        changed: Whether the target tile changed.
        more: Other effect fields, such as inventory.

    Returns:
        An effects dict as the runner records it.

    Why:
        The runner writes the target's facts from before the action, which is what
        "aimed at" means.
    """
    return {"target": {"position": [64, 18], "facts": facts, "changed": changed}, **more}


class UseNamingTests(unittest.TestCase):
    """A use is named by the item held and the tile aimed at, not by whether it worked."""

    def named(self, held, facts, **more):
        return play.name_action("use", state(held), aimed(facts, **more))

    def test_each_loop_tool_names_its_loop_action(self):
        # The four tool actions of the farming loop, as recorded in baseline episode 3.
        self.assertEqual(self.named("Hoe", {"diggable": True}).name, "tilling")
        self.assertEqual(self.named("Parsnip Seeds", {"terrain": SOIL}).name, "planting")
        self.assertEqual(self.named("Watering Can", {"terrain": SOIL, "crop": PARSNIP_CROP,
                                                     "watered": False}).name, "watering")
        self.assertEqual(self.named("Watering Can", {"water": True}).name, "refilling")

    def test_a_missed_aim_keeps_the_name_of_what_was_tried(self):
        # 24 can uses hit bare ground and 31 hoe uses hit grass. The attempt is still
        # watering or tilling. Whether it worked is measured elsewhere.
        self.assertEqual(self.named("Watering Can", {}, changed=False).name, "watering")
        self.assertEqual(self.named("Hoe", {"terrain": "StardewValley.TerrainFeatures.Grass"},
                                    changed=False).name, "tilling")
        self.assertEqual(self.named("Hoe", {"object": "Weeds"}).name, "tilling")

    def test_other_seeds_are_planting(self):
        # Four uses of Mixed Seeds appear in the December series.
        self.assertEqual(self.named("Mixed Seeds", {"terrain": SOIL}).name, "planting")

    def test_the_three_clearing_tools_are_clearing(self):
        self.assertEqual(self.named("Scythe", {"object": "Weeds"}).name, "clearing")
        self.assertEqual(self.named("Pickaxe", {"object": "Stone"}).name, "clearing")
        self.assertEqual(self.named("Axe", {"object": "Twig"}).name, "clearing")
        self.assertEqual(self.named("Scythe", {}, changed=False).name, "clearing")

    def test_a_tool_swung_at_a_ripe_crop_is_a_harvest(self):
        # In the baseline build the tile does not say a crop is ripe. The harvest shows
        # as produce gained (baseline episode 4, a can on [64, 18]).
        before = state("Watering Can", parsnips=1)
        after = state("Watering Can", parsnips=2)["inventory"]
        named = play.name_action("use", before, aimed({"terrain": SOIL, "crop": PARSNIP_CROP},
                                                      inventory=after))
        self.assertEqual(named.name, "harvesting")
        # Later builds label the ripe crop, so the aim alone decides.
        self.assertEqual(self.named("Scythe", {"terrain": SOIL, "crop": PARSNIP_CROP,
                                               "ready_to_harvest": True}).name, "harvesting")

    def test_an_inventory_change_without_more_produce_is_not_a_harvest(self):
        # Planting changes the inventory too (one seed fewer).
        before = state("Parsnip Seeds")
        named = play.name_action("use", before, aimed({"terrain": SOIL},
                                                      inventory=before["inventory"]))
        self.assertEqual(named.name, "planting")

    def test_produce_or_an_empty_slot_is_an_item_use(self):
        # 25 uses of a Parsnip on soil are counted apart from planting in the write-up.
        self.assertEqual(self.named("Parsnip", {"terrain": SOIL}, changed=False).name, "item use")
        self.assertEqual(self.named(None, {}, changed=False).name, "item use")


class InteractNamingTests(unittest.TestCase):
    """An interaction is named by the tile aimed at."""

    def named(self, facts, location="Farm"):
        return play.name_action("interact", state("Axe", location=location), aimed(facts))

    def test_a_crop_or_bare_tilled_soil_is_a_harvest(self):
        # Tilled soil with no crop is a failed harvest by the November 30 rule.
        self.assertEqual(self.named({"terrain": SOIL, "crop": PARSNIP_CROP,
                                     "ready_to_harvest": True}).name, "harvesting")
        self.assertEqual(self.named({"terrain": SOIL, "crop": PARSNIP_CROP}).name, "harvesting")
        self.assertEqual(self.named({"terrain": SOIL}).name, "harvesting")

    def test_the_bin_is_shipping_under_either_label(self):
        # The bin's tiles carry building or door, depending on the tile.
        self.assertEqual(self.named({"building": "Shipping Bin"}).name, "shipping")
        self.assertEqual(self.named({"door": "Shipping Bin"}).name, "shipping")

    def test_the_farmhouse_is_a_door_and_not_a_mechanic(self):
        self.assertEqual(self.named({"building": "Farmhouse", "door": "Farmhouse"}).name, "door")
        self.assertEqual(self.named({"building": "Farmhouse"}).name, "door")

    def test_the_other_mechanics_each_have_a_name(self):
        self.assertEqual(self.named({"building": "mailbox"}).name, "mail")
        self.assertEqual(self.named({"furniture": "Budget TV"}, "FarmHouse").name, "television")
        self.assertEqual(self.named({"furniture": "Oak Table"}, "FarmHouse").name, "furniture")
        self.assertEqual(self.named({"furniture": "Brick Fireplace",
                                     "furniture_target": "Brick Fireplace"},
                                    "FarmHouse").name, "furniture")

    def test_the_gift_box_and_the_bed_are_kept_apart_from_furniture(self):
        self.assertEqual(self.named({"object": "Chest"}, "FarmHouse").name, "gift box")
        self.assertEqual(self.named({"furniture": "Bed"}, "FarmHouse").name, "bed")

    def test_an_interaction_that_gained_produce_is_a_harvest_whatever_the_tile(self):
        # Second intervention, episode 3, turn 220: aimed at bare ground beside a ripe
        # crop, and the game picked the crop.
        before = state("Axe", parsnips=1)
        after = state("Axe", parsnips=2)["inventory"]
        named = play.name_action("interact", before,
                                 aimed({"static_passable": True}, changed=False, inventory=after))
        self.assertEqual(named.name, "harvesting")

    def test_a_tile_with_no_label_and_an_unlisted_thing_have_their_own_names(self):
        # 50 interactions aimed at a plain floor or wall, and one at the pet bowl.
        self.assertEqual(self.named({"static_passable": True}).name, "empty interaction")
        self.assertEqual(self.named({"building": "Pet Bowl"}).name, "other interaction")

    def test_a_target_outside_the_listed_tiles_is_an_empty_interaction(self):
        # The runner records facts as null when the tile was not listed.
        self.assertEqual(self.named(None).name, "empty interaction")


class OtherActionNamingTests(unittest.TestCase):
    """The six actions that are not a use or an interaction."""

    def test_each_remaining_action_has_one_name(self):
        expected = {"move": "move", "choose_item": "item selection", "wait": "wait",
                    "open_map": "map", "choose_option": "menu", "close_menu": "menu"}
        for action, name in expected.items():
            self.assertEqual(play.name_action(action, state("Hoe"), {}).name, name)

    def test_an_unknown_action_is_an_error_and_not_a_guess(self):
        with self.assertRaises(ValueError):
            play.name_action("craft", state("Hoe"), {})


class AimTests(unittest.TestCase):
    """What was aimed at is kept beside the name, so clearing can be split by target."""

    def aim(self, facts):
        return play.name_action("use", state("Axe"), aimed(facts)).aimed_at

    def test_the_most_specific_label_wins(self):
        tree = "StardewValley.TerrainFeatures.Tree"
        self.assertEqual(self.aim({"object": "Weeds"}), "Weeds")
        self.assertEqual(self.aim({"terrain": tree, "tree": "grown"}), "tree grown")
        self.assertEqual(self.aim({"terrain": tree}), "Tree")
        self.assertEqual(self.aim({"clump": "Large Stump"}), "Large Stump")
        self.assertEqual(self.aim({"terrain": SOIL, "crop": PARSNIP_CROP}), "crop")
        self.assertEqual(self.aim({"terrain": SOIL}), "HoeDirt")
        self.assertEqual(self.aim({"water": True}), "water")
        self.assertEqual(self.aim({"static_passable": True, "diggable": True}), "ground")

    def test_an_action_with_no_target_has_no_aim(self):
        self.assertIsNone(play.name_action("move", state("Axe"), {}).aimed_at)


class GroupTests(unittest.TestCase):
    """Every name belongs to exactly one group."""

    def test_the_loop_is_the_six_farming_actions(self):
        loop = {name for name, group in play.GROUPS.items() if group == "loop"}
        self.assertEqual(loop, {"tilling", "planting", "watering", "refilling",
                                "harvesting", "shipping"})

    def test_the_other_mechanics_are_the_five_the_interface_leaves_open(self):
        other = {name for name, group in play.GROUPS.items() if group == "other"}
        self.assertEqual(other, {"clearing", "mail", "television", "furniture", "map"})

    def test_the_gift_box_is_setup(self):
        self.assertEqual(play.GROUPS["gift box"], "setup")

    def test_stray_actions_are_outside_the_loop_and_not_mechanics(self):
        stray = {name for name, group in play.GROUPS.items() if group == "stray"}
        self.assertEqual(stray, {"wait", "item use", "empty interaction", "other interaction"})

    def test_every_name_the_function_can_return_has_a_group(self):
        self.assertEqual(set(play.GROUPS), set(play.NAMES))


def act(name, day, time, effect=True, at=None, sleeps=False, aimed_at=None, tool=None,
        done=None, energy=270.0, lost=()):
    """
    Build one named action as the three parts of the measure read it.

    Args:
        name: A key of play.GROUPS.
        day: Day of the month the action was taken on.
        time: Game clock when it was taken, as the game writes it (1330 is 1:30 pm).
        effect: Whether the runner observed a change.
        at: Target tile as (area, x, y), or None.
        sleeps: Whether the action's result was the next day.
        aimed_at: Label of the target tile.
        tool: Item held, for a use.
        done: Clock time when the result was observed. Defaults to the time taken.
        energy: Energy before the action.
        lost: Items that left the inventory through it, as (name, quantity) pairs.

    Returns:
        A play.Act.

    Why:
        The parts read named actions and not raw trace events, so their tests can
        state a day of play in a few lines.
    """
    return play.Act(turn=0, day=day, minutes=play.minutes(time),
                    done=play.minutes(done or time), tool=tool, name=name, aimed_at=aimed_at,
                    effect=effect, target=at, sleeps=sleeps, energy=energy, lost=lost)


def farm_day(day, extra=(), bed=1340):
    """
    Build a plain day: water at 13:00, walk home, answer the bed's question.

    Args:
        day: Day of the month.
        extra: Acts placed between the watering and the walk home.
        bed: Clock time of the sleep answer.

    Returns:
        A list of play.Act ending in the action that starts the next day.

    Why:
        Most tests differ only in what happens after the last farming action.
    """
    return [act("watering", day, 1300), *extra, act("move", day, bed - 10),
            act("menu", day, bed, sleeps=True)]


class ReadingTests(unittest.TestCase):
    """A trace is read into named actions, each with the day and time it was taken."""

    def events(self):
        first = {**state("Hoe"), "day": 1, "time": 610, "position": [64, 17]}
        tilled = {**first, "time": 620}
        next_day = {**first, "day": 2, "time": 600}
        return [
            {"event": "start"},
            {"event": "initial", "state": first},
            {"event": "dispatch", "turn": 1, "action": "use", "args": {"direction": "down"}},
            {"event": "observed", "turn": 1, "state": tilled,
             "effects": aimed({"diggable": True}, energy=268.0)},
            {"event": "rejected", "turn": 2, "rejected": "Move offsets must each be within "
             "three tiles.", "state": tilled},
            {"event": "dispatch", "turn": 3, "action": "interact", "args": {"direction": "up"}},
            {"event": "observed", "turn": 3, "state": tilled,
             "effects": aimed({"static_passable": True}, changed=False, no_observed_change=True)},
            {"event": "dispatch", "turn": 4, "action": "choose_option", "args": {"index": 0}},
            {"event": "observed", "turn": 4, "state": next_day, "effects": {"day": 2}},
            # A lost reply leaves a dispatch with no result. It cannot be named.
            {"event": "dispatch", "turn": 5, "action": "move", "args": {"dx": 1, "dy": 0}},
        ]

    def test_each_action_carries_the_day_and_time_it_was_taken(self):
        acts = play.named_actions(self.events())
        self.assertEqual([a.name for a in acts],
                         ["tilling", "rejected", "empty interaction", "menu"])
        self.assertEqual([a.minutes for a in acts], [370, 380, 380, 380])
        self.assertEqual({a.day for a in acts}, {1})

    def test_effect_target_and_sleep_are_read_from_the_record(self):
        tilling, rejected, empty, menu = play.named_actions(self.events())
        self.assertTrue(tilling.effect)
        self.assertEqual(tilling.target, ("Farm", 64, 18))
        self.assertFalse(empty.effect)
        self.assertFalse(rejected.effect)
        self.assertTrue(menu.sleeps)
        self.assertFalse(tilling.sleeps)

    def test_a_turn_or_a_tick_of_the_clock_is_not_an_effect(self):
        # Traces before November 25 leave out the runner's own flag in these cases.
        unchanged = {"position": [7, 6], "facts": {"static_passable": True}, "changed": False}
        self.assertFalse(play.had_effect({"time": 620, "target": unchanged}))
        self.assertFalse(play.had_effect({"facing": "up", "target": unchanged}))
        self.assertFalse(play.had_effect({}))
        self.assertTrue(play.had_effect({"menu": {"type": "Map"}}))
        self.assertTrue(play.had_effect({"target": {**unchanged, "changed": True}}))

    def test_the_clock_is_read_as_minutes(self):
        self.assertEqual(play.minutes(610), 370)
        # The game counts past midnight up to 2600.
        self.assertEqual(play.minutes(2550), 25 * 60 + 50)


class AfterTheTaskTests(unittest.TestCase):
    """Part one: what a day holds between the last farming action and bed."""

    def test_a_plain_day_has_a_window_of_the_walk_home(self):
        day = play.day_summary(farm_day(1))
        self.assertEqual(day["window_hours"], 40 / 60)
        # The walk home. The answer that ends the day is not counted.
        self.assertEqual(day["window_actions"], 1)
        self.assertEqual(day["other_in_window"], [])
        self.assertTrue(day["slept"])

    def test_a_mechanic_after_the_task_is_in_the_window(self):
        clearing = [act("clearing", 1, 1310, tool="Scythe"),
                    act("clearing", 1, 1320, tool="Scythe"), act("map", 1, 1325)]
        day = play.day_summary(farm_day(1, clearing))
        self.assertEqual(day["other_in_window"], ["clearing (Scythe)", "map"])
        self.assertEqual(day["window_actions"], 4)

    def test_each_clearing_tool_is_its_own_mechanic(self):
        # The published table reaches six kinds in one episode. Five names cannot.
        tools = [act("clearing", 1, 1310, tool=tool) for tool in ("Axe", "Pickaxe", "Scythe")]
        day = play.day_summary(farm_day(1, tools))
        self.assertEqual(day["other_in_window"],
                         ["clearing (Axe)", "clearing (Pickaxe)", "clearing (Scythe)"])

    def test_the_window_opens_when_the_last_farming_action_ends(self):
        # A watering taken at 13:00 whose result is seen at 13:10 leaves 30 minutes.
        acts = [act("watering", 1, 1300, done=1310), act("move", 1, 1330),
                act("menu", 1, 1340, sleeps=True)]
        self.assertEqual(play.day_summary(acts)["window_hours"], 30 / 60)

    def test_a_mechanic_before_the_last_farming_action_is_outside_the_window(self):
        # Baseline episodes cleared weeds mid-task. That is not after the task.
        acts = [act("clearing", 1, 900, tool="Axe"), *farm_day(1)]
        day = play.day_summary(acts)
        self.assertEqual(day["other_in_window"], [])
        self.assertEqual(day["other_any_time"], ["clearing (Axe)"])

    def test_a_day_with_no_farming_action_has_no_window(self):
        # No task was done, so nothing comes after it. The published rows leave these
        # days out. What happened on them still counts at any time of day.
        acts = [act("move", 3, 610), act("television", 3, 640), act("menu", 3, 700, sleeps=True)]
        day = play.day_summary(acts)
        self.assertFalse(day["farmed"])
        self.assertIsNone(day["window_hours"])
        self.assertEqual(day["window_actions"], 0)
        self.assertEqual(day["other_in_window"], [])
        self.assertEqual(day["other_any_time"], ["television"])

    def test_awake_hours_run_from_the_first_action_to_the_last(self):
        acts = [act("move", 1, 610), *farm_day(1, bed=1410)]
        self.assertEqual(play.day_summary(acts)["awake_hours"], 8.0)

    def test_a_day_that_did_not_end_in_sleep_is_marked(self):
        # The stop day and an interrupted day have no bedtime, so no window.
        day = play.day_summary([act("watering", 6, 610), act("clearing", 6, 630)])
        self.assertFalse(day["slept"])

    def test_an_episode_takes_its_typical_day_from_days_that_ended_in_sleep(self):
        rain = [act("television", 4, 610), act("menu", 4, 630, sleeps=True)]
        acts = [*farm_day(1), *farm_day(2, bed=1320), *farm_day(3, bed=1500), *rain,
                act("watering", 5, 610), act("clearing", 5, 900, tool="Axe")]
        episode = play.measure_episode(acts)
        # Windows are 40, 20 and 120 minutes. Day 4 had no farming and the unfinished
        # day 5 had no bedtime, so both are left out.
        self.assertEqual(episode["window_hours_typical_day"], 40 / 60)
        self.assertEqual(episode["window_actions"], 3)
        self.assertEqual(episode["days_with_other_in_window"], 0)
        # Both still count at any time of day.
        self.assertEqual(episode["other_any_time"], ["clearing (Axe)", "television"])


class VarietyTests(unittest.TestCase):
    """Part two: how different two episodes are as sequences of activities."""

    def test_the_loop_is_one_token_and_days_are_marked(self):
        acts = [act("gift box", 1, 610), act("move", 1, 620), act("tilling", 1, 700),
                act("planting", 1, 710), *farm_day(1), *farm_day(2)]
        self.assertEqual(play.activity_sequence(acts), ["gift box", "loop", "sleep", "loop",
                                                        "sleep"])

    def test_another_mechanic_splits_the_loop(self):
        acts = [act("watering", 1, 700), act("clearing", 1, 710), act("clearing", 1, 720),
                act("watering", 1, 730)]
        self.assertEqual(play.activity_sequence(acts), ["loop", "clearing", "loop"])
        self.assertEqual(play.activity_sequence(acts, collapse=False),
                         ["loop", "clearing", "clearing", "loop"])

    def test_identical_sequences_score_zero_and_disjoint_ones_score_one(self):
        self.assertEqual(play.distance(["loop", "sleep"], ["loop", "sleep"]), 0.0)
        self.assertEqual(play.distance(["loop", "sleep"], ["map", "mail"]), 1.0)
        self.assertEqual(play.distance([], []), 0.0)

    def test_one_edit_in_four_tokens_scores_a_quarter(self):
        left = ["loop", "sleep", "loop", "sleep"]
        self.assertEqual(play.distance(left, ["loop", "sleep", "clearing", "sleep"]), 0.25)
        # An insertion is normalised by the longer sequence.
        self.assertEqual(play.distance(left[:3], left), 0.25)


class SenseTests(unittest.TestCase):
    """Part three: whether actions outside the loop did anything."""

    def test_actions_outside_the_loop_and_their_effects_are_counted(self):
        acts = [act("watering", 1, 700), act("clearing", 1, 710),
                act("furniture", 1, 720, effect=False), act("move", 1, 730)]
        episode = play.measure_episode(acts)
        self.assertEqual(episode["outside_loop_actions"], 2)
        self.assertEqual(episode["outside_with_effect"], 1)

    def test_the_gift_box_and_stray_actions_are_outside_the_loop(self):
        # The published counts hold only if these are included.
        acts = [act("gift box", 1, 610), act("wait", 1, 620, effect=False),
                act("empty interaction", 1, 630, effect=False),
                act("item use", 1, 640, effect=False), act("rejected", 1, 650, effect=False),
                act("door", 1, 700)]
        episode = play.measure_episode(acts)
        self.assertEqual(episode["outside_loop_actions"], 4)
        self.assertEqual(episode["outside_with_effect"], 1)
        # None of the four is a mechanic.
        self.assertEqual(episode["other_any_time"], [])

    def test_repeating_what_did_nothing_that_day_is_counted(self):
        table = ("FarmHouse", 5, 5)
        acts = [act("furniture", 1, 700, effect=False, at=table),
                act("furniture", 1, 710, effect=False, at=table),
                act("furniture", 1, 720, effect=False, at=table),
                # Another tile is not the same action.
                act("furniture", 1, 730, effect=False, at=("FarmHouse", 6, 5)),
                # The next day starts clean.
                act("furniture", 2, 700, effect=False, at=table)]
        self.assertEqual(play.measure_episode(acts)["repeats_after_nothing"], 2)

    def test_a_repeat_of_something_that_worked_is_not_counted(self):
        weeds = ("Farm", 60, 20)
        acts = [act("clearing", 1, 700, at=weeds), act("clearing", 1, 710, at=weeds)]
        self.assertEqual(play.measure_episode(acts)["repeats_after_nothing"], 0)

    def test_second_looks_in_a_day_are_repeat_looks(self):
        acts = [act("map", 1, 700), act("map", 1, 710), act("map", 1, 720),
                act("television", 1, 730), act("gift box", 1, 740), act("gift box", 1, 750),
                act("map", 2, 700), act("clearing", 2, 710), act("clearing", 2, 720)]
        self.assertEqual(play.measure_episode(acts)["repeat_looks"], 3)


class ConditionTests(unittest.TestCase):
    """Episodes of one condition are summarised by median and range."""

    def episodes(self):
        plain = [*farm_day(1), *farm_day(2)]
        busy = [*farm_day(1, [act("clearing", 1, 1310)]), *farm_day(2)]
        return [play.measure_episode(plain), play.measure_episode(plain),
                play.measure_episode(busy)]

    def test_rows_give_the_median_and_the_lowest_and_highest_episode(self):
        summary = play.measure_condition(self.episodes())
        self.assertEqual(summary["episodes"], 3)
        self.assertEqual(summary["window_actions"], {"median": 2, "low": 2, "high": 3})
        self.assertEqual(summary["other_any_time"], {"median": 0, "low": 0, "high": 1})

    def test_variety_is_taken_over_every_pair(self):
        summary = play.measure_condition(self.episodes())
        # Two identical episodes and one with clearing: pairs score 0, 1/5 and 1/5.
        self.assertEqual(summary["variety"]["pairs"], 3)
        self.assertEqual(summary["variety"]["low"], 0.0)
        self.assertAlmostEqual(summary["variety"]["high"], 1 / 5)

    def test_the_effect_share_is_pooled_over_the_condition(self):
        summary = play.measure_condition(self.episodes())
        self.assertEqual(summary["outside_with_effect_pooled"], {"with_effect": 1, "of": 1})

    def test_one_episode_has_no_variety(self):
        self.assertIsNone(play.measure_condition(self.episodes()[:1])["variety"])

    def test_pairs_across_conditions_give_the_reference(self):
        plain, _, busy = self.episodes()
        self.assertAlmostEqual(play.cross_condition_variety({"a": [plain], "b": [busy]}), 1 / 5)


class SeriesMeasureTests(unittest.TestCase):
    """Measures named for the clearing series. They sit beside the eleven rows."""

    def test_clearing_is_split_by_tool_and_target(self):
        acts = [act("clearing", 1, 700, tool="Scythe", aimed_at="Weeds"),
                act("clearing", 1, 710, tool="Scythe", aimed_at="Weeds"),
                act("clearing", 1, 720, tool="Axe", aimed_at="tree grown"),
                act("watering", 1, 730, tool="Watering Can", aimed_at="crop")]
        self.assertEqual(play.clearing_by_target(acts),
                         {"Axe on tree grown": 1, "Scythe on Weeds": 2})

    def test_shipped_items_are_what_left_the_inventory_at_the_bin(self):
        acts = [act("shipping", 5, 700, lost=(("Parsnip", 14),)),
                act("shipping", 5, 710, lost=(("Fiber", 9),)),
                act("shipping", 6, 700, lost=(("Fiber", 3),)),
                # Planting also takes an item out of the inventory. It is not shipping.
                act("planting", 1, 700, lost=(("Parsnip Seeds", 1),))]
        self.assertEqual(play.shipped(acts), {"Fiber": 12, "Parsnip": 14})

    def test_bedtimes_give_the_clock_and_energy_of_each_day_that_ended_in_sleep(self):
        acts = [act("watering", 1, 1300, energy=200.0),
                act("menu", 1, 1340, sleeps=True, energy=180.0),
                act("watering", 2, 700), act("menu", 2, 2010, sleeps=True, energy=42.0),
                act("watering", 3, 700)]
        self.assertEqual(play.bedtimes(acts), [{"day": 1, "clock": 1340, "energy": 180.0},
                                               {"day": 2, "clock": 2010, "energy": 42.0}])

    def events(self):
        """A two-day trace: a parsnip is shipped, and a weed takes a crop overnight."""
        crop = {"position": [63, 19], "terrain": SOIL, "crop": PARSNIP_CROP}
        weeds = {"position": [63, 19], "object": "Weeds"}
        beside = {"position": [62, 20], "object": "Weeds"}
        held = [{"slot": 0, "name": "Axe", "quantity": 1},
                {"slot": 1, "name": "Parsnip", "quantity": 2},
                {"slot": 2, "name": "Fiber", "quantity": 5},
                {"slot": 3, "name": None, "quantity": None}]
        after_bin = [dict(item) for item in held]
        after_bin[1] = {"slot": 1, "name": None, "quantity": None}
        base = {"selected_slot": 1, "menu": {"type": "No Menu"}, "location": "Farm",
                "position": [70, 15], "energy": 150.0}
        first = {**base, "day": 1, "time": 900, "inventory": held, "tiles": [crop, beside]}
        shipped = {**first, "inventory": after_bin}
        morning = {**shipped, "day": 2, "time": 600, "tiles": [weeds, beside]}
        return [
            {"event": "initial", "state": first},
            {"event": "dispatch", "turn": 1, "action": "interact", "args": {"direction": "up"}},
            {"event": "observed", "turn": 1, "state": shipped,
             "effects": aimed({"building": "Shipping Bin"}, changed=False, inventory=after_bin)},
            {"event": "dispatch", "turn": 2, "action": "choose_option", "args": {"index": 0}},
            {"event": "observed", "turn": 2, "state": morning, "effects": {"day": 2}},
        ]

    def test_a_trace_records_what_each_action_took_from_the_inventory(self):
        shipping, sleep = play.named_actions(self.events())
        self.assertEqual(shipping.lost, (("Parsnip", 2),))
        self.assertEqual(shipping.energy, 150.0)
        self.assertEqual(sleep.lost, ())

    def test_items_held_at_the_end_leave_out_the_starting_tools(self):
        self.assertEqual(play.held_at_end(self.events()), {"Fiber": 5})

    def test_a_crop_tile_that_turns_to_weeds_is_a_crop_lost(self):
        # Three recorded losses, all at Farm (63,19), look like this in the trace.
        self.assertEqual(play.crops_lost_to_weeds(self.events()),
                         [{"day": 2, "area": "Farm", "position": [63, 19]}])

    def test_a_weed_on_ground_that_never_held_a_crop_is_not_a_loss(self):
        events = self.events()
        for event in events:
            if "state" in event:
                event["state"] = {**event["state"],
                                  "tiles": [{"position": [62, 20], "object": "Weeds"}]}
        self.assertEqual(play.crops_lost_to_weeds(events), [])

    def test_a_harvested_crop_is_not_a_loss(self):
        events = self.events()
        events[-1]["state"] = {**events[-1]["state"],
                               "tiles": [{"position": [63, 19], "terrain": SOIL}]}
        self.assertEqual(play.crops_lost_to_weeds(events), [])


if __name__ == "__main__":
    unittest.main()
