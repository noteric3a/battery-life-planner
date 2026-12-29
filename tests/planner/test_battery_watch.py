"""Battery Watch charge accounting and complete visits through the launcher."""

import json
import os
import unittest
from itertools import combinations, product
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import MINT, RED, SIZE, font
from battery_quest.planner.breadboard import load_catalog
from battery_quest.workbench import battery_watch as watch
from battery_quest.workbench.game import Workbench
from battery_quest.workbench.launcher import HOME_CARDS, WATCH
from battery_quest.workbench.watch_plan import EAST, FERRY, PRACTICE, REEF, WEST, Schedule
from battery_quest.workbench.watch_save import WATCH_PLANS


class ScheduleChecks(unittest.TestCase):
    def test_all_schedules_respect_budget_and_shore_windows(self):
        for route, wins in ((FERRY, 4), (REEF, 10)):
            draft = Schedule(route)
            count = 0
            for plan in product(range(4), repeat=6):
                draft.apply(plan)
                charge = 5
                for request, beat in zip(plan, draft.beats, strict=True):
                    cost = (0, 1, 1, 2)[request]
                    self.assertEqual(beat.cut, cost > charge)
                    self.assertEqual(beat.lit, 0 if cost > charge else request)
                    if cost <= charge:
                        charge -= cost
                    self.assertEqual(beat.remaining, charge)
                # Winning requires one charge left with no rejection. Cross-check
                # independently by intersecting each boat's window with the plan.
                served = all(any(mask & b.shore for mask in plan[b.first - 1:b.last]) for b in route.boats)
                self.assertEqual(draft.won, served and sum(mask.bit_count() for mask in plan) <= 4)
                count += draft.won
            self.assertEqual(count, wins)

    def test_rejected_pair_takes_no_charge_and_later_pulse_still_works(self):
        draft = Schedule(FERRY)
        draft.apply((3, 3, 3, EAST, 0, 0))
        before, rejected, after = draft.beats[1:4]
        self.assertEqual(rejected.guided, before.guided)
        self.assertEqual((rejected.cut, rejected.remaining, rejected.lit), (True, 1, 0))
        self.assertEqual((after.cut, after.remaining, after.lit), (False, 0, EAST))
        self.assertIn(4, after.guided)
        self.assertNotIn(4, rejected.guided)

    def test_distinct_failures_even_with_all_boats_safe(self):
        draft = Schedule(FERRY)
        for plan, left, phrase in (
            ((WEST, 3, 0, EAST, WEST, 0), 0, "empty"),
            ((0, 3, 0, EAST, WEST, 3), 1, "cut at time 6. Needed 2 charge, had 1."),
            ((WEST, 3, 0, EAST, WEST, 3), 0, "cut at time 6. No charge left"),
        ):
            draft.apply(plan)
            draft.time = 6
            self.assertFalse(draft.won)
            self.assertEqual(draft.current.remaining, left)
            self.assertEqual(len(draft.current.guided), 6)
            message, ink = watch.feedback(draft)
            self.assertEqual(ink, RED)
            self.assertIn(phrase, message)

    def test_inspection_names_boats_only_when_their_window_closes(self):
        draft = Schedule(FERRY)
        draft.apply((WEST, EAST, 0, EAST, 0, WEST))
        for time in (2, 4):
            draft.time = time
            self.assertNotIn("Missed", watch.feedback(draft)[0])
        draft.time = 3
        self.assertEqual(watch.feedback(draft),
                         ("Time 3   •   Missed West 2   •   Used 0 charge, guided 0", RED))

        draft.apply((0, 0, EAST, 0, 0, 0))
        draft.time = 3
        self.assertEqual(watch.feedback(draft),
                         ("Time 3   •   Missed West 2   •   Used 1 charge, guided 1", RED))

        draft = Schedule(REEF)
        draft.time = 4
        self.assertIn("Missed West 2 and East 2", watch.feedback(draft)[0])


class WatchWindowChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.init()
        cls.screen = pg.display.set_mode(SIZE)
        font.cache_clear()
        cls.catalog = load_catalog()

    @classmethod
    def tearDownClass(cls):
        font.cache_clear()
        pg.quit()

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        self.app = Workbench(self.screen, self.catalog, self.path)
        self.app.attach_window()
        self.app.launch()
        self.app.draw()

    def files(self):
        return {p.name: p.read_bytes() for p in self.path.iterdir()}

    def key(self, *keys, mod=0, repeat=False):
        for key in keys:
            self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=mod, repeat=repeat))
            self.app.draw()

    def click(self, rect):
        self.assertIn(rect, [area for area, _ in self.app.canvas.targets])
        for event in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.app.event(pg.event.Event(event, button=1, pos=rect.center))
        self.app.draw()

    def test_dawn_marks_a_missed_boat_whose_last_window_ends_at_dawn(self):
        self.click(WATCH)
        for shore, time in ((WEST, 2), (EAST, 2), (EAST, 4)):
            self.click(watch.switch(FERRY, shore, time))
        west_three = (837, 430)
        self.key(pg.K_5)
        self.assertNotEqual(self.screen.get_at(west_three), pg.Color(RED))
        self.click(watch.RUN)
        ferry = self.app.watch.draft
        self.assertEqual(ferry.current.guided, {0, 1, 3, 4, 5})
        self.assertIn("rows marked X", watch.feedback(ferry)[0])
        self.assertEqual(self.screen.get_at(west_three), pg.Color(RED))

    def test_quick_run_then_repair_then_independent_route_and_practice(self):
        original = self.files()
        self.click(WATCH)
        session = self.app.watch
        ferry = session.draft
        self.click(watch.switch(FERRY, WEST, 2))
        self.click(watch.RUN)
        self.assertEqual((ferry.time, len(ferry.current.guided)), (6, 2))
        self.assertIn("Missed 4 boats", watch.feedback(ferry)[0])
        self.click(watch.PLAN)
        self.assertEqual((ferry.time, ferry.plan), (0, (0, WEST, 0, 0, 0, 0)))
        self.click(watch.TEST)
        practice = session.draft
        self.click(watch.switch(PRACTICE, WEST, 1))
        self.click(watch.STEP)
        self.assertEqual((practice.current.remaining, practice.current.guided), (4, {0, 1}))
        self.click(watch.TEST)
        self.assertIs(session.draft, ferry)
        self.assertEqual(ferry.plan, (0, WEST, 0, 0, 0, 0))
        self.click(watch.ROUTE)
        reef = session.draft
        self.assertEqual(reef.route, REEF)
        for shore, time in ((EAST, 2), (WEST, 3), (EAST, 6), (WEST, 6)):
            self.click(watch.switch(REEF, shore, time))
        self.click(watch.RUN)
        self.assertTrue(reef.won)
        self.click(watch.TEST)
        self.assertEqual((practice.plan, practice.time), ((WEST, 0), 1))
        self.click(watch.UNDO)
        self.assertEqual(practice.plan, (0, 0))
        self.click(watch.TEST)
        self.assertEqual(reef.time, 6)
        self.click(watch.ROUTE)
        for shore, time in ((EAST, 2), (EAST, 4), (WEST, 5)):
            self.click(watch.switch(FERRY, shore, time))
        self.click(watch.RUN)
        self.assertEqual(watch.feedback(ferry)[1], MINT)
        self.assertEqual(ferry.current.remaining, 1)
        self.click(watch.HOME)
        self.assertEqual(self.app.view, "home")
        self.assertIsNone(self.app.campaign)
        edited = self.files()
        saved = json.loads(edited.pop(WATCH_PLANS))
        self.assertEqual(saved["plans"]["ferry"], list(ferry.plan))
        self.assertEqual(edited, original)

    def test_keyboard_inspect_edit_undo_and_resume_plan(self):
        self.key(pg.K_w, mod=pg.KMOD_CTRL)
        self.key(pg.K_w, repeat=True)
        self.assertIsNone(self.app.watch)
        self.key(pg.K_w, pg.K_RIGHT, pg.K_RETURN, pg.K_DOWN, pg.K_RETURN, pg.K_r)
        draft = self.app.watch.draft
        self.assertEqual((draft.time, draft.plan[1]), (6, 3))
        original = draft.plan, draft.beats, list(draft.history)
        self.key(pg.K_2)
        self.assertEqual(draft.current.guided, {0, 1, 3})
        self.assertEqual(draft.current.remaining, 3)
        self.key(pg.K_SPACE, repeat=True)
        self.assertEqual(draft.time, 2)
        self.key(pg.K_SPACE)
        self.assertEqual(draft.time, 3)
        self.click(watch.column(FERRY, 1))
        self.assertEqual(draft.current.remaining, 5)
        self.assertEqual((draft.plan, draft.beats, draft.history), original)
        self.key(pg.K_ESCAPE, pg.K_RETURN)
        self.assertEqual((draft.time, draft.plan[1]), (0, WEST))
        self.key(pg.K_z, pg.K_c, pg.K_z)
        self.assertEqual((draft.plan, draft.beats, draft.history), original)
        self.key(pg.K_n, pg.K_RETURN, pg.K_n, pg.K_t, pg.K_SPACE)
        self.key(pg.K_ESCAPE, pg.K_ESCAPE)
        self.assertIs(self.app.watch.draft, draft)
        self.key(pg.K_r, pg.K_ESCAPE)
        self.assertEqual((draft.plan, draft.time), (original[0], 0))
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.app.view, "home")
        self.click(HOME_CARDS[2])
        self.assertEqual(self.app.view, "characters")
        self.key(pg.K_ESCAPE)
        self.key(pg.K_w)
        self.assertIs(self.app.watch.draft, draft)
        self.assertEqual((draft.plan, draft.beats, draft.history), original)

    def test_review_arrows_follow_the_trace_without_editing_the_saved_schedule(self):
        self.key(pg.K_w)
        for shore, time in ((WEST, 1), (WEST, 2), (EAST, 1), (EAST, 3), (WEST, 5), (EAST, 5)):
            self.click(watch.switch(FERRY, shore, time))
        draft = self.app.watch.draft
        saved = draft.focus, draft.plan, draft.beats, list(draft.history), self.files()
        self.key(pg.K_r, pg.K_LEFT)
        self.assertEqual(draft.time, 5)
        self.assertTrue(draft.current.cut)
        self.key(pg.K_RETURN, pg.K_KP_ENTER, pg.K_UP)
        self.assertEqual(draft.time, 5)
        self.key(pg.K_LEFT, repeat=True)
        self.assertEqual(draft.time, 4)
        self.assertFalse(draft.current.cut)
        self.assertEqual((draft.focus, draft.plan, draft.beats, draft.history, self.files()), saved)

        self.key(pg.K_ESCAPE)
        self.assertEqual((draft.time, draft.focus), (0, saved[0]))
        self.key(pg.K_RETURN)
        self.assertEqual(draft.plan[4], WEST)

    def test_home_keeps_the_inspected_step_and_restart_restores_plans_at_dusk(self):
        original = self.files()
        self.key(pg.K_w, pg.K_RETURN, pg.K_n, pg.K_RIGHT, pg.K_RETURN, pg.K_r)
        self.key(pg.K_t, pg.K_RETURN, pg.K_1)
        self.click(watch.HOME)
        self.click(WATCH)
        practice = self.app.watch.draft
        self.assertEqual((practice.plan, practice.time, practice.current.guided), ((WEST, 0), 1, {0, 1}))
        self.click(watch.TEST)
        reef = self.app.watch.draft
        self.assertEqual((reef.route, reef.time, reef.plan[1]), (REEF, 6, WEST))
        self.click(watch.ROUTE)
        self.assertEqual(self.app.watch.draft.plan[0], WEST)
        self.click(watch.ROUTE)
        self.click(watch.TEST)
        self.click(watch.HOME)
        stored = self.files()
        self.assertEqual({name: data for name, data in stored.items() if name != WATCH_PLANS}, original)
        self.app = Workbench(self.screen, self.catalog, self.path)
        self.app.attach_window()
        self.app.launch()
        self.app.draw()
        self.key(pg.K_ESCAPE)
        self.click(WATCH)
        session = self.app.watch
        self.assertEqual((session.draft.route, session.route), (PRACTICE, REEF))
        for route, plan in ((PRACTICE, (WEST, 0)), (REEF, (0, WEST, 0, 0, 0, 0)),
                            (FERRY, (WEST, 0, 0, 0, 0, 0))):
            draft = session.drafts[route]
            self.assertEqual((draft.plan, draft.time, draft.history), (plan, 0, []))
            expected = Schedule(route)
            expected.apply(plan)
            self.assertEqual(draft.beats, expected.beats)
        self.assertEqual(self.files(), stored)

    def test_invalid_draft_does_not_blank_a_valid_route_or_rewrite_on_open(self):
        path = self.path / WATCH_PLANS
        data = {"route": "unknown", "testing": "true", "plans": {
            "ferry": [WEST, 0, 0, 0, False, 2],
            "reef": [EAST, 3, 3, WEST, 0, 0],
            "flash": [WEST, EAST, 0],
        }}
        path.write_text(json.dumps(data), encoding="utf-8")
        self.click(WATCH)
        session = self.app.watch
        self.assertIs(session.draft.route, FERRY)
        self.assertFalse(any(session.drafts[FERRY].plan) or any(session.drafts[PRACTICE].plan))
        self.assertEqual(session.drafts[REEF].plan, tuple(data["plans"]["reef"]))
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), data)

    def test_failed_plan_save_keeps_the_previous_file_and_offers_retry_on_quit(self):
        self.click(WATCH)
        self.click(watch.switch(FERRY, WEST, 1))
        path = self.path / WATCH_PLANS
        first = path.read_bytes()
        with patch.object(watch.watch_save, "save", side_effect=OSError):
            self.click(watch.switch(FERRY, EAST, 2))
            self.assertTrue(self.app.watch.save_error)
            self.assertEqual(path.read_bytes(), first)
            self.click(watch.HOME)
            self.app.request_quit()
            self.app.save_and_quit()
            self.assertTrue(self.app.running)
            self.assertEqual(self.app.quit_prompt.failed, ("Battery Watch plans",))
        self.app.save_and_quit()
        self.assertFalse(self.app.running)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["plans"]["ferry"],
                         [WEST, EAST, 0, 0, 0, 0])

    @patch("pygame.display.get_window_size", return_value=(640, 392))
    def test_half_size_targets_match_both_chart_lengths(self, _window):
        # Round through the half-size viewport, as SDL does for the logical canvas.
        def press(rect):
            x, y = rect.center
            pos = (2 * (x // 2), 2 * (y // 2))
            matches = [area for area, _ in self.app.canvas.targets if area.collidepoint(pos)]
            self.assertEqual(matches, [rect])
            for event in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                self.app.event(pg.event.Event(event, button=1, pos=pos))
            self.app.draw()

        press(WATCH)
        for route in (FERRY, PRACTICE):
            d = self.app.watch.draft
            self.assertEqual(d.route, route)
            for time in range(1, route.length + 1):
                for shore in (WEST, EAST):
                    press(watch.switch(route, shore, time))
                    self.assertTrue(d.plan[time - 1] & shore)
                press(watch.column(route, time))
                self.assertEqual(d.time, time)
            if route == FERRY:
                message, ink = watch.feedback(d)
                self.assertEqual(ink, RED)
                self.assertIn("Missed", message)
                self.assertIn("cut at time 3", message)
            draft = d.plan, d.history[:]
            with patch.object(watch.board_text, "show", wraps=watch.board_text.show) as labels:
                self.key(pg.K_1)
            shown = [call.args[2] for call in labels.call_args_list]
            self.assertIn(f"Inspect 1–{route.length}", shown)
            self.assertIn("Left / Right", shown)
            self.assertTrue(any("Run all planned flashes." in label for label in shown))
            self.assertEqual((d.time, d.plan, d.history), (1, *draft))
            with patch.object(watch.board_text, "show", wraps=watch.board_text.show) as edit_labels:
                press(watch.PLAN)
            self.assertIn(f"1–{route.length} keys", [call.args[2] for call in edit_labels.call_args_list])
            press(watch.CLEAR)
            self.assertFalse(any(d.plan))
            press(watch.UNDO)
            self.assertEqual(d.plan, (3,) * route.length)
            press(watch.TEST)
        press(watch.HOME)
        self.assertEqual(self.app.view, "home")

    def test_reduced_motion_and_saved_data_survive_a_visit(self):
        for still in (True, False):
            (self.path / "settings.json").write_text('{"reduced_motion": ' + str(still).lower() + '}')
            (self.path / "sandbox.json").write_text('{"unrelated": true}')
            original = {name: data for name, data in self.files().items() if name != WATCH_PLANS}
            self.app = Workbench(self.screen, self.catalog, self.path)
            self.app.attach_window()
            self.app.draw()
            self.key(pg.K_w, pg.K_RETURN, pg.K_1)
            self.assertEqual(self.app.canvas.reduced_motion, still)
            frames = set()
            for _ in range(8):
                self.app.advance(.04)
                self.app.draw()
                frames.add(pg.image.tobytes(self.screen, "RGB"))
            self.assertEqual(len(frames) == 1, still)
            for rect, _ in self.app.canvas.targets:
                self.assertTrue(self.screen.get_rect().contains(rect))
            for (a, _), (b, _) in combinations(self.app.canvas.targets, 2):
                self.assertFalse(a.colliderect(b))
            self.key(pg.K_ESCAPE, pg.K_ESCAPE)
            self.assertEqual(self.app.view, "home")
            self.assertEqual({name: data for name, data in self.files().items() if name != WATCH_PLANS}, original)
