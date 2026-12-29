"""Reach the live two-input selector through the actual campaign entry."""

from itertools import product
from unittest.mock import patch

from battery_quest.common.wiring import TOP_PLUS, hole, strip
from battery_quest.island import lesson_zoom, route_guide, selector_board, selector_diagnosis, selector_round
from battery_quest.island.island_drafts import Drafts
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_route import STORY
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui
from tests.island.test_island import BUILDS, build


class SelectorRoundTests(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.g.best.update(dict.fromkeys(STORY[:26], 3))

    def start(self):
        self.g.choose(14)
        self.frame(.9)
        self.assertEqual(self.g.mode, "story")
        self.key(pg.K_ESCAPE, .9)
        self.assertEqual(self.g.mode, "selector")

    def resume(self):
        g = self.g
        g.show_map()
        self.frame()
        g.drafts = Drafts(g.drafts.path)
        g.begin(37)
        g.choose(14)
        self.frame(.8)

    def tap(self, pin):
        self.click(lesson_zoom.point(self.g.selector, route_guide.CONTROLS[pin].center))

    def test_two_checked_observations_and_resume_without_a_wiring_detour(self):
        self.start()
        g = self.g
        self.assertEqual((g.live.inputs, g.stage, g.hints), ("000", 0, 0))
        self.assertEqual(len(g.wires), g.circuit.effective_par)
        self.assertFalse(g.circuit.error or g.circuit.bare_leds)
        self.assertTrue(all(row.passed for row in g.circuit.rows))
        before = g.snapshot()
        self.click(selector_round.CHECK.center)
        self.assertEqual(g.stage, 0)
        self.assertNotIn(14, g.best)
        self.tap("A")
        self.assertEqual((g.live.inputs, g.live.actual), ("100", "1"))
        self.key(pg.K_RETURN)
        self.assertEqual(g.stage, 1)
        self.resume()
        self.assertEqual((g.mode, g.live.inputs, g.stage), ("selector", "100", 1))
        self.key(pg.K_d)
        self.assertEqual((g.mode, g.sheet_return), ("sheet", "selector"))
        self.key(pg.K_ESCAPE)
        self.player.meter_key(pg.K_KP3)
        self.player.meter_key(pg.K_RETURN, repeat=True)
        self.frame()
        self.assertEqual((g.stage, g.live.inputs, g.live.actual), (1, "101", "0"))
        self.click(selector_round.CHECK.center)
        self.assertTrue(g.ready)
        self.assertEqual(g.snapshot(), before)
        self.assertNotIn(14, g.best)
        self.key(pg.K_RETURN)
        self.assertEqual((g.mode, g.stage, g.hints), ("selector_diagnosis", 2, 0))
        self.assertNotIn(14, g.best)

    def test_wrong_route_feedback_tracks_c_before_highlighting_a_setup_change(self):
        self.start()
        g = self.g
        selector = g.selector
        before = g.snapshot()

        self.key(pg.K_2)
        self.tap("C")
        self.click(selector_round.CHECK.center)
        self.assertEqual((g.live.inputs, g.live.actual, g.stage), ("011", "1", 0))
        self.assertEqual(selector.instruction()[0], "This check uses A")
        self.assertIn("The lamp copies B now", selector.instruction()[1])
        self.assertIsNone(selector.next_input)

        self.tap("A")
        self.assertIn("The lamp copies B now", selector.instruction()[1])
        self.assertIsNone(selector.next_input)
        self.key(pg.K_3)
        self.assertEqual(selector.next_input, ("B", "Turn B off"))
        self.assertEqual(selector.instruction()[0], "C picks A")
        self.tap("B")
        self.key(pg.K_RETURN)
        self.assertEqual((g.live.inputs, g.live.actual, g.stage), ("100", "1", 1))
        self.assertEqual(selector.instruction()[0], "This check uses B")
        self.assertIn("The lamp copies A now", selector.instruction()[1])
        self.assertIsNone(selector.next_input)

        self.tap("A")
        self.key(pg.K_RETURN)
        self.assertEqual((g.live.inputs, g.live.actual, g.stage), ("000", "0", 1))
        self.assertIn("The lamp copies A now", selector.instruction()[1])
        self.assertIsNone(selector.next_input)
        self.tap("C")
        self.assertEqual(selector.next_input, ("A", "Turn A on"))
        self.assertEqual(selector.instruction()[0], "C picks B")
        self.tap("A")
        self.assertTrue(g.can_record)
        self.key(pg.K_RETURN)
        self.assertTrue(g.ready)
        self.assertEqual(g.snapshot(), before)

    def test_separate_selector_wires_and_map_views_with_real_lamp_readings(self):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = True
        self.start()
        g = self.g
        for a, b, c in product((0, 1), repeat=3):
            for name, bit in zip("ABC", (a, b, c), strict=True):
                if g.bits[name] != bit:
                    self.tap(name)
            self.assertEqual(g.selector.result, {"L": (a, b)[c]})
            self.assertEqual(g.is_lit("L"), bool((a, b)[c]))
        self.click(selector_round.MAP.center)
        self.assertEqual(g.mode, "map")
        g.choose(14)
        self.frame()
        self.assertEqual((g.mode, g.live.inputs), ("selector", "111"))
        self.click(selector_round.BOARD.center)
        self.assertEqual(g.mode, "play")
        self.click(ui.QUICK_EXPLAIN.center)
        self.assertEqual(g.mode, "selector")
        self.player.meter_key(pg.K_b)
        self.player.meter_key(pg.K_3)  # A key in the same frame cannot edit the hidden board.
        self.frame()
        self.assertEqual((g.mode, g.live.inputs), ("play", "111"))
        g.remove(next(iter(g.wires)))
        self.assertTrue(g.circuit.error)
        self.key(pg.K_b)
        self.assertEqual(g.mode, "play")
        self.assertEqual(g.stage, 0)
        self.assertNotIn(14, g.best)

    def test_queued_check_and_double_click_do_not_trigger_finish(self):
        self.start()
        self.key(pg.K_1)
        self.key(pg.K_RETURN)
        self.key(pg.K_3)
        check = selector_round.CHECK.center
        self.player.click(check)
        self.assertTrue(self.g.ready)
        self.player.meter_key(pg.K_KP_ENTER)
        self.assertEqual(self.g.mode, "selector")
        self.frame(.03)
        self.click(check)
        self.assertEqual(self.g.mode, "selector")
        self.assertNotIn(14, self.g.best)
        self.click(check)
        self.assertEqual(self.g.mode, "selector_diagnosis")
        self.assertNotIn(14, self.g.best)

    def test_docked_button_and_settings_return_wait_for_visible_selector(self):
        self.start()
        self.key(pg.K_b)
        self.key(pg.K_F2, .8)
        self.assertTrue(self.ui.panels)
        self.click(selector_round.SELECTOR_BUTTON.center)
        self.assertEqual(self.g.mode, "selector")
        self.key(pg.K_1)
        self.key(pg.K_F10)
        self.assertTrue(self.app.settings_open)
        self.player.meter_key(pg.K_ESCAPE)
        self.player.meter_key(pg.K_RETURN)
        self.assertFalse(self.app.settings_open)
        self.assertEqual(self.g.stage, 0)
        self.frame()
        self.key(pg.K_RETURN)
        self.assertEqual(self.g.stage, 1)

    def test_cancel_extra_wire_review_then_remove_lamp_and_resume(self):
        self.start()
        g = self.g
        self.key(pg.K_b)
        for row in (TOP_PLUS, 6):
            self.use(board.point(hole(0, 27, row)))
        self.assertGreater(len(g.wires), g.circuit.effective_par)
        self.key(pg.K_b)
        for key in (pg.K_1, pg.K_RETURN, pg.K_3, pg.K_RETURN, pg.K_RETURN):
            self.key(key)
        self.assertEqual(g.mode, "confirm")
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "play")
        self.assertIsNone(g.selector)
        lamp = next(i for i, module in enumerate(g.level.modules) if module.led)
        self.use(board.body(g, lamp).center, button=3)
        self.assertTrue(g.circuit.error)
        self.assertEqual(g.live.actual, "?")
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "map")
        self.assertNotIn("selector", g.drafts.boards[14])
        g.choose(14)
        self.frame()
        self.assertEqual(g.mode, "play")
        self.assertIsNone(g.slots[lamp])
        self.assertNotIn(14, g.best)

    def test_older_alternate_build_keeps_its_layout_and_missing_supply_stays_visible(self):
        self.begin(14)
        g = self.g
        g.wires = dict.fromkeys(build(g.pins, BUILDS[14], alternate=True), "Orange")
        g.update()
        self.assertFalse(g.circuit.error)
        self.key(pg.K_1)
        self.key(pg.K_RETURN)
        if g.mode == "flow":
            self.key(pg.K_SPACE)
        self.assertEqual(g.stage, 1)
        before = g.snapshot()
        self.resume()
        self.assertEqual((g.mode, g.snapshot(), g.stage), ("play", before, 1))
        self.key(pg.K_b)
        self.assertEqual(g.mode, "selector")
        self.key(pg.K_b)
        self.assertEqual(g.snapshot(), before)
        g.remove(next(wire for wire in g.wires if any(
            strip(h) == strip(g.pins["N-"]) for h in wire)))
        self.assertTrue(g.circuit.error)
        self.key(pg.K_b)
        self.assertEqual(g.mode, "play")
        self.assertNotIn(14, g.best)

    def check_routes(self):
        self.start()
        for key in (pg.K_1, pg.K_RETURN, pg.K_3, pg.K_RETURN):
            self.key(key)
        self.assertTrue(self.g.ready)

    def test_relay_requires_a_distinguishing_test_and_a_verified_repair(self):
        g = self.g
        self.check_routes()
        before = g.snapshot(), g.bits.copy(), g.stage, tuple(g.circuit.rows)
        saved = g.drafts.path.read_bytes()
        with patch.object(selector_diagnosis, "choice", return_value="A"):
            self.key(pg.K_RETURN)
        relay = g.selector_diagnosis
        self.key(pg.K_RETURN)
        self.key(pg.K_4)
        self.assertEqual(relay.last, ("000", "0", "0"))
        self.assertFalse(relay.informative)
        self.assertIsNone(relay.fitted)
        # Stock cycling can find a useful test, but cannot do the repair.
        for key in (pg.K_1, pg.K_2, pg.K_1, pg.K_3, pg.K_1, pg.K_2, pg.K_1):
            self.key(key)
            self.key(pg.K_RETURN)
        self.assertTrue(relay.informative)
        self.assertNotIn(14, g.best)
        self.click(selector_diagnosis.REPAIRS[1].center)
        self.click(selector_diagnosis.ACTION.center)
        self.assertEqual(relay.verified, 6)
        self.assertEqual(relay.last, ("100", "1", "0"))
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "selector")
        self.key(pg.K_RETURN)
        self.assertIs(g.selector_diagnosis, relay)
        self.assertEqual(relay.verified, 6)
        self.assertEqual(g.drafts.path.read_bytes(), saved)
        self.key(pg.K_4)
        self.player.meter_key(pg.K_RETURN)
        self.player.meter_key(pg.K_RETURN)
        self.assertTrue(relay.done)
        self.assertNotIn(14, g.best)
        self.frame()
        self.click(selector_diagnosis.ACTION.center)
        self.assertEqual((g.mode, g.best[14], g.hints), ("win", 3, 0))
        self.assertEqual((g.snapshot(), g.bits, g.stage, tuple(g.circuit.rows)), before)

    def test_wires_resume_can_use_a_matching_reading_to_identify_the_other_lead(self):
        g = self.g
        self.check_routes()
        self.key(pg.K_b)
        self.assertEqual(g.mode, "play")
        baseline = g.snapshot()
        self.resume()
        self.assertTrue(g.ready)
        if g.mode == "selector":
            self.key(pg.K_b)
        with patch.object(selector_diagnosis, "choice", return_value="B"):
            self.key(pg.K_RETURN, 2)
            if g.mode == "flow":
                self.key(pg.K_SPACE)
        self.assertEqual(g.mode, "selector_diagnosis")
        self.click(selector_diagnosis.SWITCHES[0].center)
        self.click(selector_diagnosis.ACTION.center)
        self.assertEqual(g.selector_diagnosis.last, ("100", "1", "1"))
        self.assertTrue(g.selector_diagnosis.informative)
        self.key(pg.K_5)
        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.assertEqual((g.mode, g.best[14], g.snapshot()), ("win", 3, baseline))

    def test_service_relay_uses_real_safe_rows_for_both_grounded_leads(self):
        for grounded in (None, "A", "B"):
            with self.subTest(grounded=grounded):
                circuit = selector_board.service_circuit(ALL_LEVELS[14], grounded)
                self.assertFalse(circuit.short or circuit.bare_leds)
                self.assertEqual(len(circuit.rows), 8)
                for row in circuit.rows:
                    which = int(row.inputs[2])
                    selected = "AB"[which]
                    actual = "0" if selected == grounded else row.inputs[which]
                    self.assertEqual(row.actual, actual)
                    self.assertEqual(row.passed, actual == row.inputs[which])
