"""Hands-on coaching for the dock. The player's board drives the next instruction."""

from dataclasses import dataclass
from functools import partial
from itertools import chain
from math import sin

import pygame as pg

from battery_quest.common.console import GOLD, MINT, MUTED, WHITE
from battery_quest.common.wiring import strip
from battery_quest.island import island_board as board
from battery_quest.island.island_art import DEEP, EDGE, GUIDE, SEA, SUN, shark, wrap
from battery_quest.island.island_check import CHECKLIST, check_item, draw_checkbox


@dataclass(frozen=True)
class Step:
    """Describe one dock exercise and the control or pin it introduces."""

    number: int
    title: str
    action: str
    why: str
    tip: str
    focus: pg.Rect | None = None
    pin: str = ""


def missing_pairs(game):
    """Choose a path still compatible with the player's joins, including reversed resistors."""
    if game.installing or game.ready or game.circuit.short:
        return ()
    nodes = game.circuit.nodes
    candidates = []
    for plan in game.level.networks:
        groups = [{nodes[p] for p in pair} for pair in plan]
        if len(set.union(*groups)) != sum(map(len, groups)):
            continue
        missing = [pair for pair in plan if nodes[pair[0]] != nodes[pair[1]]]
        candidates.append(missing)
    return min(candidates, key=len, default=())


def next_pair(game, missing):
    """Choose an unfinished connection, favoring the player's current starting net."""
    if game.start:
        source = game.circuit.net(game.start)
        for a, b in missing:
            if source in (game.circuit.nodes[a], game.circuit.nodes[b]):
                return (a, b) if game.circuit.nodes[a] == source else (b, a)
    return missing[0]


