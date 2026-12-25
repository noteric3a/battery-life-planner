"""Use the window's presentation path so pixel turns run alongside live player input."""

from unittest.mock import patch

from battery_quest.common.wiring import TOP_PLUS, hole, normalized_wire
from battery_quest.island import board_pages, contact_bar
from battery_quest.island.island_art import SWITCH_KEY
from battery_quest.island.island_editor import MOVE_TIP
from battery_quest.island.island_entry import CANCEL, ENTER
from battery_quest.island.island_guide import practice_area
from battery_quest.island.island_lab_view import MIXER_CASES, MIXER_FLAT, MIXER_READY, TO_BOARD
from battery_quest.island.island_map import VIEWPORT
from battery_quest.island.island_route import PIER_LABS, ROUTES, STORY, previous_stop
from battery_quest.island.island_stars import CLOSE, COUNTER, NEXT, PREV, ROWS, ROWS_AREA, TABS
from battery_quest.island.island_story import CHARACTERS_PER_SECOND
from battery_quest.meter_bay.bench_board import pad
from battery_quest.meter_bay.bench_lessons import LABS
from battery_quest.sandbox.sandbox_builds import COPY_LIST
from battery_quest.sandbox.sandbox_library import truth_page
from battery_quest.sandbox.sandbox_sheets import SHEET, part_rect
from battery_quest.workbench.preset_picker import PRESET_PAGE, slot
from battery_quest.workbench.runtime_controls import LOAD_PAGE
from battery_quest.workbench.scene_transition import TURN_TIME, draw_turn
from battery_quest.workbench.supply_controls import RAIL_PAGE
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui
from tests.planner.test_planner_window import PlannerWindowFixture, window


