"""Exercise the two part choosers and follow the actual supply rails between boards."""

import unittest

from tests.island import test_campaign as play
from battery_quest.common.wiring import LOWER_MINUS, TOP_MINUS, TOP_PLUS, hole
from battery_quest.island import island_board as board
from battery_quest.island.island_choices import GATE_ROWS, PROGRAM_ROWS
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_editor import FIND_SUPPLY
from battery_quest.island.island_monitor import monitor_area
from battery_quest.island.fixtures import clock_frame

pg = play.pg


class BoardChoiceChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.g, self.app, self.click = self.player.g, self.player.app, self.player.click

    def key(self, key, mod=0):
        self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=mod))

    def test_exit_sign_compares_programs_without_cost_or_automatic_changes(self):
        g = self.g
        g.begin(38)
        self.player.place_wires(38)
        self.assertTrue(monitor_area(g, board.library_bottom(g)))
        g.history()
        self.player.check_circuit()
        self.assertTrue(g.circuit.program_fault)
        self.assertEqual(g.marked_case.pin, "E")
        before = g.snapshot(), g.indication, g.message, g.hints, len(g.past)
        self.key(pg.K_p, pg.KMOD_CTRL)
        self.assertEqual(g.mode, "play")
        self.key(pg.K_p)
        self.assertEqual(g.mode, "firmware")
        self.key(pg.K_UP)
        self.app.draw()
        self.key(pg.K_1)
        self.assertTrue(g.alert)
        self.assertEqual((g.snapshot(), g.indication, g.message, g.hints, len(g.past)), before)
        self.key(pg.K_p)
        self.key(pg.K_KP3)
        self.assertEqual(g.program, "Always on")
        self.assertTrue(g.circuit.program_fault)
        self.key(pg.K_p)
        self.click(PROGRAM_ROWS[1].center)
        self.assertFalse(g.circuit.error)
        self.assertTrue(g.is_lit("L"))
        self.key(pg.K_1)
        self.assertFalse(g.is_lit("L"))
        self.player.check_circuit()
        self.assertEqual(g.stage, 1)
        self.key(pg.K_p)
        self.key(pg.K_1)
        self.assertEqual(g.stage, 0)
        g.history()
        self.assertEqual((g.program, g.stage), ("Invert", 1))
        g.history(redo=True)
        self.assertEqual((g.program, g.stage), ("Copy", 0))

    def test_bad_input_is_a_wiring_fault_even_with_wrong_program(self):
        g = self.g
        g.begin(38)
        self.player.place_wires(38)
        g.history()
        g.remove(next(wire for wire in g.wires if g.pins["I"] in wire))
        self.player.check_circuit()
        self.assertFalse(g.circuit.program_fault)
        self.assertEqual(g.circuit.fault_hole, g.pins["I"])
        for name in ("+", "I"):
            self.click(board.point(g.pins[name]))
        self.assertFalse(g.circuit.program_fault)
        self.assertTrue(g.circuit.error)

    def test_rejected_gate_leaves_no_card_in_save_or_history(self):
        g = self.g
        g.begin(27)
        g.place_all()
        previous = g.snapshot(), len(g.past)
        self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=GATE_ROWS[2].center, rel=(0, 0), buttons=(0, 0, 0)))
        self.key(pg.K_g)
        self.key(pg.K_RETURN)
        self.assertEqual(g.mode, "gates")
        self.key(pg.K_UP)
        self.assertEqual(g.choices.index(g), 5)
        self.key(pg.K_6)
        self.assertEqual(g.pending_gate.op, "NOT")
        self.click(board.block(g.slots[0]).center)
        self.assertTrue(g.alert)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), len(g.past)), previous)
        self.assertFalse(g.drafts.boards[27].get("gates"))
        self.key(pg.K_g)
        self.click(GATE_ROWS[5].center)
        slot = next(s for s in range(12) if g.available(g.moving, s))
        self.click(board.block(slot).center)
        self.assertEqual(g.extra_gates, ("NOT",))
        self.assertEqual(g.level.modules[-1].terminals, ("G1a", "G1", "G1+", "G1-"))
        self.assertEqual(g.slots[-1], slot)
        after = g.snapshot()
        g.history()
        self.assertEqual(g.snapshot(), previous[0])
        g.history(redo=True)
        self.assertEqual(g.snapshot(), after)

    def test_reveal_supply_keeps_the_loose_end_and_requires_a_final_click(self):
        g = self.g
        g.begin(7)
        self.player.place_wires(7)
        en = g.pins["N-"]
        g.remove(next(wire for wire in g.wires if en in wire))
        self.click(board.point(en))
        g.set_page(1)
        pad = board.RAIL_PADS[TOP_MINUS].center
        self.click(pad)
        self.player.check_circuit()
        self.assertEqual(g.page, 1)
        self.click(pad)
        start = g.start
        self.assertEqual(g.circuit.supply_target(start), g.pins["-"])
        before = g.wires.copy(), len(g.past)
        self.click(FIND_SUPPLY.center)
        self.assertEqual((g.page, g.start), (0, start))
        self.assertEqual((g.wires, len(g.past)), before)
        self.click(pad)
        self.assertFalse(g.circuit.error)
        self.assertIsNone(g.circuit.supply_target(en))

    def test_suggest_only_an_isolated_supply_and_a_matching_powered_rail(self):
        lesson = play.ALL_LEVELS[7]
        p = pin_holes(lesson, range(12, 12 + len(lesson.modules)))
        top = hole(1, 1, TOP_MINUS)
        lower = hole(1, 1, LOWER_MINUS)
        wires = [(p["+"], top), (p["-"], lower)]
        circuit = Circuit(lesson, p, wires)
        self.assertEqual(circuit.supply_target(p["N-"]), lower)
        self.assertEqual(circuit.supply_target(p["N+"]), p["+"])
        self.assertIsNone(circuit.supply_target(p["N"]))
        for h in (p["N+"], p["N"], p["R1"], top, lower):
            self.assertIsNone(Circuit(lesson, p, wires + [(p["N-"], h)]).supply_target(p["N-"]))
        short = Circuit(lesson, p, wires + [(hole(1, 1, TOP_PLUS), lower), (top, lower)])
        self.assertIsNone(short.supply_target(p["N-"]))

    def test_paired_memory_card_can_place_either_chip_and_keep_a_remote_wire(self):
        g = self.g
        g.begin(43)
        columns = dict(board.memory_columns(g, 1))
        self.assertEqual(list(columns), [2, 1])
        self.click(columns[2].center)
        self.assertEqual(g.moving, 2)
        g.set_page(1)
        self.click(board.block(14).center)
        self.assertEqual((g.slots[2], g.moving), (14, 1))
        notice, _ = board.draw_placement(g, None)
        self.assertIn("Placed D1 Q1", notice)
        self.assertIn("D0 Q0", notice)
        self.key(pg.K_ESCAPE)
        g.set_page(0)
        self.click(board.point(g.pins["+"]))
        self.click(columns[1].center)
        self.assertEqual(g.start, g.pins["+"])
        self.key(pg.K_ESCAPE)
        self.click(columns[1].center)
        self.click(board.block(4).center)
        g.place_all()
        self.click(board.point(g.pins["B"]))
        self.click(columns[2].center)
        self.assertEqual((g.start, g.page, g.view.framed), (g.pins["B"], 1, 2))
        self.click(g.view.screen(board.point(g.pins["D1"])))
        self.assertIn(play.normalized_wire(g.pins["B"], g.pins["D1"]), g.wires)
        self.assertIsNone(g.moving)

    def test_memory_card_and_real_contacts_trace_crossed_lamps_through_resistors(self):
        g = self.g
        g.begin(44)
        g.place_all()
        plan = "A X1, B X2, X D0, Q0 D1 U1, U2 L1, K1 -, Q1 R1, R2 L0, K0 -"
        g.wires = dict.fromkeys(play.build(g.pins, plan), "Auto")
        g.update()
        self.assertTrue(g.circuit.error)
        g.toggle("A")
        g.tick()
        for i, rect in board.memory_columns(g, 2):
            for pin, dy in zip(g.level.modules[i].pins, (-9, 9), strict=True):
                for pos in ((rect.centerx, rect.centery + dy), board.point(g.pins[pin])):
                    self.app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
                    self.app.draw()
                    self.assertEqual(board.memory_at(g, g.pointer), (i, pin))
                    lamp = board.lamp_at(g)
                    if pin == "D0":
                        self.assertIsNone(lamp)
                        continue
                    m = g.level.modules[lamp]
                    self.assertEqual(m.pins[0], "L0" if pin == "Q1" else "L1")
                    self.assertEqual(bool(clock_frame(g, m)), pin != "Q1")
        self.assertEqual(g.stage, 0)

    def test_added_gate_never_displaces_the_flight_monitor(self):
        g = self.g
        g.begin(50)
        g.place_all()
        g.set_page(1)
        g.pick_gate("NOT")
        g.relocate(12)
        self.assertEqual(g.inventory_page, 1)
        for page in (1, 0):
            self.assertEqual(g.inventory_page, page)
            self.app.draw()
            bottom = board.library_bottom(g)
            area = monitor_area(g, bottom)
            self.assertGreaterEqual(area.top - bottom, 33)
            self.assertFalse(any(area.colliderect(board.card(g, i)) for i in board.visible_cards(g)))
            g.turn_inventory(-1)
