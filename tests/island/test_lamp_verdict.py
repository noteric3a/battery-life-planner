"""Name the affected outputs in live, previewed and swept truth-table rows."""

from unittest.mock import patch

from battery_quest.island import island_table as table
from tests.island.test_board_workspace import BoardWindowFixture, pg
from tests.island.test_island import BUILDS, build


class LampVerdicts(BoardWindowFixture):
    def open(self, number, plan):
        self.begin(number)
        g = self.g
        g.wires = dict.fromkeys(build(g.pins, plan, alternate=True), "Auto")
        g.update()
        self.key(pg.K_F2)
        self.click(table.TABLE_BUTTON.center)
        self.assertEqual(g.mode, "table")

    def labels(self, delay=.04):
        with patch.object(table, "center", wraps=table.center) as words, \
                patch.object(table, "wrap", wraps=table.wrap) as footer:
            self.frame(delay)
        labels = [(args[1], args[2]) for args, _ in words.call_args_list]
        return labels, footer.call_args.args[1]

    def test_split_channel_names_open_lamp_without_blame_on_the_off_lamp(self):
        self.g.c.reduced_motion = True
        self.open(36, BUILDS[36].replace("T L1, ", ""))
        g = self.g
        actual = g.live
        self.assertEqual((actual.inputs, actual.actual, actual.target), ("00", "?0", "00"))
        labels, footer = self.labels()
        row_y = table.table_layout(len(g.circuit.rows))[2][0].centery
        self.assertIn(("L1 unknown", (979, row_y)), labels)
        self.assertNotIn(("L0 unknown", (979, row_y)), labels)
        self.assertIn("L1 is open", footer)
        self.key(pg.K_SPACE)
        self.assertEqual(g.tested_cases, 4)
        self.assertEqual(g.live, actual)

    def test_beacons_show_both_actual_faults_and_sweep_labels_the_current_case(self):
        plan = BUILDS[35].replace("K0 R1, R2 -, K1 U1, U2 -", "K0 K1 -")
        self.open(35, plan)
        g = self.g
        self.assertEqual([row.actual for row in g.circuit.rows], ["?!", "!?"])
        original = g.snapshot(), g.bits.copy(), g.stage, g.hints
        labels, footer = self.labels()
        self.assertIn("L0, L1 need protection", footer)
        self.assertIn("one series resistor per lamp", footer)
        self.assertIn("L0 unsafe", [word for word, _ in labels])
        self.assertIn("L1 unsafe", [word for word, _ in labels])

        self.key(pg.K_SPACE, .025)
        labels, footer = self.labels()
        self.assertIn("Testing case 1 of 2", footer)
        self.assertIn("L0 unsafe · L1 unknown", footer)
        self.assertIn("Waiting", [word for word, _ in labels])
        labels, footer = self.labels(table.TEST_CASE_TIME)
        self.assertIn("Testing case 2 of 2", footer)
        self.assertIn("L1 unsafe · L0 unknown", footer)
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints), original)

    def test_duet_preview_separates_lamp_faults_from_unknown_data(self):
        plan = (BUILDS[43].replace("A D0, ", "").replace("Q1 L1, ", "")
                .replace("K0 R1, R2 -", "K0 -"))
        self.open(43, plan)
        g = self.g
        self.assertEqual((g.live.actual, g.circuit.rows[1].actual), ("??0?", "?!0?"))
        original = g.snapshot(), g.bits.copy(), g.stage, g.hints
        labels, _ = self.labels()
        card = [word for word, pos in labels if table.CASE_PANEL.collidepoint(pos)]
        self.assertIn("L1, L0 unknown", card)
        self.assertIn("D0 unknown", card)
        self.assertNotIn("L0 unsafe", card)

        self.key(pg.K_DOWN)
        labels, footer = self.labels()
        card = [word for word, pos in labels if table.CASE_PANEL.collidepoint(pos)]
        self.assertIn("Preview only", card)
        self.assertIn("Tick waits", card)
        self.assertEqual(card[-3:], ["L0 unsafe", "L1 unknown", "D0 unknown"])
        self.assertIn("L0 needs a series resistor", footer)
        self.assertNotIn("L1 needs a series resistor", footer)
        self.key(pg.K_t)
        self.assertEqual((g.snapshot(), g.bits, g.stage, g.hints), original)