class DockGuide:
    """Track practice actions and choose the next tutorial prompt."""

    def __init__(self, game):
        """Track which editing and strip exercises the player has practiced."""
        self.g = game
        self.practiced = False
        self.traced = False

    def skip_setup(self):
        """Place all remaining components and mark the setup exercises complete."""
        self.g.place_all()
        self.practiced = self.traced = True

    def practice_edit(self):
        """Keep the coaching tied to the actual next Undo or Redo, even after a move."""
        g = self.g
        if self.practiced or g.wires:
            return None
        if g.future and not g.future[-1][0] and None not in g.future[-1][1]:
            return True, g.future[-1]
        if not g.installing and g.past and not g.past[-1][0]:
            return False, g.past[-1]
        return None

    def practice_step(self, redo, snapshot):
        """Explain how to undo or restore the change recorded in the snapshot."""
        _, slots, pages, _, _ = snapshot
        if pages != self.g.pages:
            action = "bring back the empty board" if redo else "remove the new empty board"
            why = "Adding a board is an edit too. The parts on your other boards stay in place."
        elif self.g.installing or None in slots:
            action = "put the part back where it was" if redo else "lift the last part"
            why = "I use Undo to lift the last part. With Redo I can put it right back in the same holes."
        else:
            action = "repeat the move" if redo else "move the part back to its old holes"
            why = "You can try a new layout and undo the move if you prefer the old one."
        button = "Redo" if redo else "Undo"
        return Step(
            3,
            "Bring it back" if redo else "Try Undo",
            f"Click {button} below the board to {action}." + ("" if redo else " We'll try Redo next."),
            why,
            "Use Ctrl or Cmd + Z to undo. Hold Shift with that shortcut to redo.",
            pg.Rect(101 if redo else 18, 625, 76, 35),
        )

    def skip_step(self):
        """Bypass the current practice action, restoring any temporarily removed part."""
        practice = self.practice_edit()
        if practice and practice[0]:
            self.g.history(True)
        elif self.next_step().number == 4:
            self.traced = True
        self.practiced = True

    def shared_pins(self):
        """Find a direct resistor-to-LED connection made by placement alone."""
        pins = self.g.pins
        for end in ("R1", "R2"):
            for leg in ("A", "K"):
                if strip(pins[end]) == strip(pins[leg]):
                    return end, leg

    def inspect(self, pos) -> bool:
        """Report a newly completed trace so a hover-only step can be saved."""
        g = self.g
        if (
            self.traced
            or self.practice_edit()
            or g.installing
            or g.moving is not None
            or g.start
            or g.wires
        ):
            return False
        h = board.contact(pos, g.page)
        shared = self.shared_pins()
        target = g.pins[shared[0] if shared else "R1"]
        if h and board.part_at(g, pos) is None and strip(h) == strip(target):
            self.traced = True
            return True
        return False

    def placement(self, i):
        """Show one optional placement and follow the preview at any valid drop point."""
        g = self.g
        part = g.level.modules[i]
        name = "red LED" if part.led else "330 Ω resistor"
        why = (
            "I check the legs first. Current enters my LED at A (anode) and leaves at K (cathode)."
            if part.led
            else "I read 330 Ω from these bands. I use it to limit current and protect the LED. Either end can go first."
        )
        number = 2 - g.slots.count(None) + int(g.slots[i] is None)
        if g.moving is None:
            return Step(
                number,
                "Pick a part",
                f"Choose the {name} in the Parts library on the right. Click its card or drag it onto the board.",
                why,
                "Each level gives you a set of parts. A check mark means the part is on a board. Skip setup places the remaining parts for you.",
                board.card(g, i),
            )
        placed = g.slots[i] is not None
        hover = g.drop_at(g.pointer)
        focus = None
        if g.available(i, hover):
            focus = board.block(hover)
        elif not board.BOARD.collidepoint(g.pointer):
            # Give beginners one example without restricting the rest of the board.
            for slot in chain(board.slots(g.page), board.positions(part, g.page)):
                rect = board.block(slot)
                if slot != g.slots[i] and g.view.crop.contains(rect) and g.available(i, slot):
                    focus = rect
                    break
        action = f"Drop the {name} on free holes. Right-click to cancel."
        if focus and hover is None:
            action = f"Try the gold outline or choose any free spot for the {name}. Right-click to cancel."
        return Step(
            number,
            "Move a part" if placed else "Place a part",
            action,
            why,
            "Drag a part by its body. Right-click it to return it to the library. Wires stay in their holes.",
            focus,
        )

    def next_step(self):
        """Choose the next instruction from the player's current build and active tool."""
        g = self.g
        if g.moving is not None:
            return self.placement(g.moving)
        practice = self.practice_edit()
        if practice and not g.start:
            return self.practice_step(*practice)
        if g.installing:
            return self.placement(g.slots.index(None))
        if g.selected:
            return Step(
                5,
                "Edit a wire",
                "Choose a color below the board to recolor this wire. Click the empty board edge to deselect it.",
                "I color my wires to trace a route. Each wire still joins the same two holes.",
                "Right-click a wire to remove it. If it overlaps a hole, Shift-click the wire and press Delete.",
                pg.Rect(384, 627, 339, 30),
            )
        if g.ready:
            return Step(
                6,
                "Light on!",
                "Choose Check circuit to watch current flow and unlock level 1.",
                "I can see a whole loop! Follow the glow past the resistor and LED, then back to the blue rail.",
                "Checking is free. If you used extra wires, you can finish or keep editing.",
                pg.Rect(940, 649, 322, 48),
            )
        if not g.wires and not g.start and not self.traced:
            shared = self.shared_pins()
            pin = shared[0] if shared else "R1"
            if g.pins[pin][1] != g.page:
                return self.change_board(pin, 4)
            return Step(
                4,
                "Find a strip",
                f"Hover over {pin} or a gold ring in its column. Watch the connected holes turn green.",
                (
                    f"{pin} and {shared[1]} share a strip. The metal clip already joins them, so skip that wire."
                    if shared
                    else "I count five holes on one clip. The center gap separates the clips on either side."
                ),
                "Wire to a round pin or an exposed hole on the same strip.",
                pin=pin,
            )
        return self.wiring()

    def change_board(self, pin, number):
        """Point to the page control needed to reach the requested terminal."""
        g = self.g
        page = g.pins[pin][1]
        return Step(
            number,
            "Switch boards",
            f"Use the arrows below the board to find {pin} on B{page + 1}.",
            "Each board has its own rails. Only the top rails on B1 supply power.",
            "You can start a wire on one board, switch boards with the arrows and click the other end.",
            pg.Rect(736 if page < g.page else 844, 625, 35, 35),
        )

    def guide_open_path(self):
        """On an early check, point to the same jumper the player is learning to add."""
        g = self.g
        missing = missing_pairs(g)
        if not missing or g.circuit.bare_leds or self.next_step().number != 5:
            return False
        start, end = next_pair(g, missing)
        destination = "the top blue − rail" if end == "-" else end
        g.alert = True
        g.message = "The loop is still open. Add the next jumper to continue."
        g.indicate(g.pins[start], f"Click here, then {destination} on B{g.pins[end][1] + 1}.")
        return True

    def wiring(self):
        """Guide one missing connection at a time from either end of the jumper."""
        g = self.g
        missing = missing_pairs(g)
        shared = self.shared_pins()
        if not missing:
            if shared and not g.circuit.short:
                end, leg = shared
                return Step(
                    5,
                    "Check a strip",
                    "Undo the last edit, or move the LED to unused columns and check the wires.",
                    f"{end} and {leg} share a strip. Moving the LED can separate them. Wires stay in their holes.",
                    "Right-click a wrong wire to remove it. Drag the LED by its body to move it.",
                )
            return Step(
                5,
                "Trace a fault",
                "Choose Check circuit to find the problem. Undo the last change or right-click a bad jumper.",
                "A direct path from + to − bypasses the parts. The LED also needs its resistor in the same path.",
                "Hover over a hole to trace its connections. Undo removes your last change without clearing the whole board.",
                pg.Rect(940, 649, 322, 48),
            )
        pair = next_pair(g, missing)
        a, b = pair
        if g.start and g.circuit.net(g.start) != g.circuit.nodes[a]:
            return Step(
                5,
                "Let go",
                "Right-click the board or press Esc to cancel the loose wire. Then start again at a gold ring.",
                "The first click starts a jumper. Your second click sets its other end.",
                "You can start at either end. An unfinished wire won't change the circuit.",
            )
        target = b if g.start else a
        if g.pins[target][1] != g.page:
            return self.change_board(target, 5)
        names = {"+": "a hole on the top red + rail", "-": "a hole on the top blue − rail"}
        origin = names.get(a, a)
        dest = names.get(b, b)
        if g.start:
            action = f"Now click {dest} to finish this jumper."
        else:
            cue = "Start at the marked contact." if g.indication else "Follow the gold rings."
            action = f"Click {origin}, then {dest}. {cue}"
        why = (
            "Use the round pins or the holes on their strips. A is the LED's positive leg. K is its return."
        )
        if "+" in pair:
            why = "The top red rail on B1 supplies power. Its holes are connected, so any hole on that rail works."
        if "-" in pair:
            why = "The blue rail at the top is the return. Power needs a way back for current to flow."
        if shared:
            why = f"{shared[0]} and {shared[1]} already share a strip. You only need to wire the two free ends to the top rails."
        return Step(
            5,
            "Next wire",
            action,
            why,
            f"Click {origin} and then {dest}. Choose a color or leave Auto on. Right-click to cancel a loose wire.",
            pin=target,
        )


