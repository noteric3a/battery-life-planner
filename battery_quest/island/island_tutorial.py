"""Hands-on coaching for the dock. The player's board drives the next instruction."""

from dataclasses import dataclass, replace
from functools import partial
from itertools import chain
from math import pi, sin

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, MINT, MUTED, RED, WHITE
from battery_quest.common.wiring import normalized_wire, strip
from battery_quest.island import island_board as board
from battery_quest.island import task_button
from battery_quest.island.island_art import DEEP, EDGE, FOAM, GUIDE, SEA, SUN, center, wrap
from battery_quest.island.island_check import CHECKLIST, check_item
from battery_quest.island.island_editor import wire_preview
from battery_quest.island.island_polarity import polarity_key
from battery_quest.island.island_story import shark_pose
from battery_quest.island.wire_controls import REMOVE_MARKED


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
    contact: tuple | None = None  # A reachable hole on the same net, possibly on another board.
    link: tuple = ()  # The chosen connection, in click order.
    conflict: str = ""  # A named contact that would rule out every valid loop.
    held_key: int | None = None
    wire_pick: int = 0  # The first jumper's start or finish prompt.


def loop_options(game):
    """Pair each possible loop with its missing links, counting shared strips as connections."""
    if game.installing or game.circuit.short:
        return
    nodes = game.circuit.nodes
    for plan in game.level.networks:
        groups = [{nodes[p] for p in pair} for pair in plan]
        if len(set.union(*groups)) != sum(map(len, groups)):
            continue
        missing = tuple(pair for pair in plan if nodes[pair[0]] != nodes[pair[1]])
        yield plan, missing


def compatible_paths(game):
    """Keep every path that still works, including reversed resistors and LED-first builds."""
    return [missing for _, missing in loop_options(game) if missing]


def shown_loop(game, step):
    """Keep the picture in sync when the player starts from the other end or chooses another path."""
    choices = ((plan, missing) for plan, missing in loop_options(game)
               if not step.link or step.link in missing or step.link[::-1] in missing)
    return min(choices, key=lambda option: len(option[1]), default=None)


def unsupplied_rail(circuit, contact):
    """Use the same supply state shown on the printed rail's badge."""
    return (contact is not None and strip(contact)[0] == "bus"
            and circuit.rail_label(contact) in ("FREE", "OPEN", "LINK"))


def next_pair(game, missing, alternatives=()):
    """Find a compatible connection from the held end before suggesting a fresh jumper."""
    if game.start:
        source = game.circuit.net(game.start)
        for path in alternatives or (missing,):
            for a, b in path:
                if source in (game.circuit.nodes[a], game.circuit.nodes[b]):
                    return (a, b) if game.circuit.nodes[a] == source else (b, a)
    return missing[0]


def matching_pair(circuit, paths, source, dest):
    """Use the same acceptable routes for the gold rings and the live jumper preview."""
    for path in paths:
        for a, b in path:
            if source == circuit.nodes[a] and dest == circuit.nodes[b]:
                return a, b
            if source == circuit.nodes[b] and dest == circuit.nodes[a]:
                return b, a


