"""Keep passive-board safety feedback visible in the Wide workspace."""

from unittest.mock import patch

from battery_quest.common.console import RED
from tests.island.test_board_workspace import BoardWindowFixture, board, build, pg, ui


class PassiveSafetyHeader(BoardWindowFixture):
    def connect(self, plan):
        for lead in build(self.g.pins, plan):
            if lead not in self.g.wires:
                for end in lead:
                    self.use(board.point(end), delay=.07)
                self.assertIn(lead, self.g.wires)

    def captions(self):
        self.move((710, 500))
        with (
            patch.object(ui.board_text, "show", wraps=ui.board_text.show) as fitted,
            patch.object(ui, "wrap", wraps=ui.wrap) as wrapped,
            patch.object(self.g.c, "text", wraps=self.g.c.text) as regular,
        ):
            self.frame(.44)
        captions = {call.args[2]: call.args[3] for call in fitted.call_args_list if len(call.args) > 3}
        captions.update({call.args[1]: call.args[4] for call in wrapped.call_args_list})
        captions.update({call.args[0]: call.args[4] for call in regular.call_args_list if len(call.args) > 4})
        return captions

    def test_bare_pier_lamp_warns_before_check_and_yields_to_repair_or_short(self):
        self.begin(1)
        g = self.g
        self.connect("+ A R1, K R2 -")
        warning = "No resistor in lamp path at A. Check circuit."
        self.assertEqual(g.circuit.unprotected, {"A"})
        self.assertFalse(g.is_lit("A"))
        self.assertFalse(g.alert)
        self.assertEqual(self.captions()[warning], RED)

        self.key(pg.K_RETURN)
        if g.mode == "flow":
            self.key(pg.K_SPACE)
        self.assertTrue(g.alert and g.indication and g.wire_marker)
        captions = self.captions()
        self.assertTrue(any("Move changes one end." in label for label in captions))
        self.assertNotIn(warning, captions)
        self.connect("+ -")
        self.assertTrue(g.circuit.short)
        captions = self.captions()
        self.assertEqual(captions["Short detected. Use Check circuit."], RED)
        self.assertNotIn(warning, captions)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertFalse(g.circuit.short)
        self.assertEqual(self.captions()[warning], RED)

    def test_warning_matches_current_switch_state_and_yields_to_drawer_controls(self):
        self.begin(3)
        g = self.g
        self.connect("+ S1, S2 A, K -")
        warning = "No resistor in lamp path at A. Check circuit."
        self.assertEqual(self.captions()[warning], RED)

        self.key(pg.K_F5)
        self.assertEqual(self.ui.drawer, "tools")
        self.assertNotIn(warning, self.captions())
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.captions()[warning], RED)

        self.key(pg.K_1)
        self.assertTrue(g.switch_open)
        self.assertFalse(g.circuit.unprotected)
        self.assertNotIn(warning, self.captions())
        self.key(pg.K_1)
        self.assertFalse(g.switch_open)
        self.assertEqual(self.captions()[warning], RED)
