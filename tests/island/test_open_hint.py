"""Open the free gate experiment through Check and real practice controls."""

import unittest

import pygame as pg

from battery_quest.island import enable_hint, island_board as board, open_hint, power_hint, row_hint
from battery_quest.island.gate_display import gate_values
from battery_quest.island.island_pulse import along, arc_lengths
from tests.island import test_campaign as play


class OpenHintPlay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.app, self.game = self.player.app, self.player.g

    def frame(self, seconds=.25):
        self.app.advance(seconds)
        self.app.draw()

    def key(self, key, *, repeat=False, mod=0):
        for kind in (pg.KEYDOWN, pg.KEYUP):
            self.app.event(pg.event.Event(kind, key=key, repeat=repeat, mod=mod))

    def click(self, pos):
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(kind, pos=pos, button=1))

    def start(self, level, plan, *, steady=False, alternate=False):
        g = self.game
        self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
        g.begin(level)
        self.player.click((1171, 44))
        self.assertFalse(g.installing)
        self.connect(plan, alternate)
        return next(part for part in g.level.modules if part.op)

    def connect(self, plan, alternate=False):
        for lead in play.build(self.game.pins, plan, alternate=alternate):
            for contact in lead:
                self.player.click(board.point(contact))
            self.assertIn(lead, self.game.wires)

    def state(self):
        g = self.game
        return g.snapshot(), g.view.crop.copy(), g.past[:], g.future[:], g.bits.copy(), g.hints, g.best.copy()

    def open_visit(self):
        self.player.check_circuit()
        self.frame()
        baseline = self.state()
        self.key(pg.K_h)
        visit = self.game.hint_visit
        self.assertIsNotNone(visit)
        return visit, baseline

    def remove_supply(self, pin):
        g = self.game
        wire = next(w for w in g.wires if g.pins[pin] in w)
        path = board.paths(g)[wire]
        lengths = arc_lengths(path)
        for distance in range(8, int(lengths[-1]) - 8, 3):
            _, spot = along(path, lengths, distance)
            if board.target_at(g, spot) == (None, wire):
                self.player.click(spot, button=3)
                break
        self.assertNotIn(wire, g.wires)

    def test_and_open_input_practice_first_paint_and_lossless_return(self):
        gate = self.start(8, "A P1, P L, K R1, R2 -", alternate=True)
        g = self.game
        self.assertEqual(gate_values(g, gate), ((0, None, None), (True, True)))
        visit, baseline = self.open_visit()
        practice = visit.illustration
        self.assertIsInstance(practice, open_hint.OpenPractice)
        self.assertEqual((practice.pin, visit.target), ("P2", g.pins["P2"]))
        self.assertEqual((practice.bit, practice.output), (None, None))
        self.frame(.8)
        self.key(pg.K_RETURN)
        self.key(pg.K_KP_ENTER)
        self.key(pg.K_KP3)
        self.click(open_hint.SOURCES[1].center)
        self.assertEqual((visit.page, practice.bit), (1, None))

        self.frame(.01)
        self.click(open_hint.SOURCES[1].center)
        self.assertEqual((practice.bit, practice.output), (0, 0))
        self.key(pg.K_KP3)
        self.assertEqual((practice.bit, practice.output), (1, 0))
        self.key(pg.K_1, repeat=True)
        self.key(pg.K_1, mod=pg.KMOD_CTRL)
        self.assertEqual(practice.bit, 1)
        self.click(open_hint.OPTIONS[0].center)
        self.assertEqual((practice.bit, practice.output), (None, None))

        self.frame()
        self.key(pg.K_RETURN)
        self.frame()
        self.key(pg.K_2)
        self.assertEqual((visit.page, practice.bit), (2, None))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.frame(.72)
        self.assertIsNone(g.hint_visit)
        self.assertEqual(self.state(), baseline)
        self.assertEqual(gate_values(g, gate), ((0, None, None), (True, True)))
        self.connect("B P2", alternate=True)
        self.assertEqual(gate_values(g, gate), ((0, 0, 0), (True, True)))
        self.assertFalse(g.circuit.error)

    def test_zoom_shows_the_real_open_input_after_trying_a_practice_bit(self):
        for steady in (False, True):
            self.start(8, "A P1, P L, K R1, R2 -", steady=steady, alternate=steady)
            visit, before = self.open_visit()
            self.frame(.85)
            self.key(pg.K_RETURN)
            self.frame()
            self.key(pg.K_3)
            self.assertEqual(visit.illustration.bit, 1)
            self.key(pg.K_z)
            self.assertFalse(visit.zoomed)
            self.key(pg.K_RETURN)
            self.frame(.025)
            self.key(pg.K_z)
            self.frame()
            self.assertTrue(visit.zoomed)
            pins = visit.gate_map
            self.assertEqual(pins.pin, "P2")
            self.assertEqual(pins.pins, ("P1", "P+", "P2", "P-", "P"))
            self.assertEqual(pins.readings, {"P1": 0, "P+": 1, "P2": None, "P-": 0, "P": None})
            self.assertEqual(visit.zoom_view.address, board.address(self.game.pins["P2"]))
            self.key(pg.K_LEFT)
            self.frame()
            self.assertEqual((visit.page, visit.zoomed, visit.illustration.bit), (1, False, 1))
            self.key(pg.K_ESCAPE)
            self.frame(.8)
            self.assertEqual(self.state(), before)

    def test_enabled_not_can_invert_a_real_low_but_has_no_output_for_open(self):
        gate = self.start(7, "N L, K R1, R2 -", steady=True)
        g = self.game
        self.assertEqual(gate_values(g, gate), ((None, None), (True, True)))
        visit, baseline = self.open_visit()
        practice = visit.illustration
        self.assertIsInstance(practice, open_hint.OpenPractice)
        self.assertEqual((practice.pin, practice.bit, practice.output), ("N1", None, None))
        self.frame()
        self.player.click(visit.controls[2].center)
        self.frame(0)
        self.key(pg.K_KP2)
        self.assertEqual((practice.bit, practice.output), (0, 1))
        self.frame(.12)
        area = pg.Rect(109, 75, 1062, 489)
        first = pg.image.tobytes(g.c.screen.subsurface(area), "RGB")
        self.frame(.63)
        self.assertEqual(pg.image.tobytes(g.c.screen.subsurface(area), "RGB"), first)
        self.key(pg.K_KP3)
        self.assertEqual((practice.bit, practice.output), (1, 0))
        self.key(pg.K_ESCAPE)
        self.frame()
        self.assertEqual(self.state(), baseline)

    def test_a_second_unknown_input_is_not_filled_in_by_practice(self):
        self.start(8, "P L, K R1, R2 -")
        visit, _ = self.open_visit()
        practice = visit.illustration
        self.assertEqual(practice.pin, "P1")
        self.frame(.8)
        self.key(pg.K_RETURN)
        self.frame(.01)
        self.key(pg.K_2)
        self.assertEqual((practice.bit, practice.output), (0, None))
        self.key(pg.K_3)
        self.assertEqual((practice.bit, practice.output), (1, None))

    def test_grounded_wrong_row_and_missing_supply_keep_their_own_explanations(self):
        for pin in ("N+", "N-"):
            with self.subTest(pin=pin):
                self.start(7, "A N1, N L, K R1, R2 -")
                self.remove_supply(pin)
                visit, _ = self.open_visit()
                self.assertEqual(visit.target, self.game.pins[pin])
                if pin == "N-":
                    self.assertIsInstance(visit.illustration, enable_hint.EnablePractice)
                else:
                    self.assertIsInstance(visit.illustration, power_hint.PowerPractice)
                    self.assertEqual(visit.illustration.links, [False, True])
                self.key(pg.K_ESCAPE)
                self.frame(.8)

        gate = self.start(8, "A P1, P2 -, P L, K R1, R2 -", alternate=True)
        self.assertEqual(gate_values(self.game, gate), ((0, 0, 0), (True, True)))
        visit, _ = self.open_visit()
        self.assertIsInstance(visit.illustration, row_hint.RowPractice)
        checked = visit.illustration.checked
        self.assertEqual((checked.inputs, checked.actual, checked.target), ("11", "0", "1"))
        self.assertEqual(checked.levels["P2"], 0)
        self.assertTrue(all(row.levels["P2"] == 0 for row in visit.illustration.rows.values()))
