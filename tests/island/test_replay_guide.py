"""The paused guide can ask about one gate without running a new trial."""

from itertools import product
from unittest import TestCase
from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.common.console import font
from battery_quest.common.logic import OPERATIONS
from battery_quest.island import replay_gates, replay_guide as guide
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


class Questions(TestCase):
    def test_mixed_rows_label_the_deciding_pin_in_either_direction(self):
        for op, fixed in (("AND", 0), ("NAND", 0), ("OR", 1), ("NOR", 1)):
            for first in (0, 1):
                row = first, 1 - first
                value = int(OPERATIONS[op](row))
                line = guide.question(op, ("P1", "P2", "P"), (*row, value))
                pin = "P1" if first == fixed else "P2"
                self.assertIn(f"{pin} stays {fixed}", line)
                self.assertIn(f"{op} give {1 - value}?", line)

    def test_each_question_fits_the_speech_box_at_a_readable_size(self):
        pg.font.init()
        for op, rule in OPERATIONS.items():
            names = ("IN", "OUT") if op == "NOT" else ("X1", "X2", "X")
            for bits in product((0, 1), repeat=len(names) - 1):
                line = guide.question(op, names, (*bits, int(rule(bits))))
                self.assertIn(op, line)
                size, lines, _, extent = board_text.layout(line, 284, 83, 26, 3)
                self.assertGreaterEqual(size, 23, line)
                self.assertLessEqual((extent + 2) * len(lines) - 2, 83)
                self.assertTrue(all(font(size).size(row)[0] <= 284 for row in lines))


class PausedGuide(BoardWindowFixture):
    def start(self, level, steady):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
        self.begin(level, wired=True)
        self.key(pg.K_F2, .72)
        self.assertTrue(self.ui.panels)
        for key in ((pg.K_1,) if level == 7 else (pg.K_1, pg.K_2, pg.K_3)):
            self.key(key)
        self.key(pg.K_RETURN, .02)

    def portrait(self):
        return pg.image.tobytes(self.g.c.screen.subsurface((943, 20, 316, 127)), "RGB")

    def check_panel(self, output, readings):
        self.assertEqual(replay_gates.focus(self.g).pins[-1], output)
        with patch.object(guide, "terminal", wraps=guide.terminal) as draw:
            self.app.draw()
        self.assertEqual([call.args[-2:] for call in draw.call_args_list], readings)

    def test_new_gate_asks_once_at_the_same_frozen_instant(self):
        self.start(14, False)
        g = self.g
        before = g.snapshot(), g.stage, g.hints, g.bits.copy()
        for _ in g.flow.stops():
            self.key(pg.K_RIGHT, .02)
            gate = replay_gates.focus(g)
            if gate and gate.pins[-1] == "T":
                break
        self.check_panel("T", [("T1", 1), ("T2", 1), ("T", 1)])
        phase = g.flow_phase
        start = self.portrait()
        self.frame(.22)
        self.assertNotEqual(start, self.portrait())
        self.frame(4)
        resting = self.portrait()
        self.frame(8)
        self.assertEqual(resting, self.portrait())
        chip = next(m for m in g.circuit.blocks if m.pins[-1] == "P")
        self.use(board.body(g, g.level.modules.index(chip)).center)
        self.check_panel("P", [("P1", 1), ("P2", 0), ("P", 0)])
        self.frame(.22)
        self.assertNotEqual(resting, self.portrait())
        self.assertEqual(g.flow_phase, phase)
        with patch.object(guide, "draw") as draw:
            self.key(pg.K_RIGHT)
            self.key(pg.K_p)
            draw.assert_not_called()
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.stage, g.hints, g.bits), before)

    def test_steady_not_speaks_without_motion_and_clears_on_tab(self):
        self.start(7, True)
        self.key(pg.K_p)
        self.key(pg.K_TAB)
        self.check_panel("N", [("IN", 1), ("OUT", 0)])
        still = self.portrait()
        for t in (.22, .32, 5):
            self.frame(t)
            self.assertEqual(still, self.portrait())
        with patch.object(guide, "draw") as draw:
            self.key(pg.K_TAB)
            self.key(pg.K_ESCAPE)
            draw.assert_not_called()
