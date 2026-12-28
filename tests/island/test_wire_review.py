"""Free, optional wire savings on working campaign builds."""

import unittest

from battery_quest.common.wiring import LOWER_MINUS, hole, normalized_wire, valid_hole
from battery_quest.island import island_board as board
from battery_quest.island.island_board import point
from battery_quest.island.island_trim import AFTER, BACK, BEFORE, NEXT, PREVIEW, USE, shorter_route
from battery_quest.island.island_trials import experiment_key
from battery_quest.workbench import board_workspace as ui
from tests.island import test_campaign as play
from tests.island.test_board_workspace import BoardWindowFixture

pg = play.pg


class WireReviewChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.g = self.player.g

    def test_preview_is_read_only_and_keeps_the_camera_and_history(self):
        p, g = self.player, self.g
        g.begin(1)
        p.place_wires(1)
        for row in (0, 3):
            p.click(point(hole(0, 0, row)))
        p.click((898, 694))
        self.assertGreater(g.view.zoom, 1)
        p.check_circuit()
        self.assertEqual(g.mode, "confirm")
        before = g.snapshot(), list(g.past), g.view.crop.copy(), g.drafts.path.read_bytes()
        p.meter_key(pg.K_f, repeat=True)
        p.meter_key(pg.K_f, mod=pg.KMOD_CTRL)
        self.assertEqual(g.mode, "confirm")
        p.click(PREVIEW.center)
        self.assertEqual(g.mode, "trim")
        review = g.wire_review
        self.assertEqual(review.after_focus.shared, review.edit.removed[0])
        p.click(point(g.pins["A"]))
        p.meter_key(pg.K_u, repeat=True)
        p.meter_key(pg.K_u, mod=pg.KMOD_CTRL)
        p.meter_key(pg.K_RETURN)
        p.click(AFTER.center)
        self.assertTrue(review.after)
        p.click(BEFORE.center)
        self.assertFalse(review.after)
        p.click(BACK.center)
        self.assertEqual(g.mode, "confirm")
        p.meter_key(pg.K_ESCAPE)
        review.open()
        review.use()
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.snapshot(), g.past, g.view.crop, g.drafts.path.read_bytes()), before)
        self.assertEqual((g.hints, g.rating), (0, 2.5))
        self.assertNotIn(1, g.best)

    def test_cross_board_shortcut_keeps_the_first_color_and_both_switch_checks(self):
        p, g = self.player, self.g
        g.begin(3)
        p.place_wires(3)
        a, b = direct = normalized_wire(g.pins["K"], g.pins["R1"])
        g.remove(direct)
        g.pick_color("Violet")
        p.click(point(a))
        p.click((906, 640))
        x, y = hole(1, 16, 5), hole(1, 16, 8)
        p.click(point(x))
        g.pick_color("Red")
        p.click(point(y))
        p.click((753, 642))
        p.click(point(b))
        self.assertFalse(g.circuit.error)
        self.assertIsNone(shorter_route(g))  # Wiring alone does not finish a level.
        p.demonstrate()
        before, key, history = g.snapshot(), experiment_key(g.circuit), len(g.past)
        p.check_circuit()
        self.assertEqual(g.mode, "confirm")
        # A queued shortcut must wait until the new result card is visible.
        p.meter_key(pg.K_f)
        self.assertEqual(g.mode, "confirm")
        p.app.draw()
        p.meter_key(pg.K_f)
        self.assertEqual(g.wire_review.edit.replacement, direct)
        p.click(NEXT.center)
        self.assertEqual((g.wire_review.page, g.page), (1, 0))
        self.assertEqual(set(g.wire_review.before_focus.shared), {x, y})
        p.meter_key(pg.K_2)
        p.meter_key(pg.K_LEFT)
        self.assertTrue(g.wire_review.after)
        p.click(USE.center)
        self.assertEqual((g.mode, g.stage, g.ready, g.rating, g.pages), ("play", 2, True, 3, 2))
        self.assertEqual(experiment_key(g.circuit), key)
        self.assertEqual(g.wires[direct], "Violet")
        self.assertEqual(len(g.past), history + 1)
        p.meter_key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(g.snapshot(), before)
        self.assertEqual((g.stage, g.rating), (2, 2.5))
        p.meter_key(pg.K_y, mod=pg.KMOD_CTRL)
        self.assertEqual(g.wires[direct], "Violet")
        self.assertNotIn(3, g.best)
        p.check_circuit()
        self.assertEqual((g.mode, g.best[3]), ("win", 3))

    def test_rail_wire_keeps_the_logged_measurements_and_paid_hint(self):
        p, g = self.player, self.g
        g.begin(25)
        p.place_wires(25)
        g.hints = g.shown_hint = 1
        for _ in g.probes[1:]:
            p.meter_key(pg.K_v)
        self.assertTrue(g.ready)
        self.assertIsNone(shorter_route(g))
        before = g.measured, g.probe_index, g.reading
        for col in (2, 8):
            p.click(point(hole(0, col, -2)))
        p.check_circuit()
        self.assertEqual(g.rating, 1.5)
        self.assertIn("rail", g.wire_review.edit.reason)
        for key in (pg.K_f, pg.K_2, pg.K_u):
            p.meter_key(key)
        self.assertEqual((g.hints, g.rating, g.ready), (1, 2, True))
        self.assertEqual((g.measured, g.probe_index, g.reading), before)
        p.check_circuit()
        self.assertEqual(g.best[25], 2)

    def test_a_loop_then_a_spare_branch_are_independent_edits(self):
        p, g = self.player, self.g
        g.begin(1)
        p.place_wires(1)
        before = g.wires.copy()
        a, b = next(iter(before))
        x, y = hole(1, 2, 0), hole(1, 2, 4)
        g.pages = 2
        g.wires[normalized_wire(a, x)] = "Violet"
        g.wires[normalized_wire(b, y)] = "Red"
        g.update()
        for reason, count in (("loop", 4), ("unused", 3)):
            p.check_circuit()
            self.assertIn(reason, g.wire_review.edit.reason)
            p.meter_key(pg.K_f)
            p.meter_key(pg.K_u)
            self.assertTrue(g.ready)
            self.assertEqual(len(g.wires), count)
        self.assertEqual(g.wires, before)
        g.wires[normalized_wire(g.pins["+"], g.pins["-"])] = "Red"
        g.update()
        self.assertIsNone(shorter_route(g))

    def test_recheck_rejects_a_change_to_a_different_valid_pin_grouping(self):
        p, g = self.player, self.g
        g.begin(1)
        p.place_wires(1)
        g.wires[normalized_wire(hole(0, 0, 0), hole(0, 0, 1))] = "Auto"
        g.update()
        alternate = g.evaluate_wiring(play.build(g.pins, "+ R1, R2 A, K -"))
        self.assertFalse(alternate.error)
        self.assertNotEqual(experiment_key(alternate), experiment_key(g.circuit))
        with play.patch.object(g, "evaluate_wiring", return_value=alternate):
            self.assertIsNone(shorter_route(g))