class DockGuide:
    """Track practice actions and choose the next tutorial prompt."""

    def __init__(self, game):
        """Track which editing and strip exercises the player has practiced."""
        self.g = game
        self.practiced = False
        self.traced = False
        self.reaction_build = None
        self.reaction = None
        self.seated = None
        self.seated_at = 0
        self.expression_at = None

    def skip_setup(self):
        """Place all remaining components and mark the setup exercises complete."""
        self.g.place_all()
        self.practiced = self.traced = True

    def prepare_wiring(self):
        """Start a fresh visit with two parts and an unfinished circuit."""
        self.skip_setup()
        self.g.past.clear()  # The guide placed these parts before the player's first edit.
        self.g.return_to_board()

    @property
    def needs_first_wire(self):
        """Keep the first exercise active until a real jumper bridges two strips."""
        g = self.g
        return (self.practiced and self.traced and not g.installing
                and not (g.ready or g.circuit.short or g.circuit.bare_leds)
                and not any(strip(a) != strip(b) for a, b in g.wires))

    def progress(self, step):
        """Count connections once the parts are ready. Older saved setup steps still work."""
        if self.practiced and self.traced and step.number >= 5:
            if options := shown_loop(self.g, step):
                plan, missing = options
                wired = len(plan) - len(missing)
                return f"Links   {wired}/{len(plan)}", wired, len(plan)
            return "Fix the loop", 0, 3
        return f"Step   {step.number}/6", step.number, 6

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
            "Undo with Ctrl+Z or Cmd+Z. Redo with Ctrl+Y or add Shift to the undo shortcut.",
            pg.Rect(101 if redo else 18, 625, 76, 35),
        )

    def skip_step(self):
        """Bypass the current practice action, restoring any temporarily removed part."""
        step = self.next_step()
        if step.number not in (3, 4):
            return
        self.g.reset_tools()
        practice = self.practice_edit()
        if practice and practice[0]:
            self.g.history(True)
        elif step.number == 4:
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
        h = board.mounted_contact(g, pos)
        shared = self.shared_pins()
        target = g.pins[shared[0] if shared else "R1"]
        if h and board.part_at(g, pos) is None and strip(h) == strip(target):
            self.traced = True
            g.message = ""
            return True
        return False

    def placement(self, i):
        """Show one optional placement and follow the preview at any valid drop point."""
        g = self.g
        part = g.level.modules[i]
        name = "red LED" if part.led else "330 Ω resistor"
        why = (
            "I check the legs first. When the LED lights, current goes in at A (+) and out at K (−)."
            if part.led
            else "I read 330 Ω from these bands. I use it to limit current and protect the LED. Either end can go first."
        )
        number = 2 - g.slots.count(None) + int(g.slots[i] is None)
        if g.moving is None:
            return Step(
                number,
                "Pick a part",
                f"Choose the {name}. Click its card and then the board, or drag it to free holes.",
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
            if g.start:
                return Step(
                    3 - g.slots.count(None),
                    "Loose wire",
                    "Click Cancel below the board to let go of the wire. Then finish placing the parts.",
                    "The first click starts a wire. Cancel releases it and keeps everything you already placed.",
                    "Right-click the board or press Esc to cancel a loose wire.",
                    pg.Rect(18, 625, 76, 35),
                )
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
        if g.ready and not g.start:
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
                "Wire to a labeled pin or an exposed hole on the same strip.",
                pin=pin,
            )
        return self.wiring()

    def change_board(self, pin, number, link=(), conflict=""):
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
            contact=g.pins[pin],
            link=link,
            conflict=conflict,
        )

    def aim_pin(self, step):
        """Offer a real, reachable contact during tracing and wiring, including another board."""
        g = self.g
        if (not g.can_frame or g.installing or g.view.space or g.moving_wire
                or not (step.number == 4 or step.link)):
            return
        if step.pin:
            return step.pin
        return next((pin for pin, h in g.pins.items() if h == step.contact), None)

    def board_instruction(self, step):
        """Fit the current action above the large board. Find works with either input."""
        g = self.g
        action = step.action.replace("a hole on the top red + rail", "a top red + hole")
        action = action.replace("a hole on the top blue − rail", "a top blue − hole")
        if step.title == "Pick a part":
            name = "330 Ω resistor" if g.level.modules[g.slots.index(None)].ohms else "lantern"
            return f"Pick the {name} below, then click a free spot."
        if step.title == "Edit a wire":
            return "Open Recolor [C] to pick a color. Press Esc to deselect."
        if step.number == 6:
            if g.c.keyboard_contact:
                return "Lamp on! Click Check circuit or press Esc, then Enter."
            action = "for the spare lantern" if g.needs_dock_transfer else "to finish"
            return f"Lamp on! Click Check circuit {action}."
        if step.number == 4:
            if step.pin:
                return f"Point to {step.pin} or use Find [J] to trace the connected holes."
            return step.action + " J finds it."
        if step.held_key is not None:
            return action
        if h := g.c.keyboard_contact:
            if step.link and not step.conflict and (pin := self.aim_pin(step)):
                prefix = f"{step.wire_pick}/2  " if step.wire_pick else ""
                if g.circuit.net(h) == g.circuit.nodes[pin]:
                    verb = "finish the jumper" if g.start else "start a jumper"
                    return f"{prefix}Press Enter to {verb}."
                label = {"+": "the red + rail", "-": "the blue − rail"}.get(pin, pin)
                return f"{prefix}Find {label} [J]. Click or press Enter."
        return action

    def preview_contact(self):
        """Follow Aim when the pointer moves to an on-screen key."""
        g = self.g
        if g.start and not g.indication:
            aimed = g.c.keyboard_contact
            return aimed if aimed and aimed[1] == g.page else board.target_at(g, g.pointer)[0]

    def expression(self):
        """React once to a real change, using connected lesson pairs instead of wire count."""
        g = self.g
        options = tuple(loop_options(g))
        linked = max((len(plan) - len(missing) for plan, missing in options), default=0)
        all_parts = not g.installing
        fault = bool(g.circuit.short or g.circuit.bare_leds or (not options and all_parts))
        previous = self.reaction_build
        if previous is None or previous[0] is not g.circuit:
            self.reaction_build = (g.circuit, linked, fault, all_parts)
            self.seated = None
            if previous and all_parts and not fault:
                _, previous_links, was_fault, had_all_parts = previous
                if was_fault and had_all_parts:
                    self.seated = "repaired"
                elif linked > previous_links:
                    self.seated = "linked"
            self.seated_at = g.time

        risky = False
        if not (g.view.space or g.view.pan_button or g.moving is not None) and (end := self.preview_contact()):
            a, b = g.circuit.net(g.start), g.circuit.net(end)
            nodes = g.circuit.nodes.values()
            if a != b and a in nodes and b in nodes:
                if all_parts:
                    paths = (missing for _, missing in options)
                    risky = not matching_pair(g.circuit, paths, a, b)
                else:
                    risky = bool(wire_preview(g.circuit, g.start, end))
        if fault or risky:
            mode = "alert"
        elif all_parts and g.ready:
            mode = "lit"
        elif g.start or g.alert or g.moving is not None or g.installing:
            mode = "curious"
        elif self.seated and (g.c.reduced_motion or g.time - self.seated_at < 1.1):
            mode = self.seated
        else:
            mode = "idle"
        cue = mode, linked, fault
        if self.reaction != cue:
            self.expression_at = g.time if self.reaction is not None else None
            self.reaction = cue
        age = None if g.c.reduced_motion or self.expression_at is None else g.time - self.expression_at
        return mode, age

    def find_pin(self, pin):
        """Locate a miniature contact on the real board without committing a jumper."""
        g = self.g
        if g.dock is not self or not g.can_frame or g.installing or pin not in g.pins:
            return
        h = g.pins[pin]
        if pin in ("+", "-"):
            if g.page != h[1]:
                g.set_page(h[1])
            area = pg.Rect(board.point(h), (1, 1)).inflate(215, 110)
            g.view.frame_part(None, area, g.view.zoom)
            g.pointer = g.view.pointer()
        else:
            index = next(i for i, part in enumerate(g.level.modules) if pin in part.pins)
            g.frame_part(index)
        g.c.targets.clear()

    def unpowered_first_jumper(self, paths):
        """Identify an unsupplied first jumper only if its rail sign fits a valid loop."""
        g = self.g
        if len(g.wires) != 1:
            return
        wire, = g.wires
        for rail, contact in (wire, wire[::-1]):
            if unsupplied_rail(g.circuit, rail):
                source = "+" if rail[-1] % 2 == 0 else "-"
                if matching_pair(g.circuit, paths, g.circuit.nodes[source], g.circuit.net(contact)):
                    return rail, wire

    def guide_open_path(self):
        """On an early check, point to the same jumper the player is learning to add."""
        g = self.g
        step = self.next_step()
        if step.number in (3, 4):
            # A supply fault would hide Undo, Redo or the strip the player must trace.
            # A missing part during Redo is intentional.
            g.message = "The loop is open. Finish this practice step or choose Skip this step to keep building."
            return True
        paths = compatible_paths(g)
        missing = min(paths, key=len, default=())
        if not missing or g.circuit.bare_leds or step.number != 5:
            return False
        if jumper := self.unpowered_first_jumper(paths):
            rail, wire = jumper
            g.alert = True
            g.message = "This rail has no supply. Remove this wire or use Undo."
            g.indicate(rail, g.message, wire=wire)
            return True
        start, end = next_pair(g, missing)
        destination = "the top blue − rail" if end == "-" else end
        g.alert = True
        g.message = ("Connect two different strips before checking."
                     if self.needs_first_wire else "The loop is still open. Add the next jumper to continue.")
        g.indicate(g.pins[start], f"Click here, then {destination} on B{g.pins[end][1] + 1}.")
        return True

    def preview(self, end):
        """Check a loose wire against every possible loop before suggesting a correction."""
        g = self.g
        paths = compatible_paths(g)
        if not paths:
            return
        circuit = g.circuit
        source, dest = circuit.net(g.start), circuit.net(end)
        if source not in circuit.nodes.values() or dest not in circuit.nodes.values():
            return "This strip is empty. You can extend the route from it."
        if matching_pair(circuit, paths, source, dest):
            return
        return "These pins need to stay separate. Try a gold ring or press Esc."

    def held_option(self, end):
        """Describe what clicking a reused or already connected contact will do."""
        g = self.g
        if end == g.start:
            return Step(5, "Same socket", "Click again or press Enter to let go at this socket.",
                        "The loose end is back where it started. The circuit stays as it was.",
                        "Choose another hole to place the loose end.", held_key=pg.K_RETURN)
        if normalized_wire(g.start, end) in g.wires:
            action = ("Click or press Enter to select the existing wire." if g.c.keyboard_contact
                      else "Click to select the existing wire.")
            return Step(5, "Existing wire", action,
                        "These two holes already have a jumper. Selecting it adds no wire.",
                        "Select it to recolor it or see its two ends.", held_key=pg.K_RETURN)
        if g.circuit.net(g.start) == g.circuit.net(end):
            return Step(5, "Already connected", "These holes already connect. You can use another hole.",
                        "A strip or jumper already joins these holes. One path is enough here.",
                        "Press Esc to let go, or choose another hole.", held_key=pg.K_RETURN)

    def wiring(self):
        """Guide one missing connection at a time from either end of the jumper."""
        g = self.g
        paths = compatible_paths(g)
        missing = min(paths, key=len, default=())
        shared = self.shared_pins()
        end = self.preview_contact()
        option = self.held_option(end) if end and (end != g.start or g.c.keyboard_contact) else None
        if self.needs_first_wire and unsupplied_rail(g.circuit, g.start):
            if option:
                return replace(option, action=f"This rail has no supply. {option.action}")
            return Step(5, "Unpowered rail", "This rail has no supply. Pick a second hole or press Esc.",
                        "The holes share one metal strip. The printed sign alone does not power it.",
                        "You can still connect to this row. Esc lets go of the loose end.")
        if not g.start and g.wire_marker:
            jumper = self.unpowered_first_jumper(paths)
            if jumper and g.wire_marker == jumper[1]:
                return Step(5, "Unpowered rail", "Remove the marked wire or use Undo.",
                            "This rail has no supply. The printed sign only labels the row.",
                            "Undo brings the jumper back if you want to try it again.", REMOVE_MARKED)
        if not missing:
            if option:
                return option
            if g.ready and g.start:
                return Step(5, "Let go", "Press Esc to let go and check the finished loop.",
                            "The lantern already has a path through the resistor.",
                            "An unfinished wire won't change the circuit.", held_key=pg.K_ESCAPE)
            check = ("Press Esc, then Enter to check the circuit." if g.c.keyboard_contact or g.start
                     else "Check circuit [Enter] to see what needs repair.")
            if strip(g.pins["R1"]) == strip(g.pins["R2"]):
                if g.pins["R1"][1] != g.page:
                    return self.change_board("R1", 5)
                return Step(
                    5,
                    "Move the resistor",
                    "Drag the resistor across the center gap so R1 and R2 sit on different strips.",
                    "One clip joins both resistor legs here. The current would skip the resistor.",
                    "Drag by the body. Press R while moving the resistor to turn it sideways.",
                    pin="R1",
                )
            if g.pier_fix and g.wire_marker:
                return Step(
                    5,
                    "Repair a wire",
                    "Choose Remove or press Delete. The parts stay in place.",
                    g.pier_fix.message,
                    "Remove lifts just the marked wire. Undo puts it back.",
                    REMOVE_MARKED,
                )
            if g.circuit.bare_leds and not g.circuit.short:
                return Step(
                    5,
                    "Trace the lamp path",
                    "Follow the lamp wires from + to −. Where can the current skip the resistor?"
                    if g.alert else check,
                    "The resistor must sit in the same loop as the lamp.",
                    "Point to a hole to see its connections. Check again after you edit.",
                    pg.Rect(940, 649, 322, 48),
                    pin="A",
                )
            if g.circuit.fault_wire:
                why = "This wire joins two paths that need to stay separate."
                if shared:
                    why = f"{shared[0]} and {shared[1]} share a strip. Keep that connection and fix the jumper."
                marked = bool(g.wire_marker)
                return Step(
                    5,
                    "Repair a wire",
                    "Press Delete or choose Remove. The parts stay in place." if marked else check,
                    why,
                    "Check circuit is free. You can fix one jumper without clearing the board.",
                    REMOVE_MARKED if marked else pg.Rect(940, 649, 322, 48),
                )
            return Step(
                5,
                "Trace a fault",
                "Read the warning below. Ctrl+Z undoes the last edit." if g.alert else check,
                "A direct path from + to − bypasses the parts. The LED also needs its resistor in the same path.",
                "Hover over a hole to trace its connections. Undo removes your last change without clearing the whole board.",
                pg.Rect(940, 649, 322, 48),
            )
        pair = next_pair(g, missing, sorted(paths, key=len))
        contact = None
        conflict = ""
        spare = False
        source = g.circuit.net(g.start) if g.start else None
        if end and end != g.start and not option:
            node = g.circuit.net(end)
            if valid := matching_pair(g.circuit, paths, source, node):
                pair, contact = valid, end
            else:
                pins = g.circuit.nodes.values()
                spare = source not in pins or node not in pins
                # Prefer the hovered pin. A prior jumper may already tie it to a supply.
                names = g.circuit.probe(end)
                local = next((p for p in names if strip(g.pins[p]) == strip(end)), names[0] if names else "")
                conflict = next((p for p in names if g.pins[p] == end), local)
                if spare:
                    conflict = ""
        a, b = pair
        if g.start and source != g.circuit.nodes[a]:
            if option:
                return option
            if spare or source not in g.circuit.nodes.values():
                return Step(5, "Spare strip", "Click a second pin or hole to connect. This strip can extend the route.",
                            "The holes on this strip already join under the board.",
                            "Use another hole on this strip for your next wire.", held_key=pg.K_RETURN if spare else None)
            return Step(
                5,
                "Let go",
                "Press Esc to let go. Start again at a gold ring." if g.c.keyboard_contact
                else "Right-click to let go. Start again at a gold ring.",
                "The first click starts a jumper. Your second click sets its other end.",
                "You can start at either end. An unfinished wire won't change the circuit.",
                held_key=pg.K_ESCAPE if end else None,
            )
        target = b if g.start else a
        if option:
            if option.title == "Same socket" and g.can_frame and not g.view.space:
                return replace(option, title="Finish this wire",
                               action="Use Find [J] for the other end, or Enter to let go here.",
                               held_key=pg.K_j, pin=target, link=pair)
            return replace(option, pin=target, link=pair)
        if not contact and g.pins[target][1] != g.page:
            step = self.change_board(target, 5, pair, conflict)
            if conflict:
                if self.aim_pin(step):
                    return replace(step, action=step.action + " Find [J] aims there.", held_key=pg.K_j)
                return replace(step, held_key=pg.K_ESCAPE)
            return step
        names = {"+": "a hole on the top red + rail", "-": "a hole on the top blue − rail"}
        origin = names.get(a, a)
        dest = names.get(b, b)
        first = "−" if a == "-" else a
        find = g.can_frame and not g.view.space and not g.moving_wire
        first_wire = not any(strip(left) != strip(right) for left, right in g.wires)
        pick = "Press Enter on" if g.c.keyboard_contact else "Click"
        if conflict:
            other = "−" if conflict == "-" else conflict
            name = {"+": "the + rail", "-": "the − rail"}.get(target, target)
            choice = f"Find {name} [J]." if find and g.c.keyboard_contact else f"Try {dest}."
            action = f"Keep {first} and {other} apart. {choice}"
        elif spare:
            action = ("You can use this spare strip. Find [J] shows a direct link." if find
                      else "You can use this spare strip as a stop on the way.")
        elif contact and strip(contact) != strip(g.pins[target]):
            action = f"This hole already leads to {b}. Click here to finish the jumper."
        elif g.start:
            action = (f"{pick} a second pin or hole. Try {dest}."
                      if first_wire else f"{pick} {dest} to finish this jumper.")
        elif first_wire:
            action = f"{pick} a pin or hole to start a wire. Try {origin}."
        else:
            cue = "Start at the marked contact." if g.indication else "Follow the gold rings."
            action = f"Click {origin}, then {dest}. {cue}"
        why = (
            "Use the pins or the holes on their strips. Current goes in at A (+) and out at K (−)."
        )
        if "+" in pair:
            why = "The top red rail on B1 supplies power. Its holes are connected, so any hole on that rail works."
        if "-" in pair:
            why = "The blue rail at the top is the return. Power needs a way back for current to flow."
        if shared:
            why = f"{shared[0]} and {shared[1]} already share a strip. You only need to wire the two free ends to the top rails."
        if conflict and {a, conflict} == {"+", "-"}:
            why = "That would join the two power rails directly. The path needs to go through the resistor and the lamp."
        elif conflict and {a, conflict} == {"R1", "R2"}:
            why = "That wire would let current skip the resistor. The lamp needs the resistor to limit current."
        elif conflict and {a, conflict} == {"A", "K"}:
            why = "A wire between A and K would go around the lamp. Current needs to pass through it to make it shine."
        elif conflict and {a, conflict} in ({"+", "K"}, {"-", "A"}):
            why = "The lamp only works one way. A faces the red + rail and K faces the blue − rail. Either side can take the resistor."
        if g.start and not (conflict or spare):
            tip = "Esc lets go of the loose end. Connected wires stay put."
        elif g.start:
            tip = f"You already picked {first}. Click {dest} to finish the wire. Right-click to cancel."
        else:
            tip = "Start at either end. A hole on the same strip works, too."
        wire_pick = 0 if not first_wire or conflict or spare else 2 if g.start else 1
        if wire_pick:
            action = f"{wire_pick}/2  {action}"
        return Step(
            5,
            "Finish this wire" if g.start else "First wire" if first_wire else "Next wire",
            action,
            why,
            tip,
            pin=target,
            contact=contact,
            link=pair,
            conflict=conflict,
            held_key=(pg.K_j if find else pg.K_ESCAPE) if conflict else pg.K_RETURN if spare else None,
            wire_pick=wire_pick,
        )


