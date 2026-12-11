"""Present major screen changes with the destination's pixel-art wipe."""

import pygame as pg

from battery_quest.island.island_transitions import PIER, SCENE_SECONDS, draw_world_transition

DURATION = SCENE_SECONDS[PIER]
CAMPAIGN_SCENES = {"brief", "lab", "lesson", "play", "sandbox", "story", "win"}
SKIP_EVENTS = {pg.KEYDOWN, pg.MOUSEBUTTONDOWN, pg.MOUSEWHEEL, pg.DROPFILE}


def scene_key(app):
    """Identify the destination, leaving temporary panels and their controls alone."""
    if app.view != "island":
        return (app.view,)

    game = app.campaign
    if game.hint_visit or (game.entry and game.entry.elapsed is not None):
        return None
    if game.travel:
        return ("voyage", game.travel.world)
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


class SceneTransition:
    """Keep one outgoing frame while the next scene draws and receives input normally."""

    def __init__(self):
        self.scene = None
        self.outgoing = None
        self.elapsed = 0.0
        self.world = PIER

    def handle_input(self, event):
        """Finish a wipe on deliberate input so the destination responds immediately."""
        if self.outgoing is not None and event.type in SKIP_EVENTS:
            # The displayed frame contains part of a wipe. Start fresh after this event.
            self.scene = self.outgoing = None

    def draw(self, app, seconds):
        """Present the current scene with a wipe only after a major screen change."""
        c = app.canvas
        scene = scene_key(app)
        if c.reduced_motion or scene is None or scene[0] == "voyage":
            self.outgoing = None
        elif self.scene is not None and scene != self.scene:
            self.outgoing = c.screen.copy()
            self.elapsed = 0.0
            if app.view == "island" and app.campaign.mode != "sandbox":
                self.world = app.campaign.active_world
            else:
                self.world = PIER
        self.scene = scene

        app.draw()
        if self.outgoing is None:
            return
        self.elapsed += seconds
        duration = SCENE_SECONDS[self.world]
        if self.elapsed >= duration:
            self.outgoing = None
        else:
            draw_world_transition(c.screen, self.outgoing, self.elapsed / duration, self.world)
