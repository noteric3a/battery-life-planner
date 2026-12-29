"""Test the shared confirmation, travel effect and settings with actual map clicks."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from battery_quest.common.wiring import normalized_wire
from battery_quest.island.island_board import block, card, point
from battery_quest.island.island_entry import CANCEL, DURATION, ENTER
from battery_quest.island.island_monitor import station_data
from battery_quest.island.island_parts import icon_state, ordered_lamps, pixel_part
from battery_quest.island.island_progress import write_progress
from battery_quest.island.island_route import PIER_LABS, ROUTES, STORY, display_number
from battery_quest.island.island_stars import CLOSE, COUNTER, NEXT, PREV, ROWS, TABS
from battery_quest.island.island_travel import CONTINUE, CROSSING_TIME, RETURN_TIME, SKIP, WELCOME_TIME
from battery_quest.island.pier_instruments import station, station_preview
from battery_quest.meter_bay.bench_board import pad
from battery_quest.workbench.preferences import MAP_GEAR
from tests.island import test_campaign as play


class EntryFlow(unittest.TestCase):
    """Exercise the normal app defaults separately from direct-entry gameplay tests."""

    @classmethod
    def setUpClass(cls):
        """Share the full-window Pygame fixture with the rest of the campaign."""
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        """Use a pristine save directory so default settings are tested too."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.launch()

    def launch(self):
        """Reopen the game with the same local preferences and saved work."""
        self.player = play.CampaignChecks()
        self.app = self.player.app = play.Workbench(self.player.surface, self.player.catalog, self.directory)
        self.app.play_island()
        self.g = self.player.g = self.app.campaign
        self.click = self.player.click
        self.click_stop = self.player.select_stop
        self.click_ferry = self.player.click_ferry

    def key(self, key, mod=0):
        """Send a keyboard shortcut to the same handler used during play."""
        self.app.event(play.pg.event.Event(play.pg.KEYDOWN, key=key, mod=mod))

    def test_keyboard_follows_trail_order_and_finds_the_first_playable_stop(self):
        """Locked previews never open a board, even across worlds and in the independent lab route."""
        pg, g = play.pg, self.g
        self.app.settings["entry_animation"] = False
        self.key(pg.K_RIGHT)
        self.assertEqual(g.focus, 1)
        with patch.object(g.c, "game_button", wraps=g.c.game_button) as button:
            self.app.draw()
        shortcut = next(call.args[1] for call in button.call_args_list if call.args[0] == (970, 691, 287, 44))
        self.assertEqual(shortcut, "Find tutorial")
        self.click((1113, 713))
        self.assertEqual(g.focus, 0)
        self.assertIsNone(g.entry)
        self.key(pg.K_RIGHT)
        self.key(pg.K_RETURN)
        self.assertEqual(g.focus, 0)
        self.assertIsNone(g.entry)
        self.key(pg.K_KP_ENTER)
        self.assertEqual((g.entry.label, g.entry.verb, g.entry.progress), ("Tutorial", "Play", ""))
        self.key(pg.K_TAB)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.world, g.focus), (0, 0))
        self.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.assertEqual((g.world, g.focus), (4, ROUTES[4][0]))
        self.key(pg.K_RETURN)
        self.assertEqual((g.world, g.focus), (0, 0))
        self.key(pg.K_TAB)
        self.key(pg.K_RIGHT)
        self.assertEqual((g.world, g.focus), (1, ROUTES[1][1]))
        self.key(pg.K_LEFT)
        self.key(pg.K_LEFT)
        self.assertEqual(g.focus, ROUTES[1][0])
        self.key(pg.K_TAB)
        self.key(pg.K_TAB)
        self.key(pg.K_RIGHT)
        self.assertEqual((g.world, g.bay.focus), (3, 2))
        self.key(pg.K_RETURN)
        self.assertEqual(g.bay.focus, 1)
        self.assertIsNone(g.entry)
        self.key(pg.K_RETURN)
        self.assertEqual(g.entry.label, "Level 1")
        self.assertLess(g.entry.icons[0][0].get_height(), 81)
        self.key(pg.K_ESCAPE)
        self.assertFalse(g.drafts.boards or g.bay.drafts.entries)

    def test_star_book_only_previews_open_stops_and_keeps_the_map_underneath(self):
        g, pg = self.g, play.pg
        self.key(pg.K_s, pg.KMOD_CTRL)
        self.assertIsNone(g.star_book)
        self.click(COUNTER.center)
        book = g.star_book
        self.assertEqual((book.stops, book.cleared), ([0], [0, 0, 0]))
        self.click(MAP_GEAR.center)
        self.assertFalse(self.app.settings_open)
        self.click(TABS[1].center)
        self.key(pg.K_RETURN)
        self.assertFalse(book.stops or g.entry)
        self.key(pg.K_TAB)
        self.assertEqual(book.stops, [1])
        self.click(ROWS[0].center)
        self.assertEqual((g.entry.world, g.entry.label), (3, "Level 1"))
        self.key(pg.K_ESCAPE)
        self.assertIs(g.star_book, book)
        self.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.assertEqual(book.route, 1)
        self.key(pg.K_LEFT)
        self.key(pg.K_KP_ENTER)
        self.assertEqual(g.entry.label, "Tutorial")
        self.click(CANCEL.center)
        self.key(pg.K_s)
        self.assertIsNone(g.star_book)
        self.assertEqual((g.world, g.focus, g.mode), (0, 0, "map"))
        self.assertFalse(g.drafts.boards or g.bay.drafts.entries)

    def test_star_book_finds_new_stops_then_partial_wins_and_keeps_the_page_on_cancel(self):
        g, pg = self.g, play.pg
        g.best = {i: 3 if i else 0 for i in (*STORY[:41], *PIER_LABS[:4])}
        g.best.update({7: 2.5, 26: 1.5, 21: 2})
        g.visit(4, stop=46)
        offset = g.map_view.offset
        self.key(pg.K_s)
        book = g.star_book
        self.assertEqual(book.stops[:3], [46, 26, 7])
        self.assertEqual(book.cleared, [40, 4, 0])
        self.assertEqual(book.totals[0][2], 118)
        self.click(ROWS[2].center)
        self.assertEqual((g.entry.label, g.entry.title), ("Level 8", "Night watch"))
        self.assertIn("2.5 / 3", g.entry.held)
        self.assertIn("fewer wires", g.entry.held)
        self.key(pg.K_ESCAPE)
        self.click(NEXT.center)
        self.assertEqual(book.index, len(ROWS))
        self.key(pg.K_DOWN)
        self.key(pg.K_RETURN)
        self.key(pg.K_ESCAPE)
        self.assertEqual(book.index, len(ROWS) + 1)
        self.click(PREV.center)
        self.assertEqual(book.index, 0)
        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=-1))
        self.assertEqual(book.index, len(ROWS))
        self.key(pg.K_END)
        self.assertEqual(book.index, 40)
        self.key(pg.K_HOME)
        self.assertEqual(book.index, 0)
        self.key(pg.K_RIGHT)
        self.assertEqual(book.stops[:2], [25, 21])
        self.click(CLOSE.center)
        self.assertEqual((g.world, g.focus, g.map_view.offset), (4, 46, offset))

    def test_trophy_links_do_not_confuse_the_two_sets_of_labs(self):
        g, pg = self.g, play.pg
        g.best = {i: 3 if i else 0 for i in (*STORY, *PIER_LABS)}
        g.best[21] = 1.5
        g.bay.best = dict.fromkeys(range(1, 21), 3)
        g.bay.best[1] = 2
        g.visit(4)
        for y, world, label in ((498, 0, "Pier bonus level 1"), (532, 3, "Level 1")):
            self.click((1100, y))
            self.assertEqual(g.star_book.cleared, [45, 5, 20])
            self.key(pg.K_RETURN)
            self.assertEqual((g.entry.world, g.entry.label), (world, label))
            self.key(pg.K_ESCAPE)
            self.key(pg.K_ESCAPE)
        self.click((1100, 464))
        self.assertEqual(g.star_book.stops, list(STORY[1:]))
        self.key(pg.K_END)
        self.key(pg.K_RETURN)
        self.assertEqual(g.entry.title, "Aurora launch")
        self.key(pg.K_RETURN)
        self.assertIsNone(g.star_book)

    def test_star_book_can_reopen_a_paid_attempt_then_confirm_a_fresh_try(self):
        g, pg = self.g, play.pg
        self.app.settings.update(entry_animation=False, confirm_entry=False)
        g.best = {0: 0}
        g.begin(1)
        self.player.place_wires(1)
        g.hints = g.shown_hint = 1
        self.player.check_circuit()
        wires = g.wires.copy()
        g.show_map()
        self.key(pg.K_s)
        self.key(pg.K_DOWN)  # Level 2 is now open. The second row is the win.
        self.key(pg.K_RETURN)
        self.assertIn("hint cost", g.entry.goal)
        self.key(pg.K_r, pg.KMOD_CTRL)
        self.assertEqual(g.entry.verb, "Replay")
        self.key(pg.K_r)
        self.assertEqual(g.entry.verb, "Restart")
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.star_book.index, 1)
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.assertIsNone(g.star_book)
        self.assertEqual((g.mode, g.hints, g.wires), ("play", 1, wires))
        g.show_map()
        self.key(pg.K_s)
        self.click(ROWS[1].center)
        self.key(pg.K_r)
        self.key(pg.K_RETURN)
        self.assertEqual((g.mode, g.hints, g.wires, g.best[1]), ("play", 0, {}, 2))
        self.player.place_wires(1)
        self.player.check_circuit()
        self.assertEqual(g.best[1], 3)

    def test_all_meter_objectives_have_distinct_pixel_art_and_a_named_terminal(self):
        g, pg = self.g, play.pg
        g.best = {i: 3 if i else 0 for i in (*STORY, *PIER_LABS)}
        pictures = set()
        for number in (5, 22, 23, 24, 25):
            g.request_entry(number)
            (sprite, pins), = g.entry.icons
            self.assertEqual(pins, "Meter   M")
            self.assertLessEqual(sprite.get_height(), 54)
            pictures.add(pg.image.tobytes(sprite, "RGBA"))
            self.key(pg.K_ESCAPE)
        self.assertEqual(len(pictures), 5)

    def test_green_tab_finds_the_last_edit_even_when_an_older_stop_was_just_opened(self):
        pg, g = play.pg, self.g
        g.best = {i: 3 if i else 0 for i in STORY[:10]}
        self.assertTrue(write_progress(g.path, g.best))
        for number in (7, 8):
            g.begin(number)
            g.place_all()
            g.show_map()
        g.choose(7)
        self.player.place_wires(7)
        wires = g.wires.copy()
        g.show_map()
        g.choose(8)
        self.assertEqual(g.number, 8)
        g.show_map()
        self.launch()
        g = self.g
        self.app.settings["entry_animation"] = False
        self.assertEqual((g.world, g.focus), (1, 7))
        g.visit(0)
        self.key(pg.K_TAB)
        self.assertEqual((g.world, g.focus), (1, 7))
        g.visit(3)
        self.click((532, 59))
        self.assertEqual((g.world, g.focus), (1, 7))
        self.key(pg.K_RETURN)
        self.assertEqual(g.entry.verb, "Resume")
        self.key(pg.K_RETURN)
        self.assertTrue(wires)
        self.assertEqual(g.wires, wires)

    def test_tutorial_resume_points_to_the_part_that_is_still_missing(self):
        pg, g = play.pg, self.g
        self.app.settings["entry_animation"] = False
        g.begin(0)
        self.click(card(g, 0).center)
        self.click(block(1).center)
        self.assertEqual(g.slots, [1, None])
        g.show_map()
        self.key(pg.K_RETURN)
        self.assertEqual(g.entry.verb, "Resume")
        self.assertIn("Parts [F3]", g.entry.goal)
        self.assertIn("lantern", g.entry.goal)
        self.key(pg.K_RETURN)
        self.assertEqual(g.slots, [1, None])
        self.assertEqual(g.dock.next_step().title, "Pick a part")

    def test_first_stop_teaches_two_clicks_without_forcing_the_suggested_route(self):
        pg, g = play.pg, self.g
        self.app.settings.update(entry_animation=False)
        self.click_stop(0)
        self.key(pg.K_RETURN)
        self.assertEqual(g.mode, "story")
        self.key(pg.K_ESCAPE)
        self.app.advance(1)
        self.app.draw()
        self.assertFalse(g.installing or g.wires or g.past)
        self.assertFalse(g.unlocked(1))
        self.assertTrue(g.dock.next_step().action.startswith("1/2  Click a pin or hole"))

        self.click(point(g.pins["+"]))
        self.assertEqual(g.start, g.pins["+"])
        self.assertTrue(g.dock.next_step().action.startswith("2/2  Click a second pin or hole"))
        self.assertFalse(g.wires or g.past)
        self.assertFalse(g.unlocked(1))
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.start)
        self.assertEqual(g.dock.next_step().title, "First wire")
        self.assertTrue(g.dock.next_step().action.startswith("1/2"))

        # Start at the lamp and attach the supply second. This reverses the
        # first two clicks and places the resistor on the return side.
        self.click(point(g.pins["A"]))
        self.click(point(g.pins["+"]))
        first = normalized_wire(g.pins["A"], g.pins["+"])
        self.assertEqual(set(g.wires), {first})
        self.assertEqual(g.dock.next_step().title, "Next wire")
        self.assertEqual(len(g.past), 1)
        self.assertFalse(g.unlocked(1))
        g.show_map()

        self.launch()
        self.app.settings.update(entry_animation=False)
        self.click_stop(0)
        self.key(pg.K_RETURN)
        g = self.g
        self.assertEqual(set(g.wires), {first})
        self.assertEqual(g.dock.next_step().title, "Next wire")
        for pin in ("K", "R2", "R1", "-"):
            self.click(point(g.pins[pin]))
        self.assertTrue(g.ready and g.is_lit("A"))
        self.player.check_circuit()
        self.assertFalse(g.unlocked(1))
        self.player.finish_spare_lantern()
        self.assertTrue(g.unlocked(1))

    def test_resume_of_an_undriven_clock_shows_the_saved_lamps_and_missing_data(self):
        pg, g = play.pg, self.g
        self.app.settings["entry_animation"] = False
        g.best = {i: 3 if i else 0 for i in STORY[:-2]}
        g.begin(49)
        self.player.place_wires(49)
        self.click((1141, 532))
        self.assertEqual(g.live.actual[:2], "01")
        g.remove(next(wire for wire in g.wires if g.pins["D1"] in wire))
        self.assertIsNone(g.next_memory)
        saved = g.bits.copy(), g.wires.copy(), g.stage
        lamps = ordered_lamps(g.level)
        g.show_map()
        self.key(pg.K_RETURN)
        self.assertEqual(g.entry.verb, "Resume")
        self.assertIn("Clock paused", g.entry.held)
        self.assertIn("Q1=0", g.entry.held)
        self.assertIn("Q0=1", g.entry.held)
        self.assertIn("D1", g.entry.goal)
        for (sprite, _), lamp, lit in zip(g.entry.icons, lamps, (False, True), strict=True):
            expected = pixel_part(lamp, (lit,), 2)
            self.assertEqual(pg.image.tobytes(sprite, "RGBA"), pg.image.tobytes(expected, "RGBA"))
        self.key(pg.K_RETURN)
        self.assertEqual((g.bits, g.wires, g.stage), saved)
        self.assertEqual(g.missing_data, "D1")

    def test_freeze_frame_resume_shows_the_saved_capture_until_a_real_tick(self):
        pg, g = play.pg, self.g
        self.app.settings["entry_animation"] = False
        g.best = dict.fromkeys((*STORY[:display_number(40)], 40), 3)
        g.begin(40)
        self.player.place_wires(40)
        self.key(pg.K_1)
        camera, = ordered_lamps(g.level)
        for stored, inputs, actual in ((0, "10", "01"), (1, "01", "10")):
            self.assertEqual((g.live.inputs, g.live.actual), (inputs, actual))
            saved = g.bits.copy(), g.wires.copy(), g.stage
            g.show_map()
            old_bytes = g.drafts.path.read_bytes()
            self.key(pg.K_RETURN)
            self.assertEqual(g.entry.verb, "Resume")
            self.assertEqual(g.entry.held, f"Stored Q0={stored}    •    Best 3 / 3 stars")
            self.assertIs(g.entry.icons[0][0], pixel_part(camera, (bool(stored),), 2))
            self.assertEqual(g.drafts.path.read_bytes(), old_bytes)
            self.key(pg.K_RETURN)
            self.assertEqual((g.bits, g.wires, g.stage), saved)
            self.assertEqual((g.live.actual, g.best[40]), (actual, 3))
            if not stored:
                self.app.draw()
                self.key(pg.K_t)
                self.key(pg.K_1)

        g.remove(normalized_wire(g.pins["A"], g.pins["D0"]))
        g.show_map()
        self.key(pg.K_RETURN)
        self.assertIn("Clock paused", g.entry.held)
        self.assertIn("D0", g.entry.goal)

    def test_resume_shows_the_unlit_bridge_and_the_switch_task_that_remains(self):
        pg, g = play.pg, self.g
        self.app.settings["entry_animation"] = False
        g.best = {i: 3 if i else 0 for i in STORY[:3]}
        g.begin(3)
        self.player.place_wires(3)
        self.key(pg.K_1)
        for step, action in enumerate(("Check task", "close the switch", "Finish level")):
            g.show_map()
            self.key(pg.K_RETURN)
            self.assertIn(f"{step}/2", g.entry.held)
            self.assertIn("Bridge on" if step == 2 else "Bridge off", g.entry.held)
            self.assertIn(action, g.entry.goal)
            self.key(pg.K_RETURN)
            self.assertEqual(g.stage, step)
            if step == 1:
                self.key(pg.K_1)
            self.player.check_circuit()
        self.assertEqual((g.mode, g.rating), ("win", 3))

    def test_greenhouse_resume_shows_the_saved_driver_and_tank(self):
        pg, g = play.pg, self.g
        self.app.settings["entry_animation"] = False
        g.best = dict.fromkeys(STORY[:display_number(16)], 3)
        base = "+ V, - G, A I, B J, "
        for tail, dry, command, status in (
            ("E L, K R1, R2 -", 1, "0", "Tank dry · Stopped"),
            ("E R2, R1 L, K -", 0, "1", "Tank full · Pumping"),
            ("E L, K -", 0, "!", "Tank full · Check wiring"),
            ("K R1, R2 -", 0, "?", "Tank full · No signal"),
        ):
            with self.subTest(status=status):
                g.begin(16)
                g.place_all()
                g.wires = dict.fromkeys(play.build(g.pins, base + tail, alternate=True), "Auto")
                g.bits.update(A=1, B=dry)
                g.update()
                self.assertEqual(g.live.actual, command)
                lamp, = ordered_lamps(g.level)
                expected = pixel_part(lamp, (command == "1",), 2)
                saved = g.bits.copy(), g.wires.copy(), g.stage
                g.show_map()
                old_bytes = g.drafts.path.read_bytes()
                self.key(pg.K_RETURN)
                self.assertEqual((g.entry.verb, g.entry.held), ("Resume", status))
                self.assertEqual(pg.image.tobytes(g.entry.icons[0][0], "RGBA"), pg.image.tobytes(expected, "RGBA"))
                self.assertEqual(g.drafts.path.read_bytes(), old_bytes)
                self.key(pg.K_RETURN)
                self.assertEqual((g.bits, g.wires, g.stage, g.live.actual), (*saved, command))

    def test_hydrophone_resume_reflects_the_saved_drive_without_editing(self):
        pg, g = play.pg, self.g
        self.app.settings["entry_animation"] = False
        g.best = dict.fromkeys(STORY[:display_number(30)], 3)
        for tail, motor, status, lit in (
            ("P L, K R1, R2 -", 1, "Idle", False),
            ("P R2, R1 L, K -", 0, "Recording", True),
            ("C L, K R1, R2 -", 1, "Interference", True),
            ("K R1, R2 -", 0, "No signal", False),
            ("P L, K -, + -", 0, "Fault", False),
        ):
            with self.subTest(status=status):
                g.begin(30)
                g.place_all()
                plan = "A O1, B O2, O P1, C P2, " + tail
                g.wires = dict.fromkeys(play.build(g.pins, plan, alternate=True), "Auto")
                g.bits.update(A=motor, B=0, C=1)
                g.update()
                lamp, = ordered_lamps(g.level)
                expected = pixel_part(lamp, (lit,), 2)
                saved = g.bits.copy(), g.wires.copy(), g.stage, g.is_lit("L")
                g.show_map()
                old_bytes = g.drafts.path.read_bytes()
                self.key(pg.K_RETURN)
                self.assertEqual((g.entry.verb, g.entry.held), ("Resume", f"Recorder · {status}"))
                self.assertEqual(pg.image.tobytes(g.entry.icons[0][0], "RGBA"), pg.image.tobytes(expected, "RGBA"))
                self.assertEqual(g.drafts.path.read_bytes(), old_bytes)
                self.key(pg.K_RETURN)
                self.assertEqual((g.bits, g.wires, g.stage, g.is_lit("L")), saved)

    def test_radio_resume_uses_the_saved_message_and_accepted_tests(self):
        pg, g = play.pg, self.g
        self.app.settings["entry_animation"] = False
        g.best = dict.fromkeys(STORY[:display_number(10)], 3)
        g.begin(10)
        g.place_all()
        plan = "B X1, C X2, X Y2, A Y1, Y R2, R1 L, K -"
        g.wires = dict.fromkeys(play.build(g.pins, plan, alternate=True), "Auto")
        g.bits.update(A=1, B=1, C=1)
        g.update()

        for lit, status, action in (
            (True, "Receiver · Accept", "C off"),
            (False, "Receiver · Resend", "Check task"),
            (False, "Receiver · Resend", "C on"),
            (True, "Receiver · Accept", "Finish level"),
        ):
            with self.subTest(status=status, action=action):
                lamp, = ordered_lamps(g.level)
                expected = pixel_part(lamp, (lit,), 2)
                saved = g.bits.copy(), g.wires.copy(), g.stage
                g.show_map()
                old_bytes = g.drafts.path.read_bytes()
                self.key(pg.K_RETURN)
                self.assertEqual(g.entry.verb, "Resume")
                self.assertIn(status, g.entry.held)
                self.assertIn(f"Message tests {saved[2]}/2", g.entry.held)
                self.assertIn(action, g.entry.goal)
                self.assertEqual(pg.image.tobytes(g.entry.icons[0][0], "RGBA"), pg.image.tobytes(expected, "RGBA"))
                self.assertEqual(g.drafts.path.read_bytes(), old_bytes)
                self.key(pg.K_RETURN)
                self.assertEqual((g.bits, g.wires, g.stage), saved)
                if action in ("C off", "C on"):
                    self.key(pg.K_3)
                if action in ("Check task", "C on"):
                    self.player.check_circuit()

    def test_radio_resume_preserves_a_checked_fault_over_the_receiver_status(self):
        pg, g = play.pg, self.g
        self.app.settings["entry_animation"] = False
        g.best = dict.fromkeys((*STORY[:display_number(10)], 10), 3)
        for tail, status in (("K R1, R2 -", "No signal"), ("Y L, K -", "Check wiring")):
            with self.subTest(status=status):
                g.begin(10)
                g.place_all()
                plan = "A X1, B X2, X Y1, C Y2, " + tail
                g.wires = dict.fromkeys(play.build(g.pins, plan), "Auto")
                g.bits.update(A=1)
                g.update()
                g.show_map()
                self.key(pg.K_RETURN)
                self.assertEqual(g.entry.held, f"Receiver · {status}    •    Best 3 / 3 stars")
                self.key(pg.K_RETURN)
                g.show_fault()
                g.show_map()
                self.key(pg.K_RETURN)
                self.assertIn("Wiring check", g.entry.held)
                self.key(pg.K_ESCAPE)

    def test_greenhouse_resume_preserves_checked_fault_priority(self):
        pg, g = play.pg, self.g
        self.app.settings["entry_animation"] = False
        g.best = dict.fromkeys(STORY[:display_number(16)], 3)
        for plan, request, label in (
            ("+ V, - G, A J, B I, E L, K R1, R2 -", 0, "Last test"),
            ("+ V, - G, A I, B J, E L, K -, + -", 1, "Wiring check"),
        ):
            with self.subTest(label=label):
                g.begin(16)
                g.place_all()
                g.wires = dict.fromkeys(play.build(g.pins, plan), "Auto")
                g.bits.update(A=request, B=1)
                g.update()
                g.show_fault()
                g.show_map()
                self.app.draw()
                self.key(pg.K_RETURN)
                self.assertEqual(g.entry.verb, "Resume")
                self.assertTrue(g.entry.held.startswith(label), g.entry.held)
                self.key(pg.K_ESCAPE)
                self.app.draw()

    def test_tag_reader_resume_shows_the_edited_reader_and_keeps_the_earned_stars(self):
        pg, g = play.pg, self.g
        self.app.settings["entry_animation"] = False
        g.best = dict.fromkeys((*STORY[:display_number(47)], 47), 3)
        g.begin(47)
        self.player.place_wires(47)
        self.key(pg.K_1)
        lamp, = ordered_lamps(g.level)
        for pulse, state in (("1", (True,)), ("0", (False,))):
            self.assertEqual(g.live.actual[0], pulse)
            g.show_map()
            self.key(pg.K_RETURN)
            self.assertIn("Tick tasks", g.entry.held)
            self.assertIs(g.entry.icons[0][0], pixel_part(lamp, state, 2))
            self.key(pg.K_RETURN)
            if pulse == "1":
                self.app.draw()
                self.key(pg.K_t)

        g.remove(normalized_wire(g.pins["L"], g.pins["P"]))
        self.assertEqual(g.live.actual[0], "?")
        saved = g.bits.copy(), g.wires.copy(), g.stage
        g.show_map()
        old_bytes = g.drafts.path.read_bytes()
        self.key(pg.K_RETURN)
        self.assertEqual(g.entry.verb, "Resume")
        self.assertEqual(g.entry.held, "No L signal    •    Best 3 / 3 stars")
        self.assertIs(g.entry.icons[0][0], pixel_part(lamp, (False, 0, None, True), 2))
        self.assertEqual(g.drafts.path.read_bytes(), old_bytes)
        self.key(pg.K_RETURN)
        self.assertEqual((g.bits, g.wires, g.stage), saved)
        self.assertEqual((g.live.actual[0], g.best[47]), ("?", 3))

    def test_repair_card_shows_the_surviving_reef_path_and_reopens_its_fault(self):
        pg, g = play.pg, self.g
        self.app.settings.update(entry_animation=False, reduced_motion=True)
        g.best = {i: 3 if i else 0 for i in STORY[:8]}
        g.begin(21)
        g.start_repair()
        self.player.check_circuit()
        lamp = next(m for m in g.level.modules if m.led)
        expected = pixel_part(lamp, icon_state(g, lamp), 2)
        message = g.message
        g.show_map()
        self.key(pg.K_RETURN)
        self.assertIn("1 path", g.entry.held)
        self.assertIn("U1", g.entry.goal)
        self.assertEqual(pg.image.tobytes(g.entry.icons[0][0], "RGBA"), pg.image.tobytes(expected, "RGBA"))
        self.key(pg.K_RETURN)
        self.assertTrue(g.repair and g.indication)
        self.assertEqual(g.message, message)

    def test_saved_instruments_show_the_actual_fault_instead_of_the_goal_picture(self):
        pg, g = play.pg, self.g
        self.app.settings["entry_animation"] = False
        g.best = {i: 3 if i else 0 for i in (*STORY[:8], *PIER_LABS)}
        for number in (5, 22, 23, 24, 25):
            g.begin(number)
            if number == 5:
                g.place_all()
            else:
                g.start_repair()
            levels = station_data(g)[0] if number != 23 else ()
            expected = station(number, False, levels, 0, bypass=g.bridge_bypass)
            g.show_map()
            self.key(pg.K_RETURN)
            self.assertEqual(g.entry.verb, "Resume")
            image = pg.image.tobytes(g.entry.icons[0][0], "RGBA")
            self.assertNotEqual(image, pg.image.tobytes(station_preview(number), "RGBA"))
            self.assertEqual(image, pg.image.tobytes(expected, "RGBA"))
            self.key(pg.K_ESCAPE)

    def test_radio_mixer_resume_names_the_accepted_point_and_the_next_control(self):
        pg, g = play.pg, self.g
        self.app.settings["entry_animation"] = False
        g.best = {i: 3 if i else 0 for i in (*STORY[:8], 21, 22)}
        g.begin(23)
        self.player.place_wires(23)
        self.key(pg.K_UP)
        self.key(pg.K_v)
        self.assertEqual((g.measured, g.probe_index), (1, 0))
        g.show_map()
        self.key(pg.K_RETURN)
        self.assertIn("1/2", g.entry.held)
        self.assertIn("Crest recorded", g.entry.held)
        self.assertIn("Down", g.entry.goal)
        self.key(pg.K_RETURN)
        self.key(pg.K_DOWN)
        self.assertTrue(g.ready)
        g.show_map()
        self.key(pg.K_RETURN)
        self.assertIn("2/2", g.entry.held)
        self.assertIn("Finish level", g.entry.goal)

    def test_meter_ferry_names_the_next_story_level_and_recovers_a_saved_board(self):
        pg, g = play.pg, self.g
        self.app.settings["entry_animation"] = False
        g.best = {i: 3 if i else 0 for i in STORY[:29]}
        g.visit(3)
        self.assertIn("Level 29", g.bay.return_link()[0])
        self.click((1100, 680))
        self.assertEqual((g.world, g.focus), (2, STORY[29]))
        g.begin(STORY[28])
        self.player.place_wires(STORY[28])
        before = g.wires.copy()
        g.show_map()
        self.assertTrue(write_progress(g.path, g.best))
        self.launch()
        self.app.settings["entry_animation"] = False
        g = self.g
        g.visit(3)
        self.assertIn("saved level 28", g.bay.return_link()[0])
        self.key(pg.K_r, pg.KMOD_CTRL)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_r, repeat=True, mod=0))
        self.assertEqual(g.world, 3)
        self.key(pg.K_r)
        self.assertEqual((g.world, g.focus), (2, STORY[28]))
        self.key(pg.K_RETURN)
        self.assertEqual(g.entry.verb, "Resume")
        self.key(pg.K_RETURN)
        self.assertEqual(g.mode, "play")
        self.assertEqual(g.wires, before)

    def test_meter_return_keeps_lab_recovery_and_completion_first(self):
        pg, g = play.pg, self.g
        self.app.settings["entry_animation"] = False
        g.visit(3, stop=2)
        self.key(pg.K_r)
        self.assertEqual((g.world, g.bay.focus), (3, 1))
        self.key(pg.K_r)
        self.assertEqual((g.world, g.focus), (0, 0))
        g.bay.best = {1: 3}
        g.bay.drafts.entries[1] = {}
        g.visit(3, stop=2)
        self.assertIn("saved level 1", g.bay.return_link()[0])
        self.key(pg.K_r)
        self.assertEqual((g.world, g.bay.focus), (3, 1))
        g.bay.drafts.entries.clear()
        g.best = dict.fromkeys(STORY, 3)
        g.visit(3, stop=2)
        self.assertIn("Pier bonus level 1", g.bay.return_link()[0])
        g.bay.best = dict.fromkeys(range(1, 21), 3)
        g.visit(3, stop=20)
        self.assertIsNone(g.bay.return_link())
        self.key(pg.K_r)
        self.assertEqual((g.world, g.bay.focus), (3, 20))

    def test_preview_distinguishes_saved_parts_from_live_objectives(self):
        """Recover the real circuit and keep its pins in the same order as the lamp readout."""
        pg, g = play.pg, self.g
        self.app.settings["entry_animation"] = False
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.player.skip_intro()
        self.player.place_wires(0)
        g.show_map()
        self.key(pg.K_RETURN)
        self.assertEqual(g.entry.verb, "Resume")
        self.assertIn(f"{len(g.slots)} parts", g.entry.progress)
        self.assertIn(f"{len(g.wires)} wires", g.entry.progress)
        self.key(pg.K_ESCAPE)
        self.click((1110, 715))
        for key in (pg.K_RETURN, pg.K_RIGHT, pg.K_TAB):
            self.key(key)
        self.assertTrue(g.confirm_restart)
        self.assertEqual((g.mode, g.world, g.focus), ("map", 0, 0))
        self.key(pg.K_ESCAPE)
        self.assertIn(0, g.drafts.boards)
        self.assertFalse(g.confirm_restart)
        g.best = dict.fromkeys(STORY, 3)
        g.visit(4, stop=STORY[-1])
        self.key(pg.K_RIGHT)
        self.key(pg.K_RETURN)
        self.assertEqual(g.entry.verb, "Replay")
        self.assertFalse(g.entry.progress)
        self.assertEqual([pins for _, pins in g.entry.icons], ["L1  K1", "L0  K0"])

    def test_all_worlds_preview_then_travel(self):
        """Enter each world's first stop, sampling both halves of its animation."""
        g = self.g
        for world, x in enumerate((424, 550, 680, 815, 915)):
            with self.subTest(world=world):
                if world == 3:
                    index = 1
                else:
                    index = ROUTES[world][0]
                    g.best = {i: 3 for i in STORY[:display_number(index)]}
                self.click((x, 34))
                if self.g.travel is not None:
                    self.key(play.pg.K_ESCAPE)
                self.click_stop(index)
                self.app.advance(3)
                self.assertEqual(g.mode, "map")
                self.assertIsNone(g.entry.elapsed)
                self.click(ENTER.center)
                self.app.advance(DURATION * 0.25)
                self.app.draw()
                self.assertEqual(g.mode, "map")
                self.assertFalse(g.c.targets)
                self.app.advance(DURATION * 0.5)
                self.app.draw()
                self.assertFalse(g.c.targets)
                self.app.advance(DURATION)
                self.assertIsNone(g.entry)
                if world == 3:
                    self.assertEqual((g.mode, g.bay.number), ("bay", index))
                    self.player.dismiss_hint()
                    g.bay.leave()
                else:
                    self.assertEqual((g.mode, g.number), ("story", index))
                    self.assertNotIn(index, g.drafts.boards)
                    g.show_map()

    def test_lab_preview_distinguishes_pending_logged_and_completed_readings(self):
        """A completed one-reading lab returns to its saved settings for a fresh measurement."""
        g, pg = self.g, play.pg
        self.app.settings["entry_animation"] = False
        g.visit(3)
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.player.dismiss_hint()
        self.click(play.point(pad("+")))
        self.click((58, 36))
        self.key(pg.K_RETURN)
        self.assertEqual(g.entry.verb, "Resume")
        self.assertIn("0/1 logged", g.entry.progress)
        self.key(pg.K_RETURN)
        self.click(play.point(pad("-")))
        self.click((1097, 736))
        self.player.dismiss_hint()
        self.click((58, 36))
        self.key(pg.K_RETURN)
        self.assertIn("1/1 logged", g.entry.progress)
        self.key(pg.K_RETURN)
        self.click((1097, 736))
        self.assertEqual(g.bay.best[1], 3)
        self.key(pg.K_ESCAPE)
        self.click_stop(1)
        self.assertEqual(g.entry.verb, "Replay")
        self.assertIn("Saved probe setup", g.entry.progress)
        self.assertNotIn("0/1", g.entry.progress)

    def test_locked_and_cancelled_visits_leave_no_draft(self):
        """A locked marker previews only. No other control can fire through a prompt."""
        self.click_stop(1)
        self.assertEqual(self.g.focus, 1)
        self.assertIsNone(self.g.entry)
        self.click_stop(0)
        self.click(MAP_GEAR.center)
        self.click((1195, 33))
        self.assertFalse(self.app.settings_open)
        self.assertEqual(self.app.view, "island")
        self.click(CANCEL.center)
        self.assertEqual(self.g.focus, 1)
        self.assertIsNone(self.g.entry)
        self.click((849, 34))
        self.key(play.pg.K_ESCAPE)
        self.click_stop(2)
        self.assertEqual(self.g.bay.focus, 2)
        self.assertIsNone(self.g.entry)
        self.click_stop(1)
        self.key(play.pg.K_ESCAPE)
        self.assertEqual(self.g.mode, "map")
        self.assertIsNone(self.g.entry)
        self.assertFalse(self.g.drafts.boards or self.g.bay.drafts.entries)

    def test_settings_persist_independently_and_can_skip(self):
        """Toggle each option via the map gear, reload and check the resulting behavior."""
        self.click(MAP_GEAR.center)
        self.click((1180, 276))  # Confirm entry off
        self.key(play.pg.K_ESCAPE)
        self.launch()
        self.assertFalse(self.app.settings["confirm_entry"])
        self.click((1110, 646))  # The shortcut opens the same cancellable preview.
        self.assertIsNone(self.g.entry.elapsed)
        self.click(CANCEL.center)
        self.assertIsNone(self.g.entry)
        self.click_stop(0)
        self.assertIsNone(self.g.entry.elapsed)
        self.assertEqual(self.g.mode, "map")
        self.click(ENTER.center)
        self.assertIsNotNone(self.g.entry.elapsed)
        self.key(play.pg.K_SPACE)
        self.assertIsNone(self.g.entry)
        self.assertEqual(self.g.mode, "story")
        self.player.skip_intro()
        self.player.place_wires(0)
        self.g.show_map()
        self.click(MAP_GEAR.center)
        self.click((1180, 276))  # Confirm entry on
        self.click((1180, 352))  # Entry animations off
        self.click((1180, 140))
        self.launch()
        self.click_stop(0)
        self.assertEqual(self.g.entry.verb, "Resume")
        self.key(play.pg.K_RETURN)
        self.assertIsNone(self.g.entry)
        self.assertEqual(self.g.mode, "play")

    def test_reduced_motion_keeps_confirmation_and_restart_protection(self):
        """The motion override never skips confirmation or changes the animation setting."""
        self.click(MAP_GEAR.center)
        self.click((1180, 200))
        self.click((1180, 140))
        self.assertTrue(self.app.settings["entry_animation"])
        self.click_stop(0)
        self.assertIsNone(self.g.entry.elapsed)
        self.key(play.pg.K_RETURN)
        self.assertIsNone(self.g.entry)
        self.assertEqual(self.g.mode, "story")
        self.player.skip_intro()
        self.player.place_wires(0)
        self.g.show_map()
        self.app.settings["confirm_entry"] = False
        self.click((1110, 715))
        self.assertTrue(self.g.confirm_restart)
        self.click((1110, 646))
        self.assertEqual(self.g.mode, "story")
        self.assertIsNone(self.g.entry)

    def test_victory_keys_cover_both_routes_and_keep_the_build_on_cancel(self):
        """Use only keys at a fork with a hint charge and a fresh bonus route."""
        pg, g = play.pg, self.g
        g.best = dict.fromkeys(STORY[:6], 3)
        g.begin(6)
        self.player.place_wires(6)
        g.hints = g.shown_hint = 1
        self.player.check_circuit()
        self.player.finish_reef_check()
        snapshot = g.snapshot()
        self.assertEqual((g.mode, g.best[6]), ("win", 2))

        def selected():
            return g.victory.buttons()[g.victory.focus].label

        self.key(pg.K_TAB, pg.KMOD_CTRL)
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_DOWN, mod=0, repeat=True))
        self.assertEqual(selected(), "Level 7")
        self.key(pg.K_DOWN)
        self.assertEqual(selected(), "Try Pier bonus levels")
        self.key(pg.K_LEFT)
        self.assertEqual(selected(), "Start over")
        self.key(pg.K_RETURN)
        self.assertEqual(g.entry.verb, "Restart")
        self.key(pg.K_ESCAPE)
        self.assertEqual((selected(), g.snapshot()), ("Start over", snapshot))
        self.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.key(pg.K_LEFT)
        self.assertEqual(selected(), "Replay")
        self.key(pg.K_KP_ENTER)
        self.assertEqual(g.entry.verb, "Replay")
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.snapshot(), snapshot)
        self.key(pg.K_RIGHT)
        self.key(pg.K_DOWN)
        self.key(pg.K_RETURN)
        self.assertEqual(g.entry.label, "Pier bonus level 1")
        self.key(pg.K_ESCAPE)
        g.best[PIER_LABS[0]] = 3
        self.app.draw()
        self.assertEqual(selected(), "Continue Pier bonus level 2")
        self.key(pg.K_RETURN)
        self.assertEqual(g.entry.label, "Pier bonus level 2")
        self.key(pg.K_ESCAPE)
        g.best.update(dict.fromkeys(PIER_LABS, 3))
        self.app.draw()
        self.assertEqual(selected(), "Replay Pier bonus level 1")
        self.key(pg.K_RETURN)
        self.assertEqual((g.entry.label, g.entry.verb), ("Pier bonus level 1", "Replay"))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_UP)
        self.assertEqual(selected(), "Level 7")
        self.key(pg.K_RIGHT)
        self.assertEqual(selected(), "Map")
        self.key(pg.K_RETURN)
        self.assertEqual((g.mode, g.best[6]), ("map", 2))

    def test_victory_brackets_travel_but_the_button_targets_never_move(self):
        """Check the actual focus artwork at rest, during travel and without motion."""
        pg, g = play.pg, self.g
        g.begin(0)
        g.complete()
        self.key(pg.K_SPACE)

        def frame(seconds):
            self.app.advance(seconds)
            self.app.draw()
            pixels = g.c.screen.subsurface((345, 584, 592, 65))
            return pg.image.tobytes(pixels, "RGB"), [r.copy() for r, _ in g.c.targets]

        first, targets = frame(.3)
        self.key(pg.K_LEFT)
        states = set()
        for elapsed in (0, .02, .03, .05, .1):
            pixels, active = frame(elapsed)
            self.assertEqual(active, targets)
            states.add(pixels)
        self.assertGreaterEqual(len(states), 3)
        self.assertNotEqual(first, pixels)
        self.assertEqual(frame(.6)[0], pixels)
        g.c.reduced_motion = True
        self.key(pg.K_RIGHT)
        self.assertEqual(frame(0)[0], first)
        self.key(pg.K_LEFT)
        self.assertEqual(frame(0), frame(.6))
        self.key(pg.K_ESCAPE)
        g.begin(0)
        g.complete()
        self.key(pg.K_RETURN)
        self.assertEqual(g.entry.label, "Level 1")

    def test_victory_actions_cancel_and_skip_into_next_level(self):
        """Replay and next both preview without losing the previous result on Cancel."""
        self.g.begin(0)
        self.g.complete()
        self.click((555, 615))
        self.assertEqual(self.g.entry.verb, "Replay")
        self.click(CANCEL.center)
        self.assertEqual(self.g.mode, "win")
        self.click((750, 615))
        self.assertEqual(self.g.entry.label, "Level 1")
        self.key(play.pg.K_RETURN)
        self.click((1150, 50))  # Only skip the wipe, never skip the first story.
        self.assertIsNone(self.g.entry)
        self.assertEqual((self.g.mode, self.g.number), ("story", 1))

    def test_enter_reveals_then_advances_without_skipping_the_confirmation(self):
        """Releasing Enter matters at the score, destination preview and ferry."""
        pg, g = play.pg, self.g
        g.best = {i: 3 if i else 0 for i in STORY[:6]}
        g.begin(6)
        self.player.place_wires(6)
        self.player.check_circuit()
        self.player.finish_reef_check()
        self.key(pg.K_KP_ENTER)
        self.assertFalse(g.travel or g.entry)
        self.key(pg.K_SPACE)
        self.key(pg.K_RETURN, pg.KMOD_CTRL)
        held = pg.event.Event(pg.KEYDOWN, key=pg.K_RETURN, mod=0, repeat=True)
        self.app.event(held)
        self.assertIsNone(g.entry)
        self.key(pg.K_RETURN)
        self.app.event(held)
        self.assertEqual((g.entry.label, g.entry.elapsed), ("Level 7", None))
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.mode, g.number), ("win", 6))
        self.key(pg.K_KP_ENTER)
        self.key(pg.K_RETURN)
        self.app.event(held)
        self.assertTrue(g.travel.first)
        self.key(pg.K_RETURN)
        self.assertEqual((g.mode, g.number), ("story", STORY[7]))

    def test_last_pier_lab_finds_the_saved_story_level_by_keyboard_and_click(self):
        """After the detour, resume Night watch with all the original leads."""
        pg, g = play.pg, self.g
        g.c.reduced_motion = True
        self.app.settings["entry_animation"] = False
        g.best = {i: 3 if i else 0 for i in (*STORY[:8], *PIER_LABS[:-1])}
        g.begin(STORY[8])
        self.player.place_wires(STORY[8])
        before = g.wires.copy()
        g.show_map()
        g.begin(PIER_LABS[-1])
        g.complete()
        self.key(pg.K_RETURN)
        self.assertEqual((g.entry.label, g.entry.verb), ("Level 8", "Resume"))
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.mode, g.number), ("win", PIER_LABS[-1]))
        self.click((758, 615))
        self.assertEqual((g.entry.label, g.entry.verb), ("Level 8", "Resume"))
        self.key(pg.K_KP_ENTER)
        self.assertEqual((g.mode, g.number, g.wires), ("play", STORY[8], before))

    def test_finished_story_keyboard_routes_to_homecoming_then_back_to_the_pier(self):
        """Keep both exits reachable when no story level remains."""
        pg, g = play.pg, self.g
        g.c.reduced_motion = True
        g.best = {i: 3 if i else 0 for i in (*STORY[:-1], *PIER_LABS[:-1])}
        g.begin(STORY[-1])
        g.complete()
        self.key(pg.K_RETURN)
        self.assertEqual(g.mode, "story")
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "map")
        g.begin(PIER_LABS[-1])
        g.complete()
        self.key(pg.K_RETURN)
        self.assertEqual((g.mode, g.world, g.focus), ("map", 0, PIER_LABS[-1]))

    def test_replay_separates_the_best_from_the_saved_score_and_uses_the_real_lamps(self):
        g, p = self.g, self.player
        g.best = {i: 3 for i in STORY}
        g.begin(50)
        p.place_wires(50)
        p.demonstrate()
        for col in (2, 8):
            p.click(play.point(play.hole(0, col, -2)))
        p.check_circuit()
        p.click((799, 503))
        self.assertEqual((g.mode, g.rating, g.best[50]), ("win", 2.5, 3))
        g.request_entry(50)
        self.assertIn("Best   3 / 3", g.entry.held)
        self.assertIn("Saved build   2.5 / 3", g.entry.held)
        self.assertIn(f"{g.circuit.effective_par} wires", g.entry.goal)
        self.assertIn("Finish level", g.entry.goal)
        self.assertTrue(g.is_lit("L1"))
        self.assertFalse(g.is_lit("L0"))
        for sprite, pins in g.entry.icons:
            lamp = next(m for m in g.level.modules if m.led and m.pins[0] == pins.split()[0])
            expected = pixel_part(lamp, (g.is_lit(lamp.pins[0]),), 2)
            self.assertEqual(play.pg.image.tobytes(sprite, "RGB"), play.pg.image.tobytes(expected, "RGB"))

    def test_victory_replay_reopens_an_editable_board(self):
        """Keep colored wires and pages after the replay confirmation and transition."""
        g = self.g
        g.best[0] = 0
        g.begin(1)
        g.pick_color("Violet")
        g.slots = [(0, 8, 2), (0, 21, 4)]
        g.update()
        self.player.place_wires(1)
        self.click((906, 640))
        self.assertEqual(g.pages, 2)
        original = g.snapshot()
        self.player.check_circuit()
        self.assertEqual(g.mode, "win")
        self.click((555, 615))
        self.assertEqual(g.entry.verb, "Replay")
        self.key(play.pg.K_RETURN)
        self.app.advance(DURATION)
        self.assertEqual(g.mode, "play")
        self.assertFalse(g.won or g.first_win)
        self.assertEqual(g.snapshot(), original)
        self.assertEqual(set(g.wires.values()), {"Violet"})
        self.launch()
        g = self.g
        self.click_stop(1)
        self.key(play.pg.K_RETURN)
        self.app.advance(DURATION)
        self.assertEqual(g.snapshot(), original)
        self.assertIn(1, g.drafts.completed)
        self.assertNotIn(1, g.drafts.boards)
        self.click((224, 641))
        self.assertFalse(g.wires)
        self.click((51, 641))
        self.assertEqual(g.snapshot(), original)

    def test_first_atoll_stop_from_map_meets_the_host_once_without_another_crossing(self):
        pg = play.pg
        self.g.path.write_text(json.dumps({i: 3 if i else 0 for i in STORY[:41]}))
        self.launch()
        g = self.g
        self.assertEqual((g.world, g.focus), (4, 46))
        self.key(pg.K_RETURN)
        self.key(pg.K_ESCAPE)
        self.assertFalse(g.arrivals or g.travel or g.entry)
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.assertTrue(g.travel.first)
        self.assertEqual(g.travel.elapsed, CROSSING_TIME)
        self.assertIsNone(g.entry)
        self.key(pg.K_SPACE)
        self.assertEqual((g.arrivals, g.mode), ({4}, "story"))
        self.launch()
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.assertIsNone(self.g.travel)
        self.app.advance(DURATION)
        self.assertEqual(self.g.number, 46)

    def test_ferry_welcome_saves_and_return_crossing_is_short(self):
        """Board the pier ferry twice with a fresh app instance between the trips."""
        self.g.best = {i: 3 if i else 0 for i in range(7)}
        self.g.path.write_text(json.dumps(self.g.best))
        self.click_ferry()
        self.assertTrue(self.g.travel.first)
        self.assertEqual(self.g.world, 0)
        self.assertFalse(self.g.arrivals_path.exists())
        self.app.advance(CROSSING_TIME + 0.2)
        self.click(CONTINUE.center)
        self.assertEqual(self.g.world, 1)
        self.assertEqual(json.loads(self.g.arrivals_path.read_text()), [1])

        self.launch()
        self.click((423, 34))
        self.app.advance(RETURN_TIME)
        self.assertEqual(self.g.world, 0)
        self.click_ferry()
        self.assertFalse(self.g.travel.first)
        self.app.advance(RETURN_TIME)
        self.assertEqual(self.g.world, 1)
        self.assertIsNone(self.g.travel)

    def test_repeated_voyage_skip_preserves_the_map_and_a_distinct_home_click(self):
        """The right side of Skip covers Home on the map that replaces the voyage."""
        skip = (1196, 44)
        repeat = (1197, 44)
        home = (1180, 24)
        self.assertTrue(SKIP.collidepoint(skip))
        self.assertTrue(SKIP.collidepoint(repeat))
        self.assertFalse(SKIP.collidepoint(home))
        for world, steady, tab in ((1, False, (509, 37)), (4, True, (913, 37))):
            with self.subTest(reduced_motion=steady):
                self.launch()
                g = self.g
                g.c.reduced_motion = self.app.settings["reduced_motion"] = steady
                first = ROUTES[world][0]
                g.best = {i: 3 if i else 0 for i in STORY[:display_number(first)]}
                self.click(tab)
                self.assertTrue(g.travel.first)
                self.click(skip)
                self.click(repeat)
                self.assertEqual((self.app.view, g.mode, g.world, g.focus), ("island", "map", world, first))
                self.assertIn(world, g.arrivals)
                self.click(home)
                self.assertEqual(self.app.view, "home")

    def test_onward_boats_have_their_own_welcomes(self):
        """Continue from the grove to the theater and from there to the rooftop."""
        unlocked = STORY[: display_number(ROUTES[2][0])]
        self.g.best = {i: 3 if i else 0 for i in unlocked}
        self.g.visit(1)
        self.click((1113, 760))
        self.assertTrue(self.g.travel.first)
        self.assertEqual(self.g.travel.world, 2)
        self.click(MAP_GEAR.center)
        self.assertFalse(self.app.settings_open)
        self.app.advance(CROSSING_TIME + WELCOME_TIME)
        self.assertEqual(self.g.world, 2)
        self.assertEqual(self.g.arrivals, {2})
        self.click((1113, 760))
        self.assertTrue(self.g.travel.first)
        self.assertEqual(self.g.travel.world, 3)
        self.key(play.pg.K_ESCAPE)
        self.assertEqual(self.g.world, 3)
        self.assertEqual(self.g.arrivals, {2, 3})
        self.assertEqual(self.g.best, {i: 3 if i else 0 for i in unlocked})

    def test_crossing_from_victory_starts_after_confirming_the_level(self):
        """Keep Cancel on the result and open the chosen level when the ferry docks."""
        self.g.best = {i: 3 if i else 0 for i in range(6)}
        self.g.begin(6)
        self.player.place_wires(6)
        self.player.check_circuit()
        self.player.finish_reef_check()
        self.click((750, 615))
        self.assertIsNotNone(self.g.entry)
        self.click(CANCEL.center)
        self.assertEqual(self.g.mode, "win")
        self.assertIsNone(self.g.travel)
        self.click((750, 615))
        self.key(play.pg.K_RETURN)
        self.assertIsNone(self.g.entry)
        self.assertTrue(self.g.travel.first)
        self.assertEqual(self.g.number, 6)
        self.key(play.pg.K_SPACE)
        self.assertEqual((self.g.mode, self.g.number), ("story", ROUTES[1][0]))
        self.assertEqual(self.g.arrivals, {1})

    def test_locked_previews_and_motion_settings(self):
        """Preview locked worlds freely and keep welcomes still under reduced motion."""
        self.click_ferry()
        self.assertEqual(self.g.world, 1)
        self.assertIsNone(self.g.travel)
        self.assertFalse(self.g.arrivals)
        self.g.visit(0)
        self.g.best = {i: 3 if i else 0 for i in range(7)}
        self.g.c.reduced_motion = True
        self.click_ferry()
        self.assertEqual(self.g.travel.elapsed, CROSSING_TIME)
        self.app.advance(10)
        self.assertEqual(self.g.travel.elapsed, CROSSING_TIME)
        self.click(CONTINUE.center)
        self.click((423, 34))
        self.assertEqual(self.g.world, 0)
        self.click_ferry()
        self.assertEqual(self.g.world, 1)
        self.assertIsNone(self.g.travel)

        self.g.c.reduced_motion = False
        self.app.settings["entry_animation"] = False
        self.click((848, 34))
        self.assertEqual(self.g.world, 3)
        self.assertIsNone(self.g.travel)
        self.assertEqual(self.g.arrivals, {1})