def draw_objective(g, step):
    """Show the tutorial goal alongside the current coaching step."""
    c = g.c
    c.box(CHECKLIST, SEA, EDGE)
    c.text("TASK CHECKLIST", 31, 81, 14, MINT, True)
    goal = pg.Rect(29, 100, 277, 44)
    task_button.draw(g, goal, 0, int(g.ready))
    if c.small_window:
        board_text.show(c, (58, 102, 243, 40), "Goal · " + g.level.goal, maximum=20, rows=2)
    else:
        wrap(c, "Goal · " + g.level.goal, (58, 102, 243, 41), 15, WHITE, 2)
    if not g.ready:
        c.targets.append((goal, partial(check_item, g, 0)))
    c.box((310, 86, 1, 53), EDGE)
    label, done, total = g.dock.progress(step)
    c.text(label.upper(), 326, 81, 14, MINT, True)
    for i in range(total):
        c.box((490 + 17 * i, 89, 14, 5), MINT if i < done else EDGE)
    action = step.action
    if g.indication and g.moving is not None:
        action = "That spot is taken. Try other holes or right-click the board to cancel."
    elif g.indication and g.start:
        if step.pin:
            action += " Right-click the board to cancel."
    elif g.indication and step.number == 5 and not (step.pin or g.wire_marker):
        action = "Check the marked contact and read the tip below the board. Click the empty board edge to dismiss it."
    width = 579
    if (step.pin or g.indication) and g.view.crop != board.BOARD:
        target = g.indication[0] if g.indication else board.point(step.contact or g.pins[step.pin])
        if board.BOARD.collidepoint(target) and not g.view.crop.inflate(-24, -24).collidepoint(target):
            # Move the camera only on request. Keep an unfinished wire attached.
            label = {"-": "− rail", "+": "+ rail"}.get(step.pin, step.pin or ("wire" if g.wire_marker else "mark"))
            c.button((777, 91, 130, 40), f"Find {label}", lambda: g.view.reveal(target), MINT, DEEP)
            width = 440
    color = RED if step.conflict else WHITE
    if c.small_window:
        board_text.show(c, (326, 102, width, 42), action, color, 22, rows=2)
    else:
        wrap(c, action, (326, 102, width, 42), 16, color, 2)


