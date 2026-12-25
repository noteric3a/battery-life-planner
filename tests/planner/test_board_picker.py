"""Recover the last breadboard or start again without committing a held part."""

from copy import deepcopy

from battery_quest.common.wiring import Feed
from tests.planner.test_planner_window import PlannerWindowFixture, pg


class BoardPickerChecks(PlannerWindowFixture):
    def setUp(self):
        super().setUp()
        a = self.app
        a.pico_example()
        b = a.bench
        b.select(["P2"])
        self.draw()
        b.zoom(3.5, b.camera.screen(b.rect("P2").center))
        self.draw()
        self.initial = deepcopy(a.design())
        self.view = self.framing()

    def framing(self):
        b = self.app.bench
        return b.camera.zoom, b.camera.crop.copy(), b.page, b.refs().copy()

    def remove(self, dt=.3):
        self.key(pg.K_MINUS)
        self.assertIn("last board", self.app.dialogs.panel.blurb)
        self.key(pg.K_RIGHT)
        self.key(pg.K_RETURN, dt=dt)
        self.assertFalse(self.app.bench.panels)
        self.assertFalse(self.app.bench.layout.wires)

    def test_cancel_and_undo_restore_the_whole_design_and_framing(self):
        a = self.app
        self.click((294, 718))
        self.key(pg.K_RETURN)
        self.assertEqual(a.design(), self.initial)
        self.assertEqual(self.framing(), self.view)
        self.remove()
        self.key(pg.K_RETURN)
        self.assertEqual(set(a.bench.panels), {0})
        self.assertEqual(a.bench.layout.wires, Feed().leads("S1"))
        self.assertEqual(a.bench.layout.feeds, {"S1": Feed()})
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertFalse(a.bench.panels)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(a.design(), self.initial)
        self.assertEqual(self.framing(), self.view)
        self.key(pg.K_y, pg.KMOD_CTRL)
        self.assertFalse(a.bench.panels)
        self.key(pg.K_y, pg.KMOD_CTRL)
        self.assertEqual(a.bench.layout.wires, Feed().leads("S1"))

    def test_blank_and_extra_boards_are_unpowered_and_undo_restores_zoom(self):
        a = self.app
        self.key(pg.K_KP_PLUS)
        self.assertEqual(a.bench.page, 1)
        self.assertEqual(a.bench.layout.board_contents(1), (set(), set(), set()))
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(self.framing(), self.view)
        self.remove()
        self.click((774, 418))
        self.assertEqual(set(a.bench.panels), {0})
        self.assertFalse(a.bench.layout.feeds or a.bench.layout.wires)
        self.key(pg.K_KP_MINUS)
        self.assertFalse(a.bench.panels)
        self.key(pg.K_EQUALS, pg.KMOD_SHIFT)
        self.assertEqual(set(a.bench.panels), {0})
        self.assertFalse(a.bench.layout.feeds)
        self.send(pg.KEYDOWN, key=pg.K_PLUS, mod=0, repeat=True)
        self.assertEqual(set(a.bench.panels), {0})

    def test_two_clicks_on_powered_leave_the_chosen_part_in_hand(self):
        a = self.app
        self.remove()
        self.key(pg.K_F2)
        self.key(pg.K_RETURN)
        self.assertEqual(a.bench.armed, "Raspberry Pi Pico")
        for _ in range(2):
            for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                self.send(kind, pos=(453, 417), button=1)
            self.draw(.04)
        self.assertEqual(a.bench.armed, "Raspberry Pi Pico")
        self.assertFalse(a.board)
        self.assertEqual(a.bench.layout.wires, Feed().leads("S1"))
        self.assertFalse(a.bench.pending)
        self.key(pg.K_RETURN)
        self.assertEqual(a.board["P1"].label, "Raspberry Pi Pico")

    def test_search_and_shortcuts_never_steal_each_others_input(self):
        a = self.app
        self.remove()
        self.key(pg.K_f, pg.KMOD_CTRL)
        for key, text in ((pg.K_MINUS, "-"), (pg.K_EQUALS, "+")):
            self.key(key)
            self.send(pg.TEXTINPUT, text=text)
        self.assertEqual(a.search.get_text(), "-+")
        self.assertFalse(a.bench.panels)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_F2)
        self.key(pg.K_KP_ENTER)
        self.assertEqual(a.bench.layout.wires, Feed().leads("S1"))
        self.assertFalse(a.bench.armed)

    def test_both_miniatures_arrive_then_stay_put_in_reduced_motion(self):
        a = self.app
        for steady in (False, True):
            a.settings["reduced_motion"] = a.canvas.reduced_motion = steady
            self.remove(.01)
            for rect in ((308, 253, 292, 112), (630, 253, 292, 112)):
                self.assertTrue(a.bench.viewport.contains(rect))
            region = self.screen.subsurface((308, 253, 614, 112))
            before = pg.image.tobytes(region, "RGB")
            self.draw(.13)
            self.assertEqual(before == pg.image.tobytes(region, "RGB"), steady)
            self.draw(.3)
            rest = pg.image.tobytes(region, "RGB")
            self.draw(.2)
            self.assertEqual(rest, pg.image.tobytes(region, "RGB"))
            self.key(pg.K_z, pg.KMOD_CTRL)
