"""Exercise the final route, objective art, and wiring feedback as a player sees them."""

import json
import tempfile
import unittest
from itertools import product
from pathlib import Path
from unittest.mock import patch

import pygame as pg

from battery_quest.common.console import font
from battery_quest.common.wiring import hole
from battery_quest.island import island_board as board
from battery_quest.island import aurora_story, island_signals, six_seven, tag_reader
from battery_quest.island.aurora_levels import ORBIT, STEPS, STORIES, TOPICS, TRIALS
from battery_quest.island.campaign import Campaign
from battery_quest.island.fixtures import clock_frame, fixture_name
from battery_quest.island.island_check import task_list
from battery_quest.island.island_editor import contact_label, part_tip, wire_preview
from battery_quest.island.island_guide import LESSON_NEXT, LESSON_RETRY, LESSON_SKIP, Example
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_monitor import FLIGHT, TICK_WINDOW, flight_status, lamp_after_tick, monitor_area
from battery_quest.island.island_parts import ordered_lamps, pixel_part, symbol
from battery_quest.island.island_route import AURORA, STORY, TOTAL_STARS, display_number
from battery_quest.island.island_trials import input_action
from battery_quest.meter_bay.bench_badges import badge
from battery_quest.meter_bay.bench_lessons import LABS
from battery_quest.meter_bay.rooftop import NIGHT
from tests.island import test_campaign as play
from tests.island.test_island import build


