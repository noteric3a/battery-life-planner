"""Check actual lesson lettering at the game's half-size window, including after mistakes."""

from unittest.mock import patch

from battery_quest.common.console import INK, font
from battery_quest.island import guide_reaction, island_guide, lesson_zoom, six_seven
from battery_quest.island.island_route import STORY
from tests.island.test_board_workspace import BoardWindowFixture, pg


class LessonReadability(BoardWindowFixture):
    def test_instructions_and_replies_fit_both_sizes(self):
        c = self.g.c
        c.reduced_motion = True
        draw = c.text
        lines = []

        def record(text, x, y, size, *args):
            face = font(size, len(args) > 1 and args[1])
            lines.append((text, size, pg.Rect((x, y), face.size(text))))
            draw(text, x, y, size, *args)

        def check(heading, prompt):
            for large in (False, True):
                with self.subTest(level=n, prompt=prompt, zoom=large):
                    lines.clear()
                    island_guide.lesson_dialogue(c, heading or "Try it", prompt, "Step 1 of 4", 0, 4,
                                                 large=large, inverter=n == 7)
                    title, *body = lines
                    self.assertLess(title[2].right, 840 if large else 1048)
                    self.assertEqual(" ".join(row[0] for row in body).split(), prompt.split())
                    bounds = pg.Rect(62, 5, 935, 83 if n == 7 else 102) if large else pg.Rect(559, 144, 645, 151)
                    last = title[2]
                    for text, size, rect in body:
                        self.assertGreaterEqual(size, 24)
                        self.assertTrue(bounds.contains(rect), (text, rect))
                        self.assertGreaterEqual(rect.top, last.bottom)
                        last = rect

        with patch.object(c, "text", record):
            for n in STORY:
                self.g.begin(n)
                self.g.teach()
                demo = self.g.example
                if demo.counting:
                    counting = demo.counting
                    for page in range(counting.total):
                        counting.page = page
                        check(counting.heading, counting.prompt)
                    counting.checked = True
                    for answer in range(4):
                        counting.answer = answer
                        check(counting.heading, counting.prompt)
                    counting.complete = True
                opening = island_guide.topic(n)[2]
                for step in range(demo.last_step + 1):
                    demo.go_to(step)
                    check(demo.next_setting(), demo.coach(opening))
                    for pin in demo.buttons:
                        demo.bits[pin] ^= 1
                        check(demo.next_setting(), demo.coach(opening))
                        demo.bits[pin] ^= 1
                    if demo.clock_exercise:
                        for _ in range(2):
                            demo.tick()
                            check(demo.next_setting(), demo.coach(opening))

    def test_navigation_art_fits_during_a_press_and_clears_the_live_circuit(self):
        for nav in (lesson_zoom.GUIDE, lesson_zoom.LARGE):
            for rect in nav:
                self.assertFalse(any(other != rect and rect.colliderect(other) for other in nav))
                circuit = lesson_zoom.INVERTER if nav is lesson_zoom.GUIDE else pg.Rect(62, 96, 1156, 614)
                self.assertFalse(rect.colliderect(circuit))
            controls = (
                (nav.zoom, "Zoom out", "Z", "lens"), (nav.skip, "Skip lesson", None, "speed"),
                (nav.skip, "Exit practice", None, None), (nav.back, "Back", None, "back"),
                (nav.retry, "Retry step", "R", None), (nav.sheet, "Selector key", "D", "book"),
                (nav.sheet, "Current lab", "C", "book"), (nav.sheet, "Datasheet", "D", "book"),
            )
            for label in ("Next", "See the adder", "Check answer", "Show me", "Go to board"):
                controls += ((nav.next, label, None, "forward"),)
            for rect, label, key, icon in controls:
                with self.subTest(rect=rect, label=label):
                    parts = lesson_zoom.artwork(label, rect.w, INK, key, icon)
                    self.assertLessEqual(sum(p.get_width() + 8 for p in parts) - 8, rect.w - 12)
                    self.assertLessEqual(max(p.get_height() for p in parts), rect.h - 12)
                    self.assertTrue(any(p.get_height() >= 21 for p in parts))
                    if key:
                        self.assertIs(parts[-1], lesson_zoom.keycap(key))

    def test_voice_follows_the_reply_without_restarting_on_zoom_or_moving_in_steady_mode(self):
        self.g.begin(49)
        self.g.teach()
        demo = self.g.example
        with patch.object(six_seven, "signal", wraps=six_seven.signal) as pose:
            self.frame()
            self.frame(.12)
            self.assertTrue(pose.call_args.kwargs["voice"])
            self.frame(3)
            self.key(pg.K_z, delay=.05)
            self.frame(.12)
            self.assertFalse(pose.call_args.kwargs["voice"])
            self.key(pg.K_t)
            self.assertTrue(demo.step_matched)
            self.assertEqual(pose.call_args.kwargs["mood"], "warm")
            self.key(pg.K_t)
            self.assertTrue(demo.needs_retry)
            self.assertEqual(pose.call_args.kwargs["mood"], "alert")
            self.assertEqual(pose.call_args.args[4], demo.stored)
            self.g.c.reduced_motion = True
            with patch.object(guide_reaction, "speech_frame") as mouth:
                self.key(pg.K_r)
                self.frame(.1)
                self.assertEqual(pose.call_args.args[4], "00")
                self.assertEqual(pose.call_args.kwargs["voice"], 0)
                mouth.assert_not_called()
