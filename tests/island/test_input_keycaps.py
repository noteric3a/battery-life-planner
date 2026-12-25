"""Operate the visible input buttons by key, pointer and mounted switch."""
from unittest.mock import patch

from battery_quest.common import board_buttons
from battery_quest.island.island_editor import WIRE_ENDS
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui


class LiveKeycaps(BoardWindowFixture):
    def logic(self):
        self.g.open_logic_board()
        self.frame()
        owner = self.g.sandbox
        owner.replace_board("Two-button AND")
        self.frame()
        return owner

    def pictures(self, owner):
        rects = [owner.input_rect(i) for i in range(2)]
        with patch.object(board_buttons, "draw", wraps=board_buttons.draw) as paint:
            self.frame()
        return [call.kwargs.get("picture") for call in paint.call_args_list if call.args[1] in rects]

    def test_two_live_controls_hide_their_digits_when_the_spools_take_over(self):
        self.begin(8, True)
        g = self.g
        self.assertEqual(self.pictures(g), ["low-1", "low-2"])
        self.key(pg.K_c)
        self.assertEqual(self.pictures(g), ["low", "low"])
        self.key(pg.K_2)
        self.assertEqual((g.ink, g.bits), ("Orange", {"A": 0, "B": 0}))
        self.key(pg.K_KP2)
        self.assertEqual(self.pictures(g), ["low-1", "high-2"])
        self.move(self.ui.project(g.input_rect(1).center))
        self.assertEqual(g.input_tip(), "B sends 1. Click or press 2 to release B.")
        self.use(g.input_rect(1).center)
        self.assertEqual(g.input_tip(), "B sends 0. Click or press 2 to hold B.")
        self.assertFalse(g.bits["B"])

    def test_both_buttons_press_together_and_settle_at_the_same_hit_areas(self):
        self.begin(8, True)
        c, g = self.g.c, self.g
        self.move((0, 0))
        for guide in (False, True):
            if guide:
                self.key(pg.K_F2)
            for steady in (False, True):
                c.reduced_motion = steady
                self.frame()
                boxes = [g.input_rect(i) for i in range(2)]
                points = [self.ui.project(rect.center) for rect in boxes]
                for key in (pg.K_1, pg.K_KP2):
                    self.player.meter_key(key)
                self.assertEqual(g.bits, {"A": 1, "B": 1})
                frames = [set(), set()]
                for _ in range(12):
                    self.frame(.02)
                    for box, point, seen in zip(boxes, points, frames, strict=True):
                        self.assertEqual(self.ui.locate(point), box.center)
                        image = box.copy()
                        image.center = point
                        seen.add(pg.image.tobytes(c.screen.subsurface(image), "RGB"))
                for seen in frames:
                    if steady:
                        self.assertEqual(len(seen), 1)
                    else:
                        self.assertGreaterEqual(len(seen), 4)
                for i in (0, 1):
                    self.click(points[i], delay=.01)
                    self.assertIsNone(c.press_point)
                self.assertEqual(g.bits, {"A": 0, "B": 0})

    def test_shift_click_on_mounted_button_animates_the_same_input(self):
        self.begin(8, True)
        g = self.g
        i = next(j for j, part in enumerate(g.level.modules) if part.is_button)
        face = dict(board.button_faces(g, i))["B"]
        pos = self.ui.project(face.center)
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=pos, mod=pg.KMOD_SHIFT))
        self.release(pos)
        self.frame(.03)
        self.assertEqual((g.bits, g.moving), ({"A": 0, "B": 1}, None))
        self.assertIsNotNone(g.motion.input_age(g, "B"))
        self.assertIsNone(g.motion.input_age(g, "A"))
        self.frame()
        self.assertIsNone(g.motion.input_age(g, "B"))

    def check_paused(self, owner):
        def state():
            return (owner.snapshot(), owner.bits.copy(), owner.start, owner.selected, owner.moving,
                    owner.moving_wire, owner.moving_tip, len(owner.past))
        pending = state()
        self.assertEqual(self.pictures(owner), ["pause", "pause"])
        self.key(pg.K_1, delay=.02)
        self.assertEqual(state(), pending)
        self.assertIsNotNone(owner.motion.input_age(owner, "A"))
        self.use(owner.input_rect(1).center, delay=.02)
        self.assertEqual(state(), pending)
        self.assertIsNotNone(owner.motion.input_age(owner, "B"))

    def test_aimed_repair_does_not_lose_the_wire_or_advance_memory(self):
        self.begin(50, True)
        g = self.g
        link = next(pair for pair in g.wires if g.pins["A"] in pair)
        g.selected = link
        self.frame()
        self.check_paused(g)
        self.key(pg.K_LEFT)
        self.assertEqual(g.moving_wire, link)
        target = self.ui.contacts.target
        self.assertIsNotNone(target)
        self.check_paused(g)
        self.assertEqual(self.ui.contacts.target, target)
        self.key(pg.K_ESCAPE)
        self.assertIn(link, g.wires)
        self.assertIsNone(g.moving_wire)
        self.assertIsNone(g.selected)
        self.key(pg.K_1)
        self.assertEqual(g.bits["A"], 1)
        self.assertEqual(g.memory_value(g.bits), 0)

    def test_sandbox_wire_and_part_survive_pointer_and_keyboard(self):
        g = self.logic()
        self.assertEqual(self.pictures(g), ["low-1", "low-2"])
        self.use(board.point(g.pins["A"]))
        self.check_paused(g)
        self.assertIn("Finish the wire", g.input_tip())
        self.key(pg.K_ESCAPE)
        g.selected = next(pair for pair in g.wires if g.pins["A"] in pair)
        self.frame()
        self.use(WIRE_ENDS[0].center)
        self.assertTrue(g.moving_wire)
        self.check_paused(g)
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.moving_wire)
        self.use(board.body(g, 0).center)
        self.assertEqual(g.moving, 0)
        self.check_paused(g)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_F2)
        self.assertEqual(self.pictures(g), ["low", "low"])
        self.key(pg.K_1)
        self.assertEqual(g.bits["A"], 1)

    def test_lifted_probe_pauses_inputs_but_seated_probes_measure_live_changes(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        self.click(ui.QUICK.center)
        self.assertEqual(g.manual_reading, "5.00 V")
        tips = g.tips.copy()
        self.key(pg.K_TAB)
        self.assertIsNotNone(g.moving_tip)
        self.check_paused(g)
        self.key(pg.K_ESCAPE)
        self.use(g.input_rect(0).center)
        self.assertEqual((g.manual_reading, g.tips), ("0.00 V", tips))
        self.key(pg.K_KP1)
        self.assertEqual((g.manual_reading, g.tips), ("5.00 V", tips))

    def test_a_click_queued_before_the_wire_redraw_cannot_remove_it(self):
        g = self.logic()
        pos = self.ui.project(g.input_rect(0).center)
        self.press(self.ui.project(board.point(g.pins["A"])))
        self.release(self.ui.project(board.point(g.pins["A"])))
        self.press(pos)
        self.release(pos)
        self.frame()
        self.assertEqual((g.start, g.bits["A"]), (g.pins["A"], 0))
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.start)
        self.key(pg.K_1)
        self.assertTrue(g.bits["A"])