def draw_objective(g, step):
    """Show the tutorial goal alongside the current coaching step."""
    c = g.c
    c.box(CHECKLIST, SEA, EDGE)
    c.text("TASK CHECKLIST", 31, 81, 14, MINT, True)
    goal = pg.Rect(29, 100, 277, 44)
    draw_checkbox(c, pg.Rect(34, 102, 17, 17), g.ready, not g.ready)
    wrap(c, "Goal · " + g.level.goal, (58, 102, 243, 41), 15, WHITE, 2)
    if not g.ready:
        c.targets.append((goal, partial(check_item, g, 0)))
    c.box((310, 86, 1, 53), EDGE)
    c.text(f"STEP {step.number}/6", 326, 81, 14, MINT, True)
    for i in range(6):
        c.box((439 + 17 * i, 89, 14, 5), MINT if i < step.number else EDGE)
    action = step.action
    if g.indication and g.moving is not None:
        action = "That spot is taken. Try other holes or right-click the board to cancel."
    elif g.indication and g.start:
        if step.pin:
            action += " Right-click the board to cancel."
    elif g.indication and not (step.number == 5 and step.pin):
        action = (
            "Follow my fin and read the tip below the board. Click the empty board edge to dismiss the tip."
        )
    width = 579
    if step.pin and g.view.crop != board.BOARD:
        target = board.point(g.pins[step.pin])
        if not g.view.crop.inflate(-24, -24).collidepoint(target):
            # Move the camera only on request. Keep an unfinished wire attached.
            label = {"-": "− rail", "+": "+ rail"}.get(step.pin, step.pin)
            c.button((777, 91, 130, 40), f"Find {label}", lambda: g.view.reveal(target), MINT, DEEP)
            width = 440
    wrap(c, action, (326, 102, width, 42), 16, WHITE, 2)


def draw_coach(g, step):
    """Display the guide's explanation and outline the relevant interface target."""
    c = g.c
    c.box((940, 411, 322, 226), SEA, EDGE)
    shark(c, 1007, 514, 100, g.now, g.ready)
    c.text(GUIDE, 1074, 439, 15, SUN)
    c.text(step.title, 1074, 472, 15, MINT, True)
    wrap(c, step.why, (957, 531, 290, 94), 16, WHITE, 3)
    if g.mode != "play" or g.indication or g.alert or not step.focus:
        return
    border = step.focus.inflate(7, 7)
    width = 3 if c.reduced_motion else 3 + round(sin(g.now * 5))
    pg.draw.rect(c.screen, GOLD, border, width, border_radius=5)


def draw_library_info(g):
    """Explain the part under the pointer in the tutorial inventory."""
    c = g.c
    hover = board.card_at(g, g.pointer)
    i = g.moving if g.moving is not None else hover
    if i is None:
        i = g.slots.index(None) if g.installing else None
    rect = pg.Rect(954, 233, 294, 119)
    c.box(rect, DEEP, EDGE)
    if i is None:
        c.text("Both parts placed", 968, 246, 16, MINT, True)
        text = "Drag the body to move a part. Use its round pins to wire it. Hover over a card for pin details."
    else:
        m = g.level.modules[i]
        c.text(m.product, 968, 245, 16, SUN, width=267)
        text = (
            "A   Anode, current enters\nK   Cathode, current leaves"
            if m.led
            else "R1 and R2 are the two ends.\nEither end can face the supply."
        )
    for line, words in enumerate(text.splitlines()):
        wrap(c, words, (968, 276 + line * 26, 265, 71), 15, MUTED, 3)