class WireReviewWindowChecks(BoardWindowFixture):
    def build_shortcut(self):
        self.begin(1, wired=True)
        wire = normalized_wire(hole(0, 0, 0), hole(0, 0, 3))
        for h in wire:
            self.use(point(h))
        return wire

    def open_shortcut(self, wire):
        self.click(ui.PRIMARY.center)
        self.frame(8)
        self.assertEqual(self.g.mode, "confirm")
        self.key(pg.K_f)
        self.assertEqual(self.g.mode, "trim")
        self.assertEqual(self.g.wire_review.edit.removed, (wire,))

    def test_wire_comparison_moves_only_the_preview_and_respects_reduced_motion(self):
        g = self.g
        for reduced in (False, True):
            with self.subTest(reduced=reduced):
                g.c.reduced_motion = reduced
                wire = self.build_shortcut()
                self.open_shortcut(wire)
                before = g.snapshot(), len(g.past), g.drafts.path.read_bytes()
                route = board.paths(g)[wire]
                xs, ys = zip(*route)
                area = pg.Rect(min(xs) - 13, min(ys) - 13, max(xs) - min(xs) + 26, max(ys) - min(ys) + 26)
                area = board.BOARD.clip(area)

                def pixels():
                    return pg.image.tobytes(g.c.screen.subsurface(area), "RGB")

                original = pixels()
                self.key(pg.K_2, delay=.025)
                self.assertTrue(g.wire_review.after)
                frames = [pixels()]
                for _ in range(7):
                    self.frame(.037)
                    frames.append(pixels())
                self.assertNotEqual(frames[-1], original)
                self.assertEqual(len(set(frames)) == 1, reduced)
                self.click(BEFORE.center, delay=.027)
                self.assertFalse(g.wire_review.after)
                self.assertEqual(pixels() == original, reduced)
                self.frame(.3)
                self.assertEqual(pixels(), original)
                self.assertEqual((g.snapshot(), len(g.past), g.drafts.path.read_bytes()), before)

    def test_apply_consumes_an_immediate_repeat_over_the_exposed_rail(self):
        g = self.g
        for reduced in (False, True):
            with self.subTest(reduced=reduced):
                g.c.reduced_motion = reduced
                wire = self.build_shortcut()
                contacts = []
                for col in range(30):
                    h = hole(0, col, LOWER_MINUS)
                    if valid_hole(h):
                        pos = self.ui.project(point(h))
                        if pos and USE.collidepoint(pos):
                            contacts.append((h, pos))
                _, apply_at = contacts[0]
                next_tip, new_pos = contacts[1]
                self.open_shortcut(wire)
                history = len(g.past)
                self.click(apply_at, delay=.046)
                self.assertEqual(g.mode, "play")
                self.assertNotIn(wire, g.wires)
                self.assertEqual(len(g.past), history + 1)
                self.click(apply_at, delay=.045)
                self.assertIsNone(g.start)
                self.assertEqual(len(g.past), history + 1)
                self.click(new_pos, delay=.045)
                self.assertEqual(g.start, next_tip)
