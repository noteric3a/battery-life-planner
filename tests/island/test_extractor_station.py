"""Follow the actual workshop fan output through normal breadboard actions."""

from battery_quest.common.wiring import normalized_wire
from battery_quest.island import extractor_station as fan
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


class ExtractorChecks(BoardWindowFixture):
    def test_running_idle_floating_and_unsafe_are_separate(self):
        self.begin(9, wired=True)
        g = self.g
        original = g.wires.copy()
        for switches, signals in (((), '0'), ((pg.K_3,), '1'), ((pg.K_1,), '1'), ((pg.K_3,), '1'), ((pg.K_1,), '0')):
            with self.subTest(switches=switches, signal=signals):
                for key in switches:
                    self.key(key)
                self.assertEqual(fan.command(g), signals)
        self.assertEqual(g.wires, original)
        self.assertEqual(''.join(row.actual for row in g.circuit.rows), '01111111')

        power, input_pin = g.pins['C'], g.pins['T2']
        for h in (power, input_pin):
            self.use(board.point(h))
        self.assertEqual(g.selected, normalized_wire(power, input_pin))
        self.key(pg.K_DELETE)
        self.key(pg.K_3)
        self.assertEqual(fan.command(g), '?')
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(fan.command(g), '1')

        for name in ('K', 'R1'):
            self.use(board.point(g.pins[name]))
        self.assertEqual(g.selected, normalized_wire(g.pins['K'], g.pins['R1']))
        self.key(pg.K_DELETE)
        for name in ('K', '-'):
            self.use(board.point(g.pins[name]))
        self.assertIn('L', g.circuit.bare_leds)
        self.assertEqual(fan.command(g), '!')