class PageTurnChecks(BoardWindowFixture):
    def frame(self, delay=.42):
        self.app.advance(delay)
        self.app.present(delay)

    def test_visited_world_tabs_turn_in_place_and_reverse_to_the_saved_stop(self):
        self.app.settings["entry_animation"] = True
        self.begin(7)
        g, turn = self.g, self.app.transition
        g.best.update(dict.fromkeys((previous_stop(7), previous_stop(ROUTES[2][0])), 3))
        g.arrivals.update((1, 2))
        self.use(board.point(g.pins["A"]))
        self.use(board.point(g.pins["N1"]))
        saved = g.drafts.path.read_bytes()
        self.use(board.point(g.pins["N"]))
        self.click((62, 33), delay=.05)
        self.assertFalse(g.start)
        wires = g.wires.copy()
        self.assertTrue(wires)
        self.assertEqual(g.drafts.path.read_bytes(), saved)
        self.assertEqual(g.map_view.last_return[:2], (7, "Loose wire canceled"))

        self.key(pg.K_TAB, delay=.026)
        self.assertEqual((g.world, turn.area, turn.direction), (2, VIEWPORT, 1))
        self.assertIsNone(g.travel)
        outgoing = turn.outgoing
        self.app.event(pg.event.Event(pg.KEYDOWN, key=pg.K_LSHIFT, mod=pg.KMOD_LSHIFT))
        self.frame(.055)
        self.assertIs(turn.outgoing, outgoing)
        self.assertEqual((g.world, turn.direction), (2, 1))
        self.key(pg.K_TAB, delay=.032, mod=pg.KMOD_SHIFT)
        self.app.event(pg.event.Event(pg.KEYUP, key=pg.K_LSHIFT, mod=0))
        self.assertEqual((g.world, g.focus, turn.area, turn.direction), (1, 7, VIEWPORT, -1))
        self.assertIsNone(g.travel)
        self.assertIsNone(g.map_view.last_return)
        self.click(g.map_view.point(7), delay=.015)
        self.assertIsNone(turn.outgoing)
        self.assertEqual((g.entry.verb, g.entry.label), ("Resume", "Level 8"))
        self.click(ENTER.center, delay=.016)
        self.key(pg.K_RETURN, delay=.018)
        self.assertEqual((g.mode, g.number, g.wires), ("play", 7, wires))
        self.assertFalse(g.entry or g.start or g.hints)

    def test_star_book_turns_only_its_rows_and_keeps_the_new_replay_live(self):
        g, turn = self.g, self.app.transition
        g.best = {number: 3 if number else 0 for number in (*STORY, *PIER_LABS)}
        g.bay.best = dict.fromkeys(range(1, 21), 3)
        g.visit(4, stop=50)
        self.frame()
        for reduced in (False, True):
            with self.subTest(reduced=reduced):
                self.app.canvas.reduced_motion = reduced
                self.click(COUNTER.center)
                book = g.star_book
                self.click(NEXT.center, delay=.04)
                self.assertEqual((book.route, book.page), (0, 1))
                self.assertEqual(turn.area, None if reduced else ROWS_AREA)
                if not reduced:
                    self.assertEqual(turn.direction, 1)
                    self.assertEqual(turn.outgoing.get_alpha(), 64)
                self.click(PREV.center, delay=.04)
                self.assertEqual(book.page, 0)
                if not reduced:
                    self.assertEqual((turn.area, turn.direction), (ROWS_AREA, -1))
                self.click(TABS[2].center, delay=.045)
                self.assertEqual(book.route, 2)
                self.assertEqual(turn.area, None if reduced else ROWS_AREA)
                self.click(ROWS[1].center, delay=.04)
                self.assertIsNone(turn.outgoing)
                self.assertEqual((g.entry.verb, g.entry.label), ("Replay", "Lab 2"))
                self.click(CANCEL.center)
                self.assertIs(g.star_book, book)
                self.assertEqual((book.route, book.index), (2, 1))
                self.click(CLOSE.center)
                self.assertEqual((g.star_book, g.world, g.focus), (None, 4, 50))

    def test_saved_reading_turn_keeps_new_probes_and_comparison_live(self):
        g = self.g
        bay = g.bay
        bay.best = dict.fromkeys(range(1, 5), 3)
        bay.choose(5)
        self.frame()
        for key in (pg.K_a, pg.K_MINUS, pg.K_RETURN, pg.K_RETURN, pg.K_TAB, pg.K_b, pg.K_RETURN, pg.K_RETURN):
            if g.hint_visit:
                self.key(pg.K_ESCAPE, delay=.75)
            self.key(key)
        session = bay.session
        original = session.settings(), session.history.copy(), bay.hints
        self.assertEqual((bay.screen, session.history), ("question", ["5.00 V", "1.25 V"]))
        for reduced in (False, True):
            with self.subTest(reduced=reduced):
                self.app.canvas.reduced_motion = reduced
                self.click((428, 270), delay=.48)
                self.assertEqual((bay.displayed.index, bay.displayed.read().value), (0, 5))
                turn = self.app.transition
                self.key(pg.K_RIGHT, delay=.044)
                self.assertIs(bay.displayed, session)
                self.assertEqual(bay.displayed.read().value, 1.25)
                self.assertEqual(turn.area, None if reduced else board.BOARD)
                if not reduced:
                    self.assertEqual((turn.direction, turn.outgoing.get_alpha()), (1, 64))
                self.key(pg.K_LEFT, delay=.041)
                self.assertEqual((bay.displayed.index, bay.displayed.read().value), (0, 5))
                self.assertEqual(turn.area, None if reduced else board.BOARD)
                if not reduced:
                    self.assertEqual(turn.direction, -1)
                self.key(pg.K_RETURN, delay=.038)
                self.assertEqual(bay.screen, "question")
                self.assertIsNone(turn.outgoing)
                self.assertEqual((session.settings(), session.history, bay.hints), original)

    def test_final_meter_bay_win_shows_the_tutorial_destination_through_the_wave(self):
        g, turn = self.g, self.app.transition
        bay = g.bay
        bay.best = dict.fromkeys(range(1, 20), 3)
        bay.choose(20)
        self.frame()
        self.key(pg.K_ESCAPE, delay=.78)
        s = bay.session
        s.select("Scope")
        for name in ("B", "C"):
            s.probe(pad(name))
        for _ in range(2):
            s.cycle_scale()
        s.freeze()
        s.log()
        s.advance()
        s.generator()
        for _ in range(3):
            s.cycle_scale(-1)
        s.freeze()
        s.log()
        self.assertEqual(s.history, ["3.99 Vpp  ·  100 Hz", "2.49 Vpp  ·  2000 Hz"])
        bay.ask()
        self.frame(.49)
        self.click((944, 420), delay=2.3)
        self.assertEqual((bay.screen, bay.best[20]), ("win", 3))
        self.assertFalse(g.best)
        saved = bay.path.read_bytes(), bay.drafts.path.read_bytes()
        target = pg.Rect(970, 624, 287, 49)
        plate = []
        painted = self.app.draw

        def active_map():
            painted()
            plate.append(g.c.screen.subsurface(target).copy())

        self.press((790, 618))
        self.release((790, 618))
        with patch.object(self.app, "draw", side_effect=active_map):
            self.frame(.04)
        self.assertEqual((g.mode, g.world, bay.focus, turn.area), ("map", 3, 20, None))
        self.assertEqual(turn.outgoing.get_alpha(), 64)
        expected, = plate
        expected.blit(turn.outgoing, (0, 0), target)
        self.assertEqual(pg.image.tobytes(g.c.screen.subsurface(target), "RGB"),
                         pg.image.tobytes(expected, "RGB"))
        self.click(target.center, delay=.04)
        self.assertEqual(turn.area, VIEWPORT)
        self.assertEqual((g.mode, g.world, g.focus), ("map", 0, 0))
        self.assertEqual((bay.path.read_bytes(), bay.drafts.path.read_bytes()), saved)

    def test_aurora_homecoming_draws_the_map_before_allowing_its_routes(self):
        self.begin(STORY[-1], wired=True)
        g, turn = self.g, self.app.transition
        g.best = {number: 3 if number else 0 for number in (*STORY[:-1], *PIER_LABS)}
        g.bay.best = dict.fromkeys(range(1, len(LABS) + 1), 3)
        g.sandbox_entry = self.app.open_sandbox
        g.complete()
        self.frame(3)
        onward = next(button for button in g.victory_buttons() if button.label == "Finish adventure")
        self.click(onward.rect.center)
        self.assertEqual((g.mode, g.story.kind), ("story", "finale"))
        self.frame(len(g.story.lines[0]) / CHARACTERS_PER_SECOND + .08)
        self.key(pg.K_SPACE)
        self.frame(len(g.story.lines[1]) / CHARACTERS_PER_SECOND + .08)
        self.assertEqual(g.story.page, 1)
        before = g.snapshot(), g.bits.copy(), g.best.copy(), g.bay.best.copy(), g.path.read_bytes()
        continue_button = (g.story.bubble.left + 568, 542)
        self.press(continue_button)
        self.release(continue_button)
        self.assertEqual((g.mode, g.world, g.focus), ("map", 4, STORY[-1]))
        for key in (pg.K_RETURN, pg.K_TAB, pg.K_ESCAPE):
            self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=0))
            self.assertEqual((self.app.view, g.mode, g.world, g.focus), ("island", "map", 4, STORY[-1]))
            self.assertIsNone(g.entry or g.travel)

        target = pg.Rect(970, 624, 287, 49)
        plate = []
        draw = self.app.draw

        def active_map():
            draw()
            plate.append(g.c.screen.subsurface(target).copy())

        with patch.object(self.app, "draw", side_effect=active_map):
            self.frame(.02)
        self.assertEqual(turn.outgoing.get_alpha(), 64)
        expected, = plate
        expected.blit(turn.outgoing, (0, 0), target)
        self.assertEqual(pg.image.tobytes(g.c.screen.subsurface(target), "RGB"),
                         pg.image.tobytes(expected, "RGB"))
        self.press(target.center)
        self.release(target.center)
        self.frame(.02)
        self.assertEqual(self.app.view, "editor")
        self.assertEqual((g.snapshot(), g.bits, g.best, g.bay.best, g.path.read_bytes()), before)

    def test_drawbridge_return_reveals_the_live_switch_before_using_its_shortcuts(self):
        self.begin(3)
        g, turn = self.g, self.app.transition
        for hints in (1, 2):
            self.key(pg.K_F4)
            self.use(ui.HELP_BUTTON.center, delay=.82)
            self.assertEqual(g.hints, hints)
            self.assertIsNotNone(g.hint_visit)
            self.key(pg.K_ESCAPE, delay=.64)
        self.key(pg.K_F4)
        self.use(ui.HELP_BUTTON.center)
        self.assertEqual((g.mode, g.drawn_mode), ("schematic", "schematic"))
        self.key(pg.K_KP1)
        self.assertTrue(g.schematic_open)
        self.assertFalse(g.switch_open)
        diagram = pg.image.tobytes(g.c.screen.subsurface(SWITCH_KEY), "RGB")
        before = g.snapshot(), len(g.past), g.stage, g.hints

        self.player.meter_key(pg.K_ESCAPE)
        self.assertEqual((g.mode, g.drawn_mode), ("play", "schematic"))
        for key in (pg.K_1, pg.K_KP1):
            self.player.meter_key(key)
            self.assertFalse(g.switch_open)
        self.assertEqual((g.snapshot(), len(g.past), g.stage, g.hints), before)

        self.frame(.018)
        self.assertEqual((g.drawn_mode, turn.direction, turn.outgoing.get_alpha()), ("play", -1, 64))
        self.assertNotEqual(pg.image.tobytes(g.c.screen.subsurface(SWITCH_KEY), "RGB"), diagram)
        self.player.meter_key(pg.K_KP1)
        self.assertTrue(g.switch_open)
        self.assertTrue(g.schematic_open)
        self.assertEqual((len(g.past), g.stage, g.hints), before[1:])

    def test_datasheet_return_shows_the_held_clock_jumper_target_before_clicking(self):
        self.begin(49, wired=True)
        g, w, turn = self.g, self.ui, self.app.transition
        self.key(pg.K_t)
        self.assertEqual((g.memory_value(g.bits), g.stage), (1, 1))
        lead = next(wire for wire in g.wires if g.pins["D1"] in wire)
        for end in lead:
            self.use(board.point(end))
        self.key(pg.K_DELETE)
        start, target = lead
        self.use(board.point(start))
        point = w.project(board.point(target))
        self.move(point)
        self.key(pg.K_w)
        self.assertEqual((g.start, w.contacts.target), (start, target))
        depth = len(g.past)

        self.key(pg.K_F5)
        self.use((849, 36), delay=.035)
        self.assertEqual((g.mode, turn.direction), ("sheet", 1))
        self.assertNotEqual(turn.outgoing.get_alpha(), 64)
        self.frame(.33)
        crop = pg.Rect(0, 0, 62, 54)
        crop.center = point
        letters = pg.image.tobytes(g.c.screen.subsurface(crop), "RGB")

        self.key(pg.K_ESCAPE, delay=.035)
        self.assertEqual((g.mode, turn.direction, w.contacts.target), ("play", -1, target))
        self.assertEqual(turn.outgoing.get_alpha(), 64)
        self.assertNotEqual(pg.image.tobytes(g.c.screen.subsurface(crop), "RGB"), letters)
        self.move(point)
        self.press(point)
        self.release(point)
        self.assertIn(lead, g.wires)
        self.assertIsNone(g.start or turn.outgoing)
        self.assertEqual((g.memory_value(g.bits), g.stage, len(g.past)), (1, 1, depth + 1))

    def test_story_changes_only_the_words_without_blending_two_sentences(self):
        g, turn = self.g, self.app.transition
        g.begin(7)
        g.tell(g.teach)
        self.frame(2.1)
        self.click(g.story.bubble.center, delay=.08)
        self.assertEqual((g.story.page, turn.area, turn.direction), (1, g.story.text_area, -1))
        self.assertLess(g.story.visible_characters, len(g.story.lines[1]))
        blank = pg.Surface(turn.area.size)
        blank.fill(g.story.paper)
        self.assertEqual(pg.image.tobytes(turn.outgoing, "RGB"), pg.image.tobytes(blank, "RGB"))
        self.frame(.3)
        self.key(pg.K_BACKSPACE, delay=.02)
        self.assertEqual((g.story.page, turn.direction), (0, 1))
        self.key(pg.K_ESCAPE, delay=.016)
        self.assertEqual(g.mode, "lesson")
        self.assertIsNone(turn.outgoing)

    def test_escape_on_the_map_waits_until_the_canceled_preview_is_gone(self):
        g = self.g
        stop = STORY[-1]
        g.best[previous_stop(stop)] = 3
        for reduced in (False, True):
            for mouse in (False, True):
                with self.subTest(reduced=reduced, mouse=mouse):
                    self.app.canvas.reduced_motion = reduced
                    self.app.play_island()
                    g.visit(4, stop=stop)
                    self.frame()
                    self.key(pg.K_RETURN)
                    self.assertEqual((g.entry.verb, g.entry.title), ("Play", "Aurora launch"))
                    original = pg.image.tobytes(g.c.screen.subsurface(CANCEL), "RGB")
                    if mouse:
                        self.press(CANCEL.center)
                        self.release(CANCEL.center)
                    else:
                        self.player.meter_key(pg.K_ESCAPE)
                    for _ in range(2):
                        self.player.meter_key(pg.K_ESCAPE)
                        self.assertEqual((self.app.view, g.mode, g.focus), ("island", "map", stop))
                        self.assertIsNone(g.entry)
                        self.assertEqual(pg.image.tobytes(g.c.screen.subsurface(CANCEL), "RGB"), original)
                    self.frame(.017)
                    self.assertNotEqual(pg.image.tobytes(g.c.screen.subsurface(CANCEL), "RGB"), original)
                    self.player.meter_key(pg.K_ESCAPE)
                    self.assertEqual(self.app.view, "home")

    def test_story_handoff_keeps_the_first_practice_controls_visible_and_live(self):
        g, turn = self.g, self.app.transition
        for reduced in (False, True):
            for lab in (False, True):
                with self.subTest(reduced=reduced, lab=lab):
                    self.app.canvas.reduced_motion = reduced
                    g.begin(23 if lab else STORY[-1])
                    g.tell(g.teach)
                    self.frame(2.5)
                    if lab:
                        self.press((1165, 52))
                        self.release((1165, 52))
                    else:
                        self.key(pg.K_SPACE, delay=2.5)
                        self.assertEqual(g.story.page, 1)
                        self.player.meter_key(pg.K_RETURN)
                    destination = "lab" if lab else "lesson"
                    self.assertEqual((g.mode, g.drawn_mode), (destination, "story"))
                    saved = g.snapshot(), g.bits.copy(), g.past.copy(), g.hints
                    if lab:
                        self.player.meter_key(pg.K_1)
                        self.assertEqual(g.mixer_stage, MIXER_READY)
                    for key in (pg.K_KP_ENTER, pg.K_ESCAPE, pg.K_RETURN):
                        self.player.meter_key(key)
                        self.assertEqual(g.mode, destination)
                    if not lab:
                        self.assertEqual(g.example.step, 0)

                    target = MIXER_CASES[0] if lab else g.example.controls.next
                    old = pg.image.tobytes(g.c.screen.subsurface(target), "RGB")
                    fresh = []
                    draw = self.app.draw

                    def draw_practice():
                        draw()
                        fresh.append(g.c.screen.subsurface(target).copy())

                    with patch.object(self.app, "draw", side_effect=draw_practice):
                        self.frame(.018)
                    expected, = fresh
                    if reduced:
                        self.assertIsNone(turn.outgoing)
                    else:
                        self.assertEqual(turn.outgoing.get_alpha(), 64)
                        expected.blit(turn.outgoing, (0, 0), target)
                    painted = pg.image.tobytes(g.c.screen.subsurface(target), "RGB")
                    self.assertNotEqual(painted, old)
                    self.assertEqual(painted, pg.image.tobytes(expected, "RGB"))

                    if lab:
                        self.player.meter_key(pg.K_1)
                        self.assertEqual(g.mixer_stage, MIXER_FLAT)
                        self.press(TO_BOARD.center)
                        self.release(TO_BOARD.center)
                        self.assertEqual(g.mode, "play")
                    else:
                        self.player.meter_key(pg.K_KP_ENTER)
                        self.assertEqual((g.mode, g.example.step), ("lesson", 1))
                    self.assertEqual((g.snapshot(), g.bits, g.past, g.hints), saved)

    def test_pier_drawing_return_reveals_live_probe_controls_on_its_first_wave(self):
        g, turn = self.g, self.app.transition
        for reduced in (False, True):
            with self.subTest(reduced=reduced):
                self.app.canvas.reduced_motion = reduced
                self.begin(25, wired=True)
                self.key(pg.K_m)
                red, black = g.pins["2"], g.pins["-"]
                self.use(board.point(red))
                self.use(board.point(black))
                self.assertAlmostEqual(g.manual_reading[0], 2.5)
                before = g.wires.copy(), g.past.copy(), g.hints, g.measured
                old_hotspot = next(
                    pos for h in board.CONTACTS
                    if h not in (red, black)
                    and (pos := self.ui.project(g.view.screen(board.point(h))))
                    and TO_BOARD.inflate(-12, -8).collidepoint(pos)
                )

                self.key(pg.K_F5)
                self.use((680, 36), delay=.46)
                self.assertEqual(g.mode, "lab")
                self.key(pg.K_g, delay=.42)
                self.assertTrue(g.gain_demo)
                old = pg.image.tobytes(g.c.screen.subsurface(TO_BOARD), "RGB")
                self.player.meter_key(pg.K_RETURN)
                self.assertEqual((g.mode, g.drawn_mode), ("play", "lab"))
                self.press(old_hotspot)
                self.release(old_hotspot)
                self.assertEqual((g.tips, g.moving_tip), ([red, black], None))
                self.assertAlmostEqual(g.manual_reading[0], 2.5)

                fresh = []
                draw = self.app.draw

                def draw_board():
                    draw()
                    fresh.append(g.c.screen.subsurface(TO_BOARD).copy())

                with patch.object(self.app, "draw", side_effect=draw_board):
                    self.frame(.018)
                expected, = fresh
                if reduced:
                    self.assertIsNone(turn.outgoing)
                else:
                    self.assertEqual(turn.outgoing.get_alpha(), 64)
                    expected.blit(turn.outgoing, (0, 0), TO_BOARD)
                painted = pg.image.tobytes(g.c.screen.subsurface(TO_BOARD), "RGB")
                self.assertNotEqual(painted, old)
                self.assertEqual(painted, pg.image.tobytes(expected, "RGB"))
                target = self.ui.project(MOVE_TIP[1].center)
                self.press(target)
                self.release(target)
                self.assertEqual((g.tips, g.moving_tip), ([red, black], 1))
                self.assertEqual((g.wires, g.past, g.hints, g.measured), before)
                self.use(board.point(g.pins["3"]))
                self.assertEqual((g.tips, g.moving_tip, g.measured), ([red, g.pins["3"]], None, 1))
                self.assertAlmostEqual(g.manual_reading[0], 0)

    def test_recent_paging_changes_cards_only_and_immediate_enter_uses_the_new_page(self):
        self.g.open_logic_board()
        self.frame()
        s, turn = self.g.sandbox, self.app.transition
        self.key(pg.K_n)
        for key in (pg.K_1, pg.K_2, pg.K_1, pg.K_2):
            self.key(key)
            self.key(pg.K_b)
            self.key(pg.K_s)
            self.key(pg.K_ESCAPE)
        self.key(pg.K_b)
        before = s.snapshot(), tuple(s.tips), s.path.read_bytes(), s.recent_path.read_bytes()
        self.click((439, 665), delay=.04)
        self.assertEqual((s.recent_page, turn.area, turn.direction), (1, COPY_LIST, 1))
        self.assertEqual(turn.outgoing.get_alpha(), 64)
        self.key(pg.K_PAGEUP, delay=.04)
        self.assertEqual((s.recent_page, turn.area, turn.direction), (0, COPY_LIST, -1))
        self.key(pg.K_PAGEDOWN, delay=.04)
        self.assertEqual((s.recent_page, turn.area, turn.direction), (1, COPY_LIST, 1))
        self.assertEqual((s.snapshot(), tuple(s.tips), s.path.read_bytes(), s.recent_path.read_bytes()), before)
        expected = s.copies[3]
        self.key(pg.K_RETURN, delay=.01)
        self.assertEqual((s.mode, s.snapshot(), tuple(s.tips)), ("play", expected.state, expected.probes))
        self.assertIsNone(turn.outgoing)

    def test_truth_table_turns_rows_and_output_columns_without_editing_the_circuit(self):
        self.g.open_logic_board()
        self.frame()
        s, turn = self.g.sandbox, self.app.transition
        for i, name in enumerate(["button"] * 4 + ["switch"] + ["red"] * 7):
            s.add_part(name)
            s.relocate((0, 2 + 4 * (i % 6), 3 if i < 6 else 6))
            self.assertIsNone(s.pending)
        self.assertTrue(s.autosave())
        self.frame()
        before = s.snapshot(), len(s.past), s.path.read_bytes()
        self.key(pg.K_t)
        self.assertEqual((s.mode, len(s.samples)), ("truth", 32))
        self.key(pg.K_PAGEDOWN, delay=.03)
        self.assertEqual((s.row_page, turn.area, turn.direction), (1, truth_page(s), 1))
        self.assertEqual(turn.outgoing.get_alpha(), 64)
        self.key(pg.K_PAGEUP, delay=.04)
        self.assertEqual((s.row_page, turn.area, turn.direction), (0, truth_page(s), -1))
        self.key(pg.K_PAGEDOWN, delay=.04)
        self.assertEqual((s.row_page, turn.area, turn.direction), (1, truth_page(s), 1))
        self.key(pg.K_RIGHT, delay=.04)
        self.assertEqual((s.output_page, turn.area, turn.direction), (1, truth_page(s), 1))
        self.key(pg.K_LEFT, delay=.04)
        self.assertEqual((s.output_page, turn.area, turn.direction), (0, truth_page(s), -1))
        self.assertLess(turn.area.bottom, 695)
        self.key(pg.K_ESCAPE, delay=.01)
        self.assertEqual((s.snapshot(), len(s.past), s.path.read_bytes()), before)
        self.assertIsNone(turn.outgoing)

    def test_extra_gate_tray_keeps_the_page_keys_in_place_on_a_short_page(self):
        self.begin(27)
        g, turn = self.g, self.app.transition
        for _ in range(3):
            self.key(pg.K_g)
            self.key(pg.K_TAB, mod=pg.KMOD_SHIFT)
            self.key(pg.K_RETURN)
            self.key(pg.K_RIGHT)
            self.key(pg.K_RETURN)
        self.key(pg.K_F3)
        self.assertEqual(g.inventory_page, 1)
        previous = self.ui.project((1091, 373))
        bounds = self.ui.cover.copy()
        self.click(previous, delay=.04)
        self.assertEqual(g.inventory_page, 0)
        self.assertEqual(self.ui.cover, bounds)
        self.assertEqual(self.ui.project((1091, 373)), previous)
        self.assertTrue(bounds.contains(turn.area))
        self.assertFalse(turn.area.collidepoint(previous))
        self.assertEqual(turn.outgoing.get_alpha(), 64)
        self.key(pg.K_PAGEDOWN, delay=.02)
        self.assertEqual((g.inventory_page, turn.direction), (1, 1))
        self.assertEqual(self.ui.cover, bounds)
        self.assertEqual(board.card_at(g, g.pointer), len(g.slots) - 1)

    def test_controls_leave_space_on_both_sides_of_the_board(self):
        self.begin(8)
        for group, minimum in (((ui.TASKS, ui.TOOLS, ui.PARTS, ui.GUIDE), 16),
                               (list(contact_bar.KEYS.values()), 8),
                               ([self.g.input_rect(i) for i in range(2)], 16)):
            for left, right in zip(group, group[1:]):
                self.assertGreaterEqual(right.left - left.right, minimum)
        self.assertFalse(any(r in (board_pages.PREVIOUS, board_pages.NEXT) for r, _ in self.g.c.targets))
        self.assertEqual(self.ui.board_frame().size, (1256, 619))
        self.use(board_pages.ADD.center)
        for arrow in (board_pages.PREVIOUS, board_pages.NEXT):
            self.assertIn(arrow, [r for r, _ in self.g.c.targets])
        self.begin(9)
        for index in range(3):
            rect = self.g.input_rect(index)
            if index:
                self.assertGreaterEqual(rect.left - self.g.input_rect(index-1).right, 14)
            self.use(rect.center)
            self.assertTrue(self.g.bits["ABC"[index]])

    def test_board_turn_is_local_and_the_next_press_lands_on_the_new_board(self):
        self.begin(7)
        g, turn = self.g, self.app.transition
        self.use(board.point(g.pins["A"]))
        start = g.start
        self.use(board_pages.ADD.center, delay=.04)
        self.assertEqual((turn.area, turn.direction), (ui.LARGE, 1))
        self.assertEqual(turn.outgoing.get_size(), ui.LARGE.size)
        self.assertEqual(turn.outgoing.get_alpha(), 64)
        self.assertEqual((g.page, g.start), (1, start))
        self.frame(.035)
        self.key(pg.K_PAGEUP, delay=.016)
        self.assertEqual((turn.area, turn.direction), (ui.LARGE, -1))
        self.assertEqual((g.page, g.start), (0, start))
        self.key(pg.K_PAGEDOWN, delay=.025)
        self.frame(TURN_TIME)
        self.assertIsNone(turn.outgoing)
        self.use(board_pages.PREVIOUS.center, delay=.03)
        self.assertEqual((turn.area, turn.direction), (ui.LARGE, -1))
        self.use(board.point(g.pins["N1"]), delay=.02)
        self.assertIsNone(turn.outgoing)
        self.assertEqual(len(g.wires), 1)
        self.assertFalse(g.start)

    def test_reference_turns_both_ways_and_keeps_the_aimed_part(self):
        self.begin(7)
        g, turn = self.g, self.app.transition
        self.move(self.ui.project(board.point(g.pins["N1"])))
        self.key(pg.K_w)
        target = self.ui.contacts.target
        before = g.snapshot(), len(g.past), g.bits.copy()
        self.key(pg.K_d, delay=.03)
        self.assertEqual((g.mode, turn.area, turn.direction), ("sheet", g.c.screen.get_rect(), 1))
        self.frame(.25)
        self.key(pg.K_DOWN, delay=.03)
        self.assertEqual(turn.area, practice_area(g.level))
        self.frame(.25)
        self.key(pg.K_ESCAPE, delay=.03)
        self.assertEqual((g.mode, turn.area, turn.direction), ("play", g.c.screen.get_rect(), -1))
        self.assertEqual(self.ui.contacts.target, target)
        self.assertEqual((g.snapshot(), len(g.past), g.bits), before)

    def test_logic_sheet_turns_the_example_and_keeps_part_list_and_truth_inputs_live(self):
        self.g.open_logic_board()
        self.frame()
        s, turn = self.g.sandbox, self.app.transition
        self.key(pg.K_n)
        saved = s.snapshot(), len(s.past), s.tips.copy(), s.bits.copy()
        self.key(pg.K_d)
        self.click(part_rect("green").center, delay=.03)
        self.assertEqual((s.sheet.key, turn.area), ("green", SHEET))
        self.frame(.3)
        self.click(part_rect("red").center, delay=.02)
        self.assertEqual((s.sheet.key, turn.direction), ("red", -1))
        self.key(pg.K_ESCAPE, delay=.02)
        self.assertIsNone(turn.outgoing)
        self.assertEqual((s.snapshot(), len(s.past), s.tips, s.bits), saved)

    def test_no_page_movement_or_delayed_input_with_reduced_motion(self):
        self.app.canvas.reduced_motion = self.app.settings["reduced_motion"] = True
        self.begin(7)
        for r in (board_pages.ADD, board_pages.PREVIOUS, board_pages.NEXT):
            self.use(r.center, delay=.02)
            self.assertIsNone(self.app.transition.outgoing)
        self.assertEqual(self.g.page, 1)

    def test_stripe_never_paints_beyond_its_page_or_moves_the_destination(self):
        bounds = pg.Rect(7, 9, 110, 75)
        frame = pg.Surface((125, 98))
        old = pg.Surface(bounds.size)
        old.fill("navy")
        for x in (12, 98):
            old.set_at((x, 23), "gold")
        for direction in (-1, 1):
            frame.fill("white")
            frame.fill("red", bounds)
            draw_turn(frame, old, bounds, direction, .5)
            self.assertEqual(frame.get_clip(), frame.get_rect())
            for p in ((5, 50), (34, 8), (60, 84), (117, 60)):
                self.assertEqual(frame.get_at(p), pg.Color("white"))
            self.assertEqual(frame.get_at((62 + 45 * direction, 50)), pg.Color("red"))
            self.assertEqual(frame.get_at((62 - 45 * direction, 50)), pg.Color("navy"))
            self.assertEqual(frame.get_at((62 - 43 * direction, 32)), pg.Color("gold"))


