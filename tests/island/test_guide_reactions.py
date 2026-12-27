"""React to real practice inputs without editing the checked campaign board."""

import unittest
from unittest.mock import patch

import pygame as pg

from battery_quest.island import buoy_hint, island_dancer, island_elephant, island_hint
from battery_quest.island import lamp_hint, open_hint, six_seven, tide_hint
from battery_quest.island.guide_reaction import GLYPHS, Reaction, reply_pose
from battery_quest.island.island_art import GUIDE
from battery_quest.meter_bay import triple_t
from tests.island import test_lamp_hint as play


class GuideReactions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.LampHintPlay.setUpClass()
        cls.addClassCleanup(play.LampHintPlay.doClassCleanups)

    def setUp(self):
        self.player = play.LampHintPlay()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.game = self.player.game
        self.key, self.click, self.frame = self.player.key, self.player.queued_click, self.player.frame

    def board_state(self):
        g = self.game
        return self.player.state(), g.stage, g.rating, g.drafts.path.read_bytes()

    def own_line(self, page):
        self.assertEqual(self.visit.page, page)
        self.assertIsNone(self.visit.reaction)
        self.assertIsNone(self.visit.reacted_at)
        self.assertEqual(self.visit.current_line, self.original[page])
        self.assertEqual(tuple(self.visit.lines), self.original)

    def open_practice(self, steady, level, plan, kind, click_target):
        self.player.start_level(level, plan, spare=True, steady=steady)
        target = self.player.check()
        self.before = self.board_state()
        self.key(pg.K_h)
        self.visit = self.game.hint_visit
        self.assertIsNotNone(self.visit)
        self.assertEqual(self.visit.target, target)
        self.practice = self.visit.illustration
        self.assertIsInstance(self.practice, kind)
        self.original = tuple(self.visit.lines)
        self.own_line(0)
        self.frame(.8)
        self.key(pg.K_KP2)
        self.own_line(0)
        self.key(pg.K_RETURN)
        self.key(pg.K_KP2)
        self.click(click_target)
        self.own_line(1)
        self.frame(.01)
        self.key(pg.K_KP2, repeat=True)
        self.key(pg.K_KP2, mod=pg.KMOD_CTRL)
        self.own_line(1)

    def reply(self, *meaning):
        reaction = self.visit.reaction
        self.assertIsInstance(reaction, Reaction)
        self.assertIn(reaction.mark, GLYPHS)
        for pattern in meaning:
            self.assertRegex(reaction.line, pattern)
        self.assertEqual(self.visit.current_line, reaction.line)
        self.assertNotEqual(reaction.line, self.original[1])
        self.assertEqual(self.visit.reacted_at, self.visit.age)
        self.assertEqual(tuple(self.visit.lines), self.original)
        self.assertEqual(self.board_state(), self.before)
        return reaction

    def first_reply(self, key, *meaning):
        self.key(key)
        reaction = self.reply(*meaning)
        first_age = self.visit.reacted_at
        self.frame(.01)
        self.key(pg.K_1, repeat=True)
        self.assertEqual((self.visit.reaction, self.visit.reacted_at), (reaction, first_age))
        # Replay is an action even when the selected input stays the same.
        self.key(key)
        self.assertGreater(self.visit.reacted_at, first_age)
        self.assertEqual(self.reply(*meaning), reaction)
        with patch.object(self.game.c, "text", wraps=self.game.c.text) as drawn:
            self.frame(.01)
        box = self.visit.explain_text
        rendered = [call.args[0] for call in drawn.call_args_list
                    if box.collidepoint(call.args[1], call.args[2])]
        self.assertEqual(" ".join(rendered), reaction.line)

    def finish_practice(self):
        self.frame(.23)
        shown = self.visit.current_line
        self.key(pg.K_RETURN)
        self.assertEqual(self.visit.previous_line, shown)
        self.own_line(2)
        self.frame(.23)
        self.key(pg.K_KP2)
        self.own_line(2)
        self.click(self.visit.controls[1].center)
        self.own_line(1)
        self.frame(.23)
        self.key(pg.K_KP2)
        self.reply()
        self.key(pg.K_LEFT)
        self.assertEqual(self.visit.previous_line, self.original[1])
        self.own_line(0)
        self.key(pg.K_ESCAPE)
        self.frame(.8)
        self.assertIsNone(self.game.hint_visit)
        self.assertEqual(self.board_state(), self.before)

    def test_each_guide_expresses_the_choice_even_without_the_thought_bubble(self):
        def portrait(mark, age, steady):
            image, lift = reply_pose(guide, Reaction("What changed? Try another one.", mark), age, steady)
            # Compare the faces and gestures at the small window scale, excluding text and icons.
            frame = pg.Surface((104, 84), pg.SRCALPHA)
            bounds = image.get_rect().fit((0, 0, 93, 64))
            bounds.midbottom = (52, 80 - lift // 2)
            frame.blit(pg.transform.scale(image, bounds.size), bounds)
            return pg.image.tobytes(frame, "RGBA")

        for guide in (GUIDE, island_elephant.NAME, island_dancer.NAME, six_seven.NAME, triple_t.NAME):
            for steady in (False, True):
                with self.subTest(guide=guide, steady=steady):
                    for age in (.04, .24, .9, 4):
                        self.assertEqual(len({portrait(mark, age, steady) for mark in GLYPHS}), 3)
                    for mark in GLYPHS:
                        held = portrait(mark, 4, steady)
                        self.assertEqual(held, portrait(mark, 42, steady))
                        self.assertEqual(held == portrait(mark, .24, steady), steady)

    def test_a_new_press_restarts_speech_after_an_idle_page_then_settles(self):
        self.open_practice(False, 8, "A P1, P L, K R1, R2 -", open_hint.OpenPractice,
                           open_hint.SOURCES[2].center)
        self.frame(50)
        self.key(pg.K_3)
        self.reply(r"P2")
        area = pg.Rect(0, 636, 190, 141)

        def face(delay):
            with patch.object(island_hint, "show_thought"):
                self.frame(delay)
            return pg.image.tobytes(self.game.c.screen.subsurface(area), "RGB")

        gesture = face(.24)
        rest = face(3)
        self.assertNotEqual(gesture, rest)
        self.assertEqual(rest, face(30))
        self.key(pg.K_3, repeat=True)
        self.assertEqual(rest, face(.24))
        self.key(pg.K_3)
        self.assertEqual(gesture, face(.24))
        self.assertEqual(self.board_state(), self.before)

    def test_reversed_lamp_describes_the_current_direction(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.open_practice(steady, 1, "+ R1, R2 K, A -", lamp_hint.LampTrace, lamp_hint.EXAMPLES[1].center)
                self.first_reply(pg.K_KP2, r"enters A\b", r"leaves K\b")
                self.assertEqual(self.practice.selection, 1)
                self.click(lamp_hint.EXAMPLES[0].center)
                self.reply(r"supply.*\bK\b")
                self.assertEqual(self.practice.selection, 0)
                self.finish_practice()

    def test_open_and_reports_actual_output_with_second_input_held_low(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.open_practice(steady, 8, "A P1, P L, K R1, R2 -", open_hint.OpenPractice,
                                   open_hint.SOURCES[2].center)
                self.first_reply(pg.K_KP3, r"\bP2\b.{0,10}\b1\b", r"\bP1 at 0\b", r"\bP is 0\b")
                self.assertEqual((self.practice.bit, self.practice.output), (1, 0))
                self.click(open_hint.SOURCES[1].center)
                self.reply(r"\bP2\b.{0,10}\b0\b", r"\bP is 0\b")
                self.assertEqual((self.practice.bit, self.practice.output), (0, 0))
                self.click(open_hint.SOURCES[0].center)
                self.reply(r"\bgap\b.*\bP2\b")
                self.assertIsNone(self.practice.output)
                self.finish_practice()

    def test_powered_not_replies_with_the_inverted_bit(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.open_practice(steady, 7, "N L, K R1, R2 -", open_hint.OpenPractice,
                                   open_hint.OPTIONS[1].center)
                self.first_reply(pg.K_KP2, r"\bN1\b.{0,10}\b0\b", r"\b1\b.{0,8}\bN\b")
                self.assertEqual((self.practice.bit, self.practice.output), (0, 1))
                self.click(open_hint.SOURCES[2].center)
                self.reply(r"\bN1\b.{0,10}\b1\b", r"\b0\b.{0,8}\bN\b")
                self.assertEqual((self.practice.bit, self.practice.output), (1, 0))
                self.finish_practice()

    def test_buoy_replies_name_the_route_and_its_real_pins(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.open_practice(steady, 4, "+ R1, R2 A1, A1 A2, K1 -, K2 -", buoy_hint.BuoyTrace,
                                   buoy_hint.LAMPS[1].center)
                self.first_reply(pg.K_KP2, r"\bgreen\b", r"\bA2\b", r"\bK2\b")
                self.assertEqual(self.practice.lane, 1)
                self.click(buoy_hint.LAMPS[0].center)
                self.reply(r"\bred\b", r"\bA1\b", r"\bK1\b")
                self.assertEqual(self.practice.lane, 0)
                self.finish_practice()

    def test_tide_replies_use_the_selected_tap_voltage(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.open_practice(steady, 5, "+ R1, R2 T1, T2 -, M +", tide_hint.TapPractice,
                                   tide_hint.CONTACTS[1].center)
                self.first_reply(pg.K_KP2, r"\b2\.5\s*V\b")
                self.assertEqual(self.practice.volts, 2.5)
                self.click(tide_hint.CONTACTS[2].center)
                self.reply(r"(?<![\d.])0(?:\.0+)?\s*V\b")
                self.assertEqual(self.practice.volts, 0)
                self.key(pg.K_1)
                self.reply(r"\b5(?:\.0+)?\s*V\b")
                self.assertEqual(self.practice.volts, 5)
                self.finish_practice()
