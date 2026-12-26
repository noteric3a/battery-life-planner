"""Compare both resistor positions from real checked bypasses."""

import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.island import island_board as board, lamp_hint
from tests.island import test_lamp_hint as legacy


class LampSeriesPractice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        legacy.LampHintPlay.setUpClass()
        cls.addClassCleanup(legacy.LampHintPlay.doClassCleanups)

    def setUp(self):
        self.player = legacy.LampHintPlay()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.g = self.player.game

    def enter(self, plan, *, steady=False):
        p = self.player
        p.start_level(1, plan, spare=steady, steady=steady)
        target = p.check()
        visit, before = p.open_visit(target, "A", protection=True)
        p.frame(.8)
        p.key(pg.K_RETURN)
        return visit, before

    def test_either_comparison_can_be_selected_without_editing_and_both_repairs_light(self):
        p, g = self.player, self.g
        examples = (
            (False, "+ R1, R2 A, K -", "+ A", "A"),
            (True, "+ A, K R1, R2 -", "K -", "K"),
        )
        for steady, correct, extra, leg in examples:
            with self.subTest(leg=leg):
                visit, before = self.enter(f"{correct}, {extra}", steady=steady)
                trace = visit.illustration
                self.assertEqual(board.strip(visit.target), board.strip(g.pins[leg]))
                draft = g.drafts.path.read_bytes()
                p.key(pg.K_KP3)
                p.queued_click(lamp_hint.SERIES_PATHS[2].center)
                self.assertEqual((visit.page, trace.selection), (1, 0))
                p.frame(.01)
                p.key(pg.K_3, repeat=True)
                p.key(pg.K_3, mod=pg.KMOD_CTRL)
                self.assertEqual(trace.selection, 0)

                p.queued_click(lamp_hint.SERIES_PATHS[2].center)
                self.assertEqual((trace.selection, visit.reaction.mark), (2, "bulb"))
                self.assertIn("same current", visit.reaction.line)
                p.key(pg.K_KP2)
                self.assertEqual((trace.selection, visit.reaction.mark), (1, "bulb"))
                self.assertIn("resistor comes first", visit.reaction.line)
                p.queued_click(lamp_hint.SERIES_BUTTONS[0].center)
                self.assertEqual((trace.selection, visit.reaction.mark), (0, "!"))
                self.assertIn("open for safety", visit.reaction.line)

                p.frame(.25)
                p.key(pg.K_RETURN)
                p.frame()
                p.key(pg.K_3)
                self.assertEqual((visit.page, trace.selection, visit.reaction), (2, 0, None))
                p.dismiss(before)
                self.assertEqual(g.drafts.path.read_bytes(), draft)
                p.repair(correct, spare=steady)
                self.assertTrue(g.is_lit("A"))

    def test_only_protected_examples_show_current_and_only_the_selected_route_moves(self):
        p = self.player
        for steady in (False, True):
            with self.subTest(steady=steady):
                visit, before = self.enter("+ R1, R2 A, K -, + A", steady=steady)
                p.frame(.01)
                for i in (0, 1, 2):
                    p.key(pg.K_1 + i)
                    with (patch.object(lamp_hint, "pulse", wraps=lamp_hint.pulse) as travel,
                          patch.object(lamp_hint, "polarity_key", wraps=lamp_hint.polarity_key) as bulbs):
                        p.frame(.17)
                    self.assertEqual([call.args[3] for call in bulbs.call_args_list], [False, True, True])
                    before_lamp, after_lamp = (call.args[2][0] for call in bulbs.call_args_list[1:])
                    self.assertGreater(before_lamp, after_lamp)
                    animated = [call for call in travel.call_args_list if not call.kwargs.get("steady")]
                    self.assertTrue(travel.called)
                    self.assertEqual(len(animated), int(bool(i) and not steady))
                    self.assertTrue(all(call.args[1][0][1] > lamp_hint.SERIES_PATHS[0].bottom
                                        for call in travel.call_args_list))
                    if animated:
                        self.assertGreater(animated[0].args[2], 0)
                        self.assertTrue(lamp_hint.SERIES_PATHS[i].collidepoint(animated[0].args[1][0]))
                    self.assertEqual(visit.illustration.selection, i)
                p.dismiss(before)
