"""Shared breadboard editing, animation playback and toolbar for campaign and free play."""

from functools import partial

import pygame as pg

from battery_quest.common.console import INK, MINT, RED, TILE, WHITE, font, palette
from battery_quest.common.wiring import normalized_wire, strip
from battery_quest.island import island_board as board
from battery_quest.island.island_art import EDGE, FOAM, SEA, center, wrap
from battery_quest.island.island_check import follow_page
from battery_quest.island.island_flow import trace
from battery_quest.island.island_view import BoardView


ROTATE_RESISTOR = pg.Rect(606, 679, 123, 30)


class BoardEditor:
    """Handle part placement, wire gestures and editing history on the game board."""

    drawn_mode = None
    drag_threshold_sq = 5**2

    def __init__(self):
        """Initialize the board viewport, editing tools and transient feedback state."""
        self.view = BoardView()
        self.pointer = (-1, -1)
        self.drew_meter = False
        self.switch_press = None

    def accept_event(self, event):
        """Ignore clicks through a closing dialog and abandon interrupted drags."""
        if self.switch_press is not None and (
            self.mode != "play"
            or event.type in (pg.WINDOWFOCUSLOST, pg.WINDOWLEAVE, pg.MOUSEBUTTONDOWN, pg.KEYDOWN)
            or (event.type == pg.MOUSEMOTION and not getattr(event, "buttons", (1,))[0])
        ):
            self.drag = self.switch_press = None
            if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE:
                return False
        if event.type == pg.MOUSEBUTTONDOWN and self.mode != self.drawn_mode:
            return False
        if self.mode != "play":
            self.view.release()
            if event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEMOTION):
                self.pointer = event.pos
            return True
        if event.type == pg.MOUSEBUTTONDOWN and self.drew_meter and self.tips is None and event.button == 3:
            # A right-click on the old meter frame must never delete a part or wire.
            return False
        if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE and self.moving_tip is not None:
            self.cancel_tip()
            return False
        handled = self.view.event(event, self.drag is not None)
        self.pointer = self.view.pointer()
        if handled:
            return False
        if self.drag is None:
            return True
        if self.switch_press is not None and event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONUP):
            # Remember a drag even if it circles back to the switch before release.
            if pg.Vector2(self.drag).distance_squared_to(self.pointer) > self.drag_threshold_sq:
                i, origin = self.switch_press, self.drag
                self.drag = self.switch_press = None
                if self.tips is None:
                    self.pick_part(i)
                    self.drag = origin
            return True
        # A release outside the window can be lost. A click-to-place
        # selection has no physical drag and survives moving the mouse.
        if (
            event.type == pg.WINDOWFOCUSLOST
            or (event.type == pg.MOUSEMOTION and not getattr(event, "buttons", (1,))[0])
            or (event.type == pg.MOUSEBUTTONDOWN and event.button == 1)
        ):
            self.cancel_move()
            self.message = "Drag canceled. Your parts and wires are unchanged."
        return True

    @property
    def now(self):
        """Supply a stationary animation clock when reduced motion is enabled."""
        return 0 if self.c.reduced_motion else self.time

    def return_to_board(self):
        """Resume wiring and discard click targets belonging to the previous overlay."""
        self.mode = "play"
        self.c.targets.clear()

    def reset_tools(self):
        """Cancel pending edits, probes and fault highlights without changing the build."""
        self.start = self.selected = self.moving = None
        self.vertical_placement = None  # A replacement can inherit the part's orientation.
        self.tips = None
        self.cancel_tip()
        self.manual_reading = None
        self.drag = self.switch_press = None
        self.message = ""
        self.alert = False
        self.indication = None
        self.marked_wire = None

    @property
    def installing(self):
        """Check whether any required part is still in the inventory."""
        return None in self.slots

    def record(self):
        """Save the current build for undo and discard the old redo branch."""
        self.past.append(self.snapshot())
        self.future.clear()

    def set_page(self, page):
        """Switch boards or create the next page with its own independent supply rails."""
        if not 0 <= page <= self.pages:
            return
        self.indication = None
        self.alert = False
        if page == self.pages:
            self.record()
            self.pages += 1
        if page != self.page:
            self.view.reset()
        self.page = page
        self.drag = self.switch_press = self.selected = None
        self.message = (
            "The extra board has independent rails. Wire between boards using the arrows." if page else ""
        )

    def pick_color(self, color):
        """Recolor the selected jumper or set the ink for future connections."""
        if not self.selected:
            self.ink = color
            return
        if self.wires[self.selected] != color:
            self.record()
            self.wires[self.selected] = color

    def remove(self, wire):
        """Delete an existing jumper as an undoable edit and recompute the circuit."""
        if wire in self.wires:
            self.record()
            del self.wires[wire]
            self.reset_tools()
            self.update()

    def remove_displayed_wire(self, wire):
        """Ignore stale delete actions if the indicated or selected wire has changed."""
        # Fit replaces this button when a selection or fault is dismissed.
        # Don't let an old click target lift a wire after the player moves on.
        if wire == (self.wire_marker or self.selected):
            self.remove(wire)

    def connect(self, h):
        """Start or finish a jumper and explain any redundant strip connection."""
        self.indication = None
        self.selected = None
        self.message = ""
        self.alert = False
        if self.start is None:
            self.start = h
            return
        start, self.start = self.start, None
        if start == h:
            return
        w = normalized_wire(start, h)
        if w in self.wires:
            self.selected = w
            return
        self.record()
        self.wires[w] = self.ink
        self.update()
        if strip(start) == strip(h):
            self.message = "These holes share a strip already. Undo to save a jumper."

    def indicate(self, h, advice, *, wire=None):
        """Keep the marker on the diagnosed board, independent of paid hints."""
        self.marked_wire = wire
        if h is not None:
            self.page = h[1]
            self.view.reveal(board.point(h))
            self.indication = (board.point(h), self.time, f"{board.address(h)}   •   {advice}")
        elif self.installing:
            target = board.icon_position(self, self.slots.index(None))
            self.indication = (target, self.time, advice)

    def show_fault(self):
        """Guide the player to the short or other fault found during checking."""
        self.reset_tools()
        fault = self.circuit.short
        bare = self.circuit.bare_leds
        if bare and not fault:
            fault = "LED path with no resistor at " + ", ".join(sorted(bare)) + "."
        self.message = fault or self.circuit.error
        self.alert = True
        wire = self.circuit.fault_wire
        if wire:
            advice = "Choose Remove marked wire below the board. Undo puts it back."
        elif self.circuit.short and "switch" not in self.circuit.short.lower():
            advice = "These outputs share a strip. Move one part to a different column."
        elif self.circuit.short:
            advice = "The switch joins two power sources. Check the wires on both sides of it."
        elif bare:
            advice = "Put a resistor in series on either side of the LED."
        elif self.circuit.unpowered_buttons and self.circuit.fault_hole == self.pins.get(
            self.circuit.unpowered_buttons[0].power
        ):
            advice = "Run a jumper from the red + rail on Board 1 to the marked pin."
        elif self.circuit.gate_supply_faults:
            advice = "Power the gate from both rails. The marked pin needs its own connection."
        elif self.circuit.logic_feedback:
            advice = self.circuit.logic_feedback.advice
        elif self.installing:
            advice = "Pick the marked part, then click a free spot on the board."
        else:
            advice = "Hover over the marked pin to trace its connections. Check again after your edit."
        self.indicate(self.circuit.fault_hole, advice, wire=wire)

    @property
    def wire_marker(self):
        """Expose the diagnostic jumper only while the wiring alert is visible."""
        if self.mode == "play" and self.indication and self.alert:
            return self.marked_wire

    def placement_part(self, i):
        """Resolve the part being moved, including a library part when adding in free play."""
        return self.level.modules[i]

    def drop_at(self, pos):
        """Use one snap rule for pointer previews, card clicks and drag releases."""
        part = self.placement_part(self.moving)
        return board.slot_at(pos, self.page, part, vertical=self.vertical_placement)

    def occupying_part(self, i, slot):
        """Find another component whose contacts or body would overlap this one."""
        return board.obstruction(self.placement_part(i), slot, self.level.modules, self.slots, i)

    def available(self, i, slot):
        """Allow any position with enough room for the case and all of its contacts."""
        return (
            board.in_bounds(self.placement_part(i), slot, self.pages)
            and self.occupying_part(i, slot) is None
        )

    def pick_part(self, i):
        """Start moving a part and reveal a possible landing spot."""
        self.reset_tools()
        self.moving = i
        self.vertical_placement = board.is_vertical(self.slots[i])
        self.drag = self.pointer
        if not board.BOARD.collidepoint(self.pointer):
            self.show_landing_slot()

    @property
    def can_rotate_resistor(self):
        """Make the rotation control available while a resistor is being placed."""
        return self.moving is not None and bool(self.placement_part(self.moving).ohms)

    def rotate_resistor(self):
        """Turn the placement preview by a quarter turn without editing the board."""
        if self.can_rotate_resistor:
            self.vertical_placement = not self.vertical_placement
            self.alert = False
            self.message = ""
            self.indication = None
            if self.drag is None and self.view.pan_button is None:
                self.show_landing_slot(include_pins=True)
                self.pointer = self.view.pointer()

    def show_landing_slot(self, swaps=(), *, include_pins=False):
        """Reveal a possible drop when the zoom hides every available spot."""
        crop = self.view.crop
        if crop == board.BOARD:
            return
        choices = [board.body(self, i) for i in swaps]
        if any(crop.contains(rect) for rect in choices):
            return
        across_trench = []
        part = self.placement_part(self.moving)
        for slot in board.positions(part, self.page, vertical=self.vertical_placement):
            if slot in self.slots or not self.available(self.moving, slot):
                continue
            rect = board.block(slot)
            if include_pins:
                rect.unionall_ip(board.footprint(part, board.bay(slot)))
            if crop.contains(rect):
                return
            choices.append(rect)
            if include_pins and self.vertical_placement:
                a, b = board.module_holes(part, slot)
                if strip(a) != strip(b):
                    across_trench.append(rect)
        if choices:
            center = pg.Vector2(crop.center)
            closest = min(across_trench or choices, key=lambda rect: center.distance_squared_to(rect.center))
            self.view.reveal_area(closest)

    def place_in_view(self, slot):
        """Move the component and update the pointer after adjusting the view."""
        # Include both the case and its pins even when dropping at the viewport edge.
        i = self.moving
        self.relocate(slot)
        if self.moving is None:
            if i >= len(self.slots):  # Sandbox replaced an existing part.
                i = self.slots.index(slot)
            area = board.body(self, i)
            for pin in self.level.modules[i].pins:
                area.union_ip(pg.Rect(board.point(self.pins[pin]), (1, 1)).inflate(30, 30))
            if not self.view.crop.contains(area):
                self.view.reveal_area(area)
                self.pointer = self.view.pointer()

    def cancel_move(self):
        """Release the part being carried and clear temporary placement indicators."""
        self.reset_tools()

    def is_lit(self, pin):
        """Use trace arrival time during playback and protected LED readings while editing."""
        if self.mode == "flow":
            return pin in self.flow.leds and self.flow_phase >= self.flow.leds[pin]
        reading = self.live or self.circuit
        return pin in reading.lit and pin not in reading.unprotected

    def start_flow(self, sample_time=0):
        """Build the current trace and begin following it across board pages."""
        self.flow = trace(self.circuit, self.live, time=sample_time)
        if not self.flow.active:
            self.resolve_check()
            return
        self.mode = "flow"
        self.origin_page = self.page
        self.flow_started = self.time
        self.flow_duration = min(6.0, max(2.4, 0.9 * self.flow.stages))
        self.page = follow_page(self.flow, self.flow_phase, self.page)

    @property
    def flow_phase(self):
        """Convert elapsed animation time to a fractional circuit stage."""
        if self.c.reduced_motion:
            return self.flow.stages
        return (self.time - self.flow_started) * self.flow.stages / self.flow_duration

    def advance(self, seconds):
        """Tick the editor clock and resolve the circuit check when playback finishes."""
        self.time += seconds
        if self.mode != "flow":
            return
        self.page = follow_page(self.flow, self.flow_phase, self.page)
        duration = 0 if self.c.reduced_motion else self.flow_duration
        if self.time - self.flow_started >= duration + 0.8:
            self.resolve_check()

    def stop_check(self):
        """Return to the original board page after interrupting a current trace."""
        if self.mode == "flow":
            self.page = self.origin_page
        self.return_to_board()

    def toggle_meter(self):
        """Switch between circuit editing and placing a pair of meter probes."""
        active = self.tips is not None
        self.reset_tools()
        # Clear wires and Clear tips occupy the same spot in different tools.
        self.c.targets.clear()
        if not active:
            self.tips = []

    def clear_tips(self):
        """Lift both probes and discard the measurement from their former positions."""
        if self.tips is None:
            return
        self.cancel_tip()
        self.tips = []
        self.manual_reading = None

    def cancel_tip(self):
        """Stop repositioning an individual probe and clear its warning."""
        self.moving_tip = None
        self.tip_warning = ""

    def move_tip(self, index):
        """Choose one of two connected probes to move to another contact."""
        if not self.tips or len(self.tips) != 2:
            return
        cancel = self.moving_tip == index
        self.cancel_tip()
        if not cancel:
            self.moving_tip = index

    def touch_meter(self, h):
        """Keep the last reading until the player chooses a new contact."""
        if self.tips is None:
            return
        if self.moving_tip is not None:
            self.tips[self.moving_tip] = h
        else:
            if len(self.tips) == 2:
                self.clear_tips()
            self.tips.append(h)
        self.cancel_tip()
        if len(self.tips) == 2:
            self.read_tips()

    def restore_tips(self, tips):
        """History may remove a board. Never attach a probe to a nonexistent hole."""
        if tips is None:
            return
        self.tips = tips if all(h[1] < self.pages for h in tips) else []
        if len(self.tips) == 2:
            self.read_tips(record=False)

    def swap_tips(self):
        """Reverse red and black probes and measure again with the new polarity."""
        if self.tips and len(self.tips) == 2:
            red, black = self.tips
            self.clear_tips()
            # Run the same measurement and lab checks as two manual clicks.
            self.touch_meter(black)
            self.touch_meter(red)

    def handle_board(self, pos, button, mods=None):
        """Dispatch a board click to a component, probe, jumper or empty socket."""
        # The cap is above any jumper crossing it. Use the same input state
        # as the sidebar so checks, meters, undo and saved boards stay in sync.
        if (
            button == 1
            and (pin := board.button_at(self, pos))
            and (pg.key.get_mods() if mods is None else mods) & pg.KMOD_SHIFT
        ):
            self.toggle(pin)
            return
        i = board.part_at(self, pos)
        if (
            button == 1
            and i is not None
            and self.level.modules[i].label == "Closed switch"
            and not self.start
            and self.moving is None
            and self.moving_tip is None
            and not board.target_at(self, pos)[1]
        ):
            # Delay the action until release so moving the switch never changes its state.
            self.switch_press, self.drag = i, pos
            return
        if self.tips is not None:
            h = board.contact(pos, self.page)
            if button == 3:
                if self.moving_tip is not None:
                    self.cancel_tip()
                else:
                    self.clear_tips()
            elif i is not None:
                self.tip_warning = (
                    "Touch a round pin or an exposed hole in its strip. The body is insulated."
                )
            elif h is not None:
                self.touch_meter(h)
            else:
                self.tip_warning = "Click a hole or a round pin to place the probe."
            return
        if button == 3:
            if self.start or self.moving is not None:
                self.cancel_move()
            elif i is not None:
                self.put_back(i)
            else:
                self.remove(board.wire_at(self, pos))
            return
        if self.moving is not None:
            slot = self.drop_at(pos)
            if slot is not None:
                self.place_in_view(slot)
            else:
                self.alert = True
                self.message = "Place parts in rows A–J. Use the rails for power wires."
            return
        h, wire = board.target_at(self, pos)
        if wire:
            self.reset_tools()
            if board.badge_at(self, wire, pos) and not pg.key.get_mods() & pg.KMOD_SHIFT:
                self.set_page(next(end[1] for end in wire if end[1] != self.page))
            self.selected = wire
            return
        if i is not None and self.start:
            self.message = "That's the part body. Click a round pin or any exposed hole in its strip."
            self.alert = True
            if dock := getattr(self, "dock", None):
                # A nearby pin can be the wrong end, or even on the wrong part.
                step = dock.next_step()
                if step.pin:
                    self.indicate(
                        self.pins[step.pin],
                        "Your first end is still in place. Click here or another hole on this strip.",
                    )
                return
            pins = (self.pins[p] for p in self.level.modules[i].pins)
            nearest = min(pins, key=lambda h: pg.Vector2(pos).distance_squared_to(board.point(h)))
            self.indicate(nearest, "These round pins are the contacts. Pick the one you want to wire.")
            return
        if i is not None:
            self.pick_part(i)
            return
        if h:
            self.connect(h)
            return
        self.reset_tools()

    def pin_readout(self, pin):
        """Describe the known live signal at a named terminal."""
        if self.live and pin in self.live.levels:
            return "1 High" if self.live.levels[pin] else "0 Low"
        return ""

    @staticmethod
    def pin_names(names):
        """Keep long lists of electrically connected pins within the status area."""
        listed = " · ".join(names[:8])
        return f"{listed} and {len(names) - 8} more" if len(names) > 8 else listed

    def draw_toolbar(self, hover_target):
        """Draw the active wiring or meter tools and the current interaction prompt."""
        c = self.c
        self.drew_meter = self.tips is not None
        c.button((18, 625, 76, 35), "Undo", self.history)
        c.button((101, 625, 76, 35), "Redo", partial(self.history, True))
        if self.tips is not None:
            c.box((185, 624, 536, 38), SEA, EDGE)
            if self.tips:
                c.button((185, 625, 117, 35), "Clear tips", self.clear_tips)
            else:
                center(c, "Red first", (243, 643), 16, RED)
            if len(self.tips) == 2:
                c.button((314, 625, 117, 35), "Swap tips", self.swap_tips, MINT, INK)
                for i, (name, tint) in enumerate((("red", "#ffaba0"), ("black", FOAM))):
                    active = self.moving_tip == i
                    c.button(
                        (443 + 142 * i, 625, 136, 35),
                        "Cancel move" if active else f"Move {name}",
                        partial(self.move_tip, i),
                        MINT if active else TILE,
                        INK if active else tint,
                    )
            else:
                center(c, "Black next", (372, 643), 16, FOAM)
                c.text("Voltage  =  red minus black", 456, 633, 16, WHITE)
        else:
            c.button((185, 625, 87, 35), "Clear", self.clear)
            c.text("Wire color" if not self.selected else "Recolor", 294, 633, 15, FOAM)
            palette(c, 384, 627, self.wires.get(self.selected, self.ink), self.pick_color)
        # Undo or another click can change the page count before the next frame.
        c.button((736, 625, 35, 35), "<", lambda: self.set_page(max(0, self.page - 1)))
        center(c, f"B{self.page + 1}/{self.pages}", (808, 643), 16)
        c.button((844, 625, 35, 35), ">", lambda: self.set_page(min(self.pages - 1, self.page + 1)))
        c.button((886, 625, 36, 35), "+", lambda: self.set_page(self.pages))
        status = "Click two holes to wire. Click a wire to recolor it. Right-click to remove it."
        if self.message:
            status = self.message
        if self.start:
            status = f"From {board.address(self.start)}    •    Click the second hole. Esc cancels. Use < or > to cross boards."
            if self.view.crop != board.BOARD:
                status = f"From {board.address(self.start)}    •    Middle-drag to pan or click Fit. Then pick the other end."
        if self.selected:
            status = "Wire selected. Choose a color, press Delete to remove it or Esc to deselect."
            if self.selected[0][1] != self.selected[1][1]:
                here = next(h for h in self.selected if h[1] == self.page)
                status = f"Selected at {board.address(here)}. Click its number to follow the wire. Esc deselects."
        if self.moving is not None:
            status = "Move over the holes. Green means it fits. Click to place or Esc to cancel."
        if self.alert and self.message:
            status = self.message
        if self.installing and not (self.message or self.start or self.selected or self.moving is not None):
            status = "Pick a part from the library and place it on any free spot."
            if self.dock:
                status = "Hover over a part to see its pins. Open Controls for an illustrated guide."
        if not self.alert and not self.start and not self.selected and self.moving is None:
            h, wire = hover_target
            idx = board.part_at(self, self.pointer)
            if wire or h:
                names = self.circuit.probe(wire[0] if wire else h)
                if wire:
                    status = f"Wire    {board.address(wire[0])}  to  {board.address(wire[1])}"
                else:
                    status = board.address(h)
                status += "    •    " + (
                    self.pin_names(names) or ("No pins connected" if wire else "Free strip")
                )
                if names and (reading := self.pin_readout(names[0])):
                    status += f"    •    {reading}"
                # Show why a jumper is redundant while the cursor is still on its endpoint.
                jumper = wire or next((w for w in reversed(self.wires) if h in w), None)
                if jumper and strip(jumper[0]) == strip(jumper[1]):
                    status += "    •    Shared strip. This jumper is optional."
                elif wire and board.badge_at(self, wire, self.pointer):
                    status = f"Click to follow the jumper    •    {board.address(wire[0])}  to  {board.address(wire[1])}"
            elif idx is not None:
                m = self.level.modules[idx]
                status = f"{m.product or m.label}     •     {'   '.join(m.terminals)}     •     Drag to move. Right-click to return."
        if self.tips is not None:
            prompt = (
                "Click a hole for the red probe.",
                "Now click a hole for the black probe.",
                "Click a hole for a new pair.",
            )[len(self.tips)]
            if self.moving_tip is not None:
                color = ("red", "black")[self.moving_tip]
                prompt = f"Place {color}. Esc cancels."
            if hover_target[0]:
                h = hover_target[0]
                names = self.pin_names(self.circuit.probe(h)) or "Free strip"
                status = f"{prompt}    •    {board.address(h)}    •    {names}"
            elif self.tips:
                positions = (f"{name}  {board.address(h)}" for name, h in zip(("Red", "Black"), self.tips))
                status = "    •    ".join((*positions, prompt))
            else:
                status = prompt + "    •    Esc returns to wiring."
            if self.tip_warning and not hover_target[0]:
                status = self.tip_warning
        if pin := board.button_at(self, self.pointer):
            action = "release" if self.bits[pin] else "hold"
            state = "held" if self.bits[pin] else "released"
            status = f"Button {pin} is {state}. Shift-click to {action} it."
            if self.tips is None:
                status += " Drag to move the part."
        elif not self.start and self.moving is None and self.moving_tip is None and not hover_target[1]:
            i = board.part_at(self, self.pointer)
            if i is not None and self.level.modules[i].label == "Closed switch":
                status = "Switch open. Click to close." if self.switch_open else "Switch closed. Click to open."
                if self.tips is None:
                    status += " Drag to move it."
        c.box((18, 675, 905, 40), SEA, EDGE)
        width = 704
        if wire := self.wire_marker or self.selected:
            label = "Remove marked wire" if self.wire_marker else "Remove wire"
            c.button((724, 679, 194, 30), label, partial(self.remove_displayed_wire, wire))
            width = 684
        else:
            self.view.controls(c)
            if not self.alert and pg.Rect(745, 680, 172, 29).collidepoint(self.pointer):
                status = "Scroll to zoom. Drag with the middle button or Space to pan. Fit resets the view."
        if self.alert and self.indication and (feedback := self.circuit.logic_feedback):
            c.text(feedback.tested, 32, 677, 14, FOAM, width=width)
            c.text(feedback.result, 32, 694, 16, RED, width=width)
            return
        if self.can_rotate_resistor:
            c.button(ROTATE_RESISTOR, "Rotate   R", self.rotate_resistor)
            width = min(width, ROTATE_RESISTOR.left - 42)
            if not self.alert and board.is_vertical(slot := self.drop_at(self.pointer)):
                a, b = board.module_holes(self.placement_part(self.moving), slot)
                if strip(a) == strip(b):
                    status = "Both leads share one strip here. Cross the center gap to separate them."
        color = RED if self.alert else WHITE
        if font(16).size(status)[0] > width:
            status = status.replace("    •    ", "  •  ")
        if font(14).size(status)[0] > width:
            wrap(c, status, (32, 677, width, 36), 14, color, 0)
        else:
            size = 16 if font(16).size(status)[0] <= width else 14
            c.text(status, 32, 685, size, color, width=width)

    def edit_key(self, event):
        """Handle editing shortcuts and the circuit check command."""
        if event.key == pg.K_z and event.mod & (pg.KMOD_CTRL | pg.KMOD_GUI):
            self.history(bool(event.mod & pg.KMOD_SHIFT))
        elif event.key in (pg.K_DELETE, pg.K_BACKSPACE):
            if self.moving is not None:
                self.put_back(self.moving)
            else:
                self.remove(self.selected)
        elif event.key == pg.K_r:
            self.rotate_resistor()
        elif event.key == pg.K_RETURN:
            self.check()

    def drop_part(self):
        """Toggle a clicked switch or finish a drag beyond the click threshold."""
        if self.switch_press is not None:
            i = self.switch_press
            self.drag = self.switch_press = None
            if board.part_at(self, self.pointer) == i:
                self.flip_switch()
            return
        if self.moving is not None and pg.Vector2(self.drag).distance_squared_to(self.pointer) > self.drag_threshold_sq:
            slot = self.drop_at(self.pointer)
            if slot is None:
                self.cancel_move()
                self.message = "Move canceled. Drop over the terminal holes or right-click a part to remove it."
            else:
                self.place_in_view(slot)
        elif (
            self.moving is not None
            and board.part_at(self, self.pointer) == self.moving
            and self.level.modules[self.moving].label == "Closed switch"
        ):
            # Returning a dragged switch to its origin should also end the gesture.
            self.cancel_move()
        self.drag = None
