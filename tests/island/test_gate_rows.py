"""Exercise the clickable truth tables and signal levels inside the introductory lessons."""

import unittest

from battery_quest.common.console import GOLD
from battery_quest.island.island_art import DEEP, EDGE
from battery_quest.island.island_guide import LESSON_BACK, LESSON_NEXT, LESSON_REVIEW, LESSON_SKIP, topic
from battery_quest.island.island_pulse import LOW_TRACE, YELLOW
from battery_quest.island.island_route import STORY
from battery_quest.island.island_signals import NOT_POWER, SIGNAL_BUTTON, SIGNAL_LEAD
from battery_quest.island.island_table import PRACTICE_ROWS
from tests.island import test_campaign as play


class GateRows(unittest.TestCase):
    """Use real mouse clicks to verify the lesson diagram and guided progress."""

    @classmethod
    def setUpClass(cls):
        """Share one test display for the practice circuit previews."""
        play.CampaignChecks.setUpClass()
        cls.addClassCleanup(play.CampaignChecks.tearDownClass)

    def setUp(self):
        """Give each test an isolated campaign and save directory."""
        self.player = play.CampaignChecks()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()

    def test_click_patterns_and_follow_the_lamp(self):
        """Match each preview to its truth table while staying on the same page."""
        t = self.player
        g = t.g
        for level in (7, 8):
            with self.subTest(level=level):
                g.begin(level)
                g.teach()
                g.c.reduced_motion = level % 2 == 0
                demo = g.example
                first, row, lead = 738, 507, (940, 409)
                if level == 7:
                    t.click(NOT_POWER.center)
                    first, row, lead = 843, 567, (908, 431)
                if level == 8:
                    t.click(LESSON_NEXT.center)
                for i, result in enumerate(g.level.table):
                    x = first + 105 * i
                    t.click((x, row))
                    t.app.draw()
                    self.assertEqual(tuple(demo.bits.values()), tuple(map(int, format(i, f"0{len(g.bits)}b"))))
                    color = YELLOW if int(result) else LOW_TRACE
                    self.assertEqual(t.surface.get_at(lead), play.pg.Color(color))
                    self.assertEqual(demo.step, int(level == 8))
                self.assertFalse(g.hints or g.wires or any(g.bits.values()))

    def test_two_keys_introduces_the_table_before_the_player_wires_the_board(self):
        """Enter Two keys and learn each input pair without changing the real board."""
        t = self.player
        g = t.g
        g.best.update(dict.fromkeys(STORY[:STORY.index(8)], 3))
        g.choose(8)
        self.assertEqual(g.mode, "story")
        self.assertTrue(any("truth table" in line for line in g.story.lines))
        self.assertEqual(g.story.lines[-1], topic(8)[1])
        board = g.snapshot()
        for _ in g.story.lines:
            t.click((628, 542))
        self.assertEqual(g.mode, "lesson")
        self.assertTrue(g.example.table_practice)
        for i, row in enumerate(PRACTICE_ROWS):
            t.click(row.center)
            t.app.draw()
            self.assertEqual(tuple(g.example.bits.values()), divmod(i, 2))
            self.assertEqual(g.example.result["L"], int(i == 3))
            shade = "#ffffb4" if i == 3 else "#792b36"
            self.assertEqual(t.surface.get_at((1083, 420)), play.pg.Color(shade))
        self.assertEqual((g.example.step, g.stage, g.hints, g.snapshot()), (0, 0, 0, board))
        self.assertEqual(g.bits, {"A": 0, "B": 0})
        t.click(LESSON_NEXT.center)
        self.assertFalse(g.example.table_practice)
        t.click(LESSON_BACK.center)
        self.assertTrue(g.example.table_practice)

    def test_walk_on_keeps_practice_out_of_view_and_review_preserves_the_row(self):
        """Show only the guide during the introduction and restore the chosen row after review."""
        t = self.player
        g = t.g
        g.begin(8)
        before = g.snapshot()
        t.click((688, 36))
        self.assertEqual((g.mode, g.story.kind), ("story", "lesson"))
        t.app.draw()
        self.assertEqual(len(g.c.targets), 1)  # Skip explanation is the only target during the walk.
        t.click(PRACTICE_ROWS[-1].center)
        self.assertEqual(g.mode, "story")
        t.app.event(play.pg.event.Event(play.pg.KEYDOWN, key=play.pg.K_SPACE))
        t.app.draw()
        self.assertGreater(len(g.c.targets), 1)
        t.click((628, 542))
        self.assertEqual(g.mode, "lesson")
        t.app.event(play.pg.event.Event(play.pg.KEYDOWN, key=play.pg.K_RETURN, repeat=True))
        self.assertTrue(g.example.table_practice)
        t.app.draw()
        panel = (569, 318)
        dimmed = t.surface.get_at(panel).b
        t.reveal_lesson_cue()
        t.app.draw()
        self.assertGreater(t.surface.get_at(panel).b, dimmed)
        t.click(PRACTICE_ROWS[-1].center)
        self.assertEqual(g.example.result["L"], 1)

        g.c.reduced_motion = True
        t.click(LESSON_REVIEW.center)
        self.assertEqual(g.mode, "story")
        t.app.draw()
        self.assertGreater(len(g.c.targets), 1)
        t.click((628, 542))
        self.assertEqual(g.mode, "lesson")
        self.assertEqual(g.example.bits, {"A": 1, "B": 1})
        self.assertEqual(g.snapshot(), before)

    def test_inverter_practice_switch_controls_the_led_after_power_is_connected(self):
        """Open the lesson, wire its supply and observe both output levels without altering the board."""
        t = self.player
        g = t.g
        g.begin(7)
        g.teach()
        g.c.reduced_motion = True
        demo = g.example
        lead = (908, 431)
        t.click((651, 409))
        t.app.draw()
        self.assertFalse(demo.powered)
        self.assertEqual(demo.step, 0)
        self.assertEqual(t.surface.get_at(lead), play.pg.Color(EDGE))

        t.click(NOT_POWER.center)
        t.app.draw()
        self.assertTrue(demo.powered)
        self.assertEqual(t.surface.get_at(lead), play.pg.Color(LOW_TRACE))
        t.click((651, 409))
        t.app.draw()
        self.assertEqual(t.surface.get_at(lead), play.pg.Color(YELLOW))
        self.assertEqual(demo.step, 0)

        t.click(NOT_POWER.center)
        t.app.draw()
        self.assertFalse(demo.powered)
        self.assertEqual(t.surface.get_at(lead), play.pg.Color(EDGE))
        self.assertFalse(g.wires or any(g.bits.values()))

    def test_signal_lesson_shows_floating_as_an_open_lead(self):
        """Compare a released button's 0 V with an unplugged lead and reconnect it."""
        t = self.player
        g = t.g
        g.begin(26)
        g.teach()
        g.c.reduced_motion = True
        gap = (741, 409)
        t.app.draw()
        self.assertEqual(t.surface.get_at(gap), play.pg.Color(LOW_TRACE))
        t.shift_click(SIGNAL_BUTTON.center)
        t.app.draw()
        self.assertEqual(t.surface.get_at(gap), play.pg.Color(YELLOW))

        t.click(SIGNAL_LEAD.center)
        t.app.draw()
        self.assertEqual(t.surface.get_at(gap), play.pg.Color(DEEP))
        t.shift_click(SIGNAL_BUTTON.center)
        t.app.draw()
        self.assertEqual(t.surface.get_at(gap), play.pg.Color(DEEP))
        t.click(SIGNAL_LEAD.center)
        t.app.draw()
        self.assertEqual(t.surface.get_at(gap), play.pg.Color(LOW_TRACE))

        t.click(LESSON_NEXT.center)
        t.click(LESSON_NEXT.center)
        t.app.draw()
        self.assertEqual(t.surface.get_at(gap), play.pg.Color(DEEP))
        self.assertFalse(g.wires or any(g.bits.values()))

    def test_first_signal_practices_holding_and_releasing_a_button(self):
        """Follow the modifier prompt and see a persistent lock without editing the board."""
        t = self.player
        g = t.g
        g.begin(26)
        t.place_wires(26)
        g.toggle("A")
        before = g.snapshot(), g.bits.copy(), g.stage
        t.click((688, 36))
        t.skip_lesson_explanation()
        demo = g.example
        self.assertIn("Hold Shift", demo.coach(""))

        t.click(SIGNAL_BUTTON.center)
        self.assertEqual(demo.result["L"], 0)
        t.shift_click(SIGNAL_BUTTON.center)
        t.app.advance(0.4)
        t.app.draw()
        lock_pixel = SIGNAL_BUTTON.right - 9, SIGNAL_BUTTON.top + 9
        self.assertEqual(demo.result["L"], 1)
        self.assertEqual(t.surface.get_at(lock_pixel), play.pg.Color(GOLD))

        t.click(LESSON_NEXT.center)
        self.assertIn("release A", demo.coach(""))
        t.shift_click(SIGNAL_BUTTON.center)
        t.app.advance(0.4)
        t.app.draw()
        self.assertEqual(demo.result["L"], 0)
        self.assertNotEqual(t.surface.get_at(lock_pixel), play.pg.Color(GOLD))
        t.click(LESSON_BACK.center)
        self.assertEqual((demo.step, demo.bits["A"]), (0, 0))
        self.assertEqual((g.snapshot(), g.bits, g.stage), before)

    def test_next_and_back_replay_each_step_without_revealing_skip_again(self):
        """Page through NOT by mouse and Enter, including a return to its opening page."""
        t = self.player
        g = t.g
        g.begin(7)
        g.teach()
        demo = g.example
        t.click(LESSON_BACK.center)
        self.assertEqual(demo.step, 0)
        self.assertTrue(demo.can_skip)
        t.click(LESSON_NEXT.center)
        t.click(LESSON_SKIP.center)
        self.assertEqual((g.mode, demo.step, demo.bits["A"]), ("lesson", 1, 0))
        self.assertTrue(demo.powered)
        t.click(LESSON_NEXT.center)
        self.assertEqual((demo.step, demo.bits["A"]), (2, 1))

        t.click(LESSON_BACK.center)
        self.assertEqual((demo.step, demo.bits["A"]), (1, 0))
        t.click(LESSON_BACK.center)
        t.click(LESSON_SKIP.center)
        self.assertEqual((g.mode, demo.step), ("lesson", 0))
        self.assertFalse(demo.can_skip or demo.powered)

        t.app.event(play.pg.event.Event(play.pg.KEYDOWN, key=play.pg.K_RETURN, mod=0))
        self.assertEqual(demo.step, 1)
        for step in (2, 3):
            t.click(LESSON_NEXT.center)
            self.assertEqual(demo.step, step)
        t.click(LESSON_NEXT.center)
        self.assertEqual(g.mode, "play")
        self.assertFalse(g.wires or g.hints)
