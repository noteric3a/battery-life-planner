"""Full Pygame actions, including hit testing. Keep scores and designs in scratch directories."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import GOLD, SIZE, font
from battery_quest.common.logic import OPERATIONS
from battery_quest.common.wiring import Wiring, hole, normalized_wire, strip, valid_hole
from battery_quest.island import (
    button_sheet, campaign, dock_transfer, island_board, island_polarity, island_sheet, mooring_harness, pier_practice,
    reef_check, rescue_clock, route_guide, selector_diagnosis, selector_round,
)
from battery_quest.island.gate_display import TRACE
from battery_quest.island.campaign import progress
from battery_quest.island.island_art import FERRY, point_out
from battery_quest.island.island_binary import CARGO_COUNT, ONES_BIT, TWOS_BIT
from battery_quest.island.island_board import block, point
from battery_quest.island.island_drafts import add_spare_slot
from battery_quest.island.island_check import task_list
from battery_quest.island.island_editor import CLEAR_WIRES, MOVE_MARKED, wire_preview
from battery_quest.island.island_entry import CANCEL, ENTER, START_OVER
from battery_quest.island.island_gauges import draw_meter_case
from battery_quest.island.island_guide import (
    GATE_STEPS,
    LESSON_BACK,
    LESSON_NEXT,
    LESSON_SKIP,
    TOPICS,
    Example,
    pin_row,
)
from battery_quest.island.island_hint import EXPLAIN
from battery_quest.island.island_labs import ALL_LEVELS, FIRST_LAB
from battery_quest.island.island_levels import BOOT_CAMP, LESSONS
from battery_quest.island.island_map import TRACK, VIEWPORT, WHEEL_STEP
from battery_quest.island.island_meter import PROBES, measurement_goal, meter_cue, readout
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_pinout import trainer_pins
from battery_quest.island.island_pulse import CLOCK_RISE, LOW_TRACE, PURPLE, YELLOW, along, arc_lengths
from battery_quest.island.island_route import (
    LAGOON,
    PIER_LABS,
    ROUTES,
    STORY,
    TOTAL_STARS,
    difficulty,
    display_number,
    region,
)
from battery_quest.island.island_table import TEST_CASE_TIME
from battery_quest.island.island_signals import NANO_SUPPLY
from battery_quest.island.island_trials import TRIALS
from battery_quest.island.island_victory import STARS
from battery_quest.planner.breadboard import load_catalog, read_board
from battery_quest.sandbox import sandbox_library, sandbox_sheets
from battery_quest.workbench.game import Workbench
from tests.island.test_island import BUILDS, build


class CampaignChecks(unittest.TestCase):
    """Drive the complete game through pointer and keyboard events."""

    @classmethod
    def setUpClass(cls):
        """Initialize a shared display and catalog for full-window interaction tests."""
        pg.init()
        font.cache_clear()
        cls.surface = pg.display.set_mode(SIZE)
        cls.catalog = load_catalog()

    @classmethod
    def tearDownClass(cls):
        """Release cached fonts before shutting down the display they depend on."""
        font.cache_clear()
        pg.quit()

    def setUp(self):
        """Start each campaign through the workbench with an isolated save directory."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = Workbench(self.surface, self.catalog, Path(temp.name))
        self.app.settings.update(confirm_entry=False, entry_animation=False)
        self.click((310, 584))
        self.g = self.app.campaign
        self.g.sandbox_entry = None

    def click(self, pos, button=1):
        """Refresh hover targets and send a complete press and release at the given point."""
        self.app.advance(0.032)
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
        self.app.draw()
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(kind, pos=pos, button=button))

    def select_stop(self, i):
        """Bring a marker into view and open its preview by clicking it."""
        view = self.g.map_view
        view.reveal(i)
        self.click(view.point(i))

    def click_stop(self, i):
        """Play an unlocked marker with its triangle or preview a locked one."""
        self.select_stop(i)
        if self.g.entry:
            self.click(ENTER.center)

    def click_ferry(self):
        """Find the pier ferry beside the last story stop."""
        view = self.g.map_view
        view.reveal(6)
        x, y = view.translate(FERRY)
        self.click((x, y + 32))

    def wait_for_check(self):
        # Render a frame in the middle of the check, then let it resolve on its own.
        """Sample the current animation and require it to resolve without another click."""
        if self.g.mode == "flow":
            self.app.advance(0.35)
            self.app.draw()
            self.app.advance(10)
            self.app.draw()  # Show the result before sending any further shortcuts.
        self.assertNotEqual(self.g.mode, "flow")

    def check_circuit(self):
        """Submit the build through the board controls and wait for a verdict."""
        self.click((1100, 676))
        self.wait_for_check()

    def finish_spare_lantern(self):
        """Apply the strip rule at the tutorial's next board through two free holes."""
        g = self.g
        self.assertEqual(g.mode, "dock_transfer")
        self.assertNotIn(0, g.best)
        for h in (hole(0, 6, 6), hole(0, 8, 3)):
            self.click(dock_transfer.point(h))
        self.assertTrue(g.dock_transfer.lit)
        self.app.advance(.35)
        self.click(dock_transfer.ACTION.center)
        self.assertEqual((g.mode, g.best[0]), ("win", 0))

    def finish_reef_check(self):
        """Log both operating modes with the actual circuit and finish the level."""
        self.assertEqual(self.g.mode, "reef_check")
        self.click(reef_check.TESTS[1].center)
        self.click(reef_check.SWITCHES[0].center)
        self.click(reef_check.TESTS[0].center)
        self.click(reef_check.FINISH.center)
        self.assertEqual(self.g.mode, "win")
        self.app.draw()

    def finish_selector_diagnosis(self):
        """Identify the failed lead from an actual test and verify the repair."""
        g = self.g
        self.assertEqual(g.mode, "selector_diagnosis")
        self.click(selector_diagnosis.SWITCHES[0].center)
        self.click(selector_diagnosis.ACTION.center)
        reference, actual = g.selector_diagnosis.last[1:]
        self.assertEqual(reference, "1")
        self.assertIn(actual, ("0", "1"))
        self.click(selector_diagnosis.REPAIRS[int(actual)].center)
        self.click(selector_diagnosis.ACTION.center)
        self.assertTrue(g.selector_diagnosis.done)
        self.app.advance(.35)
        self.click(selector_diagnosis.ACTION.center)
        self.assertEqual(g.mode, "win")

    def place_wires(self, i, alternate=False):
        """Install the parts and connect each fixture net through actual hole clicks."""
        if self.g.installing:
            self.click((1171, 44))
        self.assertFalse(self.g.installing)
        for wire in build(self.g.pins, BUILDS[i], alternate):
            if wire in self.g.wires:
                continue
            for h in wire:
                self.click(point(h))
            self.assertIn(wire, self.g.wires)
        if self.g.level.programmable:
            self.click((1100, 376))
            self.click((371, 376))

    def click_switch(self, game):
        """Find the physical switch, changing boards through the page arrows if needed."""
        page = game.pins["S1"][1]
        for _ in range(abs(page - game.page)):
            self.click((753 if page < game.page else 860, 642))
        self.assertEqual(game.page, page)
        i = next(j for j, part in enumerate(game.level.modules) if "S1" in part.pins)
        self.click(game.view.screen(island_board.body(game, i).center))

    def demonstrate(self, *, through=None):
        """Check the required input setups or perform their clock edges in order."""
        g = self.g
        end = len(g.trials) if through is None else through
        for stage in range(g.stage, end):
            pattern, _ = g.trials[stage]
            self.assertEqual(g.stage, stage)
            self.assertFalse(g.ready)
            if g.number == 3:
                if int(pattern) != g.switch_open:
                    self.click_switch(g)
            else:
                for j, (k, value) in enumerate(g.bits.items()):
                    if k.startswith("Q") or pattern[j] == "-" or str(value) == pattern[j]:
                        continue
                    self.click((983 + j * 76, 532))
            if "Q0" in g.bits:
                self.click((1141, 532))
            else:
                self.assertEqual(g.stage, stage)
                self.check_circuit()
            self.assertEqual(g.stage, stage + 1)
        if through is None:
            self.assertTrue(g.ready)

    def skip_intro(self):
        """Dismiss the opening dialogue and any introductory lesson."""
        if self.g.mode == "brief":
            self.click((953, 592))
            self.assertEqual(self.g.mode, "play")
            return
        self.assertEqual(self.g.mode, "story")
        self.click((1156, 50))
        if self.g.mode == "lesson":
            self.click(LESSON_SKIP.center)
        elif self.g.mode == "lab":
            self.click((1048, 95))
        self.assertEqual(self.g.mode, "play")

    def test_tide_lock_explains_the_failed_case_at_the_gate_output(self):
        """Show actual and expected lamp states while preserving the live buttons."""
        g = self.g
        g.begin(STORY[19])
        self.click((1171, 44))
        swapped = "A N1, N P1, B P2, P R1, R2 L, K -"
        for wire in build(g.pins, swapped):
            for h in wire:
                self.click(point(h))
        before = g.snapshot(), g.bits.copy()
        self.assertFalse(g.live.lit)
        self.check_circuit()

        self.assertEqual((g.snapshot(), g.bits), before)
        feedback = g.circuit.logic_feedback
        self.assertEqual(feedback.tested, "Tested A off (0), B on (1).")
        self.assertEqual(feedback.result, "Lamp L was on (1). It should have been off (0).")
        self.assertEqual(g.indication[0], point(g.pins["P"]))
        self.assertIn("The AND output P drives lamp L.", g.indication[2])
        self.assertIn("check what feeds P1 and P2", g.indication[2])
        with patch.object(g.c, "text", wraps=g.c.text) as labels:
            self.app.draw()
        status = [call.args[0] for call in labels.call_args_list if 675 <= call.args[2] < 715]
        self.assertIn(feedback.tested, status)
        self.assertIn(feedback.result, status)

    def test_flag_match_accepts_resistive_signal_with_protected_led(self):
        """Drive NOT through the stock resistor and give the lamp its own spare."""
        g = self.g
        g.begin(34)
        self.click((1171, 44))
        spare = len(g.slots) - 1
        self.assertFalse(g.installing)
        self.assertIsNone(g.slots[spare])
        wiring = BUILDS[34].replace("X N1", "X R2, R1 N1").replace("K R1, R2 -", "K -")
        for wire in build(g.pins, wiring):
            for contact in wire:
                self.click(point(contact))

        self.assertEqual(g.circuit.signal_source(g.circuit.nodes["N1"]), "X")
        self.assertTrue(all(row.levels["N1"] == row.levels["X"] for row in g.circuit.rows))
        self.assertEqual(g.circuit.bare_leds, {"L"})
        self.check_circuit()
        self.assertIn("no resistor", g.message)
        self.assertEqual(g.indication[0], point(g.pins["L"]))

        # Earlier saves have the same parts and wires, minus the unplaced spare.
        g.drafts.save(g)
        before = g.snapshot()
        old_draft = {**g.drafts.boards[34], "slots": g.drafts.boards[34]["slots"][:-1]}
        with_gate = {**old_draft, "gates": ["OR"], "slots": old_draft["slots"] + [11]}
        self.assertEqual(add_spare_slot(34, with_gate)["slots"], old_draft["slots"] + [None, 11])
        g.drafts.path.write_text(json.dumps({"34": old_draft}))
        g.drafts = type(g.drafts)(g.drafts.path)
        g.begin(34)
        self.assertTrue(g.drafts.restore(g))
        self.assertEqual(g.snapshot(), before)

        part = g.level.modules[spare]
        used = {strip(h) for h in g.pins.values()}
        slot = next(
            i for i in range(island_board.SLOTS) if g.available(spare, i)
            and used.isdisjoint(strip(h) for h in island_board.module_holes(part, i))
        )
        self.click(island_board.card(g, spare).center)
        self.click(block(slot).center)
        self.assertIsNotNone(g.slots[spare])
        g.remove(normalized_wire(g.pins["K"], g.pins["-"]))
        for a, b in (("K", "U1"), ("U2", "-")):
            self.click(point(g.pins[a]))
            self.click(point(g.pins[b]))

        self.assertFalse(g.circuit.error, g.circuit.error)
        self.assertFalse(g.circuit.bare_leds)
        self.assertTrue(all(row.passed for row in g.circuit.rows))
        self.assertEqual(len(g.wires), g.circuit.effective_par)
        self.demonstrate()
        if g.mode == "play":
            self.check_circuit()
        self.assertEqual(g.mode, "win", g.message)

    def test_play_through_both_routes(self):
        """Play both wiring routes from a fresh save to catch progression dead ends."""
        for alternate in (False, True):
            if alternate:
                self.setUp()
            g = self.g
            self.click((458, 35))
            self.click_stop(0)
            for i in STORY:
                with self.subTest(i=i, alternate=alternate):
                    self.assertEqual(g.number, i)
                    if i == 14:
                        self.assertEqual(g.mode, "story")
                        self.click((1156, 50))
                        self.assertEqual(g.mode, "selector")
                        self.assertEqual(len(g.wires), g.circuit.effective_par)
                        self.click(selector_round.BOARD.center)
                        self.click(CLEAR_WIRES.center)  # Rebuild both routes by hand.
                        self.assertFalse(g.wires)
                    else:
                        self.skip_intro()
                    self.assertEqual(g.mode, "play")
                    self.assertEqual(g.installing, i not in (0, 14, 29))
                    self.check_circuit()
                    self.assertEqual(g.mode, "play")
                    self.assertNotIn(i, g.best)
                    if i == mooring_harness.STOP:
                        self.assertTrue(g.mooring_reading.agrees)
                        self.assertIsNone(g.indication)
                        self.assertEqual([row.actual[0] for row in g.circuit.rows], ["1", "1", "1", "0"])
                        self.assertTrue(all(row.actual[1] in "01" for row in g.circuit.rows))
                        tied, = (index for index, value in enumerate(g.bits.values()) if value)
                        self.meter_key(pg.K_1 + tied)
                        self.check_circuit()
                        reading = g.mooring_reading
                        self.assertFalse(reading.agrees)
                        self.click(MOVE_MARKED[reading.wire.index(reading.loose)].center)
                        self.assertEqual(strip(g.start), strip(g.pins["N1"]))
                        self.click(g.view.screen(point(g.pins["P"])))
                    else:
                        self.assertIsNotNone(g.indication)
                        self.place_wires(i, alternate)
                    self.assertFalse(g.circuit.error)
                    self.demonstrate()
                    if g.mode == "play":
                        self.check_circuit()
                    if not i:
                        self.finish_spare_lantern()
                    elif i == 14:
                        self.finish_selector_diagnosis()
                    elif i == reef_check.STOP:
                        self.finish_reef_check()
                    elif i == rescue_clock.STOP:
                        self.assertEqual(g.mode, "rescue_clock")
                        self.assertNotIn(i, g.best)
                        timing = g.rescue_clock
                        slots = [slot for slot, bits in enumerate(zip(*timing.signals, strict=True)) if bits == (1, 0)]
                        self.click(rescue_clock.SLOTS[slots[int(alternate)]].center)
                        self.click(rescue_clock.ACTION.center)
                        self.assertTrue(timing.passed)
                        self.assertNotIn(i, g.best)
                        self.app.advance(.35)
                        self.click(rescue_clock.ACTION.center)
                    self.assertEqual(g.mode, "win", g.message)
                    self.assertEqual(g.rating, 3 if i else 0)
                    self.click((751, 619))
            self.assertEqual(g.mode, "story")
            self.click((1156, 50))
            self.assertEqual(g.mode, "map")
            self.assertEqual(sum(progress(g.path).values()), 135)
        self.assertFalse(self.app.save_path.exists())
        self.click((1192, 35))
        self.assertEqual(self.app.view, "home")

    def test_replay_then_next_level_checks_each_input_task_before_victory(self):
        """Leave a replay and verify that the next level checks off its own tasks."""
        g = self.g
        g.best.update(dict.fromkeys(STORY[:8], 3))
        g.visit(1, stop=STORY[8])
        self.click_stop(STORY[8])
        self.skip_intro()
        self.place_wires(STORY[8])
        self.demonstrate()
        self.check_circuit()
        self.assertEqual(g.mode, "win")
        saved = g.snapshot()
        self.click((420, 619))
        self.click_stop(STORY[8])
        self.assertEqual((g.mode, g.snapshot(), g.stage), ("play", saved, 2))
        self.click((60, 36))

        self.click_stop(STORY[9])
        self.skip_intro()
        tasks = (g.level.goal, "A on  ·  B on", "One key · Lock closed")
        self.assertEqual(task_list(g), (tasks, 0))
        self.place_wires(STORY[9])
        self.assertEqual(task_list(g), (tasks, 1))
        for pos in ((983, 532), (1060, 532), (1060, 532), (983, 532)):
            self.click(pos)
        self.assertEqual(g.bits, {"A": 0, "B": 0})
        self.assertEqual(g.stage, 0)
        self.check_circuit()
        self.assertEqual((g.mode, task_list(g)), ("play", (tasks, 1)))

        self.click((983, 532))
        self.click((1060, 532))
        self.click((538, 110))  # The first demonstration's checkbox.
        self.assertEqual(g.mode, "flow")
        self.click((1100, 738))  # Cancel the check while it is still running.
        self.assertEqual((g.mode, g.stage), ("play", 0))
        self.click((538, 110))
        self.wait_for_check()
        self.assertEqual((g.mode, task_list(g)), ("play", (tasks, 2)))
        self.assertEqual(g.drafts.boards[STORY[9]]["stage"], 1)
        self.check_circuit()  # Both held cannot credit the closed-lock observation.
        self.assertEqual(task_list(g), (tasks, 2))
        self.click((983, 532))
        self.click((1060, 532))
        self.check_circuit()  # Releasing both cannot credit it either.
        self.assertEqual(task_list(g), (tasks, 2))
        self.click((1060, 532))
        self.assertEqual(g.bits, {"A": 0, "B": 1})
        self.assertEqual(task_list(g), (tasks, 2))
        self.click((538, 110))  # A completed box cannot credit the next task.
        self.assertEqual(task_list(g), (tasks, 2))
        self.click((732, 110))
        self.wait_for_check()
        self.assertEqual((g.mode, task_list(g)), ("play", (tasks, 3)))
        with patch.object(g.c, "button", wraps=g.c.button) as buttons:
            self.app.draw()
        self.assertIn("Finish level   >", [call.args[1] for call in buttons.call_args_list])
        self.check_circuit()
        self.assertEqual((g.mode, task_list(g)), ("win", (tasks, 3)))
        self.assertEqual(g.best[STORY[9]], 3)

    def test_milestones_and_testbench_run_all_cases_without_editing_the_board(self):
        """Enter level 10 from its challenge brief and play all eight testbench rows."""
        g = self.g
        self.assertEqual(
            [(display_number(i), difficulty(i)) for i in STORY if difficulty(i)],
            [(n, "Super hard" if n % 10 == 0 else "Hard") for n in range(5, 46, 5)],
        )
        g.best.update(dict.fromkeys(STORY[:10], 3))
        g.choose(STORY[10])
        self.assertEqual(g.mode, "brief")
        self.skip_intro()
        self.place_wires(STORY[10])
        self.assertFalse(g.circuit.error, g.circuit.error)
        self.click((1101, 605))
        self.assertEqual(g.mode, "table")
        before = g.snapshot(), g.bits.copy(), g.stage
        cases = len(g.circuit.rows)
        top = (784 - (224 + 43 * cases)) // 2
        self.click((966, top + 76))
        self.assertEqual(g.tested_cases, 0)
        for i in range(1, cases + 1):
            self.app.advance(TEST_CASE_TIME + 0.001)
            self.app.draw()
            self.assertEqual(g.tested_cases, i)
        self.assertEqual(cases, 8)
        self.assertTrue(all(row.passed for row in g.circuit.rows))
        self.assertEqual((g.snapshot(), g.bits, g.stage), before)

    def test_exit_sign_ferry_skips_the_memory_levels(self):
        """Wire the controller, load and restore firmware, then travel after its win."""
        g = self.g
        g.begin(STORY[28])
        self.place_wires(g.number)
        self.assertEqual(g.program, "Invert")
        self.assertFalse(g.circuit.error, g.circuit.error)
        g.history()
        self.assertEqual(g.program, "Copy")
        self.assertTrue(g.circuit.error)
        g.history(redo=True)
        self.assertEqual(g.program, "Invert")
        self.demonstrate()
        self.check_circuit()
        self.assertEqual(g.mode, "win", g.message)
        self.click((751, 663))
        self.assertEqual(g.world, 3)
        self.assertEqual(g.mode, "map")
        self.assertTrue(all(i not in g.best for i in STORY[29:]))
        g.begin(STORY[28])
        self.assertTrue(g.drafts.restore(g))
        self.assertEqual(g.program, "Invert")
        self.assertFalse(g.circuit.error)

    def test_crew_vote_chip_picker_keeps_more_gates_than_one_inventory_page(self):
        """Place custom gates from two pages and reopen the saved board."""
        g = self.g
        g.begin(STORY[25])
        gate_button = (358, 267 + 53 * tuple(OPERATIONS).index("NOT"))
        self.click((1007, 376))
        self.assertEqual(g.mode, "gates")
        self.click(gate_button)
        self.assertEqual(g.mode, "play")
        i = len(g.slots)
        self.assertEqual(g.moving, i)
        self.assertEqual(g.pending_gate.op, "NOT")
        self.assertEqual(g.extra_gates, ())
        self.click(point(hole(0, 12, 3)))
        self.assertIsNotNone(g.slots[i])
        self.assertEqual(g.extra_gates, ("NOT",))
        extra = island_board.INVENTORY_PAGE + 1 - len(island_board.inventory_groups(g))
        for n in range(extra):
            self.click((1007, 376))
            self.click(gate_button)
            i = g.moving
            slot = next(s for s in island_board.positions(g.placement_part(i), 0) if g.available(i, s))
            self.click(block(slot).center)
            self.assertIsNotNone(g.slots[i], n)
        self.assertEqual(g.inventory_page, 1)
        self.assertEqual(island_board.visible_cards(g), (i,))
        g.history()
        self.assertEqual(g.inventory_page, 0)
        self.assertEqual(len(g.slots), i)
        g.history(redo=True)
        self.assertEqual(g.inventory_page, 1)
        self.assertEqual(island_board.visible_cards(g), (i,))
        self.click((1091, 373))
        self.assertEqual(g.inventory_page, 0)
        self.click((1231, 373))
        self.assertEqual(g.inventory_page, 1)
        saved = g.snapshot()
        g.drafts.save(g)
        g.begin(STORY[25])
        self.assertTrue(g.drafts.restore(g))
        self.assertEqual(g.extra_gates, ("NOT",) * (1 + extra))
        self.assertEqual(g.snapshot(), saved)
        self.assertEqual(g.inventory_page, 1)
        self.check_circuit()
        self.assertEqual(g.inventory_page, 0)
        self.assertEqual(g.indication[0], island_board.icon_position(g, 0))

    def test_added_chip_cards_follow_close_ups_and_missing_supplies(self):
        """Find the first faulty gate and a two-digit part on different inventory pages."""
        g = self.g
        g.begin(STORY[25])
        self.place_wires(STORY[25])
        g.set_page(1)
        for j in range(12):
            g.pick_gate("XOR" if j else "NOT")
            g.relocate(12 + j)
        last = len(g.slots) - 1
        self.assertIn(last, island_board.visible_cards(g))
        g.pointer = island_board.card(g, last).center
        for first_end in (None, g.pins["A"]):
            g.start = first_end
            caption = island_board.card_prompt(g, "")
            self.assertLessEqual(font(14).size(caption)[0], 296)
            for pin in g.level.modules[last].terminals:
                self.assertIn(pin, caption)
        self.meter_key(pg.K_ESCAPE)
        self.assertIsNone(g.start)
        self.check_circuit()
        self.assertEqual(g.circuit.fault_hole, g.pins["G1+"])
        self.assertEqual(g.inventory_page, 0)
        self.assertIn(island_board.fault_part(g), island_board.visible_cards(g))
        self.click(point(g.pins["G12a"]))
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_f, mod=0))
        self.assertEqual(g.inventory_page, island_board.card_index(g, last) // island_board.INVENTORY_PAGE)
        self.assertEqual(g.view.framed, last)
        self.assertEqual(g.start, g.pins["G12a"])

    def test_duplicate_gate_card_counts_copies_and_selects_the_next_part(self):
        """Place two inverters from one card and interrupt the selection to add a button."""
        g = self.g
        g.begin(STORY[14])
        first, second = 1, 2
        rect = island_board.card(g, first)
        self.assertEqual(rect, island_board.card(g, second))
        self.assertEqual(island_board.card_members(g, first), (first, second))
        self.assertNotIn(second, island_board.visible_cards(g))

        def assert_count(count):
            """Read the quantity drawn inside the shared NOT card."""
            with patch.object(g.c, "text", wraps=g.c.text) as labels:
                self.app.draw()
            text = [call.args[0] for call in labels.call_args_list if rect.collidepoint(call.args[1:3])]
            self.assertIn(f"{count}/2 left" if count else "2 placed", text)

        assert_count(2)
        start, end = rect.center, block(1).center
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=start))
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=end, rel=(0, 0), buttons=(1, 0, 0)))
        self.app.event(pg.event.Event(pg.MOUSEBUTTONUP, button=1, pos=end))
        self.assertEqual((g.slots[first], g.moving, g.drag), (1, second, None))
        assert_count(1)
        notice = island_board.draw_placement(g, None)[0]
        self.assertIn("Placed N1 N", notice)
        self.assertIn("F1 F", notice)

        self.click(end)
        self.assertTrue(g.alert)
        self.assertIn("Blocked by NOT", island_board.draw_placement(g, None)[0])
        self.assertEqual((g.slots[second], g.moving), (None, second))
        self.click(island_board.card(g, 0).center)
        self.assertEqual(g.moving, 0)
        self.click(block(0).center)
        self.assertIsNone(g.moving)
        self.click(rect.center)
        self.assertEqual(g.moving, second)
        self.click(block(3).center)
        self.assertIsNone(g.moving)
        self.assertEqual((g.slots[first], g.slots[second]), (1, 3))
        self.assertNotEqual(g.pins["N1"], g.pins["F1"])
        assert_count(0)

        self.click(island_board.body(g, second).center, 3)
        assert_count(1)
        self.click((52, 641))
        assert_count(0)
        self.click((132, 641))
        assert_count(1)
        saved = g.snapshot()
        g.begin(STORY[14])
        self.assertTrue(g.drafts.restore(g))
        self.click(rect.center)
        self.assertEqual(g.moving, second)
        self.assertEqual(g.snapshot(), saved)

    def test_heat_follows_the_resistor_and_leaves_the_led_alone(self):
        """Keep the heat effect attached to the resistor even with a nearby LED."""
        g = self.g
        g.begin(1)
        self.place_wires(1)
        self.click((1100, 676))
        with patch("battery_quest.island.island_pulse._heat") as heat:
            for pair in (("A", "K"), ("R1", "R2")):
                stage = g.flow.parts[pair]
                g.time = (
                    g.flow_started + (stage - island_board.PART_TIME / 2) * g.flow_duration / g.flow.stages
                )
                self.app.draw()
                if pair[0] == "A":
                    heat.assert_not_called()
            heat.assert_called_once()
            _, trace, fraction, fade, color = heat.call_args.args
            self.assertEqual(trace[0][1], island_board.body(g, 1).centery)
            self.assertAlmostEqual(fraction, 0.5)
            self.assertEqual((fade, color), (0, YELLOW))
            self.assertTrue(g.is_lit("A"))
            self.app.advance(0.3)
            self.app.draw()
            self.assertGreater(heat.call_args.args[3], 0)
            heat.reset_mock()
            self.app.advance(0.5)
            self.app.draw()
            heat.assert_not_called()

    def test_check_replays_led_arrival_and_can_be_canceled(self):
        """Allow the player to interrupt the pulse before the LED receives it."""
        g = self.g
        g.begin(1)
        self.place_wires(1)
        self.assertTrue(g.is_lit("A"))
        before = g.snapshot()
        self.click((1100, 676))
        self.assertEqual(g.mode, "flow")
        self.assertFalse(g.is_lit("A"))
        self.app.advance(g.flow_duration / 6)
        self.app.draw()
        self.assertFalse(g.is_lit("A"))
        self.click(point(g.pins["A"]), 3)  # The animation locks the work surface.
        self.app.advance(g.flow_duration / 3)
        self.assertTrue(g.is_lit("A"))
        self.assertFalse(g.path.exists())
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE))
        self.assertEqual(g.mode, "play")
        self.assertEqual(g.snapshot(), before)
        self.assertFalse(g.path.exists())
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN))
        self.assertEqual(g.mode, "play")  # The departing frame still owns Enter.
        self.app.draw()
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN))
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_SPACE))
        self.assertEqual(g.mode, "flow")
        self.app.draw()
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_SPACE))
        self.assertEqual(g.mode, "win")
        self.assertEqual(g.best[1], 3)

    def test_longer_build_can_be_improved_without_saving_or_losing_undo(self):
        """Keep undo history available when declining a win to save a wire."""
        g = self.g
        g.begin(1)
        self.place_wires(1)
        for row in (0, 1):
            self.click(point(hole(0, 0, row)))
        before = g.snapshot()
        self.check_circuit()
        self.assertEqual(g.mode, "confirm")
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN))
        self.assertEqual(g.mode, "confirm")
        self.click((480, 503))
        self.assertEqual(g.mode, "play")
        self.assertEqual(g.snapshot(), before)
        self.assertFalse(g.path.exists())
        self.click((52, 641))  # Undo the extra jumper.
        self.check_circuit()
        self.assertEqual(g.mode, "win")
        self.assertEqual(g.best[1], 3)

    def test_check_follows_jumper_both_ways_and_restores_view(self):
        """Restore the original camera after following the jumper in either direction."""
        g = self.g
        g.begin(1)
        g.set_page(1)
        g.place_all()
        for pair in build(g.pins, BUILDS[1]):
            for end in pair:
                g.connect(end)
        g.check()
        self.assertEqual(g.page, 0)
        self.app.advance(g.flow_duration / 4)
        self.app.draw()
        self.assertEqual(g.page, 1)
        self.app.advance(g.flow_duration * 0.65)
        self.app.draw()
        self.assertEqual(g.page, 0)
        self.click((1100, 738))
        self.assertEqual((g.mode, g.page), ("play", 1))
        g.c.reduced_motion = True
        g.check()
        self.assertTrue(g.is_lit("A"))
        self.app.advance(3.95)
        self.assertEqual(g.mode, "flow")
        self.assertFalse(g.path.exists())
        self.app.advance(.1)
        self.assertEqual(g.mode, "win")
        self.assertEqual(g.best[1], 3)

    def test_skip_cannot_bypass_demonstrations_or_meter_readings(self):
        """Require experimental evidence even when the player skips the explanation."""
        g = self.g
        for i in (3, 7, 45, 23):
            with self.subTest(level=i):
                g.begin(i)
                self.place_wires(i)
                if i == 45:
                    self.click((986, 531))
                self.click((1100, 676))
                self.assertEqual(g.mode, "flow")
                self.click((1100, 676))  # Skip animation.
                self.assertEqual(g.mode, "play")
                self.assertIn(g.trial[1] if g.trial else g.probes[1].action, g.message)
                self.assertFalse(g.path.exists())

    def test_victory_animation_and_half_star(self):
        """Check the star reveal timing and the fractional reward for extra wires."""
        g = self.g

        def win():
            """Complete a build to start the victory sequence."""
            g.begin(1)
            self.place_wires(1)
            # A redundant jumper on one strip earns a half-star deduction.
            for row in (0, 1):
                self.click(point(hole(0, 0, row)))
            self.check_circuit()
            self.assertEqual(g.mode, "confirm")
            self.click((800, 503))
            self.assertEqual(g.mode, "win")
            self.assertEqual(g.rating, 2.5)

        def shown_stars(seconds):
            """Count the stars visible at a given point in the reveal."""
            self.app.advance(seconds)
            self.app.draw()
            # Sample both halves of each medal. Gold is warmer than its blue socket.
            pixels = (self.surface.get_at((x + dx, y)) for x, y, _ in STARS for dx in (-16, 16))
            return sum(pixel.r > pixel.b for pixel in pixels) / 2

        win()
        self.assertEqual([shown_stars(dt) for dt in (0, 0.7, 0.41, 0.41)], [0, 1, 2, 2.5])
        win()
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_SPACE, mod=0))
        self.assertEqual(shown_stars(0), 2.5)
        win()
        self.click((45, 325))
        self.assertEqual(g.mode, "win")
        self.assertEqual(shown_stars(0), 2.5)
        g.c.reduced_motion = True
        win()
        self.assertEqual(shown_stars(0), 2.5)
        settled = hash(pg.image.tobytes(self.surface, "RGB"))
        self.assertEqual(shown_stars(4), 2.5)
        self.assertEqual(settled, hash(pg.image.tobytes(self.surface, "RGB")))
        self.assertEqual(g.best[1], 2.5)

    def test_victory_controls_during_reveal(self):
        """Accept navigation while the victory animation is still running."""
        g = self.g
        g.best = {i: 3 if i else 0 for i in range(6)}
        actions = (
            ((424, 618), "map", 6),
            ((577, 618), "play", 6),
            ((791, 618), "story", LAGOON[0]),
            ((640, 665), "story", FIRST_LAB),
        )
        for button, mode, number in actions:
            with self.subTest(button=button):
                g.begin(6)
                self.place_wires(6)
                self.check_circuit()
                self.finish_reef_check()
                self.assertEqual(g.mode, "win")
                self.click(button)
                self.assertEqual((g.mode, g.number), (mode, number))

    def test_paid_hint_retry_confirms_before_clearing_and_keeps_the_bonus_route(self):
        """Offer a fresh attempt at a fork without losing the working board on Cancel."""
        g = self.g
        g.best = {i: 3 if i else 0 for i in range(6)}
        g.begin(6)
        self.place_wires(6)
        g.hints = g.shown_hint = 1
        self.check_circuit()
        self.finish_reef_check()
        self.assertEqual((g.mode, g.best[6]), ("win", 2))
        original = g.snapshot()
        self.click((440, 665))
        self.assertEqual(g.entry.verb, "Restart")
        self.click(CANCEL.center)
        self.assertEqual((g.mode, g.hints, g.snapshot()), ("win", 1, original))
        self.click((640, 665))
        self.assertEqual((g.mode, g.number), ("story", FIRST_LAB))
        g.show_map()
        self.select_stop(6)
        self.assertEqual(g.entry.verb, "Replay")
        self.assertIn("hint cost", g.entry.goal)
        self.click(START_OVER.center)
        self.assertEqual(g.entry.verb, "Restart")
        self.click(ENTER.center)
        self.assertEqual((g.mode, g.number, g.hints, g.wires), ("play", 6, 0, {}))
        self.assertNotIn(6, g.drafts.completed)
        self.assertEqual(progress(g.path)[6], 2)
        self.place_wires(6)
        self.check_circuit()
        self.finish_reef_check()
        self.assertEqual(progress(g.path)[6], 3)

    def test_five_labs_and_unlocks(self):
        """Exercise all five optional experiments and their unlock conditions."""
        g = self.g
        self.click_stop(FIRST_LAB)
        self.assertEqual(g.mode, "map")
        g.best = {i: 3 if i else 0 for i in range(7)}
        self.click_stop(FIRST_LAB)
        for i in PIER_LABS:
            self.skip_intro()
            self.place_wires(i)
            for index, probe in enumerate(PROBES.get(i, ())[1:], 1):
                self.assertFalse(g.ready)
                self.click((1090, 600))
                self.assertEqual(g.measured, index)
                expected = {22: ("-4.00 V",), 23: ("2.33 V", "1.00 V"), 24: ("0.00 V",), 25: ("0.00 V",)}
                self.assertEqual(readout(g.reading, g.now, probe), expected[i][index - 1])
            self.assertTrue(g.ready)
            self.check_circuit()
            self.assertEqual(g.mode, "win")
            # After Echo station, choose Map to take the pier ferry instead of the direct shortcut.
            if i == PIER_LABS[-1]:
                self.assertEqual(g.victory_route()[:2], (LAGOON[0], "Level 7"))
                self.click((424, 618))
            else:
                self.click((751, 619))
        self.assertEqual((g.mode, g.world, g.focus), ("map", 0, PIER_LABS[-1]))
        self.assertEqual(progress(g.path), g.best)
        self.assertEqual(g.current, LAGOON[0])
        self.click_ferry()  # The ferry links the fork at the pier to the separate logic map.
        self.assertEqual(g.world, 1)
        self.click_stop(LAGOON[0])
        self.assertEqual(g.number, LAGOON[0])

    def test_repair_every_lab_without_rebuilding(self):
        # Use the UI to snip only the faulty leads, leaving the good ones in place.
        """Fix each starter circuit in place so working branches can be reused."""
        repairs = (
            ((), ("U1 T1",)),
            (("S1 S2",), ("S1 M",)),
            (("+ T1",), ("W T1", "- U1")),
            (("R2 U2",), ("F1 R2", "F2 S1")),
            (("- 4", "R2 2", "6 3"), ("Z 4", "R2 3", "6 2", "- U2")),
        )
        g = self.g
        g.best = {i: 3 if i else 0 for i in range(7)}
        for n, (cut, add) in enumerate(repairs, FIRST_LAB):
            with self.subTest(n=n):
                g.begin(n)
                self.click((676, 34))
                self.click((862, 93))
                self.assertEqual(g.mode, "play")
                self.assertFalse(g.ready)
                self.assertTrue(g.circuit.error)
                self.assertFalse(g.circuit.short)
                self.assertEqual(g.speech(), g.repair.symptom)
                ends = [h for wire in g.wires for h in wire]
                self.assertTrue(all(valid_hole(h) for h in ends))
                self.assertEqual(len(ends), len(set(ends)))
                self.assertTrue(set(ends).isdisjoint(h for h in g.pins.values() if h[3] >= 0))
                if n == 21:
                    self.assertTrue(g.is_lit("A"))
                if n in (22, 23, 24):
                    self.assertAlmostEqual(g.reading[0], {22: 5 / 3, 23: 5, 24: 2.5}[n])
                before = g.snapshot()
                self.click((48, 641))
                self.assertTrue(g.can_repair)
                self.click((130, 641))
                self.assertEqual(g.snapshot(), before)
                self.click((676, 34))
                self.click((862, 93))
                self.assertEqual(g.mode, "lab")  # Opening the drawing never overwrites a build.
                self.click((1048, 95))
                self.assertEqual(g.snapshot(), before)
                for pair in cut:
                    contacts = {strip(g.pins[p]) for p in pair.split()}
                    wire = next(w for w in g.wires if set(map(strip, w)) == contacts)
                    path = island_board.paths(g)[wire]
                    distances = arc_lengths(path)
                    points = (along(path, distances, d)[1] for d in range(8, int(distances[-1]) - 8, 3))
                    pos = next(
                        pos
                        for pos in points
                        if island_board.part_at(g, pos) is None and island_board.wire_at(g, pos) == wire
                    )
                    self.click(pos, 3)
                    self.assertNotIn(wire, g.wires)
                if g.installing:
                    self.click((1171, 44))
                for pair in add:
                    for pin in pair.split():
                        self.click(point(g.pins[pin]))
                self.assertFalse(g.circuit.error)
                for _ in g.probes[1:]:
                    self.click((1101, 603))
                self.assertTrue(g.ready)
                self.assertEqual(g.rating, 3)
                repaired = g.snapshot()
                self.check_circuit()
                self.assertEqual(g.mode, "win")
                self.click((577, 617))
                self.assertEqual(g.mode, "play")
                self.assertEqual(g.snapshot(), repaired)
                self.assertTrue(g.ready)

    def test_repair_updates_the_next_fault_after_cut_undo_and_resume(self):
        """A repair may have several faults. Never repeat a resolved symptom."""
        g = self.g
        g.begin(25)
        g.start_repair()
        initial = g.speech()
        self.assertEqual(initial, g.repair.symptom)
        self.check_circuit()
        first = g.wire_marker
        self.click((820, 695))
        self.assertNotIn(first, g.wires)
        self.assertIn("Top −", g.message)
        self.assertIn("4  (", g.message)
        self.assertIn("Undo", g.message)
        second = g.speech()
        self.assertIn("pin 2", second)
        self.assertIn("Check circuit", second)
        self.assertIsNone(g.wire_marker)
        self.click((48, 641))
        self.assertEqual(g.speech(), initial)
        self.click((130, 641))
        self.assertEqual(g.speech(), second)
        g.begin(25)
        self.assertTrue(g.drafts.restore(g))
        self.assertEqual(g.speech(), second)
        self.check_circuit()
        self.assertIsNotNone(g.wire_marker)
        self.assertNotEqual(g.wire_marker, first)
        self.click((820, 695))
        self.assertIn("Pin 6", g.speech())
        self.assertIn("R2", g.message)
        self.assertEqual(g.hints, 0)

    def test_hand_meter_uses_real_strips_without_editing_the_board(self):
        """Probe electrically shared strips without adding jumpers or undo entries."""
        g = self.g
        g.begin(22)
        self.place_wires(22)
        original = g.snapshot()
        history = len(g.past)
        self.click((837, 35))
        _, page, col, row = g.pins["M"]
        tap = point(hole(page, col, 0 if row < 5 else 9))
        power = point(hole(0, 2, -2))
        for a, b, expected in ((power, tap, 4), (tap, power, -4)):
            if g.tips:
                self.meter_key(pg.K_BACKSPACE)
            self.click(a)
            self.assertIsNone(g.manual_reading)
            self.click(b)
            self.assertAlmostEqual(g.manual_reading[0], expected)
            self.assertEqual(g.ready, expected < 0)
        self.click(point(hole(0, 29, 0)))
        self.click(power)
        self.assertIsNone(g.manual_reading)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
        self.assertIsNone(g.tips)
        self.assertEqual(g.mode, "play")
        self.assertEqual(g.snapshot(), original)
        self.assertEqual(len(g.past), history)
        self.assertAlmostEqual(g.reading[0], -4)
        self.assertTrue(g.ready)

    def test_hand_meter_accepts_either_order_only_across_the_two_requested_nodes(self):
        """Accept reversed probe order but reject measurements across unrelated nodes."""
        g = self.g
        for n, first, second in ((24, "F2", "F1"), (25, "3", "6")):
            for red, black in ((first, second), (second, first)):
                with self.subTest(n=n, red=red):
                    g.begin(n)
                    self.place_wires(n, alternate=True)
                    self.click((837, 35))
                    before = g.snapshot()
                    self.click(point(g.pins[red]))
                    self.assertEqual(measurement_goal(g)[1], black)
                    # Two holes on the same node also measure 0 V, but miss the task.
                    _, page, col, row = g.pins[red]
                    self.click(point(hole(page, col, 0 if row < 5 else 9)))
                    self.assertAlmostEqual(g.manual_reading[0], 0)
                    self.assertFalse(g.ready)
                    self.assertIn("same connection", g.speech())
                    for p in (red, black):
                        self.click(point(g.pins[p]))
                    self.assertTrue(g.ready)
                    self.assertEqual(g.snapshot(), before)
                    self.assertEqual(g.rating, 3)

    def meter_key(self, key, *, mod=0, repeat=False):
        """Send a real editor shortcut, without forcing a redraw between keys."""
        self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=mod, repeat=repeat))
        self.app.event(pg.event.Event(pg.KEYUP, key=key, mod=mod))

    def test_half_tide_guide_follows_the_first_probe_and_suggests_ground(self):
        g = self.g
        g.begin(5)
        self.place_wires(5)
        self.meter_key(pg.K_m)
        self.assertIn("red probe", g.speech())
        self.click(point(g.pins["-"]))
        self.assertIn("negative", g.speech())
        self.click(point(g.pins["+"]))
        self.assertEqual(g.manual_reading[0], -5)
        self.meter_key(pg.K_s)
        self.assertEqual(g.manual_reading[0], 5)
        self.meter_key(pg.K_BACKSPACE)
        self.click(point(g.pins["M"]))
        self.assertIn("0 V label", g.speech())
        self.click(point(hole(0, 26, 9)))
        self.assertEqual(g.probe_focus, "Move black")
        self.meter_key(pg.K_TAB)
        self.click(point(g.pins["-"]))
        self.assertAlmostEqual(g.manual_reading[0], 2.5)

    def test_measurement_keys_respect_edits_overlays_and_wrong_polarity(self):
        g = self.g
        g.begin(4)
        self.meter_key(pg.K_m)
        self.assertIsNone(g.tips)
        g.begin(22)
        self.meter_key(pg.K_v)
        self.assertEqual(g.measured, 0)
        self.click(island_board.card(g, 0).center)
        self.meter_key(pg.K_m)
        self.assertIsNotNone(g.moving)
        self.meter_key(pg.K_ESCAPE)
        self.place_wires(22)
        snapshot = g.snapshot()
        self.click(point(g.pins["M"]))
        for key in (pg.K_m, pg.K_v):
            self.meter_key(key)
            self.assertEqual(g.start, g.pins["M"])
        self.meter_key(pg.K_ESCAPE)
        self.click((677, 34))
        self.meter_key(pg.K_v)
        self.assertEqual(g.lesson_probe, g.probes[1])
        self.meter_key(pg.K_v, repeat=True)
        self.assertEqual((g.mode, g.measured, g.probe_index), ("lab", 0, 0))
        self.meter_key(pg.K_ESCAPE)
        self.meter_key(pg.K_m)
        for pin in ("+", "M"):
            self.click(point(g.pins[pin]))
        self.assertAlmostEqual(g.manual_reading[0], 4)
        self.meter_key(pg.K_F1)
        for key in (pg.K_s, pg.K_TAB, pg.K_BACKSPACE, pg.K_m, pg.K_v):
            self.meter_key(key)
        self.meter_key(pg.K_ESCAPE)
        self.meter_key(pg.K_s, mod=pg.KMOD_CTRL)
        self.meter_key(pg.K_s, repeat=True)
        self.meter_key(pg.K_v)
        self.assertEqual((g.tips, g.moving_tip, g.measured), ([g.pins["+"], g.pins["M"]], None, 0))
        self.meter_key(pg.K_s)
        self.assertAlmostEqual(g.manual_reading[0], -4)
        self.assertTrue(g.ready)
        self.meter_key(pg.K_m)
        self.meter_key(pg.K_v)
        self.assertEqual(g.probe_index, 0)
        self.assertAlmostEqual(g.reading[0], 1)
        self.meter_key(pg.K_v)
        self.assertAlmostEqual(g.reading[0], -4)
        self.assertEqual((g.snapshot(), g.hints, g.measured), (snapshot, 0, 1))

    def test_tab_starts_with_the_bad_probe_and_leaves_the_pair_parked(self):
        g = self.g
        g.begin(24)
        self.place_wires(24)
        self.meter_key(pg.K_m)
        for pin in ("F2", "-"):
            self.click(point(g.pins[pin]))
        parked = list(g.tips)
        self.assertEqual(g.probe_focus, "Move black")
        self.meter_key(pg.K_TAB)
        for key in (pg.K_s, pg.K_BACKSPACE, pg.K_m, pg.K_v):
            self.meter_key(key)
        self.meter_key(pg.K_TAB, mod=pg.KMOD_SHIFT)
        self.meter_key(pg.K_TAB, repeat=True)
        self.assertEqual((g.tips, g.moving_tip, g.measured), (parked, 1, 0))
        self.meter_key(pg.K_TAB)
        self.assertEqual(g.moving_tip, 0)
        self.meter_key(pg.K_ESCAPE)
        self.assertEqual((g.tips, g.moving_tip), (parked, None))
        self.meter_key(pg.K_TAB)
        self.click(point(g.pins["F1"]))
        self.assertTrue(g.ready)
        self.assertAlmostEqual(g.manual_reading[0], 0)
        self.meter_key(pg.K_BACKSPACE)
        self.assertEqual((g.tips, g.measured), ([], 1))

    def test_radio_keys_separate_practice_hand_probes_and_both_held_samples(self):
        g = self.g
        g.begin(23)
        self.place_wires(23)
        self.click((677, 34))
        self.meter_key(pg.K_DOWN)
        self.assertEqual((g.lesson_probe, g.measured), (g.probes[2], 0))
        self.meter_key(pg.K_ESCAPE)
        self.meter_key(pg.K_m)
        self.meter_key(pg.K_UP)
        self.meter_key(pg.K_m)
        self.meter_key(pg.K_UP, repeat=True)
        self.meter_key(pg.K_UP, mod=pg.KMOD_CTRL)
        self.meter_key(pg.K_DOWN)
        self.assertIn("trough at 1.00 V", g.message)
        self.assertEqual(g.measured, 0)
        self.click((982, 313))  # The text label and the dot select the same crest.
        self.assertEqual((g.measured, g.probe_index), (1, 1))
        self.meter_key(pg.K_DOWN)
        self.assertEqual((g.measured, g.probe_index), (2, 2))
        self.meter_key(pg.K_UP)
        self.assertEqual((g.measured, g.probe_index), (2, 1))
        self.click((980, 350))
        self.assertEqual((g.measured, g.probe_index), (2, 2))
        self.assertTrue(g.ready)

    def test_sandbox_probe_keys_move_the_floating_tip_and_keep_the_circuit(self):
        s = self.open_sandbox()
        self.click((800, 109))
        layout = s.snapshot()
        self.assertEqual(s.manual_reading, "2.50 V")
        self.meter_key(pg.K_s)
        self.assertEqual(s.manual_reading, "-2.50 V")
        self.meter_key(pg.K_BACKSPACE)
        self.click(point(s.pins["+"]))
        self.click(point(hole(0, 27, 9)))
        self.assertIn("Floating black", s.manual_reading)
        self.meter_key(pg.K_TAB)
        self.assertEqual(s.moving_tip, 1)
        self.click(point(s.pins["-"]))
        self.assertEqual(s.manual_reading, "5.00 V")
        self.meter_key(pg.K_m)
        self.assertIsNone(s.tips)
        self.assertEqual(s.snapshot(), layout)

    def test_scope_samples_only_the_marked_point_on_a_working_mixer(self):
        """Require the requested mixer output and a working circuit for scope credit."""
        g = self.g
        crest, trough = (1079, 292), (1183, 370)
        for reduced in (False, True):
            g.c.reduced_motion = reduced
            g.begin(23)
            # The title and cursor readout occupy the whole width above the graph.
            for i in island_board.visible_cards(g):
                card = island_board.card(g, i)
                self.assertLessEqual(card.bottom, 249)
                self.assertEqual(island_board.card_at(g, card.center), i)
            g.start_repair()
            self.click(crest)
            self.assertEqual(g.measured, 0)
            self.assertIsNone(measurement_goal(g)[1])
            g.begin(23)
            self.place_wires(23)
            self.click((837, 35))
            for p in ("W", "-"):
                self.click(point(g.pins[p]))
            self.click(crest)
            self.assertEqual(g.measured, 0)
            self.assertIn("Return to meter", measurement_goal(g)[0])
            self.click((1100, 603))
            self.click(trough)
            self.assertEqual(g.measured, 0)
            self.assertIn("trough at 1.00 V", g.message)
            self.assertIn("crest", g.message)
            self.assertIn("gold ring", measurement_goal(g)[0])
            self.click(crest)
            self.assertEqual(g.measured, 1)
            self.assertEqual(readout(g.reading, g.now, g.probes[g.probe_index]), "2.33 V")
            self.click(crest)
            self.assertFalse(g.ready)
            self.assertIn("Crest recorded at 2.33 V", g.message)
            self.assertIn("trough", g.message)
            self.assertEqual((g.probe_index, g.measured), (1, 1))
            self.click(trough)
            self.assertTrue(g.ready)
            self.assertEqual(readout(g.reading, g.now, g.probes[g.probe_index]), "1.00 V")
            self.click((1100, 603))
            self.assertTrue(g.ready)
            self.assertEqual(g.probe_index, 0)
            self.assertEqual(g.hints, 0)

    def test_replaying_the_lab_story_opens_the_drawing_without_resetting_a_repair(self):
        """Return from the lab introduction to the drawing with repairs intact."""
        g = self.g
        g.begin(22)
        g.start_repair()
        original = g.snapshot()
        self.click((550, 35))
        for page, line in enumerate(g.story.lines):
            self.click((1050, 545))
            self.assertEqual((g.story.page, g.story.visible_characters), (page, len(line)))
            self.click((1050, 545))
        self.assertEqual(g.mode, "lab")
        self.click((1080, 90))
        self.assertEqual(g.mode, "play")
        self.assertEqual(g.snapshot(), original)

    def test_echo_repair_reads_actual_rails_and_feedback_through_undo_and_redo(self):
        g = self.g
        g.begin(25)
        g.start_repair()
        self.assertEqual((g.amplifier.positive, g.amplifier.negative, g.amplifier.feedback), ("+", "-", ("3",)))
        self.assertEqual(g.amplifier.paths, (True, False, False))
        self.assertFalse(g.amplifier.following)
        self.click(point(g.pins["7"]))
        self.click(point(g.pins["4"]))
        self.assertTrue(g.circuit.short)
        self.assertFalse(any(g.amplifier.paths))
        self.meter_key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.amplifier.paths, (True, False, False))
        self.meter_key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertTrue(g.circuit.short)
        self.assertFalse(g.measured)

    def test_echo_output_connected_to_both_inputs_cannot_drive_the_meter(self):
        g = self.g
        g.begin(25)
        self.click((1171, 44))
        for a, b in (("+", "7"), ("Z", "4"), ("6", "2"), ("6", "3"), ("3", "R2"), ("+", "R1")):
            self.click(point(g.pins[a]))
            self.click(point(g.pins[b]))
        self.assertEqual(g.amplifier.feedback, ("2", "3"))
        self.assertTrue(g.amplifier.sensing)
        self.assertFalse(g.amplifier.following)
        self.assertIn("plus input", g.speech())
        self.meter_key(pg.K_m)
        for pin in ("6", "3"):
            self.click(point(g.pins[pin]))
        self.assertEqual(g.manual_reading[0], 0)
        self.assertIn("minus input", g.speech())
        self.assertEqual(g.measured, 0)

    def test_echo_case_follows_a_grounded_input_without_a_load_or_meter(self):
        g = self.g
        g.begin(25)
        self.click((1171, 44))
        for pin in ("-", "4"):
            self.click(point(g.pins[pin]))
        self.assertIn("−5 V supply", g.speech())
        self.meter_key(pg.K_z, mod=pg.KMOD_CTRL)
        for a, b in (("+", "7"), ("Z", "4"), ("6", "2")):
            self.click(point(g.pins[a]))
            self.click(point(g.pins[b]))
        self.assertTrue(all(g.amplifier.paths))
        self.assertFalse(g.amplifier.following)
        for pin in ("-", "3"):
            self.click(point(g.pins[pin]))
        self.assertTrue(g.circuit.error)
        self.assertTrue(g.amplifier.following)
        self.assertEqual(g.lab_leads[1][0][0], 0)
        area = island_board.body(g, 0)
        for reduced in (False, True):
            g.c.reduced_motion = reduced
            frames = set()
            for _ in range(12):
                self.app.advance(.12)
                self.app.draw()
                frames.add(pg.image.tobytes(self.surface.subsurface(area), "RGB"))
            self.assertEqual(len(frames) == 1, reduced)

    def test_gain_comparison_leaves_the_real_follower_alone(self):
        """Keep the gain illustration independent of the player's follower circuit."""
        g = self.g
        g.begin(25)
        self.place_wires(25)
        before = g.snapshot()
        self.click((680, 36))
        self.assertEqual(g.mode, "lab")
        self.assertFalse(g.gain_demo)
        for expected in (True, False):
            self.click((1050, 182))
            self.app.draw()
            self.assertEqual(g.gain_demo, expected)
            self.assertEqual(self.surface.get_at((610, 411)), pg.Color(YELLOW))
            self.assertEqual(self.surface.get_at((1020, 377)), pg.Color(PURPLE))
            self.assertEqual(g.snapshot(), before)
            self.assertAlmostEqual(g.reading[0], 2.5)
        self.assertEqual(g.measured, 0)

    def test_pier_pulse_completes_last_branch_and_lights_led_before_repeating(self):
        """Finish the last branch and light the lamp before restarting the pulse."""
        self.g.begin(21)
        self.g.teach()
        self.app.draw()
        lamp = (989, 403)
        off = self.surface.get_at(lamp)
        self.app.advance(1.22 * 2.8)
        self.app.draw()
        self.assertEqual(self.surface.get_at(lamp), pg.Color("#ff886b"))
        self.app.advance(1.22)
        self.app.draw()
        self.assertEqual(self.surface.get_at(lamp), off)

    def test_pier_drawings_animate_and_respect_reduced_motion(self):
        """Compare animated and still lab drawings under both motion settings."""
        def drawing():
            """Capture a drawing frame for comparison without changing the experiment."""
            self.app.draw()
            return hash(pg.image.tobytes(self.surface.subsurface((452, 218, 716, 397)), "RGB"))

        for reduced in (True, False):
            self.g.c.reduced_motion = reduced
            for i in PIER_LABS:
                with self.subTest(level=i, reduced=reduced):
                    self.g.begin(i)
                    self.g.teach()
                    before = drawing()
                    self.app.advance(0.62)
                    self.assertEqual(before == drawing(), reduced)

    def test_datasheet_practice_clock_is_separate_from_the_board(self):
        """Prevent practice ticks on the reference sheet from clocking the build."""
        g = self.g
        g.begin(20)
        before = g.bits.copy(), g.snapshot()
        self.click((837, 35))
        self.assertEqual(g.mode, "part_picker")
        self.app.draw()
        self.meter_key(pg.K_d)
        self.assertEqual((g.mode, g.part_reference), ("sheet", "full"))
        modules = g.level.modules
        row = next(i for i, m in enumerate(modules) if m.pins[0] == "D0")
        height = min(32, 288 // (len(modules) + 1))
        button_y = 180 + (len(modules) + 1) * height + 30
        self.click((200, 180 + (row + 1) * height + height // 2))
        self.assertEqual(g.sheet_module.pins[0], "D0")
        self.click((616, button_y))
        self.assertEqual((g.pin_setting, g.pin_stored), (1, 0))
        self.click((494, button_y))
        self.click((616, button_y))
        self.assertEqual((g.pin_setting, g.pin_stored), (0, 1))
        self.click((1100, 62))
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.bits, g.snapshot()), before)

    def test_pin_demo_places_the_voltage_marker_on_the_active_level(self):
        """Check the numbered button terminals and practice both output voltages."""
        g = self.g
        g.begin(26)
        g.teach()
        g.datasheet()
        g.c.reduced_motion = True
        before = g.snapshot(), g.bits.copy(), g.example.bits.copy()
        rows = len(g.level.modules) + 1
        top = 180 + rows * min(32, 288 // rows) + 65
        card, = button_sheet.cards(top, g.sheet_module)
        low, high = [(r.x + 6, r.y + 6) for r in button_sheet.levels(card)]
        self.assertLess(high[1], low[1])
        with patch.object(button_sheet, "center", wraps=button_sheet.center) as text:
            self.app.draw()
        labels = [str(call.args[1]) for call in text.call_args_list]
        rows = {tuple(labels[i : i + 4]) for i in range(len(labels) - 3)}
        self.assertIn(("1", "VIN", "PWR", "5 V supply"), rows)
        self.assertIn(("2", "VOUT", "A", "Signal out"), rows)
        self.assertEqual(self.surface.get_at(low), pg.Color(TRACE[0]))
        self.assertNotEqual(self.surface.get_at(high), pg.Color(TRACE[1]))
        self.click((281, top + 58))
        self.app.draw()
        self.assertEqual(self.surface.get_at(high), pg.Color(TRACE[1]))
        self.assertNotEqual(self.surface.get_at(low), pg.Color(TRACE[0]))
        self.click((500, top - 34))
        with patch.object(button_sheet, "center", wraps=button_sheet.center) as text:
            self.app.draw()
        self.assertEqual((g.pin_setting, g.pin_enabled), (1, False))
        self.assertTrue(any("No signal" in str(call.args[1]) for call in text.call_args_list))
        self.assertNotEqual(self.surface.get_at(high), pg.Color(TRACE[1]))
        self.assertNotEqual(self.surface.get_at(low), pg.Color(TRACE[0]))
        self.click((500, top - 34))
        self.app.draw()
        self.assertEqual(self.surface.get_at(high), pg.Color(TRACE[1]))
        self.click((633, top - 34))
        self.app.draw()
        self.assertEqual(self.surface.get_at(low), pg.Color(TRACE[0]))
        self.assertEqual((g.snapshot(), g.bits, g.example.bits), before)

    def test_scope_reads_the_source_separately_from_the_mixer(self):
        """Distinguish source readings from mixer output at the scope probe."""
        g = self.g
        g.begin(23)
        self.place_wires(23)
        self.click((837, 35))
        for pin in ("W", "-"):
            self.click(point(g.pins[pin]))
        self.assertEqual(g.manual_reading, (0, 2))
        self.assertAlmostEqual(g.reading[1], 2 / 3)
        self.assertFalse(g.ready)
        self.click((1100, 604))
        self.assertIsNone(g.tips)
        self.click((1100, 604))
        self.assertEqual(g.measured, 1)
        self.assertFalse(g.ready)
        self.click((1100, 604))
        self.assertTrue(g.ready)
        self.assertEqual(g.hints, 0)

    def assert_dock_step(self, number, target=None):
        """Check the expected tutorial milestone after a player action."""
        g = self.g
        self.assertEqual(g.dock.next_step().number, number)
        self.assertEqual(g.tutorial_targets(), {strip(g.pins[target])} if target else set())

    def test_manual_parts_and_story(self):
        """Follow the story into wiring and exercise a manual setup separately."""
        g = self.g
        self.click_stop(0)
        self.assertEqual(g.mode, "story")
        self.click((768, 380))
        self.assertEqual((g.story.page, g.story.visible_characters), (0, len(g.story.lines[0])))
        self.click((768, 380))
        self.assertEqual(g.story.page, 1)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_LEFT, mod=0))
        self.assertEqual(g.story.page, 0)
        g.c.reduced_motion = True
        self.skip_intro()
        self.assert_dock_step(5, "+")
        self.assertFalse(g.installing or g.wires or g.past)
        self.assertFalse(g.unlocked(1))
        self.click(point(g.pins["+"]))
        self.assertEqual(g.start, g.pins["+"])
        self.assertEqual(g.dock.next_step().title, "Finish this wire")
        self.assertFalse(g.wires or g.past)
        self.click(point(g.pins["R1"]))
        self.assertEqual(g.dock.progress(g.dock.next_step())[1:], (1, 3))
        self.assertFalse(g.unlocked(1))

        # Old drafts can still start in the manual placement and practice steps.
        g.begin(0)
        self.assert_dock_step(1)
        self.click(island_board.card(g, 0).center)
        self.assert_dock_step(1)
        self.click(block(1).center)
        self.assertEqual(g.slots, [1, None])
        self.assert_dock_step(2)
        start = island_board.card(g, 1).center
        end = block(9).center
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=start))
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=end, rel=(0, 0), buttons=(1, 0, 0)))
        self.app.draw()
        self.app.event(pg.event.Event(pg.MOUSEBUTTONUP, button=1, pos=end))
        self.assertEqual(g.slots, [1, 9])
        self.assert_dock_step(3)
        self.click((52, 641))  # Undo the drag, then redo it.
        self.assertEqual(g.slots, [1, None])
        self.assert_dock_step(3)
        self.click((132, 641))
        self.assertEqual(g.slots, [1, 9])
        self.assert_dock_step(4, "R1")
        self.click(block(9).center, 3)
        self.assertTrue(g.installing)
        self.assert_dock_step(2)
        self.click((49, 641))
        self.assertFalse(g.installing)
        self.click((530, 36))
        self.assertEqual(g.mode, "story")
        self.click((1156, 50))
        self.assertEqual(g.slots, [1, 9])
        self.assertEqual(g.mode, "play")
        self.assert_dock_step(4, "R1")

        # Only an exposed hole on R1's side of the center gap should advance the coach.
        col = g.pins["R1"][2]
        for row, step, pin in ((9, 4, "R1"), (0, 5, "+")):
            pos = point(hole(0, col, row))
            self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
            self.assert_dock_step(step, pin)
        self.click((57, 37))
        self.assertEqual(g.mode, "map")
        self.click_stop(0)
        self.assertEqual(g.mode, "play")
        self.assert_dock_step(5, "+")
        for pin in ("+", "R1", "R2", "A", "K", "-"):
            self.assert_dock_step(5, pin)
            self.click(point(g.pins[pin]))
        self.assert_dock_step(6)
        self.assertTrue(g.is_lit("A"))
        self.check_circuit()
        self.finish_spare_lantern()
        self.assertEqual(g.mode, "win")
        self.assertEqual(progress(g.path), {0: 0})

    def test_practice_board_traces_each_strip_and_only_bridges_one_column(self):
        """Teach the difference between connected holes and bridging the center gap."""
        g = self.g
        g.begin(0)
        self.click((688, 36))
        demo = g.example
        contacts = [hole(0, col, row) for col in range(2, 9) for row in range(10)]
        for h in contacts:
            _, _, col, row = h
            self.click((860 + 35 * (col - 2), 342 + 19 * row + 27 * (row >= 5)))
            self.assertEqual(demo.contact, h)
            self.assertEqual(
                [p for p in contacts if demo.connected(p)], [p for p in contacts if strip(p) == strip(h)]
            )
        self.click((679, 519))
        self.assertEqual([p for p in contacts if demo.connected(p)], contacts[-10:])
        self.click((860, 342))
        self.assertEqual([p for p in contacts if demo.connected(p)], contacts[:5])
        self.click((1070, 342))
        self.assertEqual(sum(map(demo.connected, contacts)), 10)
        g.c.reduced_motion = True
        self.click((679, 519))
        self.assertEqual(sum(map(demo.connected, contacts)), 5)
        self.click(LESSON_NEXT.center)
        self.assertEqual(sum(map(demo.connected, contacts)), 10)
        self.click(LESSON_BACK.center)
        self.assertEqual(sum(map(demo.connected, contacts)), 5)
        self.click(LESSON_NEXT.center)
        self.click(LESSON_NEXT.center)
        self.assertEqual((g.mode, g.wires, g.slots), ("play", {}, [None, None]))

    def test_dock_picking_a_part_at_rail_zoom_reveals_the_gold_slot(self):
        """Bring the placement target into view when a part is picked at high zoom."""
        g = self.g
        g.begin(0)
        for i, pos in enumerate(((131, 193), (865, 580))):
            self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
            for _ in range(2):
                self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=5))
            self.assertFalse(any(g.view.crop.colliderect(block(j)) for j in range(12)))
            self.click(island_board.card(g, i).center)
            focus = g.dock.next_step().focus
            self.assertTrue(g.view.crop.contains(focus))
            self.click(g.view.screen(focus.center))
            self.assertEqual(block(g.slots[i]), focus)
            self.assertTrue(g.view.crop.contains(island_board.body(g, i)))
            self.assertEqual(g.view.zoom, 3.5)
            self.click((831, 694))  # Fit before looking at the opposite rail.
        self.assert_dock_step(3)

    def test_sandbox_placement_stays_visible_after_zooming_before_or_after_pickup(self):
        """Keep sandbox placement usable whichever comes first, zoom or pickup."""
        s = self.open_sandbox()
        pos = (131, 193)

        def zoom_to_rail():
            """Focus the camera on a rail away from the placement target."""
            self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
            for _ in range(2):
                self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=5))

        self.click(sandbox_library.card("red").center)
        zoom_to_rail()
        self.assertFalse(s.view.crop.colliderect(block(1)))
        self.click((575, 510))  # Place on the visible upper rows, away from any preset.
        self.assertEqual(s.slots, [(0, 6, 0)])
        self.assertTrue(s.view.crop.contains(island_board.body(s, 0)))
        for pin in s.level.modules[0].pins:
            self.assertTrue(s.view.crop.collidepoint(point(s.pins[pin])))
        before = s.view.crop.copy()
        self.click(sandbox_library.card("blue").center)
        self.assertEqual(s.view.crop, before)  # A visible swap target is enough.
        self.click(s.view.screen(island_board.body(s, 0).center))
        self.assertEqual(s.keys, ["blue"])
        self.click((831, 694))
        zoom_to_rail()
        self.click(sandbox_library.card("r330").center)
        self.assertTrue(any(
            s.view.crop.contains(block(slot)) and s.available(s.moving, slot)
            for slot in island_board.positions(s.placement_part(s.moving), s.page)
        ))
        self.assertEqual(s.view.zoom, 3.5)

    def test_placing_an_amplifier_at_max_zoom_keeps_both_pin_rows_readable(self):
        """Fit both rows of amplifier contacts even from the tightest zoom."""
        g = self.g
        g.begin(25)
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=(854, 601), rel=(0, 0), buttons=(0, 0, 0)))
        for _ in range(2):
            self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=5))
        self.click(island_board.card(g, 0).center)
        slot = next(s for s in range(6) if g.view.crop.contains(block(s)))
        self.click(g.view.screen(block(slot).center))
        self.assertGreater(g.view.zoom, 2.5)
        for pin in g.level.modules[0].pins:
            self.assertTrue(g.view.crop.inflate(-26, -26).collidepoint(point(g.pins[pin])))

    def test_dock_only_marks_exposed_contacts_and_saves_hover_without_a_click(self):
        """Highlight only reachable holes during practice and retain hover progress."""
        g = self.g
        g.begin(0)
        for i, slot in enumerate((1, 9)):
            self.click(island_board.card(g, i).center)
            self.click(block(slot).center)
        for mod in (pg.KMOD_GUI, pg.KMOD_GUI | pg.KMOD_SHIFT):
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_z, mod=mod))
        self.assert_dock_step(4, "R1")
        col = g.pins["R1"][2]
        covered, exposed = (point(hole(0, col, row)) for row in (4, 0))
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=covered))
        self.app.draw()
        self.assert_dock_step(4, "R1")
        for (x, y), marked in ((covered, False), (exposed, True)):
            self.assertEqual(self.surface.get_at((x + 8, y)) == pg.Color("#e39315"), marked)
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=exposed))
        g = self.reopen_island()
        self.click_stop(0)
        self.assert_dock_step(5, "+")
        for pin in ("+", "R2", "R1", "A", "K", "-"):
            _, page, col, row = g.pins[pin]
            self.click(point(hole(page, col, row if row < 0 else 0 if row < 5 else 9)))
        self.assertTrue(g.ready and g.is_lit("A"))

    def test_dock_led_first_and_optional_practice(self):
        """Allow the LED to be placed first and the optional exercise to be skipped."""
        g = self.g
        g.begin(0)
        for i, slot in ((1, 9), (0, 1)):
            self.click(island_board.card(g, i).center)
            self.assert_dock_step(2 - i)
            self.click(block(slot).center)
        self.assert_dock_step(3)
        self.click((52, 641))
        self.assertEqual(g.slots, [None, 9])
        self.click((1100, 740))  # Skipping Redo still puts the resistor back.
        self.assertEqual(g.slots, [1, 9])
        self.assert_dock_step(4, "R1")
        self.click((1100, 740))
        self.assert_dock_step(5, "+")
        self.assertFalse(g.wires)
        self.assertFalse(g.best)

    def test_dock_early_check_follows_the_next_open_pair(self):
        """Point an early check at the next pair the player still needs to wire."""
        g = self.g
        g.begin(0)
        self.click((1171, 44))
        for a, b in (("+", "R1"), ("R2", "A"), ("K", "-")):
            before = g.snapshot()
            self.check_circuit()
            self.assertEqual(g.indication[0], point(g.pins[a]))
            self.assertEqual(g.dock.next_step().pin, a)
            self.assertEqual(g.snapshot(), before)
            for pin in (a, b):
                self.click(point(g.pins[pin]))
        self.assertTrue(g.ready)

    def test_dock_skip_setup_recover_and_finish_alternate_path(self):
        """Recover from skipped setup and finish with an equivalent circuit."""
        g = self.g
        g.begin(0)
        self.click(island_board.card(g, 1).center)
        self.click(block(9).center)
        self.click((1171, 44))
        self.assertEqual(g.slots[1], 9)
        self.assertFalse(g.installing)
        self.assertFalse(g.wires)
        self.assert_dock_step(5, "+")
        for pin in ("+", "K"):  # The LED is backwards.
            self.click(point(g.pins[pin]))
        self.assert_dock_step(5)
        self.check_circuit()
        self.assertIsNotNone(g.indication)
        self.assertFalse(g.ready)
        self.click((52, 641))
        self.assertIsNone(g.indication)
        self.assert_dock_step(5, "+")
        # Put the resistor after the LED and use it in the opposite direction.
        for pin in ("+", "A", "K", "R2"):
            self.click(point(g.pins[pin]))
        self.assert_dock_step(5, "R1")
        self.check_circuit()
        self.assertEqual(g.indication[0], point(g.pins["R1"]))
        self.assertIn("blue", g.indication[2])
        self.click(point(g.pins["R1"]))
        self.assert_dock_step(5, "-")
        self.click(point(g.pins["-"]))
        self.assert_dock_step(6)
        self.assertTrue(g.dock.next_step().focus.collidepoint(1100, 676))
        self.click((52, 641))
        self.assertFalse(g.ready)
        self.click((132, 641))
        self.assertTrue(g.dock.next_step().focus.collidepoint(1100, 676))
        self.check_circuit()
        self.finish_spare_lantern()
        self.assertEqual(g.mode, "win")

    def test_pier_controls_are_free_and_leave_meter_accessible(self):
        """Keep instrument access and stars intact while consulting the controls."""
        g = self.g
        for i in range(7):
            with self.subTest(level=i):
                g.begin(i)
                self.click((837, 35))
                if "M" in g.level.pins:
                    self.assertEqual(g.mode, "play")
                    self.assertEqual(g.tips, [])
                    continue
                self.assertEqual(g.mode, "controls")
                self.click(island_board.card(g, 0).center)
                self.assertIsNone(g.moving)
                self.click((1068, 93))
                self.assertEqual(g.mode, "play")
                self.click(island_board.card(g, 0).center)
                self.click((837, 35))
                self.assertEqual(g.mode, "controls")
                self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
                self.assertEqual(g.mode, "play")
                self.assertEqual(g.moving, 0)
                self.assertEqual(g.hints, 0)
                self.assertFalse(g.past)
                self.assertFalse(g.best)

    def test_live_led_and_manual_short_test(self):
        """Update the lamp immediately while reserving short diagnosis for Check."""
        g = self.g
        g.begin(4)
        g.place_all()
        for p in ("+", "R1", "R2", "A1", "K1", "-"):
            self.click(point(g.pins[p]))
        self.assertTrue(g.is_lit("A1"))
        self.assertFalse(g.is_lit("A2"))
        self.assertFalse(g.ready)
        for p in ("+", "-"):
            self.click(point(g.pins[p]))
        self.assertFalse(g.alert)
        self.assertFalse(g.is_lit("A1"))
        self.check_circuit()
        self.assertTrue(g.alert)
        self.assertIn("Short circuit", g.message)
        self.click((55, 643))
        self.assertTrue(g.is_lit("A1"))
        for p in ("+", "A2", "K2", "-"):
            self.click(point(g.pins[p]))
        self.assertTrue(g.is_lit("A1"))
        self.assertFalse(g.is_lit("A2"))  # The second branch bypasses its current limiter.
        self.assertFalse(g.ready)
        self.check_circuit()
        self.assertIn("no resistor", g.message)
        self.assertEqual(g.indication[0], point(g.pins["A2"]))
        self.assertEqual(g.hints, 0)
        self.assertFalse(g.best)

    def test_cancel_loose_wire_or_part_keeps_the_last_real_edit_and_redo(self):
        """Use the same Cancel behavior from the toolbar and keyboard, including rapid clicks."""
        g = self.g
        g.begin(1)
        g.place_all()
        for pin in ("+", "R1", "R2", "A"):
            self.click(point(g.pins[pin]))
        self.click((52, 643))
        state = g.snapshot(), len(g.past), len(g.future)
        for key in (pg.KMOD_CTRL, pg.KMOD_GUI):
            self.click(point(g.pins["K"]))
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_z, mod=key))
            self.assertIsNone(g.start)
            self.assertEqual((g.snapshot(), len(g.past), len(g.future)), state)
        self.click(island_board.body(g, 0).center)
        self.assertEqual(g.moving, 0)
        self.click((52, 643))
        self.press_before_redraw((52, 643))  # Previous Cancel target cannot undo an edit.
        self.assertIsNone(g.moving)
        self.assertEqual((g.snapshot(), len(g.past), len(g.future)), state)
        self.click((130, 643))
        self.assertEqual(len(g.wires), 2)

    def test_hover_after_body_miss_restores_preview_and_keeps_the_first_end(self):
        """A tip about insulated bodies must yield to a new short-circuit warning."""
        g = self.g
        g.begin(1)
        for i, slot in enumerate((2, 7)):
            self.click(island_board.card(g, i).center)
            self.click(block(slot).center)
        self.click(point(g.pins["+"]))
        self.click(island_board.body(g, 1).center)
        self.assertTrue(g.alert)
        self.assertIsNotNone(g.indication)
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=point(g.pins["-"])))
        with patch.object(g.c, "text", wraps=g.c.text) as text:
            self.app.draw()
        self.assertTrue(any("Short circuit!" in call.args[0] for call in text.call_args_list))
        self.assertEqual(g.start, g.pins["+"])
        self.assertIsNone(g.indication)
        self.assertFalse(g.alert)
        self.click(point(g.pins["R1"]))
        self.assertEqual(len(g.wires), 1)

    def test_preview_detects_bypasses_and_missing_current_limiter(self):
        """Use both end orders and a switch that conducts in the Sandbox."""
        g = self.g
        g.begin(3)
        g.place_all()
        for a, b, name in (("R2", "R1", "resistor"), ("S1", "S2", "switch")):
            self.assertIn(name, wire_preview(g.circuit, g.pins[a], g.pins[b]))
        for a, b, c, d in (("A", "+", "K", "-"), ("K", "-", "+", "A")):
            g.connect(g.pins[a])
            g.connect(g.pins[b])
            self.assertIn("without a resistor", wire_preview(g.circuit, g.pins[c], g.pins[d]))
            g.history()
        s = self.open_sandbox()
        self.click(sandbox_library.card("switch").center)
        self.click(block(2).center)
        self.assertFalse(s.switch_open)
        self.assertIn("bypass the switch", wire_preview(s.circuit, s.pins["S1"], s.pins["S2"]))
        self.click(point(s.pins["S1"]))
        self.click((52, 643))
        self.assertIsNone(s.start)
        self.assertEqual(s.keys, ["switch"])

    def test_preview_names_the_resistor_ends_joined_through_another_pin(self):
        g = self.g
        g.begin(20)
        g.place_all()
        g.connect(g.pins["Q1"])
        g.connect(g.pins["R2"])

        for start, end in (("Q1", "R1"), ("R1", "Q1")):
            warning = wire_preview(g.circuit, g.pins[start], g.pins[end])
            self.assertIn("join R1 and R2", warning)
        warning = wire_preview(g.circuit, g.pins["U1"], g.pins["U2"])
        self.assertIn("join U1 and U2", warning)
        self.assertIsNone(wire_preview(g.circuit, g.pins["L1"], g.pins["R1"]))

    def test_truth_table_short_points_to_the_wire_and_recovers_after_removal(self):
        """Make the repair reachable from a blocked test without removing other wires."""
        g = self.g
        g.begin(8)
        self.place_wires(8)
        working = g.wires.copy()
        for pin in ("+", "-"):
            self.click(point(g.pins[pin]))
        short = normalized_wire(g.pins["+"], g.pins["-"])
        self.assertTrue(g.circuit.short)

        self.click((1094, 606))
        self.assertEqual(g.mode, "table")
        self.assertFalse(g.circuit.rows)
        with patch.object(g.c, "button", wraps=g.c.button) as buttons:
            self.app.draw()
        self.assertIn("Show issue on board", [call.args[1] for call in buttons.call_args_list])
        self.click((957, 317))
        self.assertEqual(g.mode, "play")
        self.assertEqual(g.wire_marker, short)
        self.assertIn("Remove wire", g.indication[2])
        self.click((820, 695))
        self.assertEqual(g.wires, working)
        self.assertFalse(g.circuit.error)
        self.assertEqual((g.hints, g.stage), (0, 0))
        self.click((1094, 606))
        self.assertTrue(all(row.passed for row in g.circuit.rows))

    def test_check_marks_only_the_conflicting_jumper_and_removal_is_undoable(self):
        """Highlight just the faulty jumper and allow its removal to be undone."""
        g = self.g
        g.begin(3)
        self.place_wires(3)
        original = g.wires.copy()
        for p in ("S1", "S2"):
            self.click(point(g.pins[p]))
        bypass = normalized_wire(g.pins["S1"], g.pins["S2"])
        self.assertIsNone(g.wire_marker)
        self.check_circuit()
        self.assertEqual(g.wire_marker, bypass)
        self.assertIn("bypasses the switch", g.message)
        self.app.advance(5)
        self.click((820, 695))
        self.assertEqual(g.wires, original)
        self.assertIsNone(g.wire_marker)
        self.click((50, 640))
        self.assertIn(bypass, g.wires)
        self.click((140, 640))
        self.demonstrate()
        self.check_circuit()
        self.assertEqual((g.mode, g.hints, g.rating), ("win", 0, 3))

    def test_right_click_at_a_crossing_lifts_the_highlighted_wire(self):
        """Remove the hovered wire when two routes cross at the pointer."""
        s = self.open_sandbox()
        short = (hole(0, 0, -2), hole(0, 28, -1))
        other = (hole(0, 15, -2), hole(0, 15, 9))
        for h in (*short, *other):
            self.click(point(h))
        _, bridges = island_board.wire_crossings(tuple(island_board.paths(s).values()))
        (_, x, y), = bridges
        crossing = x, y
        self.assertEqual(island_board.wire_at(s, crossing), other)
        self.click(sandbox_library.RUN.center)
        self.assertEqual(s.wire_marker, short)
        self.click(crossing, 3)
        self.assertEqual(list(s.wires), [other])
        self.assertIsNone(s.wire_marker)

    def test_sandbox_cross_board_short_can_be_removed_without_touching_other_wires(self):
        """Repair a short between boards without removing unrelated wires."""
        s = self.open_sandbox()
        s.c.reduced_motion = True
        self.click(point(s.pins["+"]))
        self.click((904, 642))
        self.click(point(hole(1, 10, 1)))
        before = s.wires.copy()
        self.click(point(hole(1, 10, 3)))
        self.click((755, 642))
        self.click(point(s.pins["-"]))
        self.assertTrue(s.circuit.short)
        self.click(sandbox_library.RUN.center)
        self.assertEqual(s.page, 1)
        self.assertEqual(s.wire_marker, next(reversed(s.wires)))
        self.click((820, 695))
        self.assertEqual(s.wires, before)
        self.assertFalse(s.circuit.short)
        self.reopen_island()
        self.click((990, 34))
        self.assertEqual(self.g.sandbox.wires, before)

    def test_hint_panel_shows_price_without_revealing_the_attempt_score(self):
        """The fixed price of a new hint is visible even on a longer build."""
        g = self.g
        g.begin(2)
        self.place_wires(2)
        for row in (0, 1):
            self.click(point(hole(0, 2, row)))
        self.assertTrue(g.ready)
        with patch.object(g.c, "button", wraps=g.c.button) as buttons:
            self.app.draw()
            self.assertIn("Get a hint   •   Costs 1 star", [call.args[1] for call in buttons.call_args_list])
        panel = self.surface.subsurface((940, 411, 322, 97))
        before = pg.image.tobytes(panel, "RGB")
        g.hints = 1
        self.app.draw()
        self.assertEqual(pg.image.tobytes(panel, "RGB"), before)
        g.hints = 0
        self.check_circuit()
        self.assertEqual((g.mode, g.rating), ("confirm", 2.5))
        self.click((470, 502))
        self.click((50, 640))
        self.check_circuit()
        self.assertEqual((g.mode, g.rating), ("win", 3))

    def test_find_switch_preserves_the_trial_and_returns_from_another_board_or_zoom(self):
        """A saved open switch must be reachable, even if a paid tip was used before wiring."""
        g = self.g
        g.begin(3)
        self.click((1100, 483))
        self.dismiss_hint()
        self.assertEqual(g.shown_hint, 1)
        self.place_wires(3)
        self.assertEqual((g.shown_hint, g.hints), (0, 1))
        self.click_switch(g)
        self.check_circuit()
        self.click((904, 642))
        g.begin(3)
        self.assertTrue(g.drafts.restore(g))
        self.assertEqual((g.stage, g.switch_open, g.page), (1, True, 1))
        self.assertIn("Find switch", g.trial[1])
        self.click((40, 747))
        self.assertEqual(g.shown_hint, 1)
        self.click((1100, 483))
        self.assertIn("Find switch", g.hint_visit.lines[0])
        self.dismiss_hint()
        self.assertEqual(g.shown_hint, 0)
        self.click((1100, 585))
        self.assertTrue(g.switch_visible)
        self.assertEqual(g.page, 0)
        self.click((905, 560), 4)
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=7))
        self.assertFalse(g.switch_visible)
        close_zoom = g.view.zoom
        self.click((1100, 585))
        self.assertTrue(g.switch_visible)
        self.assertEqual(g.view.zoom, close_zoom)
        self.assertEqual((g.stage, g.switch_open), (1, True))
        self.assertNotIn("Find switch", g.trial[1])
        self.click_switch(g)
        self.check_circuit()
        self.assertTrue(g.ready)
        self.click((1100, 483))
        self.assertIn("Finish level", g.hint_visit.lines[0])
        self.dismiss_hint()
        self.check_circuit()
        self.assertEqual((g.mode, g.hints, g.rating), ("win", 1, 2))

    def test_meter_help_follows_live_probes_and_never_charges_for_a_free_button(self):
        """A valid lab needs a measurement, with no second charge to learn where to probe."""
        g = self.g
        g.begin(22)
        self.click((1100, 483))
        self.dismiss_hint()
        self.place_wires(22)
        self.assertEqual((g.hints, g.shown_hint), (1, 0))
        self.click((845, 36))
        self.click(point(g.pins["+"]))
        self.click(point(g.pins["M"]))
        self.click((1100, 483))
        self.assertIn("Swap tips", g.hint_visit.lines[0])
        self.dismiss_hint()

        pair = g.tips.copy()
        self.click((653, 642))
        self.assertEqual(g.moving_tip, 1)
        self.click((1100, 483))
        self.assertIn("Choose Cancel move, then Swap tips", g.hint_visit.lines[0])
        self.assertEqual(meter_cue(g).control, "Cancel move")
        self.dismiss_hint()
        self.click((371, 642))
        self.assertEqual((g.moving_tip, g.tips, g.measured), (1, pair, 0))
        self.click((653, 642))
        self.assertEqual(meter_cue(g).control, "Swap tips")

        self.click((371, 642))
        self.assertTrue(g.ready)
        self.click((1100, 483))
        self.assertIn("Finish level", g.hint_visit.lines[0])
        self.dismiss_hint()
        self.assertEqual((g.hints, g.measured), (1, 1))
        g.clear()
        g.task_help()  # An old click target from before the wires were cleared.
        self.assertIsNone(g.hint_visit)
        self.assertEqual(g.hints, 1)

    def test_guide_follows_fault_across_boards_and_clears_on_edit(self):
        """Follow the highlighted fault to another board and clear it after a repair."""
        g = self.g
        g.begin(1)
        g.set_page(1)
        g.place_all()
        g.set_page(0)
        self.check_circuit()
        self.assertEqual(g.page, 1)
        target = point(g.circuit.fault_hole)
        self.assertEqual(g.indication[0], target)
        self.assertIn("B2", g.indication[2])
        self.assertEqual(g.rating, 3)
        self.click(target)
        self.assertIsNone(g.indication)
        self.assertEqual(g.start, g.circuit.fault_hole)

    def test_inventory_and_occupied_slot_gestures(self):
        """Exercise placement, return and drop gestures over occupied slots."""
        g = self.g
        g.begin(1)
        self.check_circuit()
        self.assertEqual(g.indication[0], island_board.icon_position(g, 0))
        self.click(g.indication[0])
        self.click(block(1).center)
        self.click(island_board.card(g, 1).center)
        self.click(block(1).center)
        self.assertEqual(g.indication[0], point(g.pins["A"]))
        g.back()
        self.assertIsNone(g.indication)
        self.assertEqual(g.mode, "play")

    def test_fin_animation_and_reduced_motion(self):
        """Check pointing motion and the steady pose used with reduced motion."""
        c = self.g.c

        def frame(target, age, pointer=(-1, -1)):
            """Sample the guide at a given age and pointer position."""
            c.screen.fill("black")
            point_out(c, target, age, pointer)
            return pg.image.tobytes(c.screen, "RGB")

        for target in ((205, 332), (780, 215)):
            c.reduced_motion = False
            self.assertNotEqual(frame(target, 0), frame(target, 0.3))
            c.reduced_motion = True
            self.assertEqual(frame(target, 0), frame(target, 0.3))
            self.assertNotEqual(frame(target, 0), frame(target, 5))
            x, y = target
            side = 1 if x < 470 else -1
            self.assertEqual(frame(target, 0, (x + 125 * side, y)), frame(target, 5))

    def dismiss_hint(self):
        """Wait for the guide to finish walking before using the board again."""
        self.app.advance(0.8)
        self.app.draw()
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE))
        self.app.advance(0.7)
        self.assertIsNone(self.g.hint_visit)

    def test_native_explanation_replaces_the_marker_and_hides_the_exact_repair(self):
        g = self.g
        self.assertIsNone(self.app.workspace)
        g.begin(40)
        self.click((1171, 44))
        for wire in build(g.pins, "A D0, Q0 R2, R1 L, K -"):
            if g.pins["D0"] not in wire:
                for h in wire:
                    self.click(point(h))
        self.check_circuit()
        self.app.draw()
        self.assertEqual(g.checked_hole, g.pins["D0"])
        self.assertEqual(len(g.guide_backdrop), 2)
        clean = self.surface.copy()
        for rect, pixels in reversed(g.guide_backdrop):
            clean.blit(pixels, rect)
        area = island_board.BOARD
        expected = pg.image.tobytes(clean.subsurface(area), "RGB")
        self.assertNotEqual(expected, pg.image.tobytes(self.surface.subsurface(area), "RGB"))
        self.click(EXPLAIN.center)
        visit = g.hint_visit
        self.app.advance(.8)
        self.app.draw()
        self.assertEqual(visit.focus[0], g.view.screen(point(g.pins["D0"])))
        self.assertEqual(expected, pg.image.tobytes(visit.board.subsurface(area), "RGB"))
        chrome = pg.Rect(128, 4, 650, 60)
        blank = pg.Surface(chrome.size)
        blank.fill(self.surface.get_at(chrome.topleft))
        self.assertEqual(pg.image.tobytes(blank, "RGB"), pg.image.tobytes(self.surface.subsurface(chrome), "RGB"))
        self.dismiss_hint()
        self.app.draw()
        self.assertEqual(g.checked_hole, g.pins["D0"])
        self.assertEqual(g.hints, 0)

    def test_hint_visit_keeps_the_zoomed_board_and_blocks_edits_until_exit(self):
        """A visit only changes the hint charge and keeps the same view throughout."""
        g = self.g
        g.begin(1)
        self.place_wires(1)
        g.view.change(1)
        self.app.draw()
        before = g.snapshot(), g.view.crop.copy(), g.bits.copy()
        background = self.surface.get_at((401, 282))
        self.click((1080, 485))
        self.assertEqual(g.mode, "play")
        visit = g.hint_visit
        self.assertTrue(visit.entering)
        self.app.advance(0.8)
        self.app.draw()
        self.assertLess(self.surface.get_at((401, 282)).r, background.r)
        self.assertEqual(tuple(visit.lines), tuple(g.hint_pages))
        self.app.advance(40)
        self.assertIs(g.hint_visit, visit)
        self.assertEqual(visit.page, 0)
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=-1))
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_z, mod=pg.KMOD_CTRL))
        self.click(visit.controls[2].center)
        self.assertEqual(visit.page, 1)
        self.app.advance(.2)
        self.app.draw()
        self.click(visit.controls[2].center)
        self.assertIsNotNone(visit.leaving)
        self.click((1100, 485))
        self.app.advance(0.7)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(g.hints, 1)
        self.assertEqual((g.snapshot(), g.view.crop, g.bits), before)
        self.app.draw()
        self.assertEqual(self.surface.get_at((401, 282)), background)

    def test_working_circuit_offers_task_help_without_spending_stars(self):
        """Give the current task its own guide visit once the wiring passes."""
        g = self.g
        g.begin(8)
        self.click((1100, 483))
        self.assertEqual(g.hints, 1)
        self.dismiss_hint()

        self.place_wires(8)
        self.check_circuit()
        self.assertIsNotNone(g.trial)
        self.assertFalse(g.circuit.error)
        before = g.snapshot(), g.bits.copy(), g.hints, g.stage
        with patch.object(g.c, "button", wraps=g.c.button) as buttons:
            self.app.draw()
        self.assertIn("Task help   •   Free", [call.args[1] for call in buttons.call_args_list])
        self.click((1100, 483))
        self.assertEqual(g.hint_visit.lines, (g.trial[1],))
        self.dismiss_hint()
        self.assertEqual((g.snapshot(), g.bits, g.hints, g.stage), before)
        self.demonstrate()
        self.assertTrue(g.ready)

    def test_ready_task_explains_the_lamp_without_repeating_the_input_step(self):
        """Match the free guide and live footer before crediting either NOT observation."""
        g = self.g
        g.begin(7)
        self.place_wires(7)
        self.assertIn("Turn A on", g.trial[1])
        for stage, state in enumerate(("off", "on")):
            self.click((983, 532))
            note = g.trial[1]
            self.assertIn(f"NOT stays green and L is {state}", note)
            self.assertIn(g.check_caption, note)
            with patch("battery_quest.island.campaign.wrap") as footer:
                self.app.draw()
            self.assertIn(note, [call.args[1] for call in footer.call_args_list])
            self.click((1100, 483))
            self.assertEqual(g.hint_visit.lines, (note,))
            self.dismiss_hint()
            self.assertEqual((g.stage, g.hints), (stage, 0))
            self.check_circuit()
            self.assertEqual(g.stage, stage + 1)
        self.assertTrue(g.ready)

    def test_trial_prompt_recovers_from_unexpected_buttons_and_reports_real_outputs(self):
        """Changing a row cannot strand a player following the original scripted line."""
        g = self.g
        g.begin(8)
        self.place_wires(8)
        self.click((1094, 606))
        self.click((600, 412))  # B only
        self.assertIn("Turn A on next", g.trial[1])
        self.meter_key(pg.K_ESCAPE)
        self.click((983, 532))
        self.assertIn("L on. Choose Check task", g.trial[1])
        self.check_circuit()
        self.assertEqual(g.trial, (None, "Show that the lock stays closed with one key on."))
        self.click((1100, 483))
        self.assertIn("Press 1 for A or 2 for B.", g.hint_visit.lines[0])
        self.dismiss_hint()
        self.click((983, 532))
        self.assertEqual(g.trial[0], "01")
        self.assertIn("L off. Choose Check task", g.trial[1])
        self.click((1060, 532))
        self.assertEqual(g.trial[0], None)
        self.click((983, 532))
        self.assertEqual(g.trial[0], "10")
        self.assertIn("L off. Choose Check task", g.trial[1])
        self.assertEqual((g.stage, g.hints), (1, 0))
        g.begin(3)
        self.place_wires(3)
        for switch, lamp in (("open", "off"), ("closed", "on")):
            self.click_switch(g)
            self.assertIn(f"switch is {switch} and the lamp is {lamp}", g.trial[1])
            self.check_circuit()
        self.assertTrue(g.ready)

    def test_multi_page_hints_auto_advance_then_walk_off(self):
        """All four lighthouse pages belong to one visit and one paid hint."""
        g = self.g
        g.begin(20)
        self.click((1080, 485))
        self.app.advance(30)
        self.assertIsNone(g.hint_visit)
        self.click((1080, 485))
        visit = g.hint_visit
        self.app.advance(0.8 + visit.duration)
        self.assertEqual(visit.page, 1)
        self.click(visit.controls[1].center)
        self.assertEqual(visit.page, 0)
        self.app.advance(100)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(g.hints, 2)
        self.assertEqual(g.speech(), visit.lines[0])

    def test_hints_progress_and_lock(self):
        """Track hint costs and prevent access to locked challenges."""
        g = self.g
        self.click_stop(1)
        self.assertEqual(g.mode, "map")
        self.click_stop(0)
        self.assertTrue(g.installing)
        self.skip_intro()
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN, mod=0))
        self.wait_for_check()
        self.assertNotIn(0, g.best)
        self.place_wires(0)
        self.check_circuit()
        self.finish_spare_lantern()
        self.click((751, 619))
        self.skip_intro()
        self.place_wires(1)
        self.click(point(hole(0, 29, 8)))
        self.click(point(hole(0, 27, 8)))
        self.assertEqual(g.rating, 2.5)
        self.click((1080, 485))
        self.dismiss_hint()
        self.assertEqual(g.rating, 1.5)
        self.assertIn("loop is closed", g.speech())
        self.click((57, 37))
        self.click_stop(1)
        self.assertEqual(g.rating, 1.5)
        self.click((1080, 485))
        self.dismiss_hint()
        self.assertEqual(g.rating, 1)
        self.click((40, 747))
        self.assertEqual((g.shown_hint, g.hint_page), (1, 1))
        self.assertIn("All three links", g.speech())
        self.click((40, 747))
        self.assertEqual((g.shown_hint, g.hint_page), (1, 0))
        self.assertIn("loop is closed", g.speech())
        self.check_circuit()
        self.assertEqual(g.mode, "confirm")
        self.assertEqual(progress(g.path), {0: 0})
        self.click((800, 503))
        self.assertEqual(progress(g.path), {0: 0, 1: 1})
        awarded = g.snapshot()
        self.click((582, 618))
        self.assertEqual(g.snapshot(), awarded)
        self.assertEqual(g.hints, 2)
        self.click((57, 37))
        self.click((1100, 711))
        self.assertTrue(g.confirm_restart)
        self.click((1100, 645))
        self.assertTrue(g.installing)
        self.assertEqual(g.hints, 0)
        self.place_wires(1)
        self.check_circuit()
        self.assertEqual(progress(g.path), {0: 0, 1: 3})
        self.click((582, 618))
        self.click((1080, 485))
        self.dismiss_hint()
        self.check_circuit()
        self.assertEqual(g.mode, "win")
        self.assertEqual(progress(g.path), {0: 0, 1: 3})
        g.path.write_text('{"0":0,"2":3}')
        self.assertEqual(progress(g.path), {0: 0})
        g.path.write_text("{")
        self.assertEqual(progress(g.path), {})

    def reopen_island(self):
        """Reload the campaign from the same temporary save directory."""
        self.app = Workbench(self.surface, self.catalog, self.g.path.parent)
        self.app.settings.update(confirm_entry=False, entry_animation=False)
        self.app.play_island()
        self.g = self.app.campaign
        self.g.sandbox_entry = None
        return self.g

    def test_story_unlocks_one_step_at_a_time_and_keeps_lab_scores_separate(self):
        """Unlock story stops in sequence without mixing in optional lab scores."""
        g = self.g
        self.assertEqual([display_number(i) for i in STORY], list(range(46)))
        self.assertCountEqual((*STORY, *PIER_LABS), range(len(ALL_LEVELS)))
        for n, i in enumerate(STORY):
            with self.subTest(number=n):
                self.assertEqual(g.current, i)
                self.assertTrue(g.unlocked(i))
                self.assertFalse(any(g.unlocked(j) for j in STORY[n + 1 :]))
                self.assertEqual(g.sandbox_unlocked, n > 5)
                self.assertEqual(g.unlocked(PIER_LABS[0]), n > 6)
                g.best[i] = 3 if i else 0
                g.path.write_text(json.dumps(g.best))
                self.assertEqual(progress(g.path), g.best)
        self.assertEqual(sum(g.best.values()) + 3 * len(PIER_LABS), TOTAL_STARS)

    def test_every_trail_marker_opens_the_level_it_labels(self):
        """Click each map marker and compare its destination with its label."""
        g = self.g
        g.best = {i: 3 if i else 0 for i in range(len(ALL_LEVELS))}
        for area, route in enumerate(ROUTES):
            for i in route:
                with self.subTest(level=i):
                    g.visit(area)
                    self.click_stop(i)
                    self.assertEqual(g.number, i)
                    self.assertIs(g.level, ALL_LEVELS[i])
                    self.assertNotEqual(g.mode, "map")
                    g.show_map()
                    self.assertTrue(VIEWPORT.collidepoint(g.map_view.point(i)))

    def test_wheel_reaches_later_stops_on_all_five_maps(self):
        """Scroll every trail, then preview the late level shown at its new position."""
        g = self.g
        for world in range(5):
            with self.subTest(world=world):
                g.visit(world)
                view = g.map_view
                first, last = next(iter(view.stops)), next(reversed(view.stops))
                start = view.point(first)
                self.assertTrue(VIEWPORT.collidepoint(start))
                self.assertFalse(VIEWPORT.collidepoint(view.point(last)))
                self.app.draw()
                self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=-1, precise_y=-0.5))
                self.assertEqual(view.offset, WHEEL_STEP / 2)
                self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=start, button=1))
                self.assertEqual(g.mode, "map")
                self.assertIsNone(g.entry)
                self.assertIsNone(g.number)
                self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=-20))
                self.assertEqual(view.offset, view.limit)
                self.assertTrue(VIEWPORT.collidepoint(view.point(last)))
                self.click(view.point(last))
                self.assertEqual(g.bay.focus if world == 3 else g.focus, last)
                self.assertEqual(g.mode, "map")
                self.assertIsNone(g.entry)

    def test_scrollbar_drag_and_keyboard_navigate_the_map(self):
        """Drag the scrollbar through the trail and return to its start by keyboard."""
        view = self.g.map_view
        self.app.draw()
        start = view.thumb.center
        end = (start[0], TRACK.bottom - view.thumb.height // 2)
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=start, button=1))
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=end, buttons=(1, 0, 0), rel=(0, end[1] - start[1])))
        self.app.event(pg.event.Event(pg.MOUSEBUTTONUP, pos=end, button=1))
        self.assertIsNone(view.grab)
        self.assertGreater(view.offset, 0.98 * view.limit)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_HOME))
        self.assertEqual(view.offset, 0)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_END))
        self.assertEqual(view.offset, view.limit)

    def test_old_save_can_resume_an_interrupted_level_across_new_stops(self):
        """Restore legacy drafts even when new levels precede them on the route."""
        g = self.g
        old = {i: 2.5 if i else 0 for i in range(9)}
        g.path.write_text(json.dumps(old))
        g.begin(9)
        self.place_wires(9)
        wires = dict(g.wires)
        g.show_map()
        g = self.reopen_island()
        self.assertEqual(g.best, old)
        self.assertEqual(g.focus, 9)
        self.assertTrue(g.unlocked(9))
        self.assertFalse(g.unlocked(10))
        self.click_stop(9)
        self.assertEqual(g.number, 9)
        self.assertEqual(g.wires, wires)
        self.demonstrate()
        self.check_circuit()
        self.assertEqual(g.mode, "win")
        g = self.reopen_island()
        self.assertEqual(g.best, {**old, 9: 3})
        self.assertTrue(g.unlocked(10))
        self.assertTrue(all(g.unlocked(i) for i in STORY[: display_number(9)]))

    def test_old_finale_unlocks_inserted_lessons_without_granting_stars(self):
        """Make new lessons accessible to returning players without awarding credit."""
        old = {i: 1.5 if i else 0 for i in range(26)}
        self.g.path.write_text(json.dumps(old))
        g = self.reopen_island()
        self.assertEqual(g.best, old)
        self.assertEqual(g.current, LAGOON[0])
        self.assertEqual(g.world, region(LAGOON[0]))
        self.assertTrue(all(g.unlocked(i) for i in STORY[:42]))
        self.assertFalse(g.unlocked(STORY[42]))
        self.click_stop(g.current)
        self.skip_intro()
        self.place_wires(g.number)
        self.demonstrate()
        self.check_circuit()
        self.assertEqual(progress(g.path), {**old, LAGOON[0]: 3})
        self.assertEqual(g.current, 27)
        self.click((751, 619))
        self.assertEqual((g.mode, g.number), ("brief", 27))

    def test_dock_practices_the_latest_edit_and_resumes_the_right_board(self):
        """Resume the tutorial at the right board and most recent practice edit."""
        for extra_board in (True, False):
            with self.subTest(extra_board=extra_board):
                g = self.g
                g.begin(0)
                for i, slot in enumerate((1, 9)):
                    self.click(island_board.card(g, i).center)
                    self.click(block(slot).center)
                if extra_board:
                    self.click((904, 642))
                else:
                    self.click(block(1).center)
                    self.click(block(2).center)
                expected = g.snapshot()
                for redo in (False, True):
                    g = self.reopen_island()
                    self.click_stop(0)
                    self.assert_dock_step(3)
                    step = g.dock.next_step()
                    self.assertIn("Redo" if redo else "Undo", step.action)
                    self.assertIn("board" if extra_board else "move", step.why)
                    self.click((137 if redo else 55, 641))
                    if not redo:
                        self.assertEqual((g.slots, g.pages, g.page), ([1, 9], 1, 0))
                        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=point(g.pins["R1"])))
                        self.assertFalse(g.dock.traced)
                self.assertEqual(g.snapshot(), expected)
                if extra_board:
                    self.assert_dock_step(4)
                    self.click((752, 642))
                self.assert_dock_step(4, "R1")
                self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=point(g.pins["R1"])))
                self.assert_dock_step(5, "+")

    def test_dock_accepts_legacy_practice_and_ignores_bad_history(self):
        """Read older practice saves while discarding invalid history entries."""
        self.g.begin(0)
        self.g.slots = [1, 9]
        self.g.drafts.save(self.g)
        path = self.g.drafts.path
        data = json.loads(path.read_text())
        data["0"].pop("practiced")
        for practice in ([1, None], {"page": 0, "pages": 1, "slots": [20, 9], "redo": False}):
            data["0"]["practice"] = practice
            path.write_text(json.dumps(data))
            g = self.reopen_island()
            self.click_stop(0)
            self.assertEqual(g.slots, [1, 9])
            self.click((52, 641))
            self.assertEqual(g.slots, [1, None] if isinstance(practice, list) else [1, 9])

    def test_dock_practice_survives_restart_and_discard_needs_confirmation(self):
        """Retain practice after relaunch and require confirmation before discarding."""
        self.g.begin(0)
        for i, slot in enumerate((1, 9)):
            self.click(island_board.card(self.g, i).center)
            self.click(block(slot).center)
        for pos, expected in (((52, 641), [1, None]), ((132, 641), [1, 9])):
            g = self.reopen_island()
            self.click_stop(0)
            self.assert_dock_step(3)
            self.click(pos)
            self.assertEqual(g.slots, expected)
        self.assert_dock_step(4, "R1")
        self.click((57, 37))
        self.click((1100, 710))
        self.assertTrue(g.confirm_restart)
        self.click((1100, 710))
        self.assertFalse(g.confirm_restart)
        self.assertIn(0, g.drafts.boards)
        self.click((1100, 710))
        self.click((1100, 645))
        self.assertEqual(g.mode, "story")
        self.assertEqual(g.slots, [None, None])
        self.assertFalse(self.reopen_island().drafts.boards)

    def test_completed_routes_offer_the_next_stop_but_keep_replays_and_drafts(self):
        """Suggest the next challenge without hiding replay and resume options."""
        g = self.g
        g.best = {i: 3 if i else 0 for i in (*range(7), *PIER_LABS)}
        g.visit(0)
        self.click((1113, 645))
        self.assertEqual((g.mode, g.world, g.focus), ("map", 1, LAGOON[0]))
        self.click_stop(LAGOON[0])
        self.assertEqual((g.mode, g.number), ("story", LAGOON[0]))
        self.skip_intro()
        self.click((1171, 44))
        self.click((60, 36))
        self.click((420, 35))
        self.click((1113, 645))
        self.assertEqual((g.mode, g.world, g.focus), ("map", 1, LAGOON[0]))
        self.click_stop(LAGOON[0])
        self.assertEqual((g.mode, g.number, g.installing), ("play", LAGOON[0], False))
        self.click((60, 36))
        self.click((420, 35))
        self.click_stop(PIER_LABS[-1])
        self.assertEqual((g.mode, g.number), ("lab", PIER_LABS[-1]))

        g.best.update(dict.fromkeys(LAGOON, 3))
        g.show_map()
        g.visit(1)
        self.click((1113, 645))
        self.assertEqual((g.mode, g.world, g.focus), ("map", 2, 15))
        self.click_stop(15)
        self.assertEqual((g.mode, g.number), ("story", 15))

    def test_after_the_finale_continue_bonus_labs_then_meter_bay_then_free_play(self):
        """Advance from the finale through unfinished labs to free play."""
        g = self.g
        g.best = {i: 3 if i else 0 for i in (*STORY, *PIER_LABS[:2])}
        g.visit(2)
        self.click((1113, 645))
        self.assertEqual((g.mode, g.world, g.focus), ("map", 0, FIRST_LAB + 2))
        self.click_stop(FIRST_LAB + 2)
        self.assertEqual((g.mode, g.number), ("story", FIRST_LAB + 2))
        g.best.update(dict.fromkeys(PIER_LABS[2:], 3))
        g.show_map()
        self.click((850, 35))
        self.click_stop(20)
        self.assertEqual(g.bay.focus, 20)
        self.click((705, 35))
        self.click((1113, 645))
        self.assertEqual((g.mode, g.world, g.bay.focus), ("map", 3, 1))
        g.bay.best = dict.fromkeys(range(1, 21), 1)
        self.click((705, 35))
        self.click((1113, 645))
        self.assertEqual(g.mode, "sandbox")

    def test_combined_stars_and_replay_shortcut_respect_route_keys_and_half_stars(self):
        """Count each level once and name its route before opening a star replay."""
        g = self.g
        g.best = {i: 3 if i else 0 for i in (*STORY, *PIER_LABS)}
        g.visit(4)
        g.bay.best = dict.fromkeys(range(1, 21), 3)
        g.best[LAGOON[0]] = 2.5
        g.best[PIER_LABS[-1]] = 1.5
        g.bay.best[7] = 2
        self.assertEqual(g.star_totals(), (("Story", 45, 134.5), ("Pier bonus", 5, 13.5), ("Meter Bay", 20, 59)))
        for destination, label, scores, key in (
            ("Level 7", "Level 7", g.best, LAGOON[0]),
            ("Pier bonus level 5", "Pier bonus level 5", g.best, PIER_LABS[-1]),
            ("Meter Bay level 7", "Level 7", g.bay.best, 7),
        ):
            self.assertEqual(g.next_star()[0], f"{destination} · Try for 3 stars")
            self.click((1113, 577))
            self.assertEqual(g.entry.label, label)
            self.click(CANCEL.center)
            self.assertEqual((g.world, g.focus), (4, STORY[-1]))
            scores[key] = 3
        self.assertIsNone(g.next_star())
        self.assertEqual(sum(score for _, _, score in g.star_totals()), 210)
        self.click((1113, 577))
        self.assertIsNone(g.entry)
        self.click((1113, 645))
        self.assertEqual(g.mode, "sandbox")

    def test_end_of_route_restart_does_not_hide_or_erase_a_saved_next_stop(self):
        """The last marker retains a retry even while the guide points to a saved circuit."""
        g = self.g
        g.best = {i: 3 if i else 0 for i in STORY[:display_number(LAGOON[-1])]}
        g.begin(LAGOON[-1])
        self.place_wires(LAGOON[-1])
        self.demonstrate()
        self.check_circuit()
        self.finish_selector_diagnosis()
        g.begin(ROUTES[2][0])
        self.click((1171, 44))
        self.click((60, 36))
        g.visit(1)
        draft = g.drafts.boards[ROUTES[2][0]].copy()
        self.assertIn("saved", g.next_destination()[3])
        self.click((1113, 715))
        self.assertTrue(g.confirm_restart)
        self.click((1113, 715))
        self.assertFalse(g.confirm_restart)
        self.assertIn(LAGOON[-1], g.drafts.completed)
        self.click((1113, 715))
        self.click((1113, 645))
        self.assertEqual((g.mode, g.number, g.best[g.number]), ("selector", LAGOON[-1], 3))
        self.assertEqual((g.live.inputs, g.stage), ("000", 0))
        self.assertEqual(len(g.wires), g.circuit.effective_par)
        self.assertEqual(g.drafts.boards[ROUTES[2][0]], draft)

    def test_locked_preview_cancels_previous_map_action_before_next_frame(self):
        """Retire the last map action immediately when previewing a locked stop."""
        g = self.g
        self.click_stop(6)
        self.assertFalse(g.c.targets)
        self.press_before_redraw((1113, 645))
        self.assertEqual((g.mode, g.focus), ("map", 6))
        self.click((850, 35))
        self.click_stop(20)
        self.assertFalse(g.c.targets)
        self.press_before_redraw((1113, 622))
        self.assertEqual((g.mode, g.bay.focus), ("map", 20))

    def test_locked_stop_hint_matches_the_playable_find_destination(self):
        def hint():
            with patch.object(campaign, "center", wraps=campaign.center) as labels:
                self.app.draw()
            return next(call.args[1] for call in labels.call_args_list if call.args[2] == (1113, 650))

        self.click_stop(6)
        self.assertEqual(hint(), "Follow the trail to unlock it.")
        self.assertEqual(self.g.map_selection()[0], "Find tutorial")

        self.g.path.write_text(json.dumps({i: 3 if i else 0 for i in range(7)}), encoding="utf-8")
        g = self.reopen_island()
        g.visit(1)
        for stop, caption in ((STORY[15], "Follow the trail to unlock it."),
                              (STORY[8], "Finish level 7 first")):
            with self.subTest(stop=stop):
                self.click_stop(stop)
                self.assertEqual(hint(), caption)
                self.assertEqual(g.map_selection()[0], "Find level 7")
                self.click((1113, 714))
                self.assertEqual((g.mode, g.focus), ("map", STORY[7]))

    def test_current_stop_skips_replays_and_follows_the_bonus_route(self):
        """Prefer unfinished stops over replays when choosing the next destination."""
        self.g.path.write_text('{"0":0,"1":3,"2":3,"3":3}')
        g = self.reopen_island()
        self.click_stop(2)
        self.click((1171, 44))
        self.click((60, 36))
        self.click_stop(6)
        self.click((1070, 714))
        self.assertEqual((g.current, g.focus), (4, 4))
        self.assertIn(2, g.drafts.boards)
        g.best.update({4: 3, 5: 3, 6: 3, FIRST_LAB: 3})
        self.click_stop(FIRST_LAB + 3)
        self.click((1070, 714))
        self.assertEqual((g.world, g.focus), (0, FIRST_LAB + 1))

    def open_sandbox(self):
        """Enter free play from the unlocked campaign map."""
        self.g.path.write_text(json.dumps({i: int(i > 0) for i in range(6)}))
        g = self.reopen_island()
        self.click((990, 34))
        self.assertEqual(g.mode, "sandbox")
        return g.sandbox

    def press_before_redraw(self, pos, button=1):
        """Send another button press before the next frame can refresh hit targets."""
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(kind, pos=pos, button=button))

    def test_quick_undo_then_add_board_keeps_campaign_and_sandbox_saves_valid(self):
        """Keep both save formats valid through rapid undo and board creation."""
        self.g.path.write_text('{"0":0}')
        g = self.reopen_island()
        g.begin(1)
        g.place_all()
        for sandbox in (False, True):
            with self.subTest(sandbox=sandbox):
                editor = self.open_sandbox() if sandbox else g
                if sandbox:
                    self.click((800, 109))
                self.click((904, 643))
                self.app.draw()
                self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_z, mod=pg.KMOD_CTRL))
                self.assertEqual((editor.page, editor.pages), (0, 1))
                self.press_before_redraw((904, 643))
                self.assertEqual((editor.page, editor.pages), (1, 2))
                saved = editor.snapshot()
                g = self.reopen_island()
                if sandbox:
                    self.click((990, 34))
                    self.assertEqual(g.sandbox.snapshot(), saved)
                else:
                    g.choose(1)
                    self.assertEqual(g.snapshot(), saved)

    def test_removed_sandbox_inputs_ignore_stale_clicks_without_losing_redo(self):
        """Ignore stale controls after removing an input without clearing redo."""
        s = self.open_sandbox()
        for key, controls in (
            ("button", (sandbox_library.button_rect(0), sandbox_library.TRUTH)),
            ("switch", (block(2),)),
        ):
            self.click(sandbox_library.card(key).center)
            self.click(block(2).center)
            self.app.draw()
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_z, mod=pg.KMOD_CTRL))
            for control in controls:
                self.press_before_redraw(control.center)
            self.assertEqual((s.keys, s.bits, s.mode), ([], {}, "play"))
            self.click((139, 643))
            self.assertEqual(s.keys, [key])
            self.click(block(2).center, 3)
            self.press_before_redraw(controls[0].center)
            self.assertEqual(s.keys, [])

    def test_double_click_does_not_start_a_wire_under_a_closing_panel(self):
        """Prevent a closing panel's second click from reaching a board contact."""
        s = self.open_sandbox()
        self.click((565, 34))
        self.click((780, 256))
        self.press_before_redraw((780, 256))
        self.assertEqual(s.mode, "play")
        self.assertIsNone(s.start)
        # Once rendered, rapid clicks on the board must still place a wire.
        self.app.draw()
        wire = normalized_wire(hole(0, 26, 0), hole(0, 28, 0))
        for end in wire:
            self.press_before_redraw(point(end))
        self.assertIn(wire, s.wires)

    def test_sandbox_cancel_preserves_the_experiment_and_confirm_clears_it(self):
        """Exercise both choices in the confirmation for clearing a sandbox build."""
        s = self.open_sandbox()
        self.click((800, 109))
        before = s.tips.copy(), s.manual_reading, s.path.read_bytes(), len(s.past)
        for x, mode, back in (
            (740, "controls", (1050, 90)),
            (860, "reset", (650, 524)),
            (610, "examples", (650, 655)),
        ):
            self.click((x, 34))
            self.assertEqual(s.mode, mode)
            self.click(back)
            self.assertEqual(s.mode, "play")
            self.assertEqual((s.tips, s.manual_reading, s.path.read_bytes(), len(s.past)), before)
        self.click((495, 35))
        self.click(point(s.pins["T1"]))
        self.click((740, 34))
        self.click((1050, 90))
        self.assertEqual(s.start, s.pins["T1"])
        self.click((860, 34))
        self.click((640, 446))
        self.assertEqual((s.start, s.tips, s.keys, s.wires), (None, None, [], {}))

    def test_sandbox_datasheets_cover_every_card_and_do_not_place_parts(self):
        """Read every library reference without consuming or placing a component."""
        s = self.open_sandbox()
        before = s.snapshot()
        keys = tuple(sandbox_library.CATALOG)
        for reduced in (False, True):
            s.c.reduced_motion = reduced
            for i, key in enumerate(keys):
                with self.subTest(key=key, reduced_motion=reduced):
                    self.click(sandbox_library.card(key).center, 3)
                    self.assertEqual(s.mode, "sheet")
                    self.assertEqual(s.sheet.key, key)
                    self.app.advance(0.7)
                    self.app.draw()
                    other = keys[i - 1]
                    self.click(sandbox_sheets.part_rect(other).center)
                    self.assertEqual(s.sheet.key, other)
                    self.app.draw()
                    self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
                    self.assertEqual(s.mode, "play")
                    self.press_before_redraw(sandbox_library.card(key).center)
                    self.assertIsNone(s.pending)
                    self.assertEqual(s.snapshot(), before)
        self.assertFalse(s.path.exists())

    def test_sandbox_demo_truth_tables_drive_a_protected_led_with_prewired_supplies(self):
        """Drive the demonstration LED with every gate powered by its own supply pins."""
        s = self.open_sandbox()
        self.click(sandbox_library.DATASHEETS.center)
        for key, expected in (
            ("and", "0001"),
            ("or", "0111"),
            ("xor", "0110"),
            ("not", "10"),
            ("nand", "1110"),
            ("nor", "1000"),
            ("button", "01"),
        ):
            with self.subTest(key=key):
                self.click(sandbox_sheets.part_rect(key).center)
                demo = s.sheet
                self.assertFalse(demo.circuit.error)
                part = next(m for m in demo.circuit.parts if m.op or m.label == "Button")
                for pin, rail in part.supply:
                    self.assertEqual(demo.circuit.nodes[pin], demo.circuit.nodes[rail])
                self.assertTrue(demo.row.lit)
                self.assertEqual(len(demo.rows), len(expected))
                for i, bit in enumerate(expected):
                    self.click((1050, 216 + 32 * i))
                    self.assertIs(demo.row, demo.rows[i])
                    output = "A" if key == "button" else "O1"
                    self.assertEqual(demo.row.levels[output], int(bit))
                    self.assertEqual(bool(demo.row.lit), bit == "1")
                    self.assertAlmostEqual(demo.current_ma, 9.37 if bit == "1" else 0, places=2)
                self.click((1050, 216))
                for j in range(len(demo.row.inputs)):
                    self.click((451, 496 + (2 * j - len(demo.row.inputs) + 1) * 33))
                    self.assertEqual(demo.row.inputs[j], "1")
                self.assertIs(demo.row, demo.rows[-1])
        self.assertTrue(s.empty)
        self.assertFalse(s.path.exists())

    def test_sandbox_button_sheet_maps_the_selected_button_terminals(self):
        """The power pin shortcut opens the selected button's VIN and VOUT mapping."""
        s = self.open_sandbox()
        s.replace_board("Two-button AND")
        pos = point(s.pins["B+"])
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
        before = s.snapshot()
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_d, mod=0))
        self.assertEqual(s.mode, "sheet")
        pins = trainer_pins(s.sheet.module)
        self.assertEqual(
            [(p.number, p.name, p.board) for p in pins], [(1, "VIN", "B+"), (2, "VOUT", "B")]
        )
        self.click((1050, 216))
        self.assertFalse(s.sheet.row.lit)
        self.click((1050, 248))
        self.assertTrue(s.sheet.row.lit)
        self.click(sandbox_sheets.BACK.center)
        self.assertEqual(s.snapshot(), before)

    def test_sandbox_divider_heats_each_resistor_in_order(self):
        """Show heat at each divider resistor as the illustrated current reaches it."""
        s = self.open_sandbox()
        s.try_divider()
        before = s.snapshot()
        self.click(sandbox_library.RUN.center)
        for i in range(2):
            stage = s.flow.parts[f"R{i + 1}", f"T{i + 1}"]
            s.time = s.flow_started + (stage - island_board.PART_TIME / 2) * s.flow_duration / s.flow.stages
            with patch("battery_quest.island.island_pulse._heat") as heat:
                self.app.draw()
                heat.assert_called_once()
                start, end = heat.call_args.args[1]
                self.assertEqual((start[0] + end[0]) / 2, island_board.body(s, i).centerx)
        self.assertEqual(s.snapshot(), before)

    def test_sandbox_flow_demo_tracks_current_and_stops_at_an_open_switch(self):
        """Stop the example current at a break and restart it when the switch closes."""
        s = self.open_sandbox()
        self.click(sandbox_library.DATASHEETS.center)
        for key, ma in (
            ("red", 9.37),
            ("green", 9.06),
            ("blue", 5.44),
            ("r220", 14.03),
            ("r330", 9.37),
            ("r680", 4.55),
            ("r1000", 3.10),
            ("switch", 9.37),
        ):
            with self.subTest(key=key):
                self.click(sandbox_sheets.part_rect(key).center)
                self.assertAlmostEqual(s.sheet.current_ma, ma, places=2)
                self.click(sandbox_sheets.SWITCH.center)
                self.assertFalse(s.sheet.row.lit)
                self.assertEqual(s.sheet.current_ma, 0)
                with patch("battery_quest.sandbox.sandbox_sheets.pulse") as marker:
                    self.app.draw()
                    marker.assert_not_called()
                self.click(sandbox_sheets.SWITCH.center)
                self.assertTrue(s.sheet.row.lit)
                with patch("battery_quest.sandbox.sandbox_sheets.pulse") as marker:
                    self.app.advance(0.4)
                    self.app.draw()
                    first = marker.call_args.args[2]
                    self.app.advance(0.6)
                    self.app.draw()
                    self.assertGreater(marker.call_args.args[2], first)
                    self.click(sandbox_sheets.REPLAY.center)
                    self.app.draw()
                    self.assertLess(marker.call_args.args[2], first)

    def test_sandbox_datasheets_keep_probes_and_undo_history(self):
        """Preserve the measuring points and edit stack across a reference visit."""
        s = self.open_sandbox()
        self.click((800, 109))  # Starter divider with both probes in place.
        before = s.snapshot(), s.path.read_bytes(), s.tips.copy(), s.manual_reading, len(s.past)
        with patch("battery_quest.sandbox.sandbox_save.save") as save:
            self.click(sandbox_library.DATASHEETS.center)
            self.assertEqual(s.mode, "sheet")
            self.click(sandbox_sheets.part_rect("r680").center)
            self.assertEqual(s.sheet.key, "r680")
            self.click(sandbox_sheets.SWITCH.center)
            self.assertTrue(s.sheet.switch_open)
            self.click(sandbox_sheets.BACK.center)
            self.assertEqual(s.mode, "play")
            save.assert_not_called()
        self.assertEqual((s.snapshot(), s.path.read_bytes(), s.tips, s.manual_reading, len(s.past)), before)
        self.click((53, 642))
        self.assertTrue(s.empty)

    def test_sandbox_datasheet_shortcut_uses_zoomed_chip_and_preserves_unfinished_wire(self):
        """Open the zoomed chip's sheet without abandoning an unfinished jumper."""
        s = self.open_sandbox()
        # The second copy uses X2, Y2 and O2 even though the library has just one XOR card.
        for slot in (1, 7):
            self.click(sandbox_library.card("xor").center)
            self.click(block(slot).center)
        self.click(point(s.pins["O2"]))
        self.assertEqual(s.start, s.pins["O2"])
        center = island_board.body(s, 1).center
        s.view.change(3, center)
        pos = s.view.screen(center)
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
        before = s.snapshot(), s.path.read_bytes(), s.view.crop.copy()
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_d, mod=0))
        self.assertEqual(s.mode, "sheet")
        self.assertEqual(s.sheet.key, "xor")
        self.assertEqual(s.sheet.module, s.level.modules[1])
        self.click(sandbox_sheets.BACK.center)
        self.assertEqual(s.mode, "play")
        self.assertEqual(s.start, s.pins["O2"])
        self.assertEqual((s.snapshot(), s.path.read_bytes(), s.view.crop), before)

    def test_recent_sandbox_builds_survive_examples_reset_and_restarts(self):
        """Keep past experiments recoverable after resets, examples and relaunches."""
        s = self.open_sandbox()
        scores = self.g.path.read_bytes()
        self.click((800, 109))
        self.click((905, 642))
        self.click(sandbox_library.card("blue").center)
        self.click(block(13).center)
        original = s.snapshot()
        self.click((610, 34))
        self.click((800, 331))
        for i in range(2):
            self.click(sandbox_library.button_rect(i).center)
        self.assertTrue(s.is_lit("A1"))
        logic = s.snapshot()
        self.click((860, 34))
        self.click((630, 450))
        self.assertTrue(s.empty)
        g = self.reopen_island()
        self.click((990, 34))
        s = g.sandbox
        self.click((380, 34))
        self.assertEqual([item.state for item in s.copies], [logic, original])
        self.click((920, 412))
        self.press_before_redraw((920, 412))
        self.assertEqual(s.snapshot(), original)
        self.assertIsNone(s.start)
        self.click((380, 34))
        self.click((920, 278))
        self.assertTrue(s.is_lit("A1"))
        self.assertEqual(s.snapshot(), logic)
        s.view.change(4)
        self.click((53, 642))
        self.assertEqual(s.snapshot(), original)
        self.assertEqual(s.view.zoom, 1)
        self.click((137, 642))
        self.assertEqual(s.snapshot(), logic)
        self.assertEqual(g.path.read_bytes(), scores)

    def test_sandbox_failed_recovery_copy_cancels_replacement(self):
        """Retain the current build if its recovery copy cannot be saved."""
        s = self.open_sandbox()
        self.click((800, 109))
        before = s.snapshot(), s.tips.copy(), len(s.past), s.path.read_bytes()
        for button, action in (((860, 34), (630, 450)), ((610, 34), (800, 258)), ((380, 34), (920, 113))):
            self.click(button)
            with patch("battery_quest.sandbox.sandbox_save.remember", side_effect=PermissionError):
                self.click(action)
            self.assertIn("unchanged", s.panel_error)
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
            self.assertEqual((s.snapshot(), s.tips, len(s.past), s.path.read_bytes()), before)

    def test_undo_starter_clears_probes_and_no_op_replacements_preserve_redo(self):
        """Clear stale probes on undo but keep redo when a replacement changes nothing."""
        s = self.open_sandbox()
        self.click((800, 109))
        self.click((53, 642))
        self.assertIsNone(s.tips)
        self.assertTrue(s.empty)
        self.click((860, 34))
        self.click((630, 450))
        self.click((137, 642))
        self.assertEqual(s.keys, ["r330", "r330"])
        self.click((610, 34))
        self.click((800, 258))
        self.click_switch(s)
        self.click((53, 642))
        self.click((610, 34))
        self.click((800, 258))
        self.click((137, 642))
        self.assertTrue(s.switch_open)

    def test_sandbox_save_copy_keeps_instruments_and_recent_paging_is_read_only(self):
        """Keep instrument settings while copying and browsing recent builds."""
        s = self.open_sandbox()
        self.click((800, 109))
        tips = s.tips.copy()
        self.click((380, 34))
        self.click((920, 113))
        self.assertEqual(s.copies[0].state, s.snapshot())
        self.click((940, 661))
        self.assertEqual(s.tips, tips)
        for i in (0, 1, 3, 4):
            self.click((610, 34))
            self.click((800, 258 + i * 73))
        before = s.snapshot(), s.recent_path.read_bytes(), s.path.read_bytes()
        self.click((380, 34))
        self.click((440, 665))
        self.assertEqual(s.recent_page, 1)
        self.press_before_redraw((920, 278))
        self.assertEqual(s.mode, "recent")
        self.click((260, 665))
        self.assertEqual(s.recent_page, 0)
        self.click((940, 661))
        self.assertEqual((s.snapshot(), s.recent_path.read_bytes(), s.path.read_bytes()), before)

    def test_quick_meter_toolbar_click_cannot_clear_the_wiring(self):
        """Prevent a stale toolbar target from clearing jumpers after opening the meter."""
        s = self.open_sandbox()
        self.click((800, 109))
        before = s.snapshot()
        for measuring in (False, True):
            self.click((495, 35))
            self.press_before_redraw((220, 642))
            self.assertEqual(s.tips is not None, measuring)
            self.assertEqual(s.snapshot(), before)

    def test_quick_fit_after_deselect_cannot_remove_the_old_wire(self):
        """Avoid deleting a previously selected wire when fitting the board view."""
        s = self.open_sandbox()
        self.click((800, 109))
        self.click((495, 35))
        wire = next(iter(s.wires))
        for h in wire:
            self.click(point(h))
        self.assertEqual(s.selected, wire)
        self.app.draw()
        saved = s.path.read_bytes()
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
        self.assertIsNone(s.selected)
        self.press_before_redraw((823, 693))
        self.assertIn(wire, s.wires)
        self.assertEqual(s.path.read_bytes(), saved)

    def test_restoring_parked_probes_cannot_leave_clear_wires_active(self):
        """Disable the old clear action as soon as parked probes are restored."""
        s = self.open_sandbox()
        self.click((800, 109))
        wires = s.wires.copy()
        for button, expected in ((3, "2.50 V"), (1, "1.63 V")):
            self.click(sandbox_library.card("r680").center)
            self.click(block(2).center, button)
            saved = s.path.read_bytes()
            self.press_before_redraw((220, 642))
            self.assertEqual(s.wires, wires)
            self.assertEqual(s.manual_reading, expected)
            self.assertEqual(s.path.read_bytes(), saved)
        self.click((220, 642))
        self.assertEqual(s.tips, [])
        self.assertEqual(s.wires, wires)

    def test_sandbox_unlocks_on_level_five_victory_not_entry(self):
        """Grant free play only after a successful fifth level."""
        self.g.path.write_text(json.dumps({i: int(i > 0) for i in range(5)}))
        g = self.reopen_island()
        self.assertEqual(g.current, 5)
        self.click((990, 34))
        g.open_sandbox()
        self.assertEqual(g.mode, "map")
        self.assertIsNone(g.sandbox)
        self.click_stop(5)
        self.skip_intro()
        self.place_wires(5)
        self.assertFalse(g.sandbox_unlocked)
        self.check_circuit()
        self.assertEqual(g.mode, "win")
        self.assertTrue(g.sandbox_unlocked)
        self.click((610, 666))
        self.assertEqual(g.mode, "sandbox")
        self.click((60, 34))
        self.assertEqual((g.mode, g.focus), ("map", 6))
        g = self.reopen_island()
        self.assertTrue(g.sandbox_unlocked)
        for world, x in enumerate((420, 540, 680, 810, 910)):
            self.click((x, 35))
            self.click((990, 34))
            self.assertEqual(g.mode, "sandbox")
            self.click((60, 34))
            self.assertEqual((g.mode, g.world), ("map", world))

    def test_one_star_unlock_waits_for_confirmation_and_keeps_the_sandbox_separate(self):
        """Wait for the one-star win to be accepted before opening a separate sandbox."""
        self.g.path.write_text(json.dumps({i: int(i > 0) for i in range(5)}))
        g = self.reopen_island()
        self.click_stop(5)
        self.skip_intro()
        self.place_wires(5, alternate=True)
        for _ in range(2):
            self.click((1080, 485))
            self.dismiss_hint()
        for row in (0, 1):
            self.click(point(hole(0, 0, row)))
        self.check_circuit()
        self.assertEqual(g.mode, "confirm")
        self.assertFalse(g.sandbox_unlocked)
        self.click((800, 503))
        self.assertEqual(g.best[5], 1)
        scores = g.path.read_bytes()
        self.click((610, 666))
        self.click((800, 109))
        self.assertEqual(g.sandbox.manual_reading, "2.50 V")
        saved = g.sandbox.snapshot()
        g = self.reopen_island()
        self.assertEqual(g.focus, 6)
        self.click((990, 34))
        self.assertEqual(g.sandbox.snapshot(), saved)
        self.assertEqual(g.path.read_bytes(), scores)

    def test_retry_level_five_save_after_visiting_sandbox_keeps_the_build_and_unlock(self):
        """Preserve progress and the experiment while retrying a failed unlock save."""
        self.g.path.write_text(json.dumps({i: int(i > 0) for i in range(5)}))
        g = self.reopen_island()
        self.click_stop(5)
        self.skip_intro()
        self.place_wires(5)
        saved_board = g.drafts.path.read_bytes()
        with patch.object(Path, "replace", side_effect=PermissionError):
            self.check_circuit()
            self.assertTrue(g.save_error)
            self.assertTrue(g.sandbox_unlocked)
            self.click((870, 717))
            self.assertEqual(g.mode, "win")
            self.assertNotIn(5, progress(g.path))
            self.assertEqual(saved_board, g.drafts.path.read_bytes())
            self.click((610, 666))
            self.assertEqual(g.mode, "sandbox")
        self.click(sandbox_library.card("red").center)
        self.click(block(0).center)
        self.click((60, 34))
        self.assertEqual(g.mode, "map")
        self.click((160, 34))
        self.assertFalse(g.save_error)
        self.assertEqual(progress(g.path)[5], 3)
        g = self.reopen_island()
        self.assertEqual(g.focus, 6)
        self.assertNotIn(5, g.drafts.boards)
        self.click((990, 34))
        self.assertEqual(g.sandbox.keys, ["red"])

    def test_quit_retries_failed_circuit_draft(self):
        """Keep an unsaved jumper after a failed write and reload it after retrying."""
        g = self.g
        g.path.write_text('{"0": 0}', encoding="utf-8")
        g.begin(1)
        self.click((1171, 44))
        previous = g.drafts.path.read_bytes()
        replace = Path.replace

        def deny_draft(path, target):
            if target == g.drafts.path:
                raise PermissionError
            return replace(path, target)

        quit_event = pg.event.Event(pg.QUIT)
        with patch.object(Path, "replace", deny_draft):
            self.click(point(hole(0, 0, 0)))
            self.click(point(hole(0, 1, 1)))
            wires = g.wires.copy()
            self.assertTrue(wires and g.drafts.error)
            self.app.event(quit_event)
            self.assertTrue(self.app.running and self.app.quit_open)
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE))
            self.assertFalse(self.app.quit_open)
            self.assertEqual(g.wires, wires)

            self.app.event(quit_event)
            self.click((819, 434))
            self.assertTrue(self.app.running and self.app.quit_open)
            self.assertIn("Campaign", self.app.quit_error)
            self.assertEqual(g.drafts.path.read_bytes(), previous)

        self.click((819, 434))
        self.assertFalse(self.app.running)
        g = self.reopen_island()
        g.choose(1)
        self.assertEqual(g.wires, wires)

    def test_next_win_retires_only_unchanged_drafts_after_a_failed_save(self):
        """Protect edited drafts when an earlier score write is retried on a later win."""
        g = self.g
        g.best = {0: 0}
        g.begin(1)
        self.place_wires(1)
        replace = Path.replace

        def fail_score(path, target):
            """Simulate a failed progress write while allowing unrelated saves."""
            if target == g.path:
                raise PermissionError
            return replace(path, target)

        with patch.object(Path, "replace", fail_score):
            self.check_circuit()
            self.click((790, 618))
            self.skip_intro()
            self.place_wires(2)
            self.check_circuit()
            self.click((420, 618))
            self.click_stop(1)
            self.click((1080, 485))
            self.assertEqual(g.hints, 1)
            self.dismiss_hint()
            self.click((57, 37))
            self.assertEqual(set(g.drafts.boards), {1, 2})
        self.click_stop(3)
        self.skip_intro()
        self.place_wires(3)
        self.demonstrate()
        self.check_circuit()
        g = self.reopen_island()
        self.assertEqual(g.best, {0: 0, 1: 3, 2: 3, 3: 3})
        self.assertEqual(set(g.drafts.boards), {1})
        self.assertEqual(g.drafts.boards[1]["hints"], 1)

    def test_sandbox_level_five_starter_measures_swaps_and_leaves_other_builds_alone(self):
        """Measure and modify the unlocked starter without changing other designs."""
        s = self.open_sandbox()
        progress_before = self.g.path.read_bytes()
        starter = (800, 109)
        self.click(starter)
        self.assertEqual(s.manual_reading, "2.50 V")
        self.assertEqual(s.keys, ["r330", "r330"])
        tips, wires = list(s.tips), dict(s.wires)
        self.assertNotIn(tips[0], s.pins.values())
        self.click(sandbox_library.card("r680").center)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
        self.assertEqual((s.tips, s.manual_reading), (tips, "2.50 V"))
        self.click(sandbox_library.card("r220").center)
        self.click(block(2).center, 3)
        self.assertEqual((s.tips, s.manual_reading), (tips, "2.50 V"))
        for key, voltage in (("r680", "1.63 V"), ("r220", "3.00 V")):
            self.click(sandbox_library.card(key).center)
            self.click(block(2).center)
            self.assertEqual((s.tips, s.wires, s.manual_reading), (tips, wires, voltage))
        self.click((53, 643))
        self.assertEqual(s.manual_reading, "1.63 V")
        self.click((139, 643))
        self.assertEqual(s.manual_reading, "3.00 V")
        state = s.snapshot()
        g = self.reopen_island()
        self.click((990, 34))
        self.click(starter)
        self.assertEqual(g.sandbox.snapshot(), state)
        self.assertEqual(g.path.read_bytes(), progress_before)

    def test_sandbox_edits_and_replays_keep_the_campaign_untouched(self):
        """Isolate campaign state from free play and its animation replays."""
        s = self.open_sandbox()
        g = self.g
        self.click((60, 34))
        self.click_stop(6)
        self.skip_intro()
        self.click((1171, 44))
        self.click((60, 34))
        scores, draft = g.path.read_bytes(), g.drafts.path.read_bytes()
        self.click((990, 34))
        self.click((565, 34))
        self.click((810, 258))
        self.assertTrue(s.is_lit("A1"))
        self.click_switch(s)
        self.assertFalse(s.is_lit("A1"))
        self.click_switch(s)
        self.click(sandbox_library.RUN.center)
        self.assertEqual(s.mode, "flow")
        self.assertFalse(s.is_lit("A1"))
        self.click(sandbox_library.card("nor").center)
        self.assertIsNone(s.moving)
        self.app.advance(8)
        self.assertEqual(s.mode, "play")
        self.assertTrue(s.is_lit("A1"))
        lamp = s.snapshot()
        self.click((565, 34))
        self.click((810, 331))
        self.assertFalse(s.is_lit("A1"))
        for index in range(2):
            self.click(sandbox_library.button_rect(index).center)
            self.assertEqual(s.is_lit("A1"), index == 1)
        self.click((710, 35))
        self.assertEqual(s.mode, "controls")
        self.click((1050, 90))
        self.assertEqual(s.mode, "play")
        self.click((855, 35))
        self.click((630, 525))
        self.assertTrue(s.is_lit("A1"))
        self.click((855, 35))
        self.click((630, 450))
        self.assertFalse(s.keys)
        for _ in range(4):
            self.click((50, 642))
        self.assertEqual(s.snapshot(), lamp)
        self.click((60, 34))
        self.assertEqual(g.path.read_bytes(), scores)
        self.assertEqual(g.drafts.path.read_bytes(), draft)
        self.assertFalse(self.app.save_path.exists())
        self.click_stop(6)
        self.assertFalse(g.installing)

    def test_sandbox_build_with_mouse_then_reopen_and_correct_a_short(self):
        """Build by mouse, reload the saved circuit and repair a short."""
        s = self.open_sandbox()
        start = sandbox_library.card("blue").center
        end = block(4).center
        self.app.draw()
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=start))
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=end, rel=(0, 0), buttons=(1, 0, 0)))
        self.app.draw()
        self.app.event(pg.event.Event(pg.MOUSEBUTTONUP, button=1, pos=end))
        self.click(sandbox_library.card("r330").center)
        self.click(end)
        self.assertTrue(s.alert)
        self.click(block(1).center)
        self.assertEqual(s.keys, ["blue", "r330"])
        for p in ("+", "R1", "T1", "A1", "K1", "-"):
            self.click(point(s.pins[p]))
        self.assertTrue(s.is_lit("A1"))
        self.click(point(s.pins["+"]))
        self.click(point(s.pins["-"]))
        self.click(sandbox_library.RUN.center)
        self.assertTrue(s.alert)
        self.assertTrue(s.indication)
        self.assertIn("Short", s.message)
        self.assertFalse(s.is_lit("A1"))
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_z, mod=pg.KMOD_CTRL))
        self.assertTrue(s.is_lit("A1"))
        self.click((905, 642))
        self.click(sandbox_library.card("blue").center)
        self.click(block(14).center)
        self.click((634, 641))
        self.click(point(s.pins["K2"]))
        self.click((753, 643))
        self.click(point(s.pins["-"]))
        self.assertIn("Violet", s.wires.values())
        before = s.snapshot()
        g = self.reopen_island()
        self.click((990, 34))
        s = g.sandbox
        self.assertEqual(s.snapshot(), before)
        self.assertTrue(s.is_lit("A1"))
        self.click(block(4).center, 3)
        self.assertIn("A2", s.pins)
        self.assertNotIn("A1", s.pins)
        self.click((50, 641))
        self.assertEqual(s.snapshot(), before)
        self.click((135, 641))
        self.assertNotIn("A1", s.pins)

    def test_sandbox_hover_and_click_trace_the_same_wire_across_unrelated_holes(self):
        """Select the visible route even where it passes over an unrelated hole."""
        s = self.open_sandbox()
        for part, slot in (("blue", 4), ("r330", 1)):
            self.click(sandbox_library.card(part).center)
            self.click(block(slot).center)
        for pin in ("+", "R1", "T1", "A1", "K1", "-"):
            self.click(point(s.pins[pin]))
        before = s.snapshot()
        for pos, pins in (((662, 287), ("K1", "-")), ((482, 312), ("T1", "A1"))):
            wire = normalized_wire(*(s.pins[p] for p in pins))
            beneath = island_board.contact(pos, 0)
            self.assertNotEqual(s.circuit.net(beneath), s.circuit.net(wire[0]))
            self.assertEqual(island_board.target_at(s, pos), (None, wire))
            self.click(pos)
            self.assertEqual((s.selected, s.start), (wire, None))
            self.click(point(beneath))
            self.assertEqual(s.start, beneath)
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
        self.assertEqual(s.snapshot(), before)
        self.click((494, 34))
        self.click((662, 287))
        self.assertEqual(s.tips, [island_board.contact((662, 287), 0)])

    def test_sandbox_not_example_distinguishes_off_from_zero_and_disconnected(self):
        """Operate the enable button without lifting the probes or removing a good wire."""
        s = self.open_sandbox()
        self.click((610, 34))
        self.click((810, 598))
        self.assertEqual(s.keys, ["button", "button", "not", "r330", "green"])
        self.assertTrue(s.is_lit("A1"))
        original = s.wires.copy()
        self.click((495, 35))
        for pin in ("O1", "-"):
            self.click(point(s.pins[pin]))
        self.assertEqual(s.manual_reading, "5.00 V")
        self.click(sandbox_library.button_rect(0).center)
        self.assertEqual(s.manual_reading, "0.00 V")
        self.assertFalse(s.circuit.disabled)
        button = sandbox_library.button_rect(1)
        self.click(button.center)
        self.click(sandbox_library.RUN.center)
        self.app.advance(10)
        self.app.draw()
        self.assertEqual(s.circuit.disabled_by_button, ("O1", "B"))
        self.assertEqual(s.tips, [s.pins["O1"], s.pins["-"]])
        self.assertIn("Floating output", s.manual_reading)
        self.assertFalse(s.alert)
        self.assertEqual(self.surface.get_at((button.centerx, button.top - 3)), pg.Color(GOLD))
        self.click(sandbox_library.TRUTH.center)
        self.assertEqual([r.inputs for r in s.samples if "O1" in r.disabled], ["01", "11"])
        self.click((560, 450))
        self.assertEqual(s.manual_reading, "0.00 V")
        self.assertEqual(s.wires, original)
        self.click((495, 35))
        enable_lead = normalized_wire(s.pins["B"], s.pins["O1-"])
        s.remove(enable_lead)
        self.click(sandbox_library.RUN.center)
        self.app.advance(10)
        self.assertEqual(s.circuit.fault_hole, s.pins["O1-"])
        self.assertTrue(s.alert)
        self.click(sandbox_library.TRUTH.center)
        self.assertTrue(all("O1" not in row.levels and "O1" not in row.disabled for row in s.samples))

    def test_sandbox_recall_cross_board_tips_on_same_and_replaced_circuits(self):
        """Keep measurements in Recent without making probing a wiring edit."""
        s = self.open_sandbox()
        self.click((800, 109))
        self.click((905, 642))
        self.click((655, 642))
        self.click(point(hole(1, 8, 0)))
        tips = s.tips.copy()
        self.assertIn("Floating black", s.manual_reading)
        self.app.draw()
        self.assertEqual(self.surface.get_at((655, 622)), pg.Color(GOLD))
        self.click((380, 34))
        self.click((920, 113))
        self.assertEqual(s.copies[0].probes, tuple(tips))
        g = self.reopen_island()
        self.click((990, 34))
        s = g.sandbox
        saved = s.snapshot()
        self.click((380, 34))
        self.click((920, 278))  # Recall the pair on the active build.
        self.assertEqual(s.tips, tips)
        self.assertFalse(s.past)
        self.assertEqual(s.wires, saved["wires"])
        self.click((610, 34))
        self.click((800, 258))
        self.assertIsNone(s.tips)
        self.click((380, 34))
        self.click((920, 278))
        self.assertEqual(s.tips, tips)
        self.click((53, 642))
        self.assertIsNone(s.tips)
        self.click((137, 642))
        self.assertEqual(s.tips, tips)
        self.click((655, 642))
        self.click(point(s.pins["-"]))
        self.assertEqual(s.manual_reading, "2.50 V")
        self.click(sandbox_library.RUN.center)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
        self.assertEqual(s.manual_reading, "2.50 V")

    def test_sandbox_half_adder_counts_buttons_and_reopens_after_replay(self):
        """Check half-adder inputs after replay and restoring the saved design."""
        s = self.open_sandbox()
        self.click((565, 34))
        self.click((810, 550))
        self.assertFalse(s.circuit.error)
        self.click(sandbox_library.TRUTH.center)
        self.assertEqual(
            [(r.inputs, r.lit) for r in s.samples],
            [("00", set()), ("01", {"A2"}), ("10", {"A2"}), ("11", {"A1"})],
        )
        self.click((635, 495))
        self.assertEqual(s.bits, {"A": 1, "B": 1})
        self.click(sandbox_library.RUN.center)
        self.assertEqual(s.mode, "flow")
        self.assertEqual(set(s.flow.leds), {"A1"})
        self.app.advance(12)
        self.assertEqual(s.mode, "play")
        self.assertTrue(s.is_lit("A1"))
        before = s.snapshot()
        self.click((60, 34))
        g = self.reopen_island()
        self.click((990, 34))
        self.assertEqual(g.sandbox.snapshot(), before)
        self.click(sandbox_library.button_rect(1).center)
        self.assertEqual(g.sandbox.live.lit, {"A2"})

    def test_sandbox_bridge_can_be_unbalanced_and_restored_without_rewiring(self):
        """Change the bridge balance through component swaps alone."""
        s = self.open_sandbox()
        self.click((565, 34))
        self.click((810, 477))
        self.assertEqual(s.keys, ["r330"] * 5)
        before = s.snapshot()
        self.click((495, 35))
        for pin in ("R5", "T5"):
            self.click(point(s.pins[pin]))
        for key, drop, direction in (
            (None, "0.00 V", None),
            ("r220", "0.26 V", ("R5", "T5")),
            ("r680", "-0.40 V", ("T5", "R5")),
        ):
            if key:
                self.click(sandbox_library.card(key).center)
                self.click(block(0).center)
            self.assertEqual(s.wires, before["wires"])
            self.assertEqual(s.ids, before["ids"])
            self.assertEqual(s.manual_reading, drop)
            self.click(sandbox_library.RUN.center)
            paths = {pair for pair in s.flow.parts if "T5" in pair}
            self.assertEqual(paths, {direction} if key else set())
            self.app.advance(8)
            self.assertEqual(s.tips, [s.pins["R5"], s.pins["T5"]])
            self.assertEqual(s.manual_reading, drop)
            if key:
                self.click((50, 642))
                self.assertEqual(s.snapshot(), before)

    def test_sandbox_swap_needs_a_matching_footprint_and_a_body_drop(self):
        """Allow a drop to replace only a matching component body."""
        s = self.open_sandbox()
        self.click((565, 34))
        self.click((810, 331))
        self.click(sandbox_library.button_rect(0).center)
        before = s.snapshot()
        self.click(sandbox_library.card("or").center)
        self.click(block(4).center)  # LED
        self.assertEqual(s.snapshot(), before)
        self.click(point(s.pins["X1"]))  # pin, not body
        self.assertEqual(s.snapshot(), before)
        self.click(block(1).center)
        self.assertEqual(s.keys[2], "or")
        self.assertTrue(s.is_lit("A1"))
        self.click(sandbox_library.card("blue").center)
        self.click(block(4).center)
        self.assertEqual(s.keys[4], "blue")
        self.assertTrue(s.is_lit("A1"))
        self.assertEqual(s.wires, before["wires"])
        self.assertEqual(s.bits, before["bits"])
        saved = s.snapshot()
        g = self.reopen_island()
        self.click((990, 34))
        self.assertEqual(g.sandbox.snapshot(), saved)

    def test_sandbox_probes_series_leds_across_boards_without_hiding_live_inputs(self):
        """Keep live switches available while probing a string across boards."""
        s = self.open_sandbox()
        for key, slot in (("r330", 0), ("red", 4), ("blue", 16), ("switch", 22), ("button", 20)):
            if slot == 16:
                self.click((905, 642))
            self.click(sandbox_library.card(key).center)
            self.click(block(slot).center)
        for wire in build(s.pins, "+ R1, T1 A1, K1 S1, S2 A2, K2 -"):
            for h in wire:
                if s.page != h[1]:
                    self.click((753 if s.page else 860, 642))
                self.click(point(h))
        before = s.snapshot()
        self.click(sandbox_library.RUN.center)
        self.app.advance(10)
        self.assertIn("5.10 V", s.indication[2])
        self.click(sandbox_library.PROBE_WITH_INPUTS.center)
        self.assertEqual(s.tips, [s.pins["A1"], s.pins["K2"]])
        self.assertIn("5.000 V", s.manual_reading)
        self.assertEqual(s.snapshot(), {**before, "page": s.pins["A1"][1]})
        self.click_switch(s)
        self.assertTrue(s.switch_open)
        self.click(sandbox_library.button_rect(0).center)
        self.assertEqual(s.bits, {"A": 1})

    def test_sandbox_probe_a_dark_string_then_repair_it_without_rewiring(self):
        """Diagnose a dark string and restore current with a component change."""
        s = self.open_sandbox()
        self.click((800, 109))
        for key, slot in (("green", 10), ("red", 8)):
            self.click(sandbox_library.card(key).center)
            self.click(block(slot).center)
        for wire in build(s.pins, "T1 A2, K2 A1, K1 -"):
            for h in wire:
                self.click(point(h))
        before = s.snapshot(), len(s.past)
        self.click(sandbox_library.RUN.center)
        self.assertFalse(s.flow.leds)
        self.app.draw()
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_SPACE, mod=0))
        self.assertIn("3.90 V", s.indication[2])
        self.click(sandbox_library.PROBE_LED.center)
        self.assertEqual(s.tips, [s.pins["A2"], s.pins["K1"]])
        self.assertIn("2.500 V", s.manual_reading)
        self.assertEqual((s.snapshot(), len(s.past)), before)
        for key, slot in (("r220", 2), ("r1000", 4)):
            self.click(sandbox_library.card(key).center)
            self.click(block(slot).center)
        self.assertEqual(s.circuit.lit, {"A1", "A2"})
        self.assertIn("3.902 V", s.manual_reading)
        self.assertIsNone(s.circuit.led_hint)

    def test_sandbox_level_five_led_experiment_and_estimated_voltage(self):
        """Check the starter LED experiment against the voltage estimate."""
        s = self.open_sandbox()
        self.click((800, 109))
        self.assertIn("blue LED", s.circuit.divider_experiment())
        self.click(sandbox_library.card("blue").center)
        self.click(block(9).center)
        for pair in (("A1", "T1"), ("K1", "-")):
            self.assertIn(pair[0], s.circuit.divider_experiment())
            for pin in pair:
                self.click(point(s.pins[pin]))
        self.assertFalse(s.is_lit("A1"))
        self.click(sandbox_library.RUN.center)
        self.assertFalse(s.flow.leds)
        self.assertTrue(s.flow.wires)
        self.app.advance(8)
        self.assertIn("2.50 V", s.indication[2])
        self.assertIn("3.20 V", s.indication[2])
        self.click((495, 35))
        for pin in ("A1", "K1"):
            self.click(point(s.pins[pin]))
        self.assertEqual(s.manual_reading, "LED branch ≈ 2.500 V")
        before = s.wires.copy()
        self.click(sandbox_library.card("red").center)
        self.click(block(9).center)
        self.assertEqual(s.wires, before)
        self.assertTrue(s.is_lit("A1"))
        self.assertEqual(s.manual_reading, "LED branch ≈ 1.904 V")
        self.click((372, 642))
        self.assertEqual(s.manual_reading, "LED branch ≈ -1.904 V")
        self.click((52, 642))
        self.assertFalse(s.is_lit("A1"))
        self.assertEqual(s.manual_reading, "LED branch ≈ -2.500 V")

    def test_sandbox_probe_divider_and_reverse_tips_without_editing(self):
        """Reverse meter polarity across the divider without creating an edit."""
        s = self.open_sandbox()
        self.click((565, 34))
        self.click((810, 404))
        self.assertEqual(s.keys, ["r330", "r330"])
        before = s.snapshot()
        self.click((495, 35))
        for red, black, expected in (("T1", "-", "2.50 V"), ("-", "R2", "-2.50 V"), ("+", "-", "5.00 V")):
            if s.tips:
                self.meter_key(pg.K_BACKSPACE)
            self.click(point(s.pins[red]))
            self.click(point(s.pins[black]))
            self.assertEqual(s.manual_reading, expected)
        self.meter_key(pg.K_BACKSPACE)
        self.click(point(s.pins["+"]))
        self.click(point(hole(0, 0, 0)))
        self.assertIn("Floating", s.manual_reading)
        self.app.draw()
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
        self.assertEqual(self.g.mode, "sandbox")
        self.assertIsNone(s.tips)
        self.assertEqual(s.snapshot(), before)

    def test_probe_toolbar_clears_only_the_tips_and_reverses_the_measurement(self):
        """Separate probe reversal and removal from wire editing."""
        s = self.open_sandbox()
        self.click((565, 34))
        self.click((810, 404))
        before = s.snapshot(), s.path.read_bytes(), len(s.past)
        self.click((495, 35))
        self.click(point(s.pins["T1"]))
        self.click((220, 642))
        self.assertEqual(s.tips, [])
        for pin in ("T1", "-"):
            self.click(point(s.pins[pin]))
        for value in ("-2.50 V", "2.50 V"):
            self.click((372, 642))
            self.assertEqual(s.manual_reading, value)
        self.click((220, 642))
        self.assertIsNone(s.manual_reading)
        self.assertEqual(s.tips, [])
        self.assertEqual((s.snapshot(), s.path.read_bytes(), len(s.past)), before)

    def test_move_one_lab_probe_keeps_reference_and_records_only_the_requested_pair(self):
        """Keep the reference probe fixed and credit only the target measurement."""
        g = self.g
        for n, red, black in ((22, "M", "+"), (24, "F2", "F1"), (25, "3", "6")):
            with self.subTest(lab=n):
                g.begin(n)
                self.place_wires(n)
                self.click((837, 35))
                for pin in (red, "-"):
                    self.click(point(g.pins[pin]))
                self.assertFalse(g.ready)
                self.assertIn("Move black", measurement_goal(g)[0])
                self.click((137, 642))  # Redo with an empty history must keep the reading.
                self.assertEqual(g.tips, [g.pins[red], g.pins["-"]])
                self.click((653, 642))
                self.assertEqual(measurement_goal(g)[1], black)
                self.click(point(g.pins[black]))
                self.assertTrue(g.ready)
                self.assertEqual(g.tips, [g.pins[red], g.pins[black]])
                self.assertAlmostEqual(g.manual_reading[0], -4 if n == 22 else 0)
                self.assertEqual(g.rating, 3)

    def test_moving_a_probe_onto_an_occupied_hole_keeps_the_pair_and_history(self):
        """A failed placement or a canceled move must not remove a completed jumper."""
        g = self.g
        g.begin(22)
        self.place_wires(22)
        before = g.snapshot(), len(g.past)
        self.click((837, 35))
        for _ in range(2):
            self.click(point(g.pins["M"]))
        self.assertEqual(g.tips, [g.pins["M"]])
        self.assertIn("already", g.tip_warning)
        self.click(point(g.pins["-"]))
        self.assertAlmostEqual(g.manual_reading[0], 1)
        self.click((511, 642))
        self.assertEqual(meter_cue(g).control, "Move black")
        self.assertIsNone(meter_cue(g).pin)
        self.click((653, 642))
        self.click(point(g.pins["M"]))
        self.assertEqual(g.moving_tip, 1)
        self.assertEqual(g.tips, [g.pins["M"], g.pins["-"]])
        self.assertAlmostEqual(g.manual_reading[0], 1)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_z, mod=pg.KMOD_CTRL))
        self.assertIsNone(g.moving_tip)
        self.assertFalse(g.tip_warning)
        self.click((653, 642))
        self.click((53, 642))
        self.assertIsNone(g.moving_tip)
        self.assertEqual((g.snapshot(), len(g.past)), before)
        self.click((653, 642))
        self.click(point(g.pins["+"]))
        self.assertTrue(g.ready)
        self.assertAlmostEqual(g.manual_reading[0], -4)
        self.click(point(g.pins["+"]))
        self.assertEqual(g.moving_tip, 1)
        self.assertIn("Cancel move", measurement_goal(g)[0])
        self.meter_key(pg.K_ESCAPE)
        self.assertEqual(g.tips, [g.pins["M"], g.pins["+"]])
        self.assertAlmostEqual(g.manual_reading[0], -4)
        self.assertTrue(g.ready)

    def test_lab_probe_guidance_marks_the_control_needed_to_reach_a_hidden_target(self):
        """Lead the player back from a spare board, zoom, and reversed tips."""
        g = self.g
        g.begin(22)
        self.place_wires(22)
        self.click((837, 35))
        self.click(point(g.pins["-"]))
        self.assertEqual(meter_cue(g).control, "Clear tips")
        self.click((221, 643))
        self.click(point(g.pins["M"]))
        self.click((905, 642))
        self.assertEqual(meter_cue(g).control, "<")
        self.app.draw()
        self.assertEqual(self.surface.get_at((752, 622)), pg.Color(GOLD))
        self.click((752, 642))
        self.assertEqual(measurement_goal(g)[1], "+")
        for _ in range(4):
            self.click((896, 694))
        self.app.draw()
        self.assertEqual(self.surface.get_at((830, 677)), pg.Color(GOLD))
        self.click((830, 694))
        self.assertEqual(g.tips, [g.pins["M"]])
        self.click((221, 643))
        self.click(point(g.pins["+"]))
        self.click(point(g.pins["M"]))
        self.assertEqual(meter_cue(g).control, "Swap tips")
        self.click((372, 642))
        self.assertTrue(g.ready)
        self.assertEqual(g.rating, 3)

    def test_probe_signs_leave_the_meter_and_component_labels_in_view(self):
        """Keep the plus and minus handles off components even on dense layouts."""
        g = self.g
        for n, red, black in ((5, "M", "-"), (22, "M", "+"), (23, "W", "-"),
                              (24, "F2", "F1"), (25, "3", "6")):
            with self.subTest(lab=n):
                g.begin(n)
                self.place_wires(n)
                self.click((837, 35))
                for pin in (red, black):
                    self.click(point(g.pins[pin]))
                self.app.draw()
                signs = list(island_board.probe_badges(g))
                self.assertEqual(len(signs), 2)
                areas = [island_board.body(g, i) for i in range(len(g.slots))]
                for h in g.pins.values():
                    x, y = point(h)
                    areas.append(pg.Rect(x - 11, y - 11, 23, 23))
                for _, tip, pos in signs:
                    self.assertIsNotNone(pos)
                    badge = pg.Rect(0, 0, 25, 25)
                    badge.center = pos
                    self.assertEqual(badge.collidelist(areas), -1)
                    self.assertEqual(island_board.target_at(g, tip)[0], island_board.contact(tip, 0))
                    areas.append(badge)

    def test_press_a_probe_handle_without_losing_the_physical_pair_or_its_reading(self):
        g = self.g
        g.begin(24)
        self.place_wires(24)
        self.meter_key(pg.K_m)
        self.click(point(g.pins["F2"]))
        handle = next(island_board.probe_badges(g))[2]
        self.click(handle)
        self.assertEqual(g.tips, [g.pins["F2"]])
        self.click(point(g.pins["-"]))
        before = g.tips.copy(), g.manual_reading, g.measured, g.snapshot(), len(g.past)
        for i in (0, 1):
            g.view.reset()
            g.view.change(4, point(g.tips[i]))
            g.view.reveal_area(pg.Rect(point(g.tips[i]), (1, 1)).inflate(130, 130).clip(island_board.BOARD))
            base = list(island_board.probe_badges(g))[i][2]
            self.assertEqual(island_board.probe_handle_at(g, base), i)
            self.assertEqual(island_board.target_at(g, base), (None, None))
            self.click(g.view.screen(base))
            self.assertEqual(g.moving_tip, i)
            self.assertEqual((g.tips, g.manual_reading, g.measured, g.snapshot(), len(g.past)), before)
            self.click(g.view.screen(base))
            self.assertIsNone(g.moving_tip)
            self.assertEqual((g.tips, g.manual_reading, g.measured, g.snapshot(), len(g.past)), before)
        g.view.reset()
        self.click(list(island_board.probe_badges(g))[1][2])
        self.click(point(g.pins["F1"]))
        self.assertEqual(g.tips, [g.pins["F2"], g.pins["F1"]])
        self.assertTrue(g.ready)
        self.assertAlmostEqual(g.manual_reading[0], 0)

    def test_probe_handles_clear_all_sockets_even_on_adjacent_supply_rails(self):
        g = self.g
        g.begin(22)
        self.place_wires(22)
        self.meter_key(pg.K_m)
        for name in ("-", "+"):
            self.click(point(g.pins[name]))
        for expected in (-5, 5):
            self.assertAlmostEqual(g.manual_reading[0], expected)
            signs = list(island_board.probe_badges(g))
            self.assertEqual(len(signs), 2)
            for i, _, base in signs:
                self.assertEqual(island_board.probe_handle_at(g, base), i)
                self.assertIsNone(island_board.contact(base, g.page))
                self.assertGreaterEqual(min(pg.Vector2(base).distance_to(pt) for pt, _, _ in island_board.dots()), 16)
                self.click(base)
                self.assertEqual(g.moving_tip, i)
                self.meter_key(pg.K_ESCAPE)
                self.assertAlmostEqual(g.manual_reading[0], expected)
            self.meter_key(pg.K_s)

    def test_open_probe_between_the_amplifier_and_the_meter_can_be_lifted_by_its_sign(self):
        g = self.g
        g.begin(25)
        self.place_wires(25)
        self.meter_key(pg.K_m)
        for h in (g.pins["M"], hole(0, 4, 4)):
            self.click(point(h))
        self.assertEqual(g.open_tips, (1,))
        _, tip, handle = list(island_board.probe_badges(g))[1]
        self.assertEqual(tip, point(hole(0, 4, 4)))
        self.assertIsNotNone(handle)
        self.click(handle)
        self.assertEqual(g.moving_tip, 1)
        self.click(point(g.pins["3"]))
        self.assertEqual(g.tips, [g.pins["M"], g.pins["3"]])
        self.assertFalse(g.open_tips)
        self.assertAlmostEqual(g.manual_reading[0], 0)

    def test_meter_face_stays_clear_when_a_probe_or_wire_starts_at_the_edge(self):
        g = self.g
        g.begin(22)
        self.place_wires(22)
        case = island_board.body(g, next(i for i, m in enumerate(g.level.modules) if m.label == "Meter"))
        meter = point(g.pins["M"])
        neighbor = point(hole(0, 10, 4))
        self.assertEqual(neighbor[0], case.left - 1)

        def check_face():
            self.app.draw()
            rendered = pg.image.tobytes(self.surface.subsurface(case), "RGB")
            draw_meter_case(g, case)
            self.assertEqual(rendered, pg.image.tobytes(self.surface.subsurface(case), "RGB"))
            self.assertEqual(island_board.target_at(g, meter)[0], g.pins["M"])

        self.click(neighbor)
        self.assertTrue(g.start)
        check_face()
        self.meter_key(pg.K_ESCAPE)
        self.meter_key(pg.K_m)
        self.click(meter)
        self.click(neighbor)
        self.assertEqual(g.tips, [g.pins["M"], hole(0, 10, 4)])
        check_face()
        signs = list(island_board.probe_badges(g))
        self.assertIsNotNone(signs[1][2])
        self.assertLess(signs[1][2][0], case.left)
        self.click((653, 642))
        self.assertEqual(g.moving_tip, 1)
        check_face()

    def test_sandbox_move_probe_cancel_and_rapid_right_click_protect_autosave(self):
        """Protect saved state through canceled probe moves and rapid right-clicks."""
        s = self.open_sandbox()
        self.click((800, 109))
        before = s.snapshot(), s.path.read_bytes(), len(s.past)
        original = s.tips.copy()
        self.click((511, 642))
        self.click(block(2).center)
        self.assertIn("insulated", s.tip_warning)
        self.assertEqual(s.moving_tip, 0)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
        self.assertIsNone(s.moving_tip)
        self.assertEqual(s.tips, original)
        self.click((511, 642))
        self.click(point(s.pins["+"]))
        self.assertEqual(s.tips, [s.pins["+"], original[1]])
        self.assertEqual(s.manual_reading, "5.00 V")
        self.click(block(2).center, 3)
        self.press_before_redraw(block(2).center, 3)
        self.assertEqual(s.tips, [])
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
        self.press_before_redraw(block(2).center, 3)
        self.assertIsNone(s.tips)
        self.assertEqual((s.snapshot(), s.path.read_bytes(), len(s.past)), before)

    def test_cross_board_probe_survives_history_only_while_its_board_exists(self):
        """Retain a probe through undo only if its board is still present."""
        s = self.open_sandbox()
        self.click((800, 109))
        original = s.tips.copy()
        self.click((905, 642))
        self.click((53, 642))
        self.assertEqual(s.tips, original)
        self.assertEqual(s.manual_reading, "2.50 V")
        self.click((137, 642))
        self.click((511, 642))
        second = hole(1, 5, 0)
        self.click(point(second))
        self.assertEqual(s.tips, [second, original[1]])
        self.assertIn("Floating", s.manual_reading)
        self.click((53, 642))
        self.assertEqual(s.pages, 1)
        self.assertEqual(s.tips, [])
        self.assertIsNone(s.manual_reading)

    def test_history_updates_lab_meter_without_recording_a_new_observation(self):
        """Refresh the meter on undo without awarding new measurement credit."""
        g = self.g
        g.begin(22)
        self.place_wires(22)
        for pin in ("+", "-"):
            self.click(point(g.pins[pin]))
        self.assertTrue(g.circuit.short)
        self.click((837, 35))
        for pin in ("M", "+"):
            self.click(point(g.pins[pin]))
        self.assertIsNone(g.manual_reading)
        self.click((53, 642))
        self.assertAlmostEqual(g.manual_reading[0], -4)
        self.assertFalse(g.ready)
        self.assertIn("Log reading", measurement_goal(g)[0])
        self.click((653, 642))
        self.assertIn("Cancel move", measurement_goal(g)[0])
        self.click(point(g.pins["+"]))
        self.assertTrue(g.ready)
        self.click((137, 642))
        self.assertIsNone(g.manual_reading)
        self.assertFalse(g.ready)
        self.click((53, 642))
        self.assertTrue(g.ready)

    def test_lab_tip_swap_registers_the_required_polarity(self):
        """Recognize the requested polarity after the tips trade places."""
        g = self.g
        g.begin(22)
        self.place_wires(22)
        self.click((837, 35))
        self.assertEqual(measurement_goal(g)[1], "M")
        self.click(point(hole(0, 2, -2)))
        self.click(point(g.pins["M"]))
        self.assertIn("Swap tips", measurement_goal(g)[0])
        self.assertFalse(g.ready)
        self.click((372, 642))
        self.assertAlmostEqual(g.manual_reading[0], -4)
        self.assertTrue(g.ready)
        self.click((220, 642))
        self.assertEqual(g.tips, [])
        self.assertTrue(g.ready)

    def test_probe_check_keeps_the_wrong_tip_visible_across_boards_and_map_visits(self):
        g = self.g
        g.best = {21: 3}
        g.begin(22)
        self.place_wires(22)
        self.click((837, 35))
        self.click(point(g.pins["M"]))
        self.click((53, 34))
        self.assertEqual(g.mode, "map")
        g.choose(22)
        self.assertEqual(g.tips, [g.pins["M"]])
        self.click((903, 645))
        other = hole(1, 9, 0)
        self.click(point(other))
        self.check_circuit()
        self.assertEqual(g.tips, [g.pins["M"], other])
        self.assertEqual(g.page, 1)
        self.assertIsNone(g.manual_reading)
        self.assertIn("OPEN", g.meter_instruction().text)
        g = self.reopen_island()
        g.begin(22)
        self.assertTrue(g.drafts.restore(g))
        self.assertEqual(g.tips, [g.pins["M"], other])
        self.assertEqual(g.meter_instruction().control, "Move black")
        self.click((653, 642))
        self.assertEqual(g.meter_instruction().control, "<")
        self.click((750, 642))
        self.click(point(g.pins["+"]))
        self.assertTrue(g.ready)
        self.assertAlmostEqual(g.manual_reading[0], -4)

    def test_only_explicit_confirmation_records_a_pair_restored_by_undo(self):
        for n, red, black, pos in ((22, "M", "+", (1095, 678)), (24, "F2", "F1", (548, 109))):
            with self.subTest(n=n):
                g = self.g
                g.begin(n)
                self.place_wires(n)
                for pin in ("+", "-"):
                    self.click(point(g.pins[pin]))
                self.click((837, 35))
                for pin in (red, black):
                    self.click(point(g.pins[pin]))
                self.assertFalse(g.can_log_reading)
                self.click((53, 642))
                self.assertTrue(g.can_log_reading)
                g = self.reopen_island()
                g.begin(n)
                self.assertTrue(g.drafts.restore(g))
                self.assertFalse(g.ready)
                self.assertEqual(g.measured, 0)
                self.assertEqual(g.check_caption, "Log reading")
                self.click(pos)
                self.assertEqual((g.measured, g.hints, g.mode), (1, 0, "play"))
                self.assertTrue(g.ready)
                self.assertEqual(g.check_caption, "Finish level")

    def test_manual_scope_check_freezes_the_sample_under_the_probes(self):
        g = self.g
        g.begin(23)
        self.place_wires(23)
        self.click((1079, 292))  # The lab meter has a held crest.
        self.assertEqual(g.measured, 1)
        self.click((837, 35))
        for pin in ("W", "-"):
            self.click(point(g.pins[pin]))
        g.time = 3
        g.check()
        self.assertEqual((g.mode, g.sample_time), ("flow", 3))
        self.wait_for_check()
        self.assertEqual(g.tips, [g.pins["W"], g.pins["-"]])
        self.assertEqual(g.measured, 1)
        self.assertIn("Return to meter", g.meter_instruction().text)

    def test_sandbox_retry_from_board_or_map_preserves_live_measurements_and_history(self):
        """Preserve readings and undo history when retrying a save from either screen."""
        s = self.open_sandbox()
        self.click((800, 109))
        original = s.path.read_bytes()
        for from_map in (False, True):
            with patch("battery_quest.sandbox.sandbox_save.save", side_effect=PermissionError):
                self.click(sandbox_library.card("r220" if from_map else "r680").center)
                self.click(block(2).center)
                self.assertEqual(s.manual_reading, "3.00 V" if from_map else "1.63 V")
                self.assertTrue(s.unsaved_edits)
                if from_map:
                    self.click((60, 34))
                    self.click((850, 35))
                self.assertEqual(s.path.read_bytes(), original)
            state, history = s.snapshot(), len(s.past)
            retry = (160, 34) if from_map else (832, 748)
            self.app.draw()
            self.assertTrue(any(rect.collidepoint(retry) for rect, _ in s.c.targets))
            self.click(retry)
            self.assertFalse(s.unsaved_edits)
            if not from_map:
                self.assertEqual(s.manual_reading, "1.63 V")
            self.assertEqual((s.snapshot(), len(s.past)), (state, history))
            self.assertNotEqual(s.path.read_bytes(), original)
            original = s.path.read_bytes()
        g = self.reopen_island()
        self.click((990, 34))
        self.assertEqual(g.sandbox.snapshot(), state)

    def test_sandbox_unreadable_build_is_kept_until_a_real_edit(self):
        """Hold an unreadable save until a deliberate change supplies a replacement."""
        path = self.g.path.with_name("sandbox.json")
        damaged = b'{"keys": ["red"],"slots": [\xff'
        path.write_bytes(damaged)
        s = self.open_sandbox()
        self.assertTrue(s.save_error)
        self.assertFalse(s.unsaved_edits)
        self.g.retry_progress()
        self.assertEqual(path.read_bytes(), damaged)
        self.click((495, 35))
        self.click(point(s.pins["+"]))
        self.click(point(s.pins["-"]))
        self.assertEqual(s.manual_reading, "5.00 V")
        self.assertEqual(path.read_bytes(), damaged)
        self.assertFalse(list(path.parent.glob("sandbox-*.bak")))
        self.click((565, 34))
        with patch("battery_quest.sandbox.sandbox_save.backup", side_effect=PermissionError):
            self.click((810, 258))
            self.assertTrue(s.save_error)
            self.assertEqual(path.read_bytes(), damaged)
        self.click_switch(s)
        self.assertFalse(s.save_error)
        self.assertEqual([p.read_bytes() for p in path.parent.glob("sandbox-*.bak")], [damaged])
        self.click_switch(s)
        g = self.reopen_island()
        self.click((990, 34))
        self.assertTrue(g.sandbox.is_lit("A1"))
        self.assertFalse(g.sandbox.save_error)

    def test_sandbox_open_switch_advice_checks_the_closed_path_without_mutating_it(self):
        """Evaluate the hypothetical closed switch without moving the live switch."""
        s = self.open_sandbox()
        for keys, plan, message, marker in (
            ("switch", "", "No flow", None),
            ("switch", "+ S1, S2 -", "short", "S1"),
            ("switch button button", "A S1, S2 B", "two sources", "S1"),
            ("switch button red", "A S1, S2 A1, K1 -", "switch closed and A=1", "A1"),
            ("switch button red", "+ S1, S2 -, A A1, K1 -", "short", "S1"),
            ("switch red", "+ S1, S2 A1, K1 -", "unprotected", "A1"),
            ("switch red r330", "+ S1, S2 R1, T1 K1, A1 -", "reversed", "A1"),
            ("switch red r330", "+ S1 R1, T1 A1, K1 S2 -", "short", "S1"),
            ("switch red r330", "+ S1, S2 R1, T1 A1, K1 -", "Close it", None),
            ("switch button not", "A S1, S2 X1", "Close it", None),
            ("switch button not not", "A X1 X2, O1 S1, S2 O2-", "Close it", None),
            ("switch button not not", "A X1 X2, O1 O2-", "Click A", None),
        ):
            with self.subTest(plan=plan):
                s.replace_board()
                for slot, key in enumerate(keys.split()):
                    self.click(sandbox_library.card(key).center)
                    self.click(block(slot).center)
                self.click_switch(s)
                if plan:
                    for pair in build(s.pins, plan):
                        for h in pair:
                            self.click(point(h))
                before = s.snapshot(), len(s.past), s.path.read_bytes()
                self.click(sandbox_library.RUN.center)
                self.app.advance(10)
                self.app.draw()
                self.assertEqual(s.mode, "play")
                self.assertIn(message, s.message)
                self.assertEqual(bool(marker), s.alert)
                if marker:
                    self.assertEqual(s.indication[0], point(s.pins[marker]))
                self.assertTrue(s.switch_open)
                self.assertEqual((s.snapshot(), len(s.past), s.path.read_bytes()), before)

    def test_sandbox_hidden_led_fault_takes_priority_over_a_different_dim_lamp(self):
        """Prioritize a hidden wiring fault over an unrelated dim indicator."""
        s = self.open_sandbox()
        for slot, key in enumerate(("button", "red", "r330", "r330", "blue")):
            self.click(sandbox_library.card(key).center)
            self.click(block(slot).center)
        for pair in build(s.pins, "+ R1, T1 R2 A2, T2 - K2, A A1, K1 -"):
            for h in pair:
                self.click(point(h))
        self.assertEqual(s.circuit.led_hint.anode, "A2")
        before = s.snapshot(), len(s.past), s.path.read_bytes()
        self.click(sandbox_library.RUN.center)
        self.app.advance(10)
        self.app.draw()
        self.assertTrue(s.alert)
        self.assertIn("A=1", s.message)
        self.assertEqual(s.indication[0], point(s.pins["A1"]))
        self.assertNotIn(sandbox_library.PROBE_WITH_INPUTS, [r for r, _ in s.c.targets])
        s.probe_led(s.circuit.led_hint)
        self.assertIsNone(s.tips)
        self.assertEqual((s.snapshot(), len(s.past), s.path.read_bytes()), before)

    def test_drag_off_board_cancels_without_stealing_the_next_wire(self):
        """Let the next contact start a wire after an off-board drop is canceled."""
        s = self.open_sandbox()
        card = sandbox_library.card("green").center
        slot = block(1).center
        self.click(card)
        self.click(slot)
        for start, end in ((slot, card), (card, point(s.pins["+"]))):
            before = s.snapshot(), len(s.past)
            self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=start, button=1))
            self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=end))
            self.app.draw()
            self.app.event(pg.event.Event(pg.MOUSEBUTTONUP, pos=end, button=1))
            self.assertIsNone(s.moving)
            self.assertIsNone(s.pending)
            self.assertEqual((s.snapshot(), len(s.past)), before)
        for p in ("+", "A1"):
            self.click(point(s.pins[p]))
        self.assertEqual(len(s.wires), 1)
        self.assertEqual(s.slots, [1])

    def test_sandbox_hover_reading_yields_to_replay_status_off_the_board(self):
        """Keep examples quiet and restore real replay feedback after hovering."""
        s = self.open_sandbox()
        self.click((565, 34))
        self.click((810, 331))

        def status(pos):
            """Read the current status line from the rendered sandbox controls."""
            self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
            with patch.object(s.c, "text", wraps=s.c.text) as text:
                self.app.draw()
                return next(call.args[0] for call in text.call_args_list if call.args[1:3] == (32, 685))

        for replay in (False, True):
            if replay:
                self.click(sandbox_library.RUN.center)
                self.app.advance(10)
            self.assertEqual(s.mode, "play")
            message = s.message
            self.assertEqual(bool(message), replay)
            output = status(point(s.pins["O1"]))
            self.assertIn("O1", output)
            self.assertIn("0 Low", output)
            self.assertIn("0.00 V to ground", output)
            self.assertEqual(status((0, 0)), message)
        for j in (0, 1):
            self.click(sandbox_library.button_rect(j).center)
        self.assertIn("5.00 V to ground", status(point(s.pins["O1"])))
        self.assertIn("LED branch ≈ 2.009 V to ground", status(point(s.pins["A1"])))
        for row in (0, 1):
            endpoint = point(hole(0, s.pins["O1"][2], row))
            self.click(endpoint)
        self.assertIn("optional", status(endpoint))
        self.assertIn("5.00 V", status(endpoint))

    def test_sandbox_hover_tracks_divider_changes_and_floating_contacts(self):
        """Refresh the hover reading after changes to a divider or an isolated strip."""
        s = self.open_sandbox()
        self.click((565, 34))
        self.click((810, 404))
        self.assertEqual(s.pin_readout("T1"), "2.50 V to ground")
        self.click(sandbox_library.card("r220").center)
        self.click(block(2).center)
        self.assertEqual(s.pin_readout("T1"), "3.00 V to ground")
        self.click((55, 642))
        self.assertEqual(s.pin_readout("T1"), "2.50 V to ground")
        self.click((220, 642))
        self.assertIn("Floating", s.pin_readout("T1"))

    def shift_click(self, pos):
        """Send the modifier gesture used to latch an input high."""
        with patch("pygame.key.get_mods", return_value=pg.KMOD_LSHIFT):
            self.click(pos)

    def test_shift_click_holds_individual_buttons_through_campaign_trials(self):
        """Hold independent inputs and credit the trials through completed checks."""
        g = self.g
        g.begin(8)  # Two keys
        self.place_wires(8)
        before = g.snapshot()
        x, y = island_board.body(g, 0).center
        left, right = (x - 18, y), (x + 18, y)
        self.shift_click(left)
        self.assertEqual(g.bits, {"A": 1, "B": 0})
        self.assertFalse(g.is_lit("L"))
        self.shift_click(right)
        self.assertTrue(g.is_lit("L"))
        self.assertEqual(g.stage, 0)
        self.check_circuit()
        self.assertEqual(g.stage, 1)
        self.shift_click(right)
        self.assertEqual(g.bits, {"A": 1, "B": 0})
        self.assertFalse(g.ready)
        self.assertFalse(g.is_lit("L"))
        self.assertEqual(g.snapshot(), before)
        self.assertIsNone(g.moving)
        self.click((983, 532))  # The sidebar controls the same held input.
        self.assertEqual(g.bits, {"A": 0, "B": 0})
        self.shift_click(left)
        self.check_circuit()
        self.check_circuit()
        self.assertEqual(g.mode, "win")

    def test_held_button_stays_high_across_clock_ticks(self):
        """Keep a latched signal high through repeated sampling edges."""
        g = self.g
        g.begin(19)  # Blink buoy
        self.place_wires(19)
        cap = island_board.body(g, 0).center
        self.shift_click(cap)
        self.assertEqual(g.bits, {"A": 1, "Q0": 0})
        self.assertEqual(g.stage, 0)
        for state in (1, 0):
            self.click((1141, 532))
            self.assertEqual(g.bits, {"A": 1, "Q0": state})
            self.assertEqual(g.is_lit("L"), bool(state))
        self.shift_click(cap)
        self.click((1141, 532))
        self.assertEqual(g.bits, {"A": 0, "Q0": 0})
        self.assertTrue(g.ready)

    def test_zoomed_button_bank_keeps_drag_and_wiring_gestures(self):
        """Distinguish button gestures from dragging and wiring when zoomed in."""
        g = self.g
        g.begin(9)
        self.place_wires(9)
        x, y = island_board.body(g, 0).center
        g.view.change(3, (x, y))
        for dx, pin in ((36, "C"), (0, "B"), (-36, "A")):
            pos = g.view.screen((x + dx, y))
            self.shift_click(pos)
            self.assertEqual(g.bits[pin], 1)
        self.assertTrue(all(g.bits.values()))
        self.click(g.view.screen((x, y)))
        self.assertEqual(g.moving, 0)
        self.click(g.view.screen((x, y)), 3)
        self.click(g.view.screen(point(g.pins["A"])))
        self.shift_click(g.view.screen((x, y)))
        self.assertEqual(g.start, g.pins["A"])
        self.assertTrue(all(g.bits.values()))

    def test_sandbox_shift_click_keeps_live_probes_and_saves_inputs(self):
        """Retain the measured contacts and persist the held input on disk."""
        s = self.open_sandbox()
        self.click((565, 34))
        self.click((810, 331))  # Two-button AND
        self.click((495, 35))
        for pin in ("O1", "-"):
            self.click(point(s.pins[pin]))
        tips = s.tips.copy()
        for i in (0, 1):
            self.shift_click(island_board.body(s, i).center)
        self.assertEqual(s.bits, {"A": 1, "B": 1})
        self.assertTrue(s.is_lit("A1"))
        self.assertEqual(s.manual_reading, "5.00 V")
        self.click((55, 642))
        self.assertEqual(s.manual_reading, "0.00 V")
        self.assertEqual(s.tips, tips)
        self.click((140, 642))
        self.assertEqual(s.manual_reading, "5.00 V")
        self.click((60, 34))
        g = self.reopen_island()
        self.click((990, 34))
        self.assertTrue(g.sandbox.is_lit("A1"))
        self.shift_click(island_board.body(g.sandbox, 0).center)
        self.assertEqual(g.sandbox.bits, {"A": 0, "B": 1})
        self.assertFalse(g.sandbox.is_lit("A1"))

    def test_sandbox_meter_follows_live_inputs(self):
        """Update voltage readings immediately when the player changes an input."""
        s = self.open_sandbox()
        self.click((565, 34))
        self.click((810, 331))
        self.click((495, 35))
        self.click(point(s.pins["O1"]))
        self.click(point(s.pins["-"]))
        self.assertEqual(s.manual_reading, "0.00 V")
        for index, value in ((0, "0.00 V"), (1, "5.00 V"), (0, "0.00 V")):
            self.click(sandbox_library.button_rect(index).center)
            self.assertEqual(s.manual_reading, value)
        self.click(point(s.pins["A1"]))
        self.click(point(s.pins["-"]))
        self.assertIn("LED branch", s.manual_reading)

    def test_sandbox_table_samples_do_not_edit_until_selected(self):
        """Keep preview rows read-only until the player chooses one."""
        s = self.open_sandbox()
        self.click((565, 34))
        self.click((810, 331))
        self.click((495, 35))
        for pin in ("O1", "-"):
            self.click(point(s.pins[pin]))
        before = s.path.read_bytes()
        self.click(sandbox_library.TRUTH.center)
        self.assertEqual(s.mode, "truth")
        self.assertEqual(
            [(r.inputs, r.lit) for r in s.samples],
            [("00", set()), ("01", set()), ("10", set()), ("11", {"A1"})],
        )
        self.assertEqual(s.path.read_bytes(), before)
        self.click((635, 495))
        self.assertEqual(s.bits, {"A": 1, "B": 1})
        self.assertEqual(s.manual_reading, "5.00 V")
        self.assertTrue(s.is_lit("A1"))
        self.click((50, 642))
        self.assertEqual(s.bits, {"A": 0, "B": 0})
        self.assertFalse(s.is_lit("A1"))
        for key, slot in (
            ("button", 2),
            ("button", 5),
            ("nor", 7),
            ("green", 8),
            ("and", 9),
            ("not", 10),
            ("red", 11),
        ):
            self.click(sandbox_library.card(key).center)
            self.click(block(slot).center)
        self.click(sandbox_library.TRUTH.center)
        self.assertEqual(len(s.samples), 16)
        self.click((1058, 713))
        self.assertEqual(s.output_page, 1)
        self.click((635, 653))
        self.assertEqual(s.bits, dict.fromkeys("ABCD", 1))
        self.click(point(s.pins["+"]))
        self.click(point(s.pins["-"]))
        self.click(sandbox_library.TRUTH.center)
        self.assertEqual(s.mode, "play")
        self.assertIn("Short", s.message)

    def test_sandbox_truth_table_sweeps_the_placed_switch(self):
        """Show both switch positions and apply one as an undoable board action."""
        s = self.open_sandbox()
        s.replace_board("Lamp and switch")
        before = s.snapshot()
        self.click(sandbox_library.TRUTH.center)
        self.assertEqual((s.mode, s.truth_inputs), ("truth", ("SW",)))
        self.assertEqual([(row.inputs, row.lit) for row in s.samples], [("0", set()), ("1", {"A1"})])
        self.assertEqual(s.snapshot(), before)

        self.click((635, 405))
        self.assertTrue(s.switch_open)
        self.assertFalse(s.is_lit("A1"))
        self.click((50, 642))
        self.assertEqual(s.snapshot(), before)

        for slot in (0, 6, 8, 11):
            self.click(sandbox_library.card("button").center)
            self.click(block(slot).center)
        self.click(sandbox_library.TRUTH.center)
        self.assertEqual(s.truth_inputs, ("A", "B", "C", "D", "SW"))
        self.assertEqual(len(s.samples), 32)
        self.click((774, 713))
        self.assertEqual(s.row_page, 1)
        self.click((635, 653))
        self.assertEqual(s.bits, dict.fromkeys("ABCD", 1))
        self.assertFalse(s.switch_open)

    def test_sandbox_every_library_card_and_reduced_motion(self):
        """Draw each library item with motion effects disabled."""
        s = self.open_sandbox()
        self.click((565, 34))
        self.click((810, 258))
        self.g.c.reduced_motion = True
        self.click(sandbox_library.RUN.center)
        self.app.draw()
        self.assertTrue(s.is_lit("A1"))
        self.app.advance(1)
        self.assertEqual(s.mode, "flow")
        self.app.advance(3.05)
        self.assertEqual(s.mode, "play")
        self.click((855, 35))
        self.click((630, 450))
        for slot, key in enumerate(sandbox_library.CATALOG):
            if slot == 12:
                self.click((900, 641))
            self.click(sandbox_library.card(key).center)
            self.assertEqual(s.pending, key)
            self.click(block(slot).center)
            self.assertEqual(s.keys[-1], key)
        self.app.draw()
        self.assertEqual(s.pages, 2)
        self.click(sandbox_library.card("switch").center)
        self.assertIsNone(s.pending)
        self.click(sandbox_library.RUN.center)
        self.assertTrue(s.alert)
        self.assertIsNotNone(s.indication)

    def test_autosave_multiple_stops_and_replay(self):
        """Recover separate drafts after visiting multiple levels and replaying one."""
        g = self.g
        g.path.write_text('{"0":0,"1":3}')
        g = self.reopen_island()
        self.click_stop(1)
        self.place_wires(1)
        self.click((1080, 485))
        self.dismiss_hint()
        first = g.snapshot()
        self.click((57, 37))
        self.click_stop(2)
        self.skip_intro()
        self.click((1171, 44))
        self.click((906, 640))
        g.pick_color("Violet")
        self.click(point(hole(1, 1, 3)))
        self.click((754, 640))
        self.click(point(hole(0, 5, 2)))
        second = g.snapshot()
        self.assertIn("Violet", g.wires.values())
        # Close the window directly without first returning to the map.
        g = self.reopen_island()
        self.assertEqual(g.focus, 2)
        self.click_stop(2)
        self.assertEqual(g.snapshot(), second)
        self.assertEqual(g.past, [])
        self.click((57, 37))
        self.click_stop(1)
        self.assertEqual(g.snapshot(), first)
        self.assertEqual(g.rating, 2)
        self.assertIn("loop is closed", g.speech())
        self.check_circuit()
        self.assertEqual(g.mode, "win")
        g = self.reopen_island()
        self.assertEqual(g.best, {0: 0, 1: 3})
        self.assertEqual(set(g.drafts.boards), {2})
        self.click_stop(1)
        self.assertEqual(g.snapshot(), first)
        self.assertEqual(g.hints, 1)
        self.assertEqual(set(g.drafts.completed), {1})

    def test_undo_extra_wire_keeps_finished_experiments_and_live_inputs(self):
        """Keep valid trial credit and switch settings when undoing redundant wiring."""
        g = self.g
        for i in (3, 8, 20, 23):
            with self.subTest(level=i):
                g.begin(i)
                self.place_wires(i)
                for row in range(2):
                    self.click(point(hole(0, 0, row)))
                for _ in g.probes[1:]:
                    self.click((1101, 603))
                self.demonstrate()
                if g.mode == "play":
                    self.check_circuit()
                self.assertEqual(g.mode, "confirm")
                self.click((480, 503))
                before = g.bits.copy(), g.switch_open, g.stage, g.measured, g.probe_index
                for x in (52, 139, 52):
                    self.click((x, 641))
                    self.assertEqual((g.bits, g.switch_open, g.stage, g.measured, g.probe_index), before)
                    self.assertTrue(g.ready)
                self.check_circuit()
                self.assertEqual((g.mode, g.rating), ("win", 3))

    def test_experiment_credit_requires_the_same_valid_connections(self):
        """Invalidate experiment credit when the underlying circuit changes."""
        g = self.g
        g.begin(8)
        self.place_wires(8)
        self.demonstrate(through=1)
        g.hints = 1
        for pin in ("+", "-"):
            self.click(point(g.pins[pin]))
        self.assertTrue(g.circuit.short)
        self.assertFalse(g.ready)
        self.assertEqual(g.stage, 0)
        self.click((52, 641))
        self.assertEqual(g.stage, 1)
        self.assertFalse(g.ready)
        self.assertEqual(g.hints, 1)
        g.wires = dict.fromkeys(build(g.pins, "A P2, B P1, P L, K R1, R2 -"), "Auto")
        g.update()
        self.assertFalse(g.circuit.error)
        self.assertEqual(g.stage, 0)
        g.begin(8)
        self.place_wires(8)
        self.assertEqual(g.stage, 0)

    def test_preselected_input_needs_an_observation_and_tick_needs_a_clock_edge(self):
        """Require observation of a preset value and a real clock transition."""
        g = self.g
        for i in (3, 8, 45):
            g.begin(i)
            self.click((1171, 44))
            if i == 3:
                self.click_switch(g)
            else:
                self.click((985, 530))
                if i == 8:
                    self.click((1061, 530))
            self.place_wires(i)
            self.assertEqual(g.stage, 0)
            self.check_circuit()
            if i == 45:
                self.assertEqual(g.stage, 0)
                self.click((1140, 530))
                self.assertEqual(g.bits["Q0"], 1)
            self.assertEqual(g.stage, 1)

    def test_echo_step_rebuilds_a_lost_bit_without_advancing_the_checklist(self):
        g = self.g
        g.begin(44)
        self.place_wires(44)
        a, b, tick = (989, 532), (1065, 532), (1144, 532)
        for pos in (a, tick, a, tick):
            self.click(pos)
        self.assertEqual((g.stage, g.live.inputs), (1, "0010"))
        self.assertEqual(task_list(g)[0][2], "Restore L0")
        self.assertEqual(g.trial[0], "10--")
        self.click(a)
        self.click(tick)
        self.assertEqual((g.stage, g.live.inputs), (1, "1001"))
        self.assertEqual(g.trial[0], "1110")
        self.click(b)
        self.click(tick)
        self.assertEqual((g.stage, g.live.inputs), (2, "1110"))
        self.click(b)
        self.click(tick)
        self.assertIn("twice", g.trial[1])
        self.click(a)
        self.click(tick)
        self.assertEqual(g.stage, 2)
        self.click(tick)
        self.assertTrue(g.ready)

    def test_tick_reports_missing_upstream_signal_without_overwriting_memory(self):
        """Explain an undriven input without corrupting the previous stored bit."""
        g = self.g
        for i, missing in ((18, "N1"), (19, "X1"), (20, "V")):
            g.begin(i)
            self.place_wires(i)
            self.click((985, 530))
            self.click((1140, 530))
            before = g.bits.copy()
            g.remove(next(w for w in g.wires if g.pins[missing] in w))
            self.click((1140, 530))
            self.assertEqual(g.bits, before)
            self.assertEqual(g.message, g.circuit.error)
            self.assertEqual(g.indication[0], point(g.pins[missing]))

    def test_autosave_trials_and_readings(self):
        """Resume with completed trials and recorded measurements intact."""
        g = self.g
        g.best = {i: 3 if i else 0 for i in range(len(ALL_LEVELS))}
        g.path.write_text(json.dumps(g.best))
        for i in (3, 8, 20, 22, 23, 25, 26, 37, 41, 43, 45):
            with self.subTest(level=i):
                g.begin(i)
                self.place_wires(i)
                for _ in g.probes[1:]:
                    self.click((1101, 603))
                pending = bool(g.trials and "Q0" not in g.bits)
                self.demonstrate(through=len(g.trials) - 1 if pending else None)
                g.show_map()
                expected = g.bits, g.switch_open, g.stage, g.measured, g.probe_index
                g = self.reopen_island()
                self.assertEqual(g.focus, i)
                self.click_stop(i)
                self.assertEqual((g.bits, g.switch_open, g.stage, g.measured, g.probe_index), expected)
                self.assertEqual(g.ready, not pending)
                if pending:
                    self.demonstrate()
                self.check_circuit()
                self.assertEqual(g.mode, "win")

    def test_bad_draft_does_not_destroy_other_boards_or_unlock_stops(self):
        """Quarantine a malformed draft without affecting other saves or access."""
        g = self.g
        g.begin(0)
        self.place_wires(0)
        data = json.loads(g.drafts.path.read_text())
        data["1"] = data["0"]
        data["2"] = {"pages": 8}
        g.drafts.path.write_text(json.dumps(data))
        g = self.reopen_island()
        self.click_stop(1)
        self.assertEqual(g.mode, "map")
        self.click_stop(0)
        self.assertTrue(g.ready)
        self.assertFalse(g.path.exists())
        data["0"]["wires"][0][0][1] = 500
        g.drafts.path.write_text(json.dumps(data))
        g = self.reopen_island()
        self.click_stop(0)
        self.assertEqual(g.mode, "story")
        self.assertTrue(g.installing)

    def test_sandbox_destination_numbers_follow_the_jumper_without_editing(self):
        """Follow a jumper's destination label without editing the circuit."""
        s = self.open_sandbox()
        self.click(sandbox_library.card("r330").center)
        self.click(block(1).center)
        self.click((905, 642))
        self.click(sandbox_library.card("red").center)
        self.click(block(21).center)
        self.click(point(s.pins["A1"]))
        self.click((753, 642))
        self.click(point(s.pins["T1"]))
        wire = next(iter(s.wires))
        before = s.wires.copy(), len(s.past)
        for page in (0, 1):
            badge = island_board.paths(s)[wire][-1]
            self.assertIsNone(island_board.part_at(s, badge))
            self.assertEqual(island_board.target_at(s, badge), (None, wire))
            self.click(badge)
            self.assertEqual((s.page, s.selected, s.start), (1 - page, wire, None))
        mods = pg.key.get_mods()
        try:
            pg.key.set_mods(pg.KMOD_SHIFT)
            self.click(island_board.paths(s)[wire][-1])
            self.assertEqual((s.page, s.selected), (0, wire))
        finally:
            pg.key.set_mods(mods)
        self.assertEqual((s.wires, len(s.past)), before)

    def test_multiple_boards_wire_colors_and_undo(self):
        """Exercise wire color and undo history across separate boards."""
        g = self.g
        g.begin(1)
        g.place_all()
        self.click(block(1).center)
        self.click((906, 640))
        self.click(block(12).center)
        self.assertEqual(g.pins["A"][1], 1)
        self.click((499, 641))
        for pin, rail in (("A", "+"), ("K", "R1")):
            self.click(point(g.pins[pin]))
            self.click((754, 642))
            self.click(point(g.pins[rail]))
            self.click((863, 642))
        self.click((754, 642))
        self.click(point(g.pins["R2"]))
        self.click(point(g.pins["-"]))
        self.click((863, 642))
        self.assertFalse(g.circuit.error)
        self.assertEqual(g.rating, 3)
        self.assertEqual(list(g.wires.values()), ["Orange"] * 3)
        w = next(iter(g.wires))
        end = island_board.paths(g)[w][-1]
        self.click(end)
        self.assertEqual((g.page, g.selected), (0, w))
        self.click(island_board.paths(g)[w][-1])
        self.assertEqual((g.page, g.selected), (1, w))
        self.click(end, 3)
        self.assertTrue(g.circuit.error)
        self.click((52, 641))
        self.assertFalse(g.circuit.error)
        self.click((132, 641))
        self.assertTrue(g.circuit.error)

    def test_start_from_lamp_and_recolor_at_endpoint(self):
        """Begin at the lamp and target an existing endpoint for recoloring."""
        g = self.g
        self.click_stop(0)
        self.skip_intro()
        g.place_all()
        lamp = point(g.pins["A"])
        self.click(lamp)
        self.assertEqual(g.start, g.pins["A"])
        self.assertIn("Try R2", g.dock.next_step().action)
        self.assertIn("Esc lets go", g.speech())
        self.click(block(1).center)
        self.assertIn("part body", g.message)
        for pin in ("R2", "+", "R1", "K", "-"):
            self.click(point(g.pins[pin]))
        self.assertFalse(g.circuit.error)
        self.assert_dock_step(6)  # Wiring directly can bypass the practice steps.
        wire = next(iter(g.wires))
        previous = pg.key.get_mods()
        try:
            pg.key.set_mods(pg.KMOD_SHIFT)
            self.click(lamp)
        finally:
            pg.key.set_mods(previous)
        self.assertEqual(g.selected, wire)
        self.click((499, 641))
        self.assertEqual(g.wires[wire], "Orange")
        self.click((52, 641))
        self.assertEqual(g.wires[wire], "Auto")
        self.assertFalse(g.circuit.error)
        self.check_circuit()
        self.finish_spare_lantern()
        self.assertEqual(g.mode, "win")

    def finish_counting_primer(self):
        """Count to three, then show two crates by switching on the twos lamp."""
        for _ in range(4):
            self.click(LESSON_NEXT.center)
        self.click(TWOS_BIT.center)
        self.click(LESSON_NEXT.center)
        self.click(LESSON_NEXT.center)

    def test_cargo_guide_teaches_binary_before_showing_the_half_adder(self):
        """Require a checked place-value answer before moving from the primer to the gates."""
        g = self.g
        g.best.update(dict.fromkeys(STORY[:STORY.index(CARGO_COUNT)], 3))
        g.choose(CARGO_COUNT)
        self.assertEqual(g.mode, "story")
        self.click((1156, 50))
        self.assertEqual(g.mode, "lesson")
        demo = g.example
        before = g.snapshot(), g.bits.copy(), g.best.copy(), g.rating
        counting = demo.counting

        self.assertTrue(demo.counting_active)
        for count in range(4):
            self.assertEqual(counting.page, count)
            self.click(LESSON_NEXT.center)
        self.assertTrue(counting.practicing)
        self.click(LESSON_BACK.center)
        self.assertEqual(counting.page, 3)
        self.click(LESSON_NEXT.center)

        self.click(ONES_BIT.center)
        self.click(LESSON_NEXT.center)
        self.assertIn("01 shows 1 crate", counting.prompt)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN, mod=0))
        self.assertTrue(demo.counting_active)
        self.click(ONES_BIT.center)
        self.click(TWOS_BIT.center)
        self.assertFalse(counting.checked)
        self.click(LESSON_NEXT.center)
        self.assertTrue(counting.solved)
        self.assertTrue(demo.counting_active)

        self.click(LESSON_NEXT.center)
        self.assertFalse(demo.counting_active)
        self.assertEqual(demo.step, 0)
        self.click(LESSON_BACK.center)
        self.assertTrue(demo.counting_active)
        self.assertTrue(counting.solved)
        self.assertEqual(before, (g.snapshot(), g.bits, g.best, g.rating))

    def test_boot_camp_keeps_nano_power_on_when_a_changes(self):
        """Separate the board supply from the button voltage in the guide."""
        g = self.g
        g.begin(BOOT_CAMP)
        before = g.snapshot(), g.bits.copy()
        self.click((688, 36))
        self.assertEqual(g.mode, "lesson")
        demo = g.example

        self.assertFalse(demo.powered)
        self.assertIsNone(demo.result["L"])
        self.click((651, 409))
        self.assertEqual(demo.bits["A"], 0)
        self.click(NANO_SUPPLY.center)
        self.assertTrue(demo.powered)
        self.assertEqual((demo.bits["A"], demo.result["L"]), (0, 0))

        self.click(LESSON_NEXT.center)
        self.click((651, 409))
        self.assertTrue(demo.powered)
        self.assertEqual((demo.bits["A"], demo.result["L"]), (1, 1))
        self.click(LESSON_NEXT.center)
        self.click((651, 409))
        self.assertTrue(demo.powered)
        self.assertEqual((demo.bits["A"], demo.result["L"]), (0, 0))
        self.assertEqual(before, (g.snapshot(), g.bits))

    def test_led_practice_compares_both_sides_and_stops_at_a_gap(self):
        """A complete practice loop never powers the player's lamp or edits their wires."""
        g = self.g
        g.begin(7)
        self.place_wires(7, alternate=True)
        before = g.snapshot(), g.bits.copy(), len(g.past), g.hints
        self.click((837, 35))
        self.click((250, 292))  # Red LED
        self.assertEqual(g.sheet_module.pins, ("L", "K"))

        def reading():
            with patch.object(island_polarity, "center", wraps=island_polarity.center) as label, \
                    patch.object(island_polarity, "pulse", wraps=island_polarity.pulse) as flow:
                self.app.draw()
                words = [str(call.args[1]) for call in label.call_args_list]
                self.assertIn("L", words)
                self.assertIn("K", words)
                return next(text for text in words if text.endswith(" mA")), flow.called

        self.assertEqual(reading(), ("9.4 mA", True))
        self.click((279, 466))  # Move the physical resistor to the other side.
        self.assertFalse(g.pin_enabled)
        self.assertEqual(reading(), ("9.4 mA", True))
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_SPACE, mod=0))
        self.assertEqual(reading(), ("0.0 mA", False))
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_r, mod=0))
        self.assertTrue(g.pin_enabled)
        self.assertEqual(reading(), ("0.0 mA", False))
        self.click((198, 466))
        self.assertEqual(reading(), ("9.4 mA", True))
        self.click((1100, 64))
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.snapshot(), g.bits, len(g.past), g.hints), before)
        self.assertFalse(g.circuit.error)

    def test_numbered_lamp_practice_reduced_motion_and_part_changes(self):
        """Red and green LEDs use their own pins and voltage drops, with static arrows."""
        g = self.g
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        self.app.advance(.5)  # Finish click feedback from choosing Campaign in setUp.
        g.begin(20)
        g.teach()
        before = g.example.bits.copy()
        for module in (m for m in g.level.modules if m.led):
            g.datasheet(module)
            with patch.object(island_polarity, "center", wraps=island_polarity.center) as label:
                self.app.draw()
                words = [call.args[1] for call in label.call_args_list]
                for pin in module.pins:
                    self.assertIn(pin, words)
                self.assertIn("9.1 mA" if module.pins[0] == "L1" else "9.4 mA", words)
            region = self.surface.subsurface((98, 533, 614, 158))
            still = pg.image.tobytes(region, "RGB")
            self.app.advance(.4)
            self.app.draw()
            self.assertTrue(pg.image.tobytes(region, "RGB") == still)
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_SPACE, mod=0, repeat=True))
            self.assertEqual(g.pin_setting, 0)
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_SPACE, mod=0))
            self.assertEqual(g.pin_setting, 1)
            self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
            self.assertEqual((g.mode, g.example.bits), ("lesson", before))

    def test_every_lesson_and_reference_is_free(self):
        """Keep lessons and reference material available without spending stars."""
        self.assertEqual(len(TOPICS), len(LESSONS))
        g = self.g
        for n in STORY:
            level = ALL_LEVELS[n]
            with self.subTest(level=n):
                g.begin(n)
                self.click((688, 36))
                if difficulty(n) == "Super hard":
                    self.assertEqual(g.mode, "brief")
                    self.click((953, 592))
                    self.assertEqual(g.mode, "play")
                    g.teach()
                self.assertEqual(g.mode, "lesson")
                if level.inputs:
                    for m in level.modules:
                        _, incoming, outgoing, _ = pin_row(m)
                        names = (incoming + " " + outgoing).replace("–", "").split()
                        self.assertCountEqual(names, m.terminals)
                        pins = trainer_pins(m)
                        self.assertCountEqual([p.board for p in pins], m.terminals)
                        self.assertEqual([p.number for p in pins], list(range(1, len(pins) + 1)))
                    self.click((665, 645))
                    self.assertEqual(g.mode, "sheet")
                    if g.focused_practice_available:
                        self.assertTrue(g.sheet_practice)
                        self.click(island_sheet.FULL_REFERENCE.center)
                        self.assertFalse(g.sheet_practice)
                    if n == 14:
                        # The selector key is the only lesson sheet. Inspect parts in Wiring.
                        self.assertEqual(g.sheet_return, "lesson")
                        self.click((1100, 64))
                        self.assertEqual(g.mode, "lesson")
                        self.click(LESSON_SKIP.center)
                        self.assertEqual(g.mode, "play")
                        self.click((839, 36))
                        self.assertEqual((g.mode, g.sheet_return), ("sheet", "play"))
                    for i, module in enumerate(level.modules):
                        height = min(32, 288 // (len(level.modules) + 1))
                        self.click((250, 180 + height * (i + 1) + height // 2))
                        self.assertIs(g.sheet_module, module)
                    self.assertEqual(g.mode, "sheet")
                    self.click((1100, 64))
                    if n == 14:
                        self.assertEqual(g.mode, "play")
                        self.click((688, 36))
                    self.assertEqual(g.mode, "lesson")
                    if n == BOOT_CAMP:
                        self.click(NANO_SUPPLY.center)
                    if n == CARGO_COUNT:
                        self.finish_counting_primer()
                    demo = g.example
                    if demo.first_exercise:
                        self.click(LESSON_NEXT.center)
                        self.assertTrue(demo.powered)
                    for step, (target, _) in enumerate(GATE_STEPS[n], 1 + demo.first_exercise):
                        self.click(LESSON_NEXT.center)
                        self.assertEqual(demo.step, step)
                        self.assertEqual("".join(str(demo.bits[pin]) for pin in demo.buttons), target)
                else:
                    self.click(LESSON_NEXT.center)
                    self.assertTrue(g.example.alternate)
                self.click(LESSON_NEXT.center)
                self.assertEqual(g.mode, "play")
                self.assertEqual(g.hints, 0)
                self.assertFalse(g.best or g.wires or any(g.bits.values()))

    def test_combined_gate_practice_and_live_trials_are_independent(self):
        """Isolate the combined-gate demonstration from scored live inputs."""
        g = self.g
        for n in (12, 13, 14):
            with self.subTest(level=n):
                g.c.reduced_motion = n == 13
                g.begin(n)
                self.place_wires(n, alternate=True)
                self.assertFalse(g.circuit.error)
                for stage, (pattern, _) in enumerate(TRIALS[n]):
                    self.click((1090, 605))
                    self.assertEqual(g.mode, "table")
                    top = (784 - (224 + 43 * len(g.circuit.rows))) // 2
                    self.click((600, top + 175 + 43 * int(pattern, 2)))
                    self.assertEqual((g.mode, g.stage), ("table", stage))
                    self.meter_key(pg.K_ESCAPE)
                    self.check_circuit()
                    self.assertEqual(g.stage, stage + 1)
                    if stage:
                        continue
                    self.click((57, 640))
                    self.assertEqual(g.stage, 0)
                    self.click((138, 640))
                    self.assertEqual(g.stage, 1)
                    before = g.snapshot(), g.bits.copy(), g.past.copy(), g.stage, g.rating
                    self.click((686, 36))
                    if n == CARGO_COUNT:
                        self.finish_counting_primer()
                    demo = g.example
                    for target, _ in GATE_STEPS[n]:
                        for j, (pin, bit) in enumerate(zip(demo.bits, target, strict=True)):
                            if int(bit) != demo.bits[pin]:
                                if n == 14:
                                    self.click(route_guide.CONTROLS[pin].center)
                                else:
                                    self.click((653, 409 + (2 * j - len(target) + 1) * 26))
                        self.app.draw()
                        a, b, *other = map(int, target)
                        if n == 13:
                            self.assertEqual((demo.result["L1"], demo.result["L0"]), divmod(a + b, 2))
                        else:
                            expected = (a or b) and not other[0] if n == 12 else (a, b)[other[0]]
                            self.assertEqual(demo.result["L"], expected)
                    self.click((655, 645))
                    self.assertEqual(g.mode, "sheet")
                    self.click((1099, 65))
                    self.app.draw()
                    self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
                    self.assertEqual(g.mode, "play")
                    self.assertEqual(before, (g.snapshot(), g.bits, g.past, g.stage, g.rating))
                if n == 13:
                    self.assertEqual(g.live.actual, "10")
                self.assertTrue(g.ready)
                self.check_circuit()
                if n == 14:
                    self.finish_selector_diagnosis()
                self.assertEqual(g.mode, "win")
                self.assertEqual(g.rating, 3)

    def test_polarity_lesson_names_the_restored_lamp_on_its_second_page(self):
        g = self.g
        g.begin(1)
        self.place_wires(1)
        before = g.snapshot(), g.bits.copy(), g.past[:], g.stage, g.best.copy()
        g.teach()
        opening = TOPICS[1][2]
        demo = g.example
        self.click(pier_practice.ACTION.center)
        self.assertTrue(demo.alternate)
        self.assertEqual(demo.step, 0)
        self.click(pier_practice.ACTION.center)
        self.assertFalse(demo.alternate)
        self.assertEqual(demo.coach(opening), opening)

        self.click(LESSON_NEXT.center)
        self.assertEqual((demo.step, demo.alternate), (1, True))
        self.assertIn("Flip it back", demo.coach(opening))
        self.meter_key(pg.K_SPACE)
        self.assertEqual((demo.step, demo.alternate), (1, False))
        self.assertIn("lamp lights", demo.coach(opening))
        self.assertIn("Go to board", demo.coach(opening))

        self.click(LESSON_BACK.center)
        self.assertEqual((demo.step, demo.alternate), (0, False))
        self.meter_key(pg.K_RETURN)
        self.meter_key(pg.K_SPACE)
        self.assertEqual((demo.step, demo.alternate), (1, False))
        self.assertIn("lamp lights", demo.coach(opening))
        self.click(LESSON_NEXT.center)
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.snapshot(), g.bits, g.past, g.stage, g.best), before)
        g.teach()
        self.assertEqual((g.example.step, g.example.alternate), (0, False))

    def test_passive_lesson_pulses_follow_only_complete_paths(self):
        """Animate closed branches and leave disconnected paths still."""
        g = self.g

        def moving(y):
            """Compare successive pixel samples along a single diagram branch."""
            area = self.surface.subsurface((690, y - 14, 300, 28))
            self.app.draw()
            self.app.advance(0.62)
            self.app.draw()
            before = pg.image.tobytes(area, "RGB")
            self.app.advance(0.44)
            self.app.draw()
            return before != pg.image.tobytes(area, "RGB")

        for n in (1, 3):
            g.begin(n)
            g.teach()
            self.assertTrue(moving(409))
            self.click((679, 519) if n == 1 else (758, 409))  # Reverse the LED or open the switch.
            self.assertFalse(moving(409))
        g.begin(4)
        g.teach()
        self.click((758, 381))
        self.assertFalse(moving(381))
        self.assertTrue(moving(450))
        g.c.reduced_motion = True
        self.assertFalse(moving(450))

    def test_and_lesson_sends_inputs_before_the_output(self):
        """Keep the low traces still and animate the high output after both inputs arrive."""
        g = self.g
        g.begin(8)
        g.teach()
        self.click(LESSON_NEXT.center)
        self.click((650, 383))

        def frame(delay):
            """Advance the lesson and sample the signal animation after a delay."""
            self.app.advance(delay)
            self.app.draw()
            return tuple(
                pg.image.tobytes(self.surface.subsurface(rect), "RGB")
                for rect in ((710, 369, 74, 28), (710, 421, 74, 28), (905, 395, 54, 28))
            )

        a, b, output = frame(0.03)
        later_a, later_b, later_output = frame(0.38)
        self.assertNotEqual(a, later_a)
        self.assertEqual(b, later_b)
        self.assertEqual(output, later_output)
        self.assertEqual(self.surface.get_at((940, 409)), pg.Color(LOW_TRACE))

        self.click((650, 435))
        _, _, output = frame(0.25)
        _, _, later_output = frame(0.40)
        self.assertEqual(self.surface.get_at((940, 409)), pg.Color(YELLOW))
        self.assertEqual(output, later_output)
        self.assertNotEqual(output, frame(1.2)[2])

    def test_and_lesson_and_sheet_preserve_a_partial_build(self):
        """Restore a half-finished jumper after practicing AND and reading its sheet."""
        g = self.g
        g.begin(8)
        g.place_all()
        self.click(point(g.pins["B"]))
        self.click(point(g.pins["P2"]))
        self.click(point(g.pins["A"]))
        self.click((687, 36))
        self.click(LESSON_NEXT.center)
        for y, expected in ((383, 0), (435, 1), (383, 0), (435, 0)):
            self.click((650, y))
            self.assertEqual(g.example.result["L"], expected)
        self.click((650, 383))
        self.click((659, 645))
        self.click(LESSON_SKIP.center)  # No click-through.
        self.assertEqual(g.mode, "sheet")
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
        self.assertEqual(g.mode, "lesson")
        self.assertEqual(g.example.bits, {"A": 1, "B": 0})
        self.app.draw()
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))
        self.click((819, 36))
        self.assertEqual(g.mode, "sheet")
        self.click((1100, 64))
        self.assertEqual(g.mode, "play")
        self.assertEqual(g.start, g.pins["A"])
        self.assertEqual(g.bits, {"A": 0, "B": 0})
        self.click(point(g.pins["P1"]))
        self.click(point(g.pins["P"]))
        self.click(point(g.pins["L"]))
        for pin in ("K", "R1", "R2", "-", "+", "PWR", "+", "P+", "-", "P-"):
            self.click(point(g.pins[pin]))
        self.assertFalse(g.circuit.error)
        self.assertEqual(g.rating, 3)

    def test_first_signal_button_requires_a_power_jumper(self):
        """Wire the pictured button by mouse and see the held LED follow its supply."""
        g = self.g
        g.begin(26)
        g.place_all()
        for wire in build(g.pins, BUILDS[26], power_buttons=False):
            for h in wire:
                self.click(point(h))
        face = island_board.body(g, 0).center
        with patch.object(pg.key, "get_mods", return_value=pg.KMOD_SHIFT):
            self.click(face)
        self.assertEqual(g.bits["A"], 1)
        self.assertFalse(g.is_lit("L"))
        self.check_circuit()
        self.assertIn("Connect PWR", g.message)
        self.assertEqual(g.indication[0], point(g.pins["PWR"]))
        self.assertIn("Start a wire at PWR.", g.indication[2])

        self.click(point(g.pins["PWR"]))
        self.click(point(hole(0, 15, 0)))
        self.check_circuit()
        self.assertIn("Trace the power path for PWR.", g.indication[2])
        g.history()

        for pin in ("+", "PWR"):
            self.click(point(g.pins[pin]))
        self.assertTrue(g.is_lit("L"))
        self.assertFalse(g.circuit.error)
        g.history()
        self.assertEqual(g.bits["A"], 1)
        self.assertFalse(g.is_lit("L"))

    def test_clock_wave_runs_once_per_tick_and_holds_through_the_falling_edge(self):
        """Run a single clock cycle and hold the captured bit on the falling edge."""
        g = self.g
        g.begin(40)
        g.teach()

        def wave():
            """Inspect the rendered waveform at a chosen point in its cycle."""
            self.app.draw()
            return pg.image.tobytes(self.surface.subsurface((741, 492, 127, 49)), "RGB")

        idle = wave()
        self.click((651, 409))
        self.assertEqual(wave(), idle)
        self.assertEqual((g.example.result["D0"], g.example.bits["Q0"]), (1, 0))
        self.click((651, 518))
        rise = wave()
        self.assertNotEqual(rise, idle)
        self.assertEqual(g.example.bits["Q0"], 1)
        self.app.advance(0.68)
        self.assertNotIn(wave(), (rise, idle))
        self.assertEqual(g.example.bits["Q0"], 1)
        self.app.advance(2.0)  # The free-running data markers have looped.
        self.assertEqual(wave(), idle)
        self.click((651, 518))  # Re-sampling the same bit is still a clock event.
        self.assertEqual(wave(), rise)
        self.assertEqual(g.example.bits["Q0"], 1)
        g.c.reduced_motion = True
        self.assertEqual(wave(), idle)
        self.click((651, 409))
        self.click((651, 518))
        self.assertEqual(wave(), idle)
        self.assertEqual(g.example.bits["Q0"], 0)

    def test_clock_highlights_both_chips_only_on_a_valid_sample(self):
        """Highlight both memory chips only when the sample is valid."""
        g = self.g
        g.begin(20)
        g.place_all()
        g.tick()
        self.assertIsNone(g.tick_at)
        self.place_wires(20)
        g.toggle("A")
        self.assertIsNone(g.tick_at)
        g.tick()
        self.app.advance(0.15)
        g.tick()
        self.assertEqual(g.memory_value(g.bits), 2)
        self.assertEqual(g.memory_value(g.next_memory), 3)
        cases = [island_board.body(g, i).inflate(4, 4) for i, part in enumerate(g.level.modules)
                 if part.label == "D flip-flop"]
        self.assertEqual(len(cases), 2)
        def lit_rims():
            # The high pulse starts on the frame opposite the contacts, clear of the digits.
            high = []
            for i, part in enumerate(g.level.modules):
                if part.label == "D flip-flop":
                    body = island_board.body(g, i)
                    above = point(g.pins[part.pins[0]])[1] < body.top
                    y = body.bottom - 1 if above else body.top - 2
                    if g.c.screen.get_at((body.centerx, y)) == pg.Color(YELLOW):
                        high.append(part.pins[1])
            return high

        with patch.object(pg.draw, "rect", wraps=pg.draw.rect) as rect:
            self.app.draw()
            # Each chip highlights its whole case and the storage cell on its own face.
            edges = [call.args for call in rect.call_args_list if call.args[1] == CLOCK_RISE]
            self.assertCountEqual([box for surface, _, box, _ in edges if surface is g.c.screen], cases)
            self.assertEqual(sum(surface is not g.c.screen for surface, *_ in edges), 2)
            self.assertEqual(lit_rims(), ["Q1"])
            rect.reset_mock()
            self.app.advance(0.7)
            self.app.draw()
            self.assertFalse(lit_rims())
            self.assertFalse(any(call.args[1] == CLOCK_RISE for call in rect.call_args_list))
        self.assertEqual(g.memory_value(g.bits), 2)

    def test_demo_clock_uses_both_old_bits(self):
        """Update the two demonstration registers from the same prior state."""
        demo = Example(LESSONS[20])
        demo.toggle("A")
        for state in (1, 2, 3, 0):
            demo.tick()
            self.assertEqual(2 * demo.bits["Q1"] + demo.bits["Q0"], state)
        demo.toggle("B")
        demo.tick()
        self.assertEqual(demo.result, dict.fromkeys(LESSONS[20].outputs, 0))

    def test_memory_lesson_keeps_tick_and_page_navigation_separate(self):
        """Advance the preview clock and pages without changing the board registers."""
        g = self.g
        g.begin(20)
        self.place_wires(20)
        self.click((988, 530))
        self.click((1142, 530))
        self.assertEqual(g.live.actual, "0110")
        self.assertEqual(g.stage, 0)
        before = g.snapshot(), g.bits.copy(), g.past.copy(), g.rating
        g.teach()
        demo = g.example
        self.assertEqual(demo.clock_step, ("A", "Turn A on"))
        self.click((651, 518))  # Holding zero is valid, but this step asks for a count.
        self.assertEqual(demo.step, 0)
        self.click((653, 383))
        self.assertEqual(demo.step, 0)
        self.assertEqual(demo.clock_step, ("Tick", "Press Tick"))
        for step, state in enumerate((1, 2, 3, 0), 1):
            self.assertEqual(g.memory_value(demo.result, "D"), state)
            self.click((651, 518))
            self.assertEqual(g.memory_value(demo.bits), state)
            self.assertEqual(demo.step, step - 1)
            self.click(LESSON_NEXT.center)
            self.assertEqual(demo.step, step)
        self.assertEqual(demo.clock_step, ("B", "Turn B on"))
        self.click((653, 435))
        self.assertEqual(demo.step, 4)
        self.click((651, 518))
        self.assertEqual(demo.step, 4)
        self.click(LESSON_NEXT.center)
        self.assertEqual(demo.step, 5)
        self.assertIsNone(demo.clock_step)
        self.assertEqual(g.memory_value(demo.bits), 0)
        self.click(LESSON_BACK.center)
        self.assertEqual((demo.step, g.memory_value(demo.bits), demo.bits["B"]), (4, 0, 0))
        self.click(LESSON_NEXT.center)
        self.click(LESSON_NEXT.center)
        self.assertEqual(g.mode, "play")
        self.assertEqual(before, (g.snapshot(), g.bits, g.past, g.rating))
        self.assertEqual(g.stage, 0)
        self.assertEqual(g.hints, 0)

    def test_art_for_every_inventory_part(self):
        """Render every inventory part through the same drawing path as gameplay."""
        parts = {part for level in ALL_LEVELS for part in level.modules}
        for part in parts:
            with self.subTest(part=part.label):
                sprite = pixel_part(part)
                self.assertGreater(sprite.get_bounding_rect().width, 9)
                if part.led or part.label in ("Meter", "Closed switch"):
                    self.assertNotEqual(
                        pg.image.tobytes(sprite, "RGBA"), pg.image.tobytes(pixel_part(part, (1,)), "RGBA")
                    )
                if part.label == "Op-amp":
                    for y in (0, sprite.get_height() - 1):
                        row = [bool(sprite.get_at((x, y)).a) for x in range(sprite.get_width())]
                        self.assertEqual(sum(on and not prev for on, prev in zip(row, [False] + row)), 4)

    def test_passive_diagrams_and_switch(self):
        """Unlock the passive diagrams and check that the switch controls the LED."""
        g = self.g
        for i in range(1, 7):
            g.begin(i)
            for _ in range(2):
                self.click((1060, 485))
                self.dismiss_hint()
            self.click((1060, 485))
            self.assertEqual(g.mode, "schematic")
            if i == 3:
                self.click((436, 408))
                self.assertTrue(g.schematic_open)
                self.assertFalse(g.switch_open)
                self.click((436, 395))
                self.assertFalse(g.schematic_open)
            self.click((935, 179))
            self.assertEqual(g.mode, "play")
            self.assertEqual(g.rating, 1)
        g.begin(3)
        self.place_wires(3)
        self.assertTrue(g.is_lit("A"))
        self.click((1100, 550))  # The former switch control is now a status label.
        self.assertTrue(g.is_lit("A"))
        self.click_switch(g)
        self.assertFalse(g.is_lit("A"))
        self.assertEqual(g.stage, 0)
        self.check_circuit()
        self.assertEqual(g.stage, 1)
        self.click_switch(g)
        self.assertTrue(g.is_lit("A"))
        self.assertFalse(g.ready)
        self.check_circuit()
        self.check_circuit()
        self.assertEqual(g.mode, "win")

    def test_switch_release_preserves_zoom_wires_and_canceled_gestures(self):
        """Distinguish a real flip from lost focus, a wire in progress or a drag."""
        g = self.g
        g.begin(3)
        self.place_wires(3)
        pos = island_board.body(g, 0).center
        g.view.change(3, pos)
        pos = g.view.screen(pos)
        self.click(g.view.screen(point(g.pins["S1"])))
        self.click(pos)
        self.assertEqual(g.start, g.pins["S1"])
        self.assertFalse(g.switch_open)
        self.click(pos, 3)
        self.app.draw()
        down = pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=pos)
        up = pg.event.Event(pg.MOUSEBUTTONUP, button=1, pos=pos)
        self.app.event(down)
        self.assertFalse(g.switch_open)
        self.app.event(pg.event.Event(pg.WINDOWFOCUSLOST))
        self.app.event(up)
        self.assertFalse(g.switch_open)
        self.app.event(down)
        self.app.event(
            pg.event.Event(pg.MOUSEMOTION, buttons=(1, 0, 0), rel=(32, 0), pos=(pos[0] + 32, pos[1]))
        )
        self.app.event(up)
        self.assertIsNone(g.moving)
        self.assertFalse(g.switch_open)
        self.app.event(down)
        self.assertFalse(g.switch_open)
        self.app.event(up)
        self.assertTrue(g.switch_open)
        self.assertTrue(g.drafts.boards[3]["switch_open"])
        self.assertEqual(g.stage, 0)
        self.check_circuit()
        self.assertEqual(g.stage, 1)

    def test_sandbox_switch_drag_does_not_flip_and_click_preserves_probes(self):
        """Move a switch by dragging and operate it in place with a voltmeter attached."""
        s = self.open_sandbox()
        self.click((565, 34))
        self.click((810, 258))
        self.click((1101, 666))  # Retired sidebar button.
        self.assertFalse(s.switch_open)
        before = s.snapshot()
        pos = island_board.body(s, 0).center
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=pos))
        self.app.event(pg.event.Event(pg.MOUSEBUTTONUP, button=1, pos=block(8).center))
        self.assertNotEqual(s.slots, before["slots"])
        self.assertFalse(s.switch_open)
        self.assertEqual(s.wires, before["wires"])
        self.click((53, 642))
        self.assertEqual(s.snapshot(), before)
        self.click((495, 35))
        for pin in ("S2", "-"):
            self.click(point(s.pins[pin]))
        tips = s.tips.copy()
        self.assertEqual(s.manual_reading, "5.00 V")
        self.click_switch(s)
        self.assertTrue(s.switch_open)
        self.assertEqual(s.tips, tips)
        self.assertNotEqual(s.manual_reading, "5.00 V")
        self.click((53, 642))
        self.assertFalse(s.switch_open)
        self.assertEqual(s.tips, tips)
        self.assertEqual(s.manual_reading, "5.00 V")

    def test_unplaced_inputs_wait_for_their_buttons_before_accepting_clicks(self):
        """Preview the table without setting signals on buttons still in the tray."""
        g = self.g
        g.begin(8)
        self.assertFalse(g.inputs_placed)
        self.click((983, 532))
        self.assertEqual(g.bits, {"A": 0, "B": 0})

        self.click((1094, 606))
        self.click((600, 500))
        self.assertEqual(g.mode, "table")
        self.assertEqual(g.bits, {"A": 0, "B": 0})
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0))

        self.click((1171, 44))
        self.assertTrue(g.inputs_placed)
        self.click((983, 532))
        self.assertEqual(g.bits, {"A": 1, "B": 0})
        self.click((1094, 606))
        self.click((600, 500))
        self.assertEqual(g.mode, "table")
        self.assertEqual(g.bits, {"A": 1, "B": 1})
        self.assertFalse(g.wires)
        self.assertEqual(g.stage, 0)

        self.meter_key(pg.K_ESCAPE)
        self.click(island_board.body(g, 0).center, 3)
        self.assertFalse(g.inputs_placed)
        self.press_before_redraw((983, 532))
        self.assertEqual(g.bits, {"A": 1, "B": 1})

    def test_trying_a_truth_table_row_is_one_input_change_and_keeps_the_board(self):
        """Apply a truth-table row as one action without disturbing the wiring."""
        g = self.g
        g.begin(8)
        self.place_wires(8)
        original = g.snapshot()
        self.click((1094, 606))
        for y, pattern in ((412, "01"), (456, "10"), (500, "11"), (456, "10")):
            stage = g.stage
            self.click((600, y))
            self.assertEqual((g.mode, g.live.inputs, g.stage), ("table", pattern, stage))
            self.assertEqual(g.is_lit("L"), pattern == "11")
            self.assertEqual(g.hints, 0)
            self.assertEqual(g.snapshot(), original)
            self.assertEqual(g.drafts.boards[8]["bits"], g.bits)
            self.assertNotIn(8, g.best)
            if pattern == "11" or stage:
                with patch("battery_quest.island.island_table.wrap") as text:
                    self.app.draw()
                self.assertIn("choose Check task", text.call_args.args[1])
                self.click((953, 231))
                self.check_circuit()
                self.assertEqual(g.stage, stage + 1)
                self.click((1094, 606))
        self.click((971, 270))  # Run all cases
        self.app.advance(2)
        self.assertEqual(g.tested_cases, 4)
        with patch("battery_quest.island.island_table.wrap") as text:
            self.app.draw()
        self.assertIn("choose Finish level", text.call_args.args[1])
        self.click((953, 231))
        self.check_circuit()
        self.assertEqual(g.best[8], 3)

    def test_live_table_can_reproduce_a_failure_without_passing_the_trial(self):
        """Reproduce a failing input combination without advancing the trial."""
        g = self.g
        g.begin(8)
        self.click((1171, 44))
        for wire in build(g.pins, "A P1 P2, P L, K R1, R2 -"):
            for pin in wire:
                self.click(point(pin))
        self.assertEqual(g.circuit.logic_feedback.tested, "Tested A on (1), B off (0).")
        self.click((1094, 606))
        self.app.draw()
        self.assertEqual(self.surface.get_at((606, 455)), pg.Color("#55607d"))
        self.assertEqual(self.surface.get_at((811, 455)), pg.Color("#fffec2"))
        self.click((654, 456))
        self.assertEqual((g.live.inputs, g.live.target, g.live.actual), ("10", "0", "1"))
        self.assertTrue(g.is_lit("L"))
        self.click((654, 500))
        self.assertEqual((g.mode, g.stage), ("table", 0))
        self.click((953, 231))
        self.check_circuit()
        self.assertFalse(g.best)
        self.assertIn(g.circuit.logic_feedback.tested, g.message)

    def test_memory_table_ticks_the_live_board_and_preserves_state_after_restart(self):
        """Clock the actual circuit and restore its state on the self-directed challenge."""
        g = self.g
        g.begin(20)
        self.place_wires(20, alternate=True)
        original = g.snapshot()
        self.click((1094, 606))
        self.click((521, 75))  # A enables counting, but only Tick can change Q.
        self.assertEqual((g.live.inputs, g.stage), ("1000", 0))
        self.assertEqual(g.next_memory, {"Q1": 0, "Q0": 1})
        self.click((680, 75))
        self.assertEqual((g.live.inputs, g.stage, g.mode), ("1001", 0, "table"))
        self.assertEqual(g.next_memory, {"Q1": 1, "Q0": 0})
        self.assertTrue(g.is_lit("L0"))
        self.assertFalse(g.is_lit("L1"))

        g = self.reopen_island()
        g.begin(20)
        self.assertTrue(g.drafts.restore(g))
        self.assertEqual((g.live.inputs, g.stage), ("1001", 0))
        self.click((1094, 606))
        self.click((680, 75))
        self.assertEqual((g.live.inputs, g.stage), ("1010", 0))
        self.assertFalse(g.is_lit("L0"))
        self.assertTrue(g.is_lit("L1"))
        self.click((594, 75))  # B blocks the count, so the next edge holds 10.
        self.assertTrue(g.ready)
        self.click((680, 75))
        self.assertTrue(g.ready)
        self.assertEqual((g.live.inputs, g.hints, g.snapshot()), ("1110", 0, original))
        self.click((950, 76))
        self.check_circuit()
        self.assertEqual((g.mode, g.best[20]), ("win", 3))

    def test_table_clock_waits_for_every_d_and_uses_actual_miswired_signal(self):
        """Wait for every data input and use the connected signal even if incorrect."""
        g = self.g
        g.begin(20)
        g.place_all()
        g.wires = dict.fromkeys(build(g.pins, "+ D0"), "Auto")
        g.update()
        self.click((1094, 606))
        self.assertIsNone(g.next_memory)
        self.click((680, 75))
        self.assertEqual((g.live.inputs, g.stage), ("0000", 0))
        self.click((950, 76))
        g.connect(g.pins["-"])
        g.connect(g.pins["D1"])
        self.click((1094, 606))
        self.assertEqual(g.live.target, "0000")
        self.assertEqual(g.next_memory, {"Q1": 0, "Q0": 1})
        self.click((680, 75))
        self.assertEqual((g.live.inputs, g.stage), ("0001", 0))
        self.assertFalse(g.ready)

    def test_gate_lesson_uses_its_own_parts_after_the_board_gains_a_gate(self):
        """Reopen the two-gate lesson with an extra gate on the player's board."""
        g = self.g
        g.begin(9)
        original = g.level
        self.click((1010, 373))
        self.click((364, 268 + 53 * list(OPERATIONS).index("NAND")))
        self.click(block(1).center)
        self.assertIsNotNone(g.slots[-1])
        extra = g.level.modules[-1]
        self.assertEqual(extra.op, "NAND")
        board_before = g.snapshot(), g.bits.copy()
        self.click((690, 35))
        self.assertEqual(g.mode, "lesson")
        self.app.draw()
        self.assertIs(g.example.level, original)
        self.click((650, 357))
        self.assertEqual(g.example.bits["A"], 1)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_ESCAPE))
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.snapshot(), g.bits), board_before)
        self.assertIs(g.level.modules[-1], extra)

    def test_gate_lesson_recovers_when_the_player_tries_another_switch_first(self):
        """Let players try inputs out of order and still finish the guided example."""
        g = self.g
        g.begin(8)
        g.teach()
        demo = g.example
        self.click(LESSON_NEXT.center)
        self.click((650, 435))
        self.assertIn("A=1, B=0", demo.coach(""))
        self.assertEqual(demo.next_input, ("A", "Turn A on"))
        self.click((650, 383))
        self.assertEqual(demo.next_input, ("B", "Turn B off"))
        self.click((650, 435))
        self.assertEqual(demo.step, 1)
        self.assertIsNone(demo.next_input)
        self.click(LESSON_NEXT.center)
        self.assertEqual(demo.step, 2)
        self.assertEqual(demo.next_input, ("B", "Turn B on"))
        self.assertEqual((g.bits, g.stage, g.hints), ({"A": 0, "B": 0}, 0, 0))

    def test_clock_and_live_table(self):
        """Exercise clock transitions through the live truth-table controls."""
        g = self.g
        g.begin(20)
        self.place_wires(20)
        self.click((988, 530))
        for state in (1, 2, 3, 0):
            self.click((1142, 530))
            self.assertEqual(g.bits["Q0"] + 2 * g.bits["Q1"], state)
        self.click((1067, 530))
        self.click((1142, 530))
        self.assertEqual(g.live.actual, "0000")
        self.click((1094, 606))
        self.assertEqual(g.mode, "table")
        before = g.bits.copy(), g.stage
        self.click((653, 661))
        self.assertEqual(g.mode, "table")
        self.assertEqual((g.bits, g.stage), before)
        self.click((880, 78))
        self.assertEqual(g.mode, "play")

    def test_editor_recolor_roundtrip_and_auto(self):
        """Restore automatic wire coloring after choosing a manual color."""
        self.click((1199, 34))
        self.click((640, 581))
        self.click((371, 711))
        b = self.app.bench
        a, d = hole(0, 2, 0), hole(0, 12, 4)
        w = normalized_wire(a, d)
        b.choose_pin(a)
        b.choose_pin(d)
        self.assertEqual(b.layout.colors[w], "Orange")
        self.app.edits.select_wire(w)
        self.click((503, 709))
        self.assertEqual(b.layout.colors[w], "Violet")
        self.app.save()
        saved, _, _ = read_board(self.app.save_path)
        self.assertEqual(saved.wiring.colors[w], "Violet")
        self.app.edits.history()
        self.assertEqual(self.app.bench.layout.colors[w], "Orange")
        self.app.edits.history(True)
        self.assertEqual(self.app.bench.layout.colors[w], "Violet")
        self.app.edits.select_wire(w)
        self.click((279, 712))
        self.assertNotIn(w, self.app.bench.layout.colors)
        data = saved.wiring.encoded()
        del data["colors"]
        self.assertEqual(Wiring.decode(data, saved).colors, {})
        saved.wiring.remove_wires([w])
        self.assertNotIn(w, saved.wiring.colors)