class LibraryTurnChecks(PlannerWindowFixture):
    def test_battery_toolbar_padding_preserves_full_board_and_all_hit_targets(self):
        a = self.app
        header = (window.PARTS, window.WIRE, window.BATTERY, window.SAVE, window.LOGIC_BOARD, window.GUIDE)
        for left, right in zip(header, header[1:]):
            self.assertGreaterEqual(right.left - left.right, 22)
        for rect in (*header, window.ADD, window.REMOVE, window.ZOOM_OUT, window.ZOOM_IN, window.TEST):
            self.assertIn(rect, [r for r, _ in a.canvas.targets])
            self.assertFalse(rect.colliderect(window.LARGE))
        self.assertEqual(a.bench.camera.frame.size, (1256, 619))

    def test_catalog_turn_is_clipped_to_the_cards_and_confirm_uses_the_new_selection(self):
        a = self.app
        self.key(pg.K_F2)
        self.key(pg.K_PAGEDOWN, dt=.02)
        self.assertEqual(a.library_page, 1)
        clip = window.ui.card_rect(0).union(window.ui.card_rect(5))
        self.assertEqual((a.transition.area, a.transition.direction), (clip, 1))
        self.assertEqual(a.transition.outgoing.get_alpha(), 64)
        self.key(pg.K_PAGEUP, dt=.02)
        self.assertEqual((a.library_page, a.transition.area, a.transition.direction), (0, clip, -1))
        self.key(pg.K_PAGEDOWN, dt=.02)
        self.assertEqual((a.library_page, a.transition.area, a.transition.direction), (1, clip, 1))
        name = window.ui.filtered_parts(a)[a.planner.library.index][0]
        self.key(pg.K_RETURN, dt=.03)
        self.assertEqual(a.bench.armed, name)
        self.assertIsNone(a.transition.outgoing)

    def test_battery_board_can_be_turned_with_a_wire_still_attached(self):
        a, b = self.app, self.app.bench
        self.click(window.ADD.center)
        self.assertEqual(b.page, 1)
        self.move(self.point(hole(1, 14, 3)))
        self.key(pg.K_w)
        self.key(pg.K_RETURN)
        start = b.pending
        self.assertEqual(start, hole(1, 14, 3))
        b.zoom(3)
        self.draw()
        self.key(pg.K_PAGEUP, dt=.03)
        self.assertEqual((b.page, b.pending, a.transition.area), (0, start, window.LARGE))
        self.assertEqual(a.transition.outgoing.get_alpha(), 64)
        self.key(pg.K_PAGEDOWN, dt=.02)
        self.assertEqual((b.page, b.pending, a.transition.direction), (1, start, 1))
        self.assertEqual(a.transition.outgoing.get_alpha(), 64)
        self.key(pg.K_ESCAPE, dt=.01)
        self.assertIsNone(a.transition.outgoing)
        self.assertFalse(b.pending)

    def test_overview_keeps_both_boards_visible_while_wiring_across_them(self):
        a, b = self.app, self.app.bench
        self.click(window.ADD.center)
        for docked in (False, True):
            if docked:
                self.key(pg.K_F2, dt=.5)
            start, end = hole(0, 7, 1 + docked), hole(1, 6, 2 + docked)
            before = b.camera.crop.copy()
            for contact, expected in ((start, start), (end, None)):
                pos = self.point(contact)
                self.move(pos)
                self.send(pg.MOUSEBUTTONDOWN, pos=pos, button=1)
                self.send(pg.MOUSEBUTTONUP, pos=pos, button=1)
                self.draw(.03)
                self.assertIsNone(a.transition.outgoing)
                self.assertEqual((b.page, b.pending, b.camera.crop), (contact[1], expected, before))
            self.assertIn(normalized_wire(start, end), b.layout.wires)
            first, second = ("C", "D") if docked else ("B", "C")
            self.assertEqual(a.notice, f"Connected B1 / {first} 8 to B2 / {second} 7.")

    def test_board_keys_take_rapid_presses_while_a_mouse_jumper_is_held(self):
        b = self.app.bench
        for _ in range(2):
            self.click(window.ADD.center)
        self.key(pg.K_PAGEUP)
        self.key(pg.K_PAGEUP)
        self.assertEqual(b.page, 0)
        start = hole(0, 7, 2)
        self.click(self.point(start))
        for _ in range(3):
            self.send(pg.MOUSEBUTTONDOWN, pos=(131, 716), button=1)
            self.send(pg.MOUSEBUTTONUP, pos=(131, 716), button=1)
        self.draw(.035)
        self.assertEqual((b.page, b.pending), (2, start))
        self.key(pg.K_PAGEUP)
        self.assertEqual((b.page, b.pending), (1, start))

    def test_power_page_turn_leaves_controls_live_and_keeps_the_wire_attached(self):
        a, b = self.app, self.app.bench
        self.click(window.ADD.center)
        start = hole(1, 5, 2)
        self.click(self.point(start))
        wires, crop = b.layout.wires.copy(), b.camera.crop.copy()
        for key in (pg.K_b, pg.K_END, pg.K_RETURN):
            self.key(key, dt=.45)
        self.key(pg.K_LEFT, dt=.031)
        self.assertEqual((a.power_panel.page, a.transition.area, a.transition.direction), (0, RAIL_PAGE, -1))
        self.assertEqual(a.transition.outgoing.get_alpha(), 64)
        self.key(pg.K_RIGHT, dt=.02)
        self.assertEqual((a.power_panel.page, a.transition.area, a.transition.direction), (1, RAIL_PAGE, 1))
        self.key(pg.K_LEFT, dt=.02)
        self.assertEqual((a.power_panel.page, a.transition.area, a.transition.direction), (0, RAIL_PAGE, -1))
        self.assertEqual((b.page, b.pending, b.camera.crop, b.layout.wires), (1, start, crop, wires))
        self.key(pg.K_f, dt=.016)
        self.assertEqual((a.view, b.page, b.pending), ("editor", 0, start))
        self.assertEqual(b.cursor.target, hole(0, 28, TOP_PLUS))
        self.assertEqual(wires, b.layout.wires)
        self.assertIsNone(a.transition.outgoing)

    def test_preset_rows_turn_in_place_and_typing_uses_the_new_list(self):
        a = self.app
        self.key(pg.K_F2)
        self.click((184, 509))
        form = a.dialogs.panel
        self.click(form.selector.rect.center)
        turn = a.transition
        self.key(pg.K_PAGEDOWN, dt=.025)
        self.assertEqual((form.picker.start, turn.area, turn.direction), (7, PRESET_PAGE, 1))
        self.assertEqual(turn.outgoing.get_alpha(), 64)
        self.key(pg.K_PAGEUP, dt=.025)
        self.assertEqual((form.picker.start, turn.area, turn.direction), (0, PRESET_PAGE, -1))
        self.key(pg.K_PAGEDOWN, dt=.025)
        self.assertEqual((form.picker.start, turn.area, turn.direction), (7, PRESET_PAGE, 1))
        self.send(pg.TEXTINPUT, text="330")
        self.assertIsNone(turn.outgoing)
        self.click(slot(0).center)
        self.assertEqual(form.profile.ohms, 330)
        self.assertFalse(a.board or a.edits.past)
        self.key(pg.K_ESCAPE)
        self.assertFalse(a.dialogs.open)

    def test_load_pages_turn_without_seeking_the_paused_battery_test(self):
        a = self.app
        self.key(pg.K_g)
        self.click((1120, 672))
        self.key(pg.K_t, dt=.5)
        self.key(pg.K_SPACE)
        self.key(pg.K_TAB)
        saved = a.elapsed, a.read_hour, a.chart, a.design()
        self.key(pg.K_PAGEDOWN, dt=.03)
        self.assertEqual((a.breakdown_page, a.transition.area, a.transition.direction), (1, LOAD_PAGE, 1))
        self.assertEqual(a.transition.outgoing.get_alpha(), 64)
        self.assertLess(LOAD_PAGE.bottom, 456)
        self.key(pg.K_PAGEUP, dt=.016)
        self.assertEqual((a.breakdown_page, a.transition.area, a.transition.direction), (0, LOAD_PAGE, -1))
        self.assertEqual((a.elapsed, a.read_hour, a.chart, a.design()), saved)
