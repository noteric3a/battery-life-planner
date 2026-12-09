"""A close-up of the playable board. The controls stay at their usual size."""

import pygame as pg

from battery_quest.common.board_camera import Camera
from battery_quest.common.console import INK, MINT, TILE, WHITE
from battery_quest.island.island_board import BOARD


class BoardView(Camera):
    """Map the game's breadboard coordinates into a zoomable viewport."""

    def __init__(self):
        """Start with the full board visible and no active pan gesture."""
        super().__init__(BOARD)
        self.cursor = (-1, -1)
        self.space = False

    def reset(self):
        """Fit the entire breadboard in view and release any ongoing drag."""
        self.fit(BOARD, BOARD.center)
        self.release()

    def release(self):
        """Clear the pan anchor and the held spacebar state."""
        self.pan_button = self.pan_start = None
        self.space = False

    def pointer(self):
        """Convert the on-screen cursor to a position in the unscaled board image."""
        if not BOARD.collidepoint(self.cursor):
            return self.cursor
        x, y = self.world(self.cursor)
        return min(x, self.crop.right - 1), min(y, self.crop.bottom - 1)

    def change(self, steps, anchor=None):
        """Zoom around an anchor while keeping the visible crop inside the board."""
        scale = max(1 / self.zoom, 1.25 ** max(-5, min(5, steps)))
        self.magnify(scale, anchor or BOARD.center, BOARD)
        self.crop.clamp_ip(BOARD)

    def reveal(self, target):
        """Bring a target socket and its immediate surroundings into view."""
        # A newly diagnosed fault must be visible even on a different board.
        if BOARD.collidepoint(target):
            self.reveal_area(pg.Rect(target, (1, 1)).inflate(30, 30))

    def reveal_area(self, rect):
        """Adjust the crop to include a highlighted part or group of contacts."""
        if not self.crop.contains(rect):
            # At maximum zoom a chip spanning the trench is taller than the
            # view. Back out just enough to include both rows of pin labels.
            if rect.w > self.crop.w or rect.h > self.crop.h:
                self.magnify(min(self.crop.w / rect.w, self.crop.h / rect.h), BOARD.center, BOARD)
            self.crop.center = rect.center
            self.crop.clamp_ip(BOARD)

    def event(self, event, dragging):
        """Consume view gestures before they can pick up parts or start wires."""
        if event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP, pg.MOUSEMOTION):
            self.cursor = event.pos
        if event.type in (pg.WINDOWFOCUSLOST, pg.WINDOWLEAVE):
            self.cursor = (-1, -1)
            self.release()
        if event.type in (pg.KEYDOWN, pg.KEYUP) and event.key == pg.K_SPACE:
            self.space = event.type == pg.KEYDOWN
            return True
        if self.pan_button is not None:
            if event.type == pg.MOUSEBUTTONUP and event.button == self.pan_button:
                self.pan_start = self.pan_button = None
                return True
            if event.type == pg.MOUSEMOTION:
                if hasattr(event, "buttons") and not event.buttons[self.pan_button - 1]:
                    self.release()
                    return False
                x, y = self.world(self.cursor)
                self.crop.move_ip(self.pan_start[0] - x, self.pan_start[1] - y)
                self.crop.clamp_ip(BOARD)
                return True
            if event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEWHEEL):
                return True
        if dragging:
            return False
        over = BOARD.collidepoint(self.cursor)
        if over and event.type == pg.MOUSEWHEEL:
            self.change(getattr(event, "precise_y", event.y), self.cursor)
            return True
        if (
            over
            and event.type == pg.MOUSEBUTTONDOWN
            and (event.button == 2 or (event.button == 1 and self.space))
        ):
            self.pan_start = self.world(self.cursor)
            self.pan_button = event.button
            return True
        return False

    def draw(self, screen):
        """Scale only the cropped breadboard, leaving surrounding controls unchanged."""
        if self.crop != BOARD:
            enlarged = pg.transform.scale(screen.subsurface(self.crop), BOARD.size)
            screen.blit(enlarged, BOARD)

    def controls(self, c):
        """Provide zoom buttons and a readout that restores the full board on click."""
        # Distinguish zoom from the add-board button directly above.
        for left, direction in ((745, -1), (881, 1)):
            rect = pg.Rect(left, 680, 36, 29)
            c.button(rect, "", lambda step=direction: self.change(step))
            x, y = c.button_face(rect).move(-2, -2).center
            pg.draw.line(c.screen, WHITE, (x + 6, y + 6), (x + 11, y + 11), 3)
            pg.draw.circle(c.screen, WHITE, (x, y), 9, 2)
            pg.draw.line(c.screen, WHITE, (x - 4, y), (x + 4, y), 2)
            if direction > 0:
                pg.draw.line(c.screen, WHITE, (x, y - 4), (x, y + 4), 2)
        active = self.crop != BOARD
        caption = f"Fit  {self.zoom:.0%}" if active else "100%"
        c.button(
            (786, 680, 90, 29), caption, self.reset, MINT if active else TILE, INK if active else WHITE
        )
