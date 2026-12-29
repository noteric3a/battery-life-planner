"""Edit the displayed route of a jumper while its plugs stay in their holes."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, RED, WHITE
from battery_quest.island import island_board as board
from battery_quest.island.wire_shape_store import MAX_WAYPOINTS


APPLY = pg.Rect(484, 676, 140, 37)
RESET = pg.Rect(634, 676, 134, 37)
CANCEL = pg.Rect(778, 676, 140, 37)
GUIDE = pg.Rect(742, 731, 171, 34)
HANDLE_RADIUS = 12
STEPS = {pg.K_LEFT: (-1, 0), pg.K_RIGHT: (1, 0), pg.K_UP: (0, -1), pg.K_DOWN: (0, 1)}
MODIFIERS = pg.KMOD_CTRL | pg.KMOD_GUI | pg.KMOD_ALT
NO_CLEAR_GAP = "Choose a clear gap with room on both sides."


class Reshape:
    """Preview waypoints on one board, then commit them as one undoable edit."""

    def __init__(self, game, wire):
        self.game = game
        self.wire = wire
        self.page = game.page
        self.original = game.wire_shapes.get((wire, game.page), ())
        self.points = list(self.original)
        self.cursor = None
        self.drag = None
        self.warning = ""
        self.rejected_point = None
        self.legal_recovery = False
        self.over_handle = False
        self.painted = False

    def hint(self):
        if self.over_handle and self.warning in ("", NO_CLEAR_GAP):
            return "Drag this handle to move its bend."
        if self.warning == NO_CLEAR_GAP and self.legal_recovery:
            if self.drag is not None:
                return "Valid gap. Release to set the bend."
            if self.cursor is not None:
                return "Valid gap. Press Space to add a bend."
            return "Valid gap. Click to add a bend."
        if self.warning:
            return self.warning
        if self.cursor is not None:
            return "Arrows move the cursor. Space adds a bend."
        return "Click to add a bend. Drag a handle to move it."

    def path(self, points):
        return board.reshape_wire(self.game, self.wire, self.page, tuple(points))

    def next_points(self, point):
        if self.drag is not None:
            return [*self.points[:self.drag], point, *self.points[self.drag + 1:]]
        if len(self.points) == MAX_WAYPOINTS:
            return None
        return [*self.points, point]

    def place(self, point):
        points = self.next_points(point)
        if points is None:
            self.warning = "Remove a bend before adding another."
        elif self.path(points) is None:
            self.warning = NO_CLEAR_GAP
            self.rejected_point = point
        else:
            self.points = points
            self.warning = ""

    def reset(self):
        self.points.clear()
        self.warning = ""

    def close(self, save=False):
        game = self.game
        if save and self.drag is not None:
            return
        key = (self.wire, self.page)
        if save and tuple(self.points) != self.original:
            if self.points and self.path(self.points) is None:
                self.warning = "Move a bend into a clear gap before applying."
                return
            game.record()
            if self.points:
                game.wire_shapes[key] = tuple(self.points)
            else:
                game.wire_shapes.pop(key, None)
            game.save_wire_shapes()
        game.bend_tool = None
        game.bend_pending_paint = True
        game.c.targets.clear()

    def preview_point(self):
        pos = self.cursor if self.cursor is not None else self.game.pointer
        return pos if board.BOARD.collidepoint(pos) else None

    def point_near(self, pos):
        return next((index for index, point in reversed(tuple(enumerate(self.points)))
                     if pg.Vector2(point).distance_squared_to(pos) <= HANDLE_RADIUS**2), None)

    def key(self, event):
        if getattr(event, "mod", 0) & MODIFIERS:
            return
        if event.key in STEPS:
            route = self.path(self.points) or board.paths(self.game)[self.wire]
            preview = self.preview_point() or route[len(route) // 2]
            dx, dy = STEPS[event.key]
            stride = 20 if getattr(event, "mod", 0) & pg.KMOD_SHIFT else 5
            area = self.game.view.crop.clip(board.BOARD).inflate(-2, -2)
            self.cursor = (min(max(preview[0] + stride * dx, area.left), area.right - 1),
                           min(max(preview[1] + stride * dy, area.top), area.bottom - 1))
        elif not getattr(event, "repeat", False):
            if event.key in (pg.K_ESCAPE, pg.K_q):
                self.close()
            elif event.key in (pg.K_RETURN, pg.K_KP_ENTER):
                self.close(save=True)
            elif event.key == pg.K_SPACE:
                if point := self.preview_point():
                    self.place(point)
            elif event.key in (pg.K_BACKSPACE, pg.K_DELETE):
                if self.points:
                    self.points.pop()
                    self.warning = ""
            elif event.key == pg.K_r:
                self.reset()
            elif event.key == pg.K_TAB and tuple(self.points) == self.original:
                game = self.game
                wires = tuple(w for w in game.wires if self.page in (w[0][1], w[1][1]))
                direction = -1 if getattr(event, "mod", 0) & pg.KMOD_SHIFT else 1
                self.wire = wires[(wires.index(self.wire) + direction) % len(wires)]
                game.selected = self.wire
                self.original = game.wire_shapes.get((self.wire, self.page), ())
                self.points = list(self.original)
                self.cursor = None
                self.warning = ""

    def event(self, event):
        game = self.game
        if event.type in (pg.WINDOWFOCUSLOST, pg.WINDOWLEAVE):
            self.drag = None
        elif self.painted and event.type == pg.KEYDOWN:
            self.key(event)
        elif self.painted and event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            if board.BOARD.collidepoint(game.pointer):
                self.cursor = None
                self.drag = self.point_near(game.pointer)
                if self.drag is None and len(self.points) < MAX_WAYPOINTS:
                    self.drag = len(self.points)
                elif self.drag is None:
                    self.warning = "Remove a bend before adding another."
            elif any(rect.collidepoint(event.pos) for rect in (APPLY, RESET, CANCEL)):
                game.c.hit(event.pos)
        elif event.type == pg.MOUSEBUTTONUP and event.button == 1 and self.drag is not None:
            if board.BOARD.collidepoint(game.pointer):
                self.place(game.pointer)
            self.drag = None
        elif event.type == pg.MOUSEMOTION:
            self.cursor = None

    def paint_route(self):
        game = self.game
        screen = game.c.screen
        path = self.path(self.points)
        pos = self.preview_point()
        self.legal_recovery = False
        self.over_handle = (pos is not None and self.cursor is None and self.drag is None
                            and self.point_near(pos) is not None)
        preview = None
        if pos is not None and not self.over_handle:
            trial = self.next_points(pos)
            preview = self.path(trial) if trial is not None else None
            # After a rejected drag, the same point can offer an add preview instead.
            self.legal_recovery = bool(preview and pos != self.rejected_point)
            if self.cursor is not None:
                pg.draw.circle(screen, INK, pos, HANDLE_RADIUS)
                pg.draw.circle(screen, MINT if preview else RED, pos, HANDLE_RADIUS - 2, 3)
        if preview and preview != path:
            board.draw_dashes(screen, preview, MINT)
        for point in self.points:
            pg.draw.rect(screen, INK, (point[0] - 8, point[1] - 8, 17, 17))
            pg.draw.rect(screen, GOLD, (point[0] - 6, point[1] - 6, 13, 13), 2)

    def draw_bar(self):
        g, c = self.game, self.game.c
        c.box((18, 675, 905, 40), INK, GOLD)
        c.text(self.hint(), 31, 679, 16, WHITE, width=443)
        c.text("Arrows aim · Space adds · Backspace removes", 31, 697, 14, MINT, width=443)
        c.button(APPLY, "Apply [Enter]", lambda: self.close(save=True), MINT, INK, muted=self.drag is not None)
        c.button(RESET, "Auto route [R]", self.reset)
        c.button(CANCEL, "Cancel [Esc]", self.close)
        self.painted = True
