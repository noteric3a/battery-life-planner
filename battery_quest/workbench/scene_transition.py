"""Present major screen changes with a short pixel-art wave wipe."""

import pygame as pg


DURATION = 0.40
WAVE_WIDTH = 116
ROW_HEIGHT = 12
# The crest repeats in stepped bands to match the island scenery.
CREST = (0, 8, 16, 28, 36, 36, 28, 20, 12, 4, 0, -8, -16, -24, -28, -28, -20, -12, -4)
CREST_PAD = max(abs(offset) for offset in CREST)
CAMPAIGN_SCENES = {"brief", "lab", "lesson", "play", "sandbox", "story", "win"}
SKIP_EVENTS = {pg.KEYDOWN, pg.MOUSEBUTTONDOWN, pg.MOUSEWHEEL, pg.DROPFILE}


def scene_key(app):
    """Identify the destination, leaving temporary panels and their controls alone."""
    if app.view != "island":
        return (app.view,)

    game = app.campaign
    if game.hint_visit or game.travel or (game.entry and game.entry.elapsed is not None):
        return None
    mode = game.mode
    if mode == "map":
        return (mode, game.world)
    if mode == "bay":
        if not game.bay.pending_dialogue:
            return (mode, game.bay.number, game.bay.screen)
        return None
    if mode in ("flow", "confirm"):
        mode = "play"
    if mode in CAMPAIGN_SCENES:
        return (mode, game.number)


def draw_wave(screen, outgoing, progress):
    """Move the foam edge across the outgoing scene and reveal the destination behind it."""
    width, height = screen.get_size()
    eased = progress * progress * (3 - 2 * progress)
    front = round((width + WAVE_WIDTH + 2 * CREST_PAD) * eased) - CREST_PAD
    for row, y in enumerate(range(0, height, ROW_HEIGHT)):
        line = min(ROW_HEIGHT, height - y)
        tip = front + CREST[row % len(CREST)]
        edge = max(0, tip)
        if edge < width:
            screen.blit(outgoing, (edge, y), (edge, y, width - edge, line))
        screen.fill("#103246", (tip - WAVE_WIDTH, y, WAVE_WIDTH, line))
        screen.fill("#17647a", (tip - 64, y, 64, line))
        screen.fill("#30a7ac", (tip - 21, y, 21, line))
        screen.fill("#91e9cf", (tip - 7, y, 7, line))
        if row % 5 in (0, 1) and line > 3:
            screen.fill("#61bec0", (tip - 46, y + 3, 13, min(3, line - 3)))


class SceneTransition:
    """Keep one outgoing frame while the next scene draws and receives input normally."""

    def __init__(self):
        self.scene = None
        self.outgoing = None
        self.elapsed = 0.0

    def handle_input(self, event):
        """Finish a wipe on deliberate input so the destination responds immediately."""
        if self.outgoing is not None and event.type in SKIP_EVENTS:
            # The displayed frame contains part of a wipe. Start fresh after this event.
            self.scene = self.outgoing = None

    def draw(self, app, seconds):
        """Present the current scene with a wipe only after a major screen change."""
        c = app.canvas
        scene = scene_key(app)
        if c.reduced_motion or scene is None:
            self.outgoing = None
        elif self.scene is not None and scene != self.scene:
            self.outgoing = c.screen.copy()
            self.elapsed = 0.0
        self.scene = scene

        app.draw()
        if self.outgoing is None:
            return
        self.elapsed += seconds
        if self.elapsed >= DURATION:
            self.outgoing = None
        else:
            draw_wave(c.screen, self.outgoing, self.elapsed / DURATION)