def draw_dock_portrait(g, frame=None):
    """Keep the same expression in the full Guide pose and the Wide close-up."""
    c = g.c
    mode, age = g.dock.expression()
    mark = "!" if mode == "alert" else "?" if mode == "curious" else "bulb" if mode != "idle" else None
    mood = "alert" if mark == "!" else "curious" if mark == "?" else "warm" if mark else "explain"
    ink = GOLD if mode == "alert" else MINT if mark == "bulb" else EDGE
    pulse = sin(pi * age / .48) if age is not None and 0 <= age < .48 else 0
    voice = 1 if mark and age is not None and .07 <= age < .22 else 0
    time = g.time if mode == "idle" and not c.reduced_motion else 0
    pose = shark_pose(time, 0, False, False, False, reaction=mark, mood=mood, voice=voice)
    lift = round(5 * pulse) if mark == "bulb" else 0
    shift = round(3 * pulse) if mark == "!" else 0
    if frame is None:
        pg.draw.ellipse(c.screen, DEEP, (970, 510, 74, 9))
        image = pg.transform.scale(pose, (104, 74))
        c.screen.blit(image, image.get_rect(midbottom=(1007 + shift, 514 - lift)))
        return
    c.box(frame, DEEP, ink)
    face = pose.subsurface((10, 11, 36, 37))
    image = pg.transform.scale(face, (frame.width - 10, frame.height - 10))
    c.screen.blit(image, image.get_rect(center=(frame.centerx + shift, frame.centery - lift // 2)))
    if pulse and mark == "bulb":
        c.box((frame.right - 8, frame.y + 5 + round(7 * (1 - pulse)), 3, 3), SUN)


def draw_coach(g, step):
    """Display the guide's explanation and outline the relevant interface target."""
    c = g.c
    c.box((940, 411, 322, 226), SEA, EDGE)
    draw_dock_portrait(g)
    c.text(GUIDE, 1074, 439, 15, SUN)
    c.text(step.title, 1074, 472, 15, MINT, True)
    wrap(c, step.why, (957, 531, 290, 94), 16, WHITE, 3)
    if g.mode != "play" or not step.focus or ((g.indication or g.alert) and not g.wire_marker):
        return
    border = step.focus.inflate(7, 7)
    width = 3 if c.reduced_motion else 3 + round(sin(g.now * 5))
    pg.draw.rect(c.screen, GOLD, border, width, border_radius=5)


def draw_pin(g, pin, pos, color, radius=13):
    """Match the polarity badges on the player's actual dock light."""
    for m in g.level.modules:
        if m.led and pin in m.pins:
            board.draw_led_pad(g.c.screen, pos, pin, pin == m.pins[0], color)
            return
    pg.draw.circle(g.c.screen, color, pos, radius)
    stamp = board.pin_text("−" if pin == "-" else pin or "•")
    g.c.screen.blit(stamp, stamp.get_rect(center=pos))


def draw_link_progress(g, step, bounds):
    """Show all three connections in the footer, including those made by shared strips."""
    route = shown_loop(g, step)
    if not route:
        center(g.c, step.title, bounds.center, 16, FOAM)
        return
    plan, missing = route
    c = g.c
    c.box(bounds, SEA, EDGE)
    y = bounds.centery
    for i, pair in enumerate(plan):
        mid = bounds.x + (2 * i + 1) * bounds.w // (2 * len(plan))
        active = pair in (step.link, step.link[::-1])
        joined = pair not in missing
        amount = c.menu.motion(c, (g.dock, pair), int(joined), .24).value(c.animation_time)
        ink = MINT if joined else GOLD if active else FOAM
        if i:
            c.box((bounds.x + i * bounds.w // len(plan), y - 11, 1, 23), EDGE)
        left, right = mid - 33, mid + 33
        for x, pin in zip((left, right), pair, strict=True):
            draw_pin(g, pin, (x, y), ink)
        if not joined:
            for x in range(mid - 19, mid + 17, 8):
                c.box((x, y - 1, 4, 3), EDGE)
        if amount:
            radius = round(21 * amount)
            c.box((mid - radius, y - 2, 2 * radius, 5), MINT)
        if joined:
            pg.draw.lines(c.screen, MINT, False, ((mid - 5, y - 10), (mid - 1, y - 6), (mid + 6, y - 14)), 3)
        elif active:
            direction = 1 if pair == step.link else -1
            x = mid + (0 if c.reduced_motion else round(4 * sin(g.now * 6)) * direction)
            pg.draw.lines(c.screen, GOLD, False, ((x - 4 * direction, y - 6), (x + 3 * direction, y),
                                                  (x - 4 * direction, y + 6)), 4)


def draw_first_wire_steps(g, bounds):
    """Show the two actions in the existing footer until the wire lands."""
    c = g.c
    current = int(bool(g.start))
    half = bounds.width // 2
    c.box(bounds, SEA, EDGE)
    for i, label in enumerate(("Start", "Connect")):
        ink = MINT if i < current else GOLD if i == current else FOAM
        x = bounds.x + i * half + 24
        pos = (x, bounds.centery)
        pg.draw.circle(c.screen, DEEP, pos, 13)
        pg.draw.circle(c.screen, ink, pos, 13, 2)
        center(c, str(i + 1), pos, 18, ink, True)
        board_text.show(c, (x + 22, bounds.y + 4, half - 55, bounds.height - 8), label, ink, 24)
    pg.draw.line(c.screen, EDGE, (bounds.centerx - 22, bounds.centery),
                 (bounds.centerx - 7, bounds.centery), 2)


def draw_loop(g, step, plan, missing):
    """Draw a miniature of the real dock circuit clear of the player's board and wire targets."""
    c = g.c
    completed = len(plan) - len(missing)
    title = "Check the end" if step.conflict else "Dock light"
    c.text(title, 966, 243, 15, RED if step.conflict else SUN, True)
    c.text(f"{completed} / {len(plan)} joined", 1135, 243, 15, MINT if completed else FOAM)
    # The two gaps between the three jumpers hold the player's actual components.
    pins = tuple(chain.from_iterable(plan))
    xs = (974, 1019, 1078, 1123, 1182, 1227)
    y = 302
    for j in (1, 3):
        module = next(m for m in g.level.modules if pins[j] in m.pins)
        mid = (xs[j] + xs[j + 1]) // 2
        pg.draw.lines(c.screen, FOAM, False, ((xs[j], y), (xs[j], 280), (xs[j + 1], 280), (xs[j + 1], y)), 2)
        art = board.icon(g, module)
        c.screen.blit(art, art.get_rect(center=(mid, 280)))
    hovered = None
    for i, pair in enumerate(plan):
        x1, x2 = xs[2 * i : 2 * i + 2]
        active = pair in (step.link, step.link[::-1])
        if pair not in missing:
            c.box((x1, y - 2, x2 - x1, 5), MINT)
            mid = (x1 + x2) // 2
            pg.draw.lines(c.screen, MINT, False, ((mid - 6, y - 13), (mid - 2, y - 9), (mid + 6, y - 18)), 3)
        elif active:
            direction = 1 if pair == step.link else -1
            dx = 0 if c.reduced_motion else round(3 * sin(g.now * 5))
            mid = (x1 + x2) // 2 + dx * direction
            for k in range(-5, 6):
                c.box((mid + (2 - abs(k)) * direction - 1, y + k, 4, 2), GOLD)
        else:
            for x in range(x1 + 15, x2 - 12, 7):
                c.box((x, y - 1, 4, 3), EDGE)
        for x, pin in zip((x1, x2), pair, strict=True):
            if g.can_frame:
                hit = pg.Rect(x - 17, y - 17, 35, 35)
                c.targets.append((hit, partial(g.dock.find_pin, pin)))
                if hit.collidepoint(g.pointer):
                    hovered = pin
                    pg.draw.circle(c.screen, WHITE, (x, y), 17, 2)
                    if g.pins[pin][1] == g.page:
                        pg.draw.circle(c.screen, "#0d846f", board.point(g.pins[pin]), 14, 2)
            if active:
                pg.draw.circle(c.screen, GOLD, (x, y), 15, 2)
            color = RED if pin == "+" else "#8cc1ed" if pin == "-" else "#c0cdda" if pin == "K" else FOAM
            draw_pin(g, pin, (x, y), color, 11)
    if hovered:
        caption = f"Find {hovered}   ·   {board.address(g.pins[hovered])}"
    elif step.link:
        a, b = step.link
        next_pin = b if g.start else a
        page = (step.contact or g.pins[next_pin])[1]
        if page != g.page:
            caption = f"Find {next_pin} on B{page + 1}"
        else:
            caption = f"Next   {a} to {b}" if not g.start else f"From {a}   ·   Click {b}"
    elif not missing:
        caption = "Loop closed   ·   Check circuit"
    else:
        caption = "Finish editing to see the next link"
    center(c, caption.replace("-", "−"), (1101, 333), 15, WHITE if hovered else GOLD if step.link else MINT)


def draw_fault_wire(g, wire):
    """Match the two ends of the repair to their actual holes, even on different boards."""
    c = g.c
    c.text("Check this wire", 969, 242, 15, RED, True)
    c.box((1017, 285, 168, 4), RED)
    c.box((1087, 274, 28, 26), DEEP)
    for sign in (-1, 1):
        pg.draw.line(c.screen, RED, (1093, 287 + sign * 8), (1109, 287 - sign * 8), 4)
    for h, x in zip(wire, (1017, 1185), strict=True):
        name = next((p for p, pad in g.pins.items() if pad == h), None)
        if not name:
            name = next((p for p, pad in g.pins.items() if strip(pad) == strip(h)), None)
        pg.draw.circle(c.screen, DEEP, (x, 287), 16)
        if wire == g.wire_marker:
            hit = pg.Rect(x - 55, 267, 110, 73)
            c.targets.append((hit, partial(g.find_marked_end, wire, h)))
            if h[1] == g.page and board.point(h) == g.indication[0] and g.view.crop.collidepoint(g.indication[0]):
                pg.draw.circle(c.screen, GOLD, (x, 287), 17, 2)
            if hit.collidepoint(g.pointer):
                pg.draw.circle(c.screen, WHITE, (x, 287), 19, 2)
        draw_pin(g, name, (x, 287), RED)
        center(c, board.address(h), (x, 325), 14, WHITE)
    note = "Click either red pin to find it." if g.wire_marker else "Check circuit will mark the wire."
    c.text(note, 955, 367, 15, FOAM)


def draw_library_info(g, step):
    """Explain the part under the pointer in the tutorial inventory."""
    c = g.c
    hover = board.card_at(g, g.pointer)
    i = g.moving if g.moving is not None else hover
    if i is None:
        i = g.slots.index(None) if g.installing else None
    rect = pg.Rect(954, 233, 294, 119)
    c.box(rect, DEEP, EDGE)
    if i is None and step.number >= 5:
        if route := shown_loop(g, step):
            draw_loop(g, step, *route)
            return
        if (wire := g.wire_marker or g.circuit.fault_wire) and not g.selected:
            draw_fault_wire(g, wire)
            return
    if i is None:
        c.text("Both parts placed", 968, 246, 16, MINT, True)
        text = "Drag the body to move a part. Use its labeled pins to wire it. Hover over a card for pin details."
    else:
        m = g.level.modules[i]
        c.text(m.product, 968, 245, 16, SUN, width=267)
        if m.led:
            polarity_key(c, m, (1101, 297), False)
            center(c, "In", (1017, 331), 16, FOAM)
            center(c, "Out", (1185, 331), 16, FOAM)
            return
        text = "R1 and R2 are the two ends.\nEither end can face the supply."
    for line, words in enumerate(text.splitlines()):
        wrap(c, words, (968, 276 + line * 26, 265, 71), 15, MUTED, 3)