class Aurora(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.g = self.player.g

    def test_challenge_titles_are_distinct_across_the_story_and_both_lab_routes(self):
        titles = [level.title.casefold().strip() for level in (*ALL_LEVELS[1:], *LABS)]
        self.assertEqual(len(titles), 70)
        self.assertEqual(len(set(titles)), len(titles))
        self.assertEqual((display_number(31), ALL_LEVELS[31].title), (14, "Harbor relay"))
        self.assertEqual(ALL_LEVELS[25].title, "Echo station")

    def test_old_full_save_continues_in_atoll_then_resumes_a_build(self):
        g = self.g
        old = {i: 3 if i else 0 for i in STORY[:41]}
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "signal-island.json").write_text(json.dumps(old))
            first = Campaign(g.c, folder, None)
            self.assertEqual(first.best, old)
            self.assertEqual((first.current, first.world, first.guide), (46, 4, six_seven.NAME))
            self.assertTrue(first.can_travel(4))
            self.assertFalse(first.unlocked(47))
            first.begin(46)
            first.place_all()
            first.connect(first.pins["A"])
            first.connect(first.pins["D0"])
            first.show_map()
            second = Campaign(g.c, folder, None)
            second.choose(46)
            self.assertEqual(second.wires, first.wires)
            self.assertEqual(second.slots, first.slots)
            self.assertEqual(second.best, old)
        self.assertEqual(TOTAL_STARS + len(LABS) * 3, 210)

    def test_practice_retry_uses_the_original_pair_and_never_changes_the_board(self):
        """Take an extra clock edge, retry, skip a step and leave the lesson."""
        g, click = self.g, self.player.click
        g.begin(49)
        g.place_all()
        g.connect(g.pins["Q0"])
        g.connect(g.pins["D1"])
        before = g.snapshot(), g.bits.copy(), g.stage, g.past.copy(), g.hints
        click((690, 35))
        demo = g.example
        click((650, 518))
        self.assertTrue(demo.step_matched)
        self.assertIn("00 to 01", demo.coach(""))
        click((650, 518))
        self.assertFalse(demo.step_matched)
        self.assertTrue(demo.needs_retry)
        self.assertIn("Q is 11", demo.coach(""))
        self.assertIsNone(demo.next_input)
        click(LESSON_RETRY.center)
        self.assertEqual((demo.step, demo.stored, demo.clocked), (0, "00", False))
        self.assertEqual(demo.next_input, ("Tick", "Press Tick"))
        click(LESSON_NEXT.center)
        self.assertEqual((demo.step, demo.stored), (1, "01"))
        click((650, 518))
        self.assertIn("01 to 11", demo.coach(""))
        click(LESSON_SKIP.center)
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.past, g.hints), before)

    def test_all_memory_practice_uses_the_buttons_and_pre_tick_memory(self):
        """Check the observation even when a different input stores the same value."""
        for i, level in enumerate(ALL_LEVELS):
            if "Q0" not in level.inputs:
                continue
            demo = Example(level, i)
            for step, (target, _) in enumerate(demo.exercises):
                with self.subTest(level=i, step=step):
                    for values in product((0, 1), repeat=len(demo.buttons)):
                        demo.go_to(step)
                        self.assertFalse(demo.step_matched)
                        demo.set_inputs(values)
                        demo.tick()
                        self.assertEqual(demo.step_matched, values == tuple(map(int, target)))
                        if demo.step_matched:
                            self.assertIn("Choose Next", demo.coach(""))
                            self.assertFalse(demo.next_input)
                        elif demo.needs_retry:
                            self.assertIn("Retry step", demo.coach(""))
                        else:
                            self.assertIsNotNone(demo.next_input)
                        # Preparing another row cannot create or erase a past observation.
                        observed = demo.before_tick, demo.stored, demo.step_matched, demo.needs_retry
                        for pin in demo.buttons:
                            demo.toggle(pin)
                            self.assertFalse(demo.clocked)
                            self.assertEqual((demo.before_tick, demo.stored, demo.step_matched, demo.needs_retry),
                                             observed)
                            if demo.step_matched:
                                self.assertIn("Choose Next", demo.coach(""))
                            demo.toggle(pin)
                        demo.set_inputs(map(int, target))
                        self.assertEqual((demo.before_tick, demo.stored, demo.step_matched, demo.needs_retry),
                                         observed)
            demo.go_to(demo.last_step)
            demo.tick()
            self.assertFalse(demo.clock_exercise or demo.step_matched or demo.needs_retry)

    def test_comet_guide_distinguishes_returning_to_zero_from_holding_zero(self):
        demo = Example(ALL_LEVELS[46], 46)
        demo.toggle("A")
        demo.tick()
        self.assertIn("Q0 changed from 0 to 1", demo.coach(""))
        demo.toggle("A")
        demo.tick()
        self.assertIn("Q0 returned to 0", demo.coach(""))
        self.assertFalse(demo.step_matched)
        demo.tick()
        self.assertIn("Q0 held at 0", demo.coach(""))
        demo.go_to(1)
        demo.toggle("A")
        demo.tick()
        self.assertTrue(demo.needs_retry)
        demo.toggle("A")
        demo.tick()
        self.assertIn("back at 1", demo.coach(""))
        self.assertFalse(demo.step_matched)
        demo.tick()
        self.assertTrue(demo.step_matched)

    def test_atoll_practice_flip_flops_show_the_waiting_and_stored_bits_on_each_side_of_tick(self):
        g, p = self.g, self.player
        for number in AURORA:
            g.begin(number)
            g.teach()
            demo = g.example
            for step, (pattern, _) in enumerate(demo.exercises):
                demo.go_to(step)
                demo.set_inputs(map(int, pattern))
                pending = demo.result
                for sampled in (False, True):
                    if sampled:
                        demo.tick()
                    g.draw()
                    p.app.advance(.16)
                    with patch.object(island_signals, "gate_frame", wraps=island_signals.gate_frame) as frame:
                        g.draw()
                    cells = [call.args for call in frame.call_args_list]
                    order = ["D1", "D0"] if number >= 49 else ["D0"]
                    self.assertEqual([args[0].pins[0] for args in cells], order)
                    for module, rect, pads, values, _, phase in cells:
                        d, q = module.pins
                        self.assertEqual(values, (demo.result[d], demo.bits[q]))
                        self.assertEqual(phase is not None, sampled)
                        if sampled:
                            self.assertEqual(values[1], pending[d])
                        self.assertTrue(rect.left < pads[0][0] < pads[1][0] < rect.right)
            g.back()
            self.assertFalse(g.hints or g.stage or any(g.bits.values()))

    def test_aurora_free_play_rehearses_a_storm_from_a_meaningful_pair(self):
        g, p = self.g, self.player
        g.begin(50)
        g.teach()
        demo = g.example
        demo.go_to(demo.last_step)
        g.draw()
        for key, pair, next_pair, cue in (
            (None, "10", "00", "twice"),
            (pg.K_t, "00", "01", "once"),
            (pg.K_t, "01", "11", "Turn on B"),
            (pg.K_2, "01", "00", "Storm"),
            (pg.K_t, "00", "00", "dark"),
        ):
            if key:
                p.meter_key(key)
                g.draw()
            self.assertEqual(demo.stored, pair)
            self.assertEqual(str(demo.result["D1"]) + str(demo.result["D0"]), next_pair)
            self.assertIn(cue, demo.coach(""))
        p.click(LESSON_NEXT.center)
        self.assertEqual(g.mode, "play")
        self.assertFalse(any(g.bits.values()) or g.wires or g.hints)

    def test_launch_practice_counts_a_real_storm_reset_from_any_pair(self):
        g, p = self.g, self.player
        g.begin(50)
        g.place_all()
        before = g.snapshot(), g.bits.copy(), g.stage, g.past.copy(), g.hints
        g.teach()
        demo = g.example
        for ticks, pair in enumerate(ORBIT):
            with self.subTest(pair=pair):
                p.click(LESSON_RETRY.center)
                self.assertEqual((demo.step, demo.stored, demo.sampled_inputs), (0, "00", None))
                p.meter_key(pg.K_1)
                for _ in range(ticks):
                    p.meter_key(pg.K_t)
                self.assertEqual(demo.stored, pair)
                self.assertFalse(demo.step_matched or demo.needs_retry)
                p.meter_key(pg.K_2)
                self.assertEqual(demo.stored, pair)
                self.assertFalse(demo.step_matched)
                self.assertEqual(demo.next_input, ("Tick", "Press Tick"))
                p.click((650, 518))
                self.assertTrue(demo.step_matched)
                self.assertEqual(demo.stored, "00")
                message = "held at 00" if pair == "00" else f"changed from {pair} to 00"
                self.assertIn(message, demo.coach(""))
        p.click(LESSON_NEXT.center)
        self.assertEqual((demo.step, demo.stored), (1, "00"))
        p.meter_key(pg.K_2)
        p.meter_key(pg.K_t)
        self.assertTrue(demo.step_matched)
        self.assertIn("changed from 00 to 01", demo.coach(""))
        p.meter_key(pg.K_t)
        self.assertFalse(demo.step_matched)
        self.assertTrue(demo.needs_retry)

        demo.go_to(0)
        p.meter_key(pg.K_2)
        p.meter_key(pg.K_t)
        self.assertEqual((demo.sampled_inputs, demo.stored), ("01", "00"))
        self.assertFalse(demo.step_matched)
        p.click(LESSON_SKIP.center)
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.past, g.hints), before)

    def test_preview_for_every_state_matches_the_next_tick(self):
        for collection in (STORIES, TOPICS, TRIALS, STEPS):
            self.assertEqual(tuple(collection), AURORA)
        self.assertEqual(list(map(display_number, AURORA)), [41, 42, 43, 44, 45])
        for i in AURORA:
            g = self.g
            g.begin(i)
            self.player.place_wires(i)
            practice = Example(g.level, i)
            for bits in product((0, 1), repeat=len(g.bits)):
                with self.subTest(i=i, bits=bits):
                    g.bits.update(zip(g.bits, bits))
                    practice.bits.update(g.bits)
                    actual = dict(zip(g.level.outputs, map(int, g.live.actual)))
                    self.assertEqual(practice.result, actual)
                    practice.tick()
                    self.assertEqual({**g.bits, **g.next_memory}, practice.bits)

    def test_steady_check_shows_the_lit_result_of_an_alternate_board_route(self):
        g, p = self.g, self.player
        g.begin(47)
        p.app.settings["reduced_motion"] = g.c.reduced_motion = True
        g.set_page(1)
        g.place_all()
        plan = "Q0 N1, N P1, P L, A D0 P2, R1 K, - R2"
        for wire in build(g.pins, plan, alternate=True):
            for h in wire:
                if g.page != h[1]:
                    g.set_page(h[1])
                p.click(board.point(h))
            self.assertIn(wire, g.wires)
        self.assertFalse(g.circuit.error)
        self.assertEqual(g.rating, 3)
        self.assertEqual(g.pins["L"][1], 1)
        g.set_page(0)
        p.click((1100, 676))
        self.assertEqual((g.mode, g.page, g.is_lit("L")), ("flow", 0, False))
        p.app.advance(3.95)
        self.assertEqual((g.mode, g.page), ("flow", 0))
        p.app.advance(.1)
        p.app.draw()
        self.assertEqual((g.mode, g.page), ("play", 0))

        p.meter_key(pg.K_1)
        self.assertTrue(g.is_lit("L"))
        before = g.snapshot(), g.bits.copy(), g.stage, g.hints
        for cancel in (True, False):
            p.click((1100, 676))
            self.assertEqual((g.mode, g.page, g.is_lit("L")), ("flow", 1, True))
            self.assertEqual(g.origin_page, 0)
            if cancel:
                p.app.draw()
                p.meter_key(pg.K_ESCAPE)
            else:
                p.app.advance(4.05)
            self.assertEqual((g.mode, g.page), ("play", 0))
            self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints), before)

    def test_live_comparison_predicts_the_next_tick_without_advancing_the_board(self):
        g = self.g
        for i in (46, 47, 48):
            g.begin(i)
            g.place_all()
            self.assertNotEqual(monitor_area(g, board.library_bottom(g)), TICK_WINDOW)
            self.player.place_wires(i)
            lamp, = ordered_lamps(g.level)
            self.assertEqual(monitor_area(g, board.library_bottom(g)), TICK_WINDOW)
            for bits in product((0, 1), repeat=len(g.bits)):
                with self.subTest(stop=i, bits=bits):
                    g.bits.update(zip(g.bits, bits))
                    g.stage = 0
                    before = g.bits.copy(), g.snapshot(), len(g.past), g.hints
                    future = lamp_after_tick(g, lamp)
                    for pos in ((999, 294), (1185, 294)):
                        g.pointer = pos
                        g.draw()
                        self.assertEqual(board.lamp_at(g), g.level.modules.index(lamp))
                    self.assertEqual((g.bits, g.snapshot(), len(g.past), g.hints), before)
                    self.assertEqual(g.stage, 0)
                    g.tick()
                    self.assertEqual(future, (g.bits["Q0"], g.is_lit("L")))

    def test_comet_flashes_on_both_edges_and_sunrise_only_on_the_rising_edge(self):
        g = self.g
        for i in (46, 47):
            g.begin(i)
            self.player.place_wires(i)
            lamp, = ordered_lamps(g.level)
            for frame in (1, 1 if i == 46 else 0):
                g.toggle("A")
                self.assertEqual(clock_frame(g, lamp), frame)
                g.c.reduced_motion = True
                self.assertEqual(clock_frame(g, lamp), 0)
                self.assertEqual(g.is_lit("L"), bool(frame))
                g.c.reduced_motion = False
                self.player.app.advance(.75)
                self.assertEqual(clock_frame(g, lamp), 0)
                g.tick()
                self.assertFalse(g.is_lit("L"))

    def test_comet_resume_keeps_earned_task_and_shows_what_needs_restoring(self):
        g = self.g
        g.best = {i: 3 if i else 0 for i in STORY[:41]}
        g.begin(46)
        self.player.place_wires(46)
        g.tick()
        self.assertIn("Change A", g.message)
        g.toggle("A")
        g.tick()
        g.toggle("A")
        g.tick()
        self.assertEqual((g.stage, task_list(g)[0][2]), (1, "Restore Q0 to 1"))
        g.show_map()
        g.request_entry(46)
        self.assertIn("1/3", g.entry.held)
        self.assertIn("Q0=0", g.entry.held)
        self.assertIn("Restore Q0", g.entry.goal)
        lamp, = ordered_lamps(g.level)
        self.assertEqual(pg.image.tobytes(g.entry.icons[0][0], "RGBA"),
                         pg.image.tobytes(pixel_part(lamp, (False,), 2), "RGBA"))
        self.player.meter_key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "map")
        g.request_entry(46)
        self.player.meter_key(pg.K_RETURN)
        self.assertEqual(g.mode, "play")
        g.toggle("A")
        g.tick()
        self.assertEqual((g.stage, g.bits["Q0"]), (1, 1))
        g.tick()
        self.assertEqual((g.stage, g.hints), (2, 0))

    def test_tag_reader_waits_for_an_empty_sample_before_the_next_read_signal(self):
        g = self.g
        g.begin(47)
        self.player.place_wires(47)

        def reader():
            return tag_reader.command(g.circuit, g.live)

        self.assertEqual(reader(), "0")
        g.toggle("A")
        self.assertEqual((g.bits["Q0"], reader()), (0, "1"))
        g.tick()
        self.assertEqual((g.stage, g.bits["Q0"], reader()), (1, 1, "0"))
        self.assertIn("Read signal before Tick.", g.message)
        g.toggle("A")
        g.toggle("A")
        self.assertEqual((g.bits["Q0"], reader()), (1, "0"))
        g.toggle("A")
        g.tick()
        self.assertEqual((g.stage, g.bits["Q0"], reader()), (2, 0, "0"))
        g.toggle("A")
        self.assertEqual(reader(), "1")
        feed = next(wire for wire in g.wires if g.pins["L"] in wire)
        g.remove(feed)
        self.assertEqual(reader(), "?")
        self.player.meter_key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(reader(), "1")
        g.tick()
        self.assertTrue(g.ready)
        self.assertEqual(reader(), "0")

    def test_tag_reader_lesson_preserves_the_tick_receipt_across_input_changes(self):
        g = self.g
        g.begin(47)
        g.teach()
        g.c.reduced_motion = True
        demo = g.example
        demo.toggle("A")
        with patch.object(tag_reader, "station", wraps=tag_reader.station) as draw:
            g.draw()
            self.assertEqual(draw.call_args.args[2:], (1, "1", None))
            demo.tick()
            demo.toggle("A")
            g.draw()
            self.assertEqual(draw.call_args.args[2:], (0, "0", "1"))

    def test_early_launch_shows_the_actual_stored_pair_and_the_missing_storm_test(self):
        g = self.g
        g.best = dict.fromkeys(STORY[:STORY.index(50)], 3)
        g.begin(50)
        self.player.place_wires(50)
        demo = Example(ALL_LEVELS[50], 50)
        for a, b in product((0, 1), repeat=2):
            demo.set_inputs((a, b))
            g.bits.update(A=a, B=b)
            self.assertEqual(g.trial[1], demo.coach(""))
        g.toggle("B")
        g.tick()
        self.assertEqual((g.stage, g.live.inputs), (0, "1001"))
        g.show_map()
        g.request_entry(50)
        self.assertIn("0/4", g.entry.held)
        self.assertIn("Q0=1", g.entry.held)
        self.assertIn("turn B on", g.entry.goal)
        for lamp, (icon, _) in zip(ordered_lamps(g.level), g.entry.icons, strict=True):
            art = pixel_part(lamp, (lamp.pins[0] == "L0",), 2)
            self.assertEqual(pg.image.tobytes(icon, "RGBA"), pg.image.tobytes(art, "RGBA"))
        self.player.meter_key(pg.K_RETURN)
        self.player.app.draw()  # Expose the restored Tick control before testing its shortcut.
        self.player.meter_key(pg.K_2)
        self.assertIn("reset the lights", g.trial[1])
        self.player.meter_key(pg.K_t)
        self.assertEqual((g.stage, g.live.inputs, g.hints), (1, "1100", 0))

    def test_launch_and_storm_reset_from_every_orbit_position(self):
        demo = Example(ALL_LEVELS[50], 50)
        demo.toggle("A")
        for pair in ("01", "11", "10", "00"):
            demo.tick()
            self.assertEqual(str(demo.result["L1"]) + str(demo.result["L0"]), pair)
        for a, b in ((0, 0), (0, 1), (1, 1)):
            for q1, q0 in product((0, 1), repeat=2):
                demo.bits.update(A=a, B=b, Q1=q1, Q0=q0)
                demo.tick()
                self.assertEqual((demo.result["L1"], demo.result["L0"]), (0, 0))

    def test_flight_strip_describes_the_next_real_change_and_waits_for_valid_wiring(self):
        g = self.g
        for i in (49, 50):
            g.begin(i)
            lamps = ordered_lamps(g.level)
            self.assertIsNone(flight_status(g, lamps))
            self.assertIsNone(board.signal_at(g, FLIGHT.center))
            self.player.place_wires(i)
            for bits in product((0, 1), repeat=len(g.bits)):
                with self.subTest(i=i, bits=bits):
                    g.bits.update(zip(g.bits, bits))
                    scene, step, note = flight_status(g, lamps)
                    self.assertLessEqual(font(14).size(note)[0], 245, note)
                    before = g.live.actual[:2]
                    link, pin = board.signal_at(g, FLIGHT.center)
                    self.assertIn(pin, g.level.modules[link].pins)
                    if i == 50:
                        self.assertIn(f"E={g.live.levels['E']}", note)
                        self.assertEqual(pin, "E")
                    g.tick()
                    after = g.live.actual[:2]
                    if i == 49:
                        self.assertEqual(scene, "orbit")
                        j = 0 if before[0] != after[0] else 1
                        self.assertEqual(pin, lamps[j].pins[0])
                        self.assertIn(lamps[j].pins[0], note)
                        self.assertTrue(note.endswith("on" if after[j] == "1" else "off"))
                    elif bits[:2] == (1, 0):
                        self.assertEqual(scene, "launch")
                        self.assertNotEqual(before, after)
                    else:
                        self.assertEqual(scene, "storm" if bits[1] else "idle")
                        self.assertIn("holds" if before == "00" else "resets", note)
                        self.assertEqual(after, "00")
            g.remove(next(w for w in g.wires if g.pins["D1"] in w))
            self.assertIsNone(flight_status(g, lamps))
            self.assertEqual(g.missing_data, "D1")
            self.assertIsNone(board.signal_at(g, FLIGHT.center))

    def test_flight_forecast_focus_never_ticks_or_spends_a_hint(self):
        g, player = self.g, self.player
        for n in (49, 50):
            g.begin(n)
            player.place_wires(n, alternate=True)
            g.tick()
            before = g.snapshot(), g.bits.copy(), g.stage, g.hints, len(g.past)
            player.click(FLIGHT.center)
            i, pin = board.signal_at(g, FLIGHT.center)
            self.assertEqual(pin, "L1" if n == 49 else "E")
            self.assertEqual(g.view.framed, i)
            self.assertTrue(board.BOARD.collidepoint(g.view.screen(board.point(g.pins[pin]))))
            player.click((830, 694))
            player.app.event(pg.event.Event(pg.MOUSEMOTION, pos=FLIGHT.center, rel=(0, 0), buttons=(0, 0, 0)))
            player.meter_key(pg.K_f)
            self.assertEqual(g.view.framed, i)
            self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints, len(g.past)), before)

    def test_crossed_launch_lamps_and_clock_recover_the_checked_draft(self):
        g = self.g
        g.begin(50)
        self.player.place_wires(50)
        self.player.demonstrate(through=2)
        self.assertIn("Task checked", g.message)
        for pin in ("L0", "L1"):
            g.remove(next(w for w in g.wires if g.pins[pin] in w))
        for pin in ("Q1", "L0", "Q0", "L1"):
            self.player.click(board.point(g.pins[pin]))
        self.assertEqual((g.stage, g.live.actual[:2]), (0, "10"))
        self.player.check_circuit()
        self.assertEqual(g.indication[0], board.point(g.pins["L1"]))
        g = self.player.reopen_island()
        g.begin(50)
        self.assertTrue(g.drafts.restore(g))
        with patch.object(g.c, "text", wraps=g.c.text) as text:
            g.draw()
            self.assertTrue(any("recover checks" in call.args[0] for call in text.call_args_list))
        self.player.click((1100, 603))
        g.draw()
        self.assertEqual(g.mode, "table")
        # The failing Live row marks only the two crossed lamps, not the two D inputs.
        y = 40 + 155 + 9 * 30 + 5
        for x in (748, 796):
            self.assertEqual(g.c.screen.get_at((x + 20, y)), pg.Color("#532a44"))
        for x in (844, 892):
            self.assertNotEqual(g.c.screen.get_at((x + 20, y)), pg.Color("#532a44"))
        self.player.click((942, 77))
        for pin in ("L0", "L1"):
            g.remove(next(w for w in g.wires if g.pins[pin] in w))
        for pin in ("Q1", "L1", "Q0", "L0"):
            self.player.click(board.point(g.pins[pin]))
        self.assertEqual((g.stage, g.live.actual[:2]), (2, "01"))
        self.assertFalse(g.circuit.error)
        self.assertEqual(g.hints, 0)

    def test_trace_uses_the_storm_tick_that_failed_even_when_the_next_row_passes(self):
        """T1 sees the launch button directly while the other path checks the weather."""
        g = self.g
        g.begin(50)
        self.player.place_wires(50)
        self.player.demonstrate(through=2)
        for pin in ("E", "T1"):
            self.player.click(board.point(g.pins[pin]))
        self.player.click((820, 694))
        for pin in ("A", "T1"):
            self.player.click(board.point(g.pins[pin]))
        self.player.click((1059, 532))
        self.assertEqual((g.live.inputs, g.live.actual, g.live.target), ("1101", "0110", "0100"))
        self.assertIsNone(board.signal_at(g, FLIGHT.center))
        self.player.click((1141, 532))
        self.assertTrue(g.live.passed)
        self.assertEqual((g.missed_tick.inputs, g.live.inputs), ("1101", "1110"))
        self.assertIn("Storm tick stored 10. Goal 00.", g.message)
        before = g.bits.copy(), g.wires.copy(), len(g.past), g.hints
        self.player.click(g.trace_tick_button.center)
        self.assertEqual((g.marked_case.pin, g.marked_case.inputs), ("T1", "1101"))
        self.assertIn("compare A with E", g.marked_case.advice)
        self.assertEqual(g.indication[0], board.point(g.pins["T1"]))
        self.assertEqual((g.bits, g.wires, len(g.past), g.hints), before)
        self.assertIsNone(g.missed_tick)
        for _ in range(2):
            self.player.click((50, 640))
        self.assertEqual((g.stage, g.live.inputs, g.hints), (2, "1110", 0))
        self.player.click((1141, 532))
        self.assertEqual((g.stage, g.live.inputs), (2, "1100"))
        self.assertIsNone(g.missed_tick)

    def test_number_keys_can_reproduce_a_partial_launch_failure_before_tick(self):
        g, p = self.g, self.player
        g.begin(50)
        p.place_wires(50)
        for pin in ("E", "P1"):
            p.click(board.point(g.pins[pin]))
        p.click((820, 694))
        p.click(board.point(g.pins["P1"]))
        p.meter_key(pg.K_1)
        self.assertEqual((g.start, g.bits["A"]), (g.pins["P1"], 0))
        p.click(board.point(g.pins["A"]))
        self.assertTrue(g.circuit.failed_cases)
        self.assertEqual(g.numbered_buttons, ("A", "B"))
        p.meter_key(pg.K_1, repeat=True)
        p.meter_key(pg.K_2, mod=pg.KMOD_CTRL)
        self.assertEqual(g.live.inputs, "0000")
        p.meter_key(pg.K_1)
        p.meter_key(pg.K_KP2)
        self.assertEqual((g.live.inputs, g.live.actual, g.live.target), ("1100", "0001", "0000"))
        p.click((845, 36))
        self.assertEqual(g.mode, "part_picker")
        p.app.draw()
        p.meter_key(pg.K_RETURN)
        self.assertEqual((g.mode, g.part_reference, g.pin_setting), ("sheet", "part", 3))
        self.assertTrue(g.sheet_module.is_controller)
        p.app.draw()
        p.meter_key(pg.K_2)
        self.assertEqual(g.pin_setting, 2)
        p.meter_key(pg.K_ESCAPE)
        self.assertEqual((g.live.inputs, g.live.actual), ("1100", "0001"))
        p.app.draw()
        p.meter_key(pg.K_t)
        self.assertEqual((g.missed_tick.inputs, g.live.inputs, g.hints), ("1100", "1101", 0))

    def test_wrong_data_on_a_complete_board_can_be_clocked_and_traced_with_t(self):
        g = self.g
        for n in (46, 47, 48):
            with self.subTest(n=n):
                g.begin(n)
                self.player.place_wires(n)
                g.remove(next(w for w in g.wires if g.pins["D0"] in w and
                              g.pins["E" if n == 48 else "A"] in w))
                self.player.click((983, 532))
                self.player.app.draw()
                self.assertIsNone(g.tick_key_target)
                for pin in ("-", "D0"):
                    self.player.click(board.point(g.pins[pin]))
                self.player.app.draw()
                self.assertIsNotNone(g.tick_key_target)
                self.player.meter_key(pg.K_t)
                self.assertEqual((g.stage, g.bits["Q0"]), (0, 0))
                self.assertIsNotNone(g.missed_tick)
                self.assertIn("Last tick stored 0. Goal 1.", g.message)
                before = g.bits.copy(), g.wires.copy(), len(g.past)
                self.player.click(g.trace_tick_button.center)
                if n == 48:
                    self.assertEqual(g.circuit.unused_output, "E")
                    self.assertEqual(g.marked_hole, g.pins["E"])
                    self.assertIn("bypassed", g.message)
                else:
                    self.assertEqual(g.marked_case.pin, "D0")
                self.assertEqual((g.bits, g.wires, len(g.past)), before)
                self.assertFalse(g.missed_tick or g.hints)

    def test_one_bit_trace_clears_on_input_change_and_never_replays_a_stale_click(self):
        g = self.g
        g.begin(46)
        self.player.place_wires(46)
        g.remove(next(w for w in g.wires if g.pins["D0"] in w))
        for pin in ("-", "D0"):
            self.player.click(board.point(g.pins[pin]))
        self.player.click((983, 532))
        self.player.click((1141, 532))
        sampled = g.missed_tick
        self.assertIsNotNone(sampled)
        self.assertIn("Last tick stored 0. Goal 1.", g.message)
        self.player.click((983, 532))
        self.assertIsNone(g.missed_tick)
        g.trace_tick(sampled)
        self.assertIsNone(g.indication)
        self.assertEqual((g.live.inputs, g.stage, g.hints), ("00", 0, 0))

    def test_clock_tasks_are_distinct_and_fit_their_checkboxes(self):
        g = self.g
        for i in STORY:
            g.begin(i)
            if "Q0" not in g.bits:
                continue
            labels = task_list(g)[0][1:]
            with self.subTest(stop=i):
                self.assertEqual(len(set(labels)), len(labels))
                for text in labels:
                    width = 156
                    if i in (43, 49, 50):
                        text, pair = text.rsplit(" ", 1)
                        self.assertIn(pair, ("00", "01", "11", "10"))
                        width = 112
                    self.assertLessEqual(font(14).size(text)[0], width)
                if "Q1" in g.bits:
                    self.assertEqual([m.pins[0] for m in ordered_lamps(g.level)], ["L1", "L0"])

    def test_every_atoll_task_recovers_from_every_input_and_memory_state(self):
        g = self.g
        for i in AURORA:
            g.begin(i)
            self.player.place_wires(i)
            for stage, (expected, _) in enumerate(g.trials):
                for state in product((0, 1), repeat=len(g.bits)):
                    with self.subTest(stop=i, stage=stage, state=state):
                        g.stage = stage
                        g.bits.update(zip(g.bits, state))
                        for _ in range(8):
                            action, _ = input_action(g.bits, g.trial[0])
                            if action == "Tick":
                                g.tick()
                            else:
                                g.toggle(action)
                            if g.stage > stage:
                                break
                        self.assertEqual(g.stage, stage + 1)
                        self.assertEqual(g.live.inputs, expected)
                        self.assertEqual(g.hints, 0)

    def test_storm_recovery_keeps_progress_and_waits_for_actual_lights(self):
        g = self.g
        g.begin(50)
        self.player.place_wires(50)
        self.player.demonstrate(through=2)
        self.assertEqual(g.live.actual[:2], "01")
        self.player.click((1059, 532))  # B raises the storm signal.
        self.player.click((1141, 532))
        self.assertEqual((g.stage, g.live.actual[:2]), (2, "00"))
        self.assertIn("twice", g.trial[1])
        # Recover the same next action after quitting and returning.
        g.begin(50)
        self.assertTrue(g.drafts.restore(g))
        self.assertEqual(g.stage, 2)
        self.assertIn("twice", g.trial[1])
        self.player.click((1059, 532))
        self.player.click((540, 133))  # The active checkbox doubles as Tick.
        self.assertEqual((g.stage, g.live.actual[:2]), (2, "01"))
        self.player.click((540, 133))
        self.assertEqual((g.stage, g.live.actual[:2]), (3, "11"))
        self.assertFalse(g.ready)
        self.player.click((735, 133))
        self.assertEqual((g.stage, g.live.actual[:2]), (4, "10"))
        self.assertTrue(g.ready)
        self.assertEqual(g.rating, 3)

    def test_hold_task_requires_a_call_that_was_already_lit(self):
        g = self.g
        g.begin(48)
        self.player.place_wires(48)
        self.player.demonstrate(through=1)
        g.toggle("B")
        g.tick()  # Clear the call before demonstrating hold.
        self.assertIn("Restore", g.trial[1])
        g.toggle("A")
        g.toggle("B")
        g.tick()
        self.assertEqual((g.stage, g.bits["Q0"]), (1, 0))
        g.toggle("A")
        g.tick()
        self.assertEqual((g.stage, g.bits["Q0"]), (1, 1))
        g.toggle("A")
        g.tick()
        self.assertEqual((g.stage, g.bits["Q0"]), (2, 1))

    def test_lamp_art_changes_and_every_contact_remains_reachable(self):
        g = self.g
        art = set()
        outlines = ({}, {})
        for i, level in enumerate(ALL_LEVELS):
            with self.subTest(stop=i):
                g.begin(i)
                g.place_all()
                g.draw()
                self.assertFalse(g.installing)
                for m, slot in zip(level.modules, g.slots, strict=True):
                    if slot is None:
                        self.assertTrue(m.optional)
                        continue
                    if m.led:
                        self.assertTrue(m.fixture)
                        off = pg.image.tobytes(pixel_part(m, (0,)), "RGBA")
                        on = pg.image.tobytes(pixel_part(m, (1,)), "RGBA")
                        self.assertNotEqual(off, on)
                        self.assertNotIn(m.fixture, art)
                        art.add(m.fixture)
                        for active, known in enumerate(outlines):
                            sprite = pixel_part(m, (active,))
                            shape = tuple(sprite.get_at((x, y)).a > 0 for x in range(14, 41) for y in range(18))
                            self.assertNotIn(shape, known, f"{m.fixture} and {known.get(shape)} share a silhouette")
                            known[shape] = m.fixture
                    for pin in m.terminals:
                        h = g.pins[pin]
                        x, y = board.point(h)
                        for dx, dy in ((0, 0), (0, -7), (7, 0), (0, 7), (-7, 0)):
                            target = board.target_at(g, (x + dx, y + dy))
                            self.assertEqual(target, (h, None), (i, pin, dx, dy))
        self.assertGreaterEqual(len(art), 50)

    def test_badges_and_gate_silhouettes_are_distinct_without_color(self):
        for images in ([badge(i) for i in range(1, len(LABS) + 1)],
                       [symbol(op) for op in ("NOT", "OR", "AND", "XOR", "NAND", "NOR", "DFF")]):
            shapes = {tuple(s.get_at((x, y)) != pg.Color(NIGHT) and s.get_at((x, y)).a > 0
                            for x in range(s.get_width()) for y in range(s.get_height())) for s in images}
            self.assertEqual(len(shapes), len(images))

    def test_light_is_visible_on_the_smallest_card_without_color_or_motion(self):
        """Exclude the corner sparks. The objective itself needs a visible change."""
        for level in ALL_LEVELS:
            for m in ordered_lamps(level):
                with self.subTest(fixture=m.fixture):
                    states = []
                    for active in (0, 1):
                        # Use the central 19 columns of the unscaled 27 × 18 case.
                        face = pg.Surface((19, 18))
                        face.fill("#194c50")
                        face.blit(pixel_part(m, (active,)), (0, 0), (18, 0, 19, 18))
                        states.append(pg.transform.grayscale(face))
                    off, on = states
                    brighter = sum(
                        on.get_at((x, y)).r - off.get_at((x, y)).r >= 85
                        for x in range(19) for y in range(18)
                    )
                    self.assertGreaterEqual(brighter, 18)

    def test_objective_cards_fit_both_terminals_and_name_the_lamp(self):
        g = self.g
        for n, level in enumerate(ALL_LEVELS):
            if not ordered_lamps(level):
                continue
            g.begin(n)
            for m in ordered_lamps(level):
                with self.subTest(stop=n, fixture=m.fixture):
                    idx = level.modules.index(m)
                    if level.open_gates:
                        g.inventory_page = board.card_index(g, idx) // board.INVENTORY_PAGE
                    rect = board.card(g, idx)
                    with patch.object(g.c, "text", wraps=g.c.text) as text:
                        board.inventory(g)
                    lines = [call for call in text.call_args_list if rect.collidepoint(call.args[1:3])]
                    self.assertEqual(len(lines), 2)
                    self.assertEqual(lines[0].args[0], fixture_name(m))
                    self.assertIn(" ".join(m.pins), lines[1].args[0])
                    self.assertIn(m.label.split()[0], lines[1].args[0])
                    for call in lines:
                        self.assertLessEqual(font(call.args[3]).size(call.args[0])[0], call.kwargs["width"])
                    tip = part_tip(m)
                    self.assertIn(m.label, tip)
                    self.assertIn(fixture_name(m), tip)
                    self.assertLessEqual(font(14).size(tip)[0], 704)

    def test_hover_links_readout_card_body_and_both_pads_without_picking_up_a_part(self):
        g = self.g
        g.c.reduced_motion = True
        for n in (4, 13, 29, 31, 35, 36, 43, 49, 50):
            g.begin(n)
            g.place_all()
            for j, m in enumerate(ordered_lamps(g.level)):
                with self.subTest(stop=n, fixture=m.fixture):
                    i = g.level.modules.index(m)
                    readout = (1000 + 146 * j, 326)
                    for pos in (readout, board.card(g, i).center, board.body(g, i).center):
                        g.pointer = pos
                        self.assertEqual(board.lamp_at(g), i)
                        g.draw()
                        for pin in m.pins:
                            x, y = board.point(g.pins[pin])
                            self.assertEqual(g.c.screen.get_at((x + 13, y)), pg.Color("#e99413"))
                            self.assertEqual(board.target_at(g, (x, y)), (g.pins[pin], None))
                    self.assertIsNone(board.card_at(g, readout))
                    self.player.click(readout)
                    self.assertIsNone(g.moving)
                    self.assertIsNone(g.start)
                    if n in (35, 13, 36):
                        # The picture zooms to this lamp. Check its pads there,
                        # then fit the board for the next lamp's 100% coordinates.
                        self.assertEqual(g.view.framed, i)
                        g.draw()
                        for pin in m.pins:
                            x, y = board.point(g.pins[pin])
                            self.assertEqual(g.c.screen.get_at(g.view.screen((x + 13, y))), pg.Color("#e99413"))
                        self.player.click((828, 694))
                        self.assertEqual(g.view.crop, board.BOARD)
                    g.start = g.pins[m.pins[0]]
                    self.assertIsNone(board.lamp_at(g))
                    g.start = None

    def test_remote_card_and_live_pair_locate_both_lamps_without_lifting_them(self):
        g, click = self.g, self.player.click

        def hover(pos):
            self.player.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
            self.player.app.draw()

        g.begin(49)
        g.place_all()
        lamps = ordered_lamps(g.level)
        i = g.level.modules.index(lamps[0])
        click(board.body(g, i).center)
        click((903, 641))
        click(board.block(2).center)
        click((751, 641))
        self.assertEqual(g.page, 0)
        before = g.wires.copy(), g.slots.copy(), g.bits.copy(), len(g.past)
        click(board.card(g, i).center)
        self.assertEqual((g.page, g.view.framed, g.moving), (1, i, None))
        for j in (1, 0):
            hover((999 + 146 * j, 326))
            self.player.meter_key(pg.K_f)
            lamp = lamps[j]
            self.assertEqual((g.page, g.view.framed, g.moving), (1 - j, g.level.modules.index(lamp), None))
            self.assertEqual((g.wires, g.slots, g.bits, len(g.past)), before)
            for pin in lamp.pins:
                pos = g.view.screen(board.point(g.pins[pin]))
                self.assertTrue(board.BOARD.collidepoint(pos))
                hover(pos)
                self.assertEqual(board.target_at(g, g.pointer)[0], g.pins[pin])

    def test_warning_precedes_a_short_and_undo_recovers(self):
        g = self.g
        g.begin(4)
        g.place_all()
        pins = g.pins
        warn = lambda a, b: wire_preview(g.circuit, pins[a], pins[b])
        self.assertIn("Short", warn("+", "-"))
        self.assertIn("bypass", warn("A1", "K1"))
        self.assertIsNone(warn("A1", "R2"))
        self.assertIn("A1", part_tip(g.level.modules[0]))
        _, page, col, row = pins["A1"]
        same = hole(page, col, 0 if row < 5 else 9)
        self.assertIn("optional", wire_preview(g.circuit, pins["A1"], same))
        self.assertFalse(g.wires)
        self.player.click(board.point(pins["+"]))
        self.player.click(board.point(pins["-"]))
        self.assertTrue(g.circuit.short)
        self.player.click((54, 642))
        self.assertFalse(g.circuit.short)
        self.player.place_wires(4)
        self.assertTrue(g.ready)
        self.assertEqual(g.hints, 0)

    def test_dock_previews_both_ends_and_keeps_alternate_solutions(self):
        g = self.g
        g.begin(0)
        g.dock.skip_setup()
        pins = g.pins

        def preview(h):
            event = pg.event.Event(pg.MOUSEMOTION, pos=board.point(h), rel=(0, 0), buttons=(0, 0, 0))
            self.player.app.event(event)
            with patch.object(g.c, "text", wraps=g.c.text) as text:
                self.player.app.draw()
            return " ".join(call.args[0] for call in text.call_args_list
                            if call.args[1] < 735 and 676 < call.args[2] < 715)

        self.player.click(board.point(pins["+"]))
        before = g.snapshot(), len(g.past), g.start
        for dest in ("R1", "R2", "A"):
            line = preview(pins[dest])
            self.assertIn("Top +", line)
            self.assertIn(f"{dest}  (", line)
            self.assertIn("Click to connect", line)
            self.assertEqual(g.dock.next_step().pin, dest)
            self.assertIn(f"Try {dest}.", g.dock.next_step().action)
        blank = hole(0, 0, 0)
        self.assertIn("empty", preview(blank))
        self.assertIn("gold ring", preview(pins["K"]))
        self.assertEqual(g.dock.next_step().pin, "R1")
        self.assertIn("Short circuit", preview(pins["-"]))
        self.assertEqual((g.snapshot(), len(g.past), g.start), before)

        # The LED-first path through a spare hole leaves either resistor orientation open.
        strip_hole = hole(0, pins["A"][2], 0)
        self.assertIn(f"A  ({board.address(strip_hole)})", preview(strip_hole))
        self.assertEqual(g.dock.next_step().pin, "A")
        self.player.click(board.point(strip_hole))
        self.player.click(board.point(strip_hole))
        self.assertIn("select the existing wire", preview(pins["+"]))
        self.player.click(board.point(pins["+"]))
        self.assertIsNotNone(g.selected)
        self.assertEqual(len(g.wires), 1)
        self.player.click(board.point(pins["K"]))
        self.assertIn("Click to connect", preview(pins["R2"]))
        self.assertEqual(g.dock.next_step().pin, "R2")
        self.assertIn("without a resistor", preview(pins["-"]))
        self.player.click(board.point(pins["R2"]))
        self.player.click(board.point(pins["R1"]))
        self.player.click(board.point(pins["-"]))
        self.assertTrue(g.ready)
        self.assertEqual(g.hints, 0)

    def test_contact_labels_follow_the_strip_and_board(self):
        pins = {"A": hole(0, 2, 1), "R2": hole(0, 2, 4), "K": hole(1, 2, 2)}
        self.assertTrue(contact_label(pins, pins["R2"]).startswith("R2 "))
        self.assertIn("A +1", contact_label(pins, hole(0, 2, 0)))
        self.assertEqual(contact_label(pins, hole(1, 2, 0)), "K  (B2 / A3)")
        self.assertEqual(contact_label(pins, hole(0, 2, 5)), "B1 / F3")

    def test_ferry_clears_the_title_controls_dialogue_and_lights(self):
        sky = aurora_story
        self.assertEqual(sky.approach(sky.TOUCHDOWN), (1020, 252, 3))
        self.assertEqual(sky.approach(20), sky.approach(sky.TOUCHDOWN))
        # Allow space around the controls even during the largest flying frames.
        protected = pg.mask.Mask((1280, 310))
        for r in ((29, 25, 566, 62), (1082, 25, 166, 55), (38, 196, 730, 114),
                  (790, 182, 106, 75), (1144, 182, 106, 75)):
            protected.draw(pg.mask.Mask(r[2:], fill=True), r[:2])
        for i in range(217):
            age = i / 60
            x, y, scale = sky.approach(age)
            frame = 0 if age >= sky.TOUCHDOWN else 1 + int(age * 10) % 4
            image = pg.transform.scale_by(sky.sky_ferry(frame), scale)
            pos = image.get_rect(centerx=x, top=y - round(41 * scale)).topleft
            self.assertIsNone(protected.overlap(pg.mask.from_surface(image), pos), age)

    def test_flight_story_hands_match_each_lamp_and_replay_without_a_tick(self):
        g = self.g
        for n in (49, 50):
            g.begin(n)
            g.place_all()
            g.tell()
            before = g.snapshot(), g.bits.copy(), g.stage, len(g.past), g.hints

            def check(age, pair):
                g.story.since = g.time - age
                with patch.object(six_seven, "signal", wraps=six_seven.signal) as hands, \
                        patch.object(aurora_story, "draw_signal", wraps=aurora_story.draw_signal) as lights:
                    g.draw()
                self.assertEqual(hands.call_args.args[4], pair)
                self.assertEqual([(call.args[1].pins[0], int(call.args[3])) for call in lights.call_args_list],
                                 [("L1", int(pair[0])), ("L0", int(pair[1]))])

            if n == 50:
                check(2, "00")  # The storm keeps both lights dark.
                g.story.step()
            for j, pair in enumerate(ORBIT):
                check(.9 * j + .3, pair)
            check(3.9, "00" if n == 49 else "10")
            if n == 50:
                g.tell(kind="finale")
                for j, pair in enumerate(ORBIT):
                    check(.9 * j + .3, pair)
                g.story.key(pg.K_RIGHT)
                check(.01, "10")  # A fast reader still sees the landed ferry.
                g.story.key(pg.K_LEFT)
                check(.01, "00")
            g.story.key(pg.K_ESCAPE)
            self.assertEqual(g.mode, "play")
            self.assertEqual((g.snapshot(), g.bits, g.stage, len(g.past), g.hints), before)

    def test_six_seven_follows_the_stored_pair_in_practice_and_the_real_lights_in_play(self):
        g = self.g
        for n in (49, 50):
            g.begin(n)
            g.teach()
            with patch.object(six_seven, "signal", wraps=six_seven.signal) as hands:
                for pair in (*ORBIT, "00"):
                    if n == 50:
                        g.example.bits.update(A=1, B=1)
                        g.draw()
                        self.assertEqual(hands.call_args.args[4], pair)
                        g.example.bits.update(B=0)
                    g.draw()
                    self.assertEqual(hands.call_args.args[4], pair)
                    g.example.tick()
            g.back()
            self.player.place_wires(n)
            if n == 50:
                self.player.meter_key(pg.K_1)
            for pair in (*ORBIT, "00"):
                with patch.object(six_seven, "sprite", wraps=six_seven.sprite) as sprite:
                    g.draw()
                    sprite.assert_any_call(six_seven.SIGNALS[pair], 44)
                g.tick()

    def test_reduced_motion_story_is_still_on_every_page_including_the_landing(self):
        g = self.g
        self.player.app.settings["reduced_motion"] = g.c.reduced_motion = True
        for n, kind in [*((n, "intro") for n in AURORA), (50, "finale")]:
            g.begin(n)
            g.tell(kind=kind)
            for _ in g.story.lines:
                g.draw()
                before = pg.image.tobytes(g.c.screen, "RGB")
                g.advance(1.37)
                g.draw()
                self.assertEqual(before, pg.image.tobytes(g.c.screen, "RGB"))
                g.story.step()

    def test_fifth_guide_respects_reduced_motion(self):
        g = self.g
        g.c.reduced_motion = True
        g.visit(4)
        g.draw()
        before = pg.image.tobytes(g.c.screen, "RGB")
        g.advance(1.35)
        g.draw()
        self.assertEqual(before, pg.image.tobytes(g.c.screen, "RGB"))
