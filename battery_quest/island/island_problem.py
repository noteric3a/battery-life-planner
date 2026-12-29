"""Interactive goal previews for the four independent design challenges."""

from functools import partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, TILE, WHITE
from battery_quest.island import goal_scenes
from battery_quest.island.fixtures import capture_frame, watch_icon
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SUN, center, wrap
from battery_quest.island.island_editor import INPUT_KEYS
from battery_quest.island.island_monitor import horizon
from battery_quest.island.island_parts import pixel_part, scene_lamps
from battery_quest.island.island_pulse import clock_wave
from battery_quest.island.island_route import display_number, region
from battery_quest.island.island_scenery import lesson_frame

# Start one press away from a visible change, even before a single part is placed.
START = {27: "100", 34: "101", 39: "111", 20: "1000"}
BUILD = pg.Rect(851, 567, 244, 49)
RESET = pg.Rect(693, 567, 145, 49)
BUTTONS = tuple(pg.Rect(753 + i * 111, 363, 102, 52) for i in range(3))


class GoalPreview:
    """Read the level's target table. Only Tick can change the example's stored bits."""

    def __init__(self, number, level):
        self.number = number
        self.level = level
        self.reset()

    def reset(self):
        """Restore this goal's starting example without changing the installed circuit."""
        number, level = self.number, self.level
        self.bits = dict(zip(level.inputs.split(), map(int, START[number]), strict=True))
        self.buttons = tuple(pin for pin in self.bits if not pin.startswith("Q"))
        self.opened_at = None
        self.rising = ()
        self.ticks = 0
        self.held = False

    @property
    def outputs(self):
        index = int("".join(map(str, self.bits.values())), 2)
        return dict(zip(self.level.outputs, self.level.table[index], strict=True))

    def press(self, pin):
        if pin in self.buttons:
            before = self.outputs
            self.bits[pin] ^= 1
            if "L" in before and before["L"] != self.outputs["L"]:
                self.opened_at = None
        elif pin == "Tick" and "Q0" in self.bits:
            before = self.outputs
            self.bits.update(Q1=int(before["D1"]), Q0=int(before["D0"]))
            after = self.outputs
            self.ticks += 1
            self.held = all(before[p] == after[p] for p in ("L1", "L0"))
            self.rising = tuple(p for p in ("L1", "L0") if before[p] == "0" and after[p] == "1")
            self.opened_at = None

    def key(self, game, event):
        """Follow the same buttons as a click, including before the first drawing."""
        c = game.c
        index = INPUT_KEYS.get(event.key)
        if index is not None and index < len(self.buttons):
            c.press(BUTTONS[index].center)
            self.press(self.buttons[index])
        elif event.key == pg.K_t and "Q0" in self.bits:
            c.press(BUTTONS[2].center)
            self.press("Tick")
        elif event.key == pg.K_r:
            c.press(RESET.center)
            self.reset()
        elif event.key in (pg.K_RETURN, pg.K_KP_ENTER):
            c.press(BUILD.center)
            game.back()

    def result(self, outputs):
        """Explain the current example without suggesting a particular gate layout."""
        a, b = self.bits["A"], self.bits["B"]
        if self.number == 20:
            stored = outputs["L1"] + outputs["L0"]
            pair = outputs["D1"] + outputs["D0"]
            action = "Hold" if pair == stored else "Wrap" if pair == "00" else "Advance"
            return f"Now {stored} ({int(stored, 2)})  •  Tick {pair} ({int(pair, 2)})  •  {action}"
        c = self.bits["C"]
        if self.number == 27:
            if not (a or b):
                return "No calls. Try A or B."
            return "The captain approved a call." if c else "A dock called. Try C to approve."
        if self.number == 34:
            if not c:
                return "Press 3 to call the watcher."
            if a == b:
                return "Both up. A match!" if a else "Both down. A match!"
            return "The flags differ. Try B."
        if b:
            return "B stops the show. Turn B off."
        if not a:
            return "Waiting for A. Press 1 to start."
        return "Stage clear. The curtain rises!" if c else "Press 3 for the crew’s all clear."

    def draw_target(self, c, now):
        """Pair the objective's own lamp artwork with the preview controls."""
        c.box((735, 139, 360, 389), DEEP, EDGE)
        center(c, "Try the goal", (915, 173), 17, MINT, True)
        scene = pg.Rect(753, 203, 324, 110)
        sky = pg.transform.scale_by(horizon(region(self.number), self.number), 2)
        c.screen.blit(sky, scene, pg.Rect(130, 0, scene.w, scene.h))
        goal_scenes.draw(c, self)
        outputs = self.outputs
        if self.opened_at is None:
            self.opened_at = now
        elapsed = None if c.reduced_motion else now - self.opened_at
        lamps = scene_lamps(self.level, self.number)
        for j, lamp in enumerate(lamps):
            pin = lamp.pins[0]
            lit = outputs[pin] == "1"
            x = scene.centerx + (2 * j - len(lamps) + 1) * 81
            art = (lit,)
            if (self.number != 20 or pin in self.rising) and lit:
                art = (lit, capture_frame(elapsed))
            sprite = pixel_part(lamp, art, 5 if len(lamps) == 1 else 4)
            c.screen.blit(sprite, sprite.get_rect(center=(x, scene.centery)))
            state = "ON" if lit else "OFF"
            name = f"{lamp.fixture.title()} {pin}" if self.number == 20 else pin
            center(c, f"{name}   {state}", (x, 336), 15, GOLD if lit else FOAM, True)
        controls = (*self.buttons, "Tick") if "Q0" in self.bits else self.buttons
        for rect, pin in zip(BUTTONS, controls, strict=True):
            if pin == "Tick":
                c.button(rect, pin, partial(self.press, pin), GOLD, INK, picture="scope")
            elif self.number in (27, 34):
                bit = self.bits[pin]
                c.button(rect, "", partial(self.press, pin), "#21584f" if bit else TILE)
                x, y = c.button_face(rect).center
                art, _ = watch_icon(self.number, pin, bit)
                c.screen.blit(art, art.get_rect(center=(x - 24, y)))
                center(c, f"{pin}   {bit}", (x + 18, y), 16, MINT if bit else WHITE)
            elif self.number in (20, 39):
                roles = {"A": "Count", "B": "Pause"} if self.number == 20 else {"A": "Start", "B": "Stop", "C": "Clear"}
                bit = self.bits[pin]
                c.button(rect, "", partial(self.press, pin), MINT if bit else TILE)
                x, y = c.button_face(rect).center
                ink = INK if bit else WHITE
                center(c, f"{pin} = {bit}", (x, y - 9), 16, ink)
                center(c, roles[pin], (x, y + 9), 14, ink)
            else:
                bit = self.bits[pin]
                c.button(rect, f"{pin}   {bit}", partial(self.press, pin), MINT if bit else TILE, INK if bit else WHITE)
        center(c, self.result(outputs), (915, 436), 16 if self.number == 20 else 17, WHITE)
        c.box((753, 461, 324, 1), EDGE)
        if "Q0" in self.bits:
            # A hold is still a real clock edge. Always acknowledge it.
            clock_wave(c.screen, (764, 476, 70, 19), elapsed if self.ticks else None)
            label = "T to step the clock"
            if self.ticks:
                action = "Held" if self.held else "Stored"
                label = f"Tick {self.ticks}   •   {action} {outputs['L1']}{outputs['L0']}"
            center(c, label, (963, 481), 16, GOLD)
            center(c, "1 Count     2 Pause     T Tick", (915, 509), 15, FOAM)
        else:
            roles = {27: "1 Dock A   2 Dock B   3 Permit", 34: "1 Flag A   2 Flag B   3 Watch",
                     39: "1 Start   2 Stop   3 All clear"}
            center(c, roles[self.number], (915, 482), 16, FOAM)
            center(c, "Your board stays unchanged.", (915, 504), 15, FOAM)

    def draw_power(self, c):
        """Identify separate power contacts, especially C+ beside a shared PWR bank."""
        c.box((174, 427, 532, 101), DEEP, EDGE)
        c.text("Connect to red + on board 1", 190, 437, 16, FOAM)
        for j, module in enumerate(m for m in self.level.modules if m.is_button):
            x, y = 204 + 265 * j, 490
            c.box((x, y - 3, 45, 6), "#d55141")
            pg.draw.circle(c.screen, "#d55141", (x, y), 12)
            c.box((x-6, y-1, 12, 2), WHITE)
            c.box((x-1, y-6, 2, 12), WHITE)
            pg.draw.circle(c.screen, "#ffa397", (x+49, y), 21)
            center(c, module.power, (x+49, y), 15, INK)
            names = ", ".join(module.pins) if len(module.pins) > 2 else " and ".join(module.pins)
            c.text(f"for {names}", x+81, y-11, 17, WHITE)

    def draw(self, game):
        c = game.c
        c.board_buttons = True
        lesson_frame(c, (132, 102, 1016, 551), game.coast)
        c.text(f"Level {display_number(self.number)}  /  Super hard", 176, 141, 17, GOLD)
        c.text(self.level.title, 176, 184, 23, SUN, True)
        y = 244
        for text in self.level.requirements:
            c.box((177, y + 8, 7, 7), MINT)
            y = wrap(c, text, (200, y, 505, 75), 18, WHITE, 3) + 14
        if self.number == 34:
            c.text("C is the watcher’s signal. C+ powers its button.", 177, 387, 17, GOLD)
        self.draw_power(c)
        self.draw_target(c, game.now)
        c.box((174, 548, 921, 1), EDGE)
        c.text("Power each chip. Give each light a series resistor.", 176, 565, 17, WHITE)
        c.text(f"Check circuit tests all {len(self.level.table)} cases. Practice here is free.", 176, 597, 16, FOAM)
        c.button(RESET, "Reset [R]", self.reset, picture="replay")
        label = "Build circuit" if game.installing else "Back to board"
        c.button(BUILD, label + "   >", game.back, MINT, INK, picture="bolt" if game.installing else "back")
        center(c, "Enter", (BUILD.centerx, 633), 14, FOAM)
