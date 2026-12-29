"""Shared breadboard editing, animation playback and toolbar for campaign and free play."""

from dataclasses import dataclass, replace
from functools import partial

import pygame as pg

from battery_quest.common import board_buttons, board_text
from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE, font, palette
from battery_quest.common.wiring import normalized_wire, strip
from battery_quest.island import island_board as board
from battery_quest.island import replay_controls
from battery_quest.island import board_pages, contact_bar, short_result, wire_controls, wire_reshape, wire_tidy
from battery_quest.island.fixtures import fixture_name
from battery_quest.island.gate_focus import HOVER_DELAY, GateFocus, contact_part, has_diagram
from battery_quest.island.gate_display import (
    PANEL, SWITCHES, gate_buttons, gate_values, inverter_status, inverter_view, memory_view, source_caption, switch_view,
)
from battery_quest.island.island_art import EDGE, FOAM, SEA, center, wrap
from battery_quest.island.island_branches import pier_wire_conflict, safe_passage_preview
from battery_quest.island.island_check import follow_page, lit_lamp_summary
from battery_quest.island.island_circuit import rail_name
from battery_quest.island.island_flow import trace
from battery_quest.island.island_monitor import nano_reading
from battery_quest.island.island_motion import EditMotion
from battery_quest.island.island_nano import NANO_NAMES, power_status
from battery_quest.island.island_pinout import trainer_pins
from battery_quest.island.island_route import COVE
from battery_quest.island.island_view import BoardView
from battery_quest.island.probe_practice import ProbePractice
from battery_quest.island.wire_practice import WirePractice
from battery_quest.island.wire_controls import contact_label, local_pin, move_label


ROTATE_RESISTOR = pg.Rect(606, 679, 123, 30)
FIND_SUPPLY = pg.Rect(604, 679, 127, 30)
FIND_POWER = pg.Rect(350, 678, 161, 34)
FIND_END = pg.Rect(25, 676, 109, 37)
TRY_TESTED_INPUTS = pg.Rect(548, 679, 184, 30)
CLEAR_WIRES = pg.Rect(195, 625, 78, 35)
WIRE_ENDS = (pg.Rect(367, 676, 170, 37), pg.Rect(545, 676, 168, 37))
MOVE_MARKED = tuple(pg.Rect(r.x, 622, r.w, 41) for r in WIRE_ENDS)
CLEAR_TIPS = pg.Rect(185, 625, 117, 35)
SWAP_TIPS = pg.Rect(314, 625, 117, 35)
MOVE_TIP = (pg.Rect(443, 625, 136, 35), pg.Rect(585, 625, 136, 35))
INPUT_KEYS = {
    key: i
    for row in ((pg.K_1, pg.K_2, pg.K_3, pg.K_4), (pg.K_KP1, pg.K_KP2, pg.K_KP3, pg.K_KP4))
    for i, key in enumerate(row)
}


ALREADY_JOINED = "Already joined. This wire is optional."
TICK_RECEIPT_TIME = 1.5


OPERATIONS_HELP = {
    "AND": "1 only if both inputs are 1",
    "OR": "1 if either input is 1",
    "XOR": "1 if the inputs differ",
    "NOT": "flips 0 and 1",
    "NAND": "0 only if both inputs are 1",
    "NOR": "1 only if both inputs are 0",
}


def wire_preview(circuit, start, end, *, compact=False):
    """Explain a proposed jumper before committing it. Leave the choice to the player."""
    if not end or end == start:
        return
    if normalized_wire(start, end) in circuit.wires:
        return "Selects existing wire." if compact else "Click to select the existing wire."
    a, b = circuit.net(start), circuit.net(end)
    # A closed Sandbox switch joins two strips for now. A jumper would join them permanently.
    if strip(start) != strip(end) and any(
        {strip(circuit.pins[p]) for p in pair} == {strip(start), strip(end)} for pair in circuit.contacts
    ):
        if compact:
            return "Bypasses switch when open."
        return "This would bypass the switch even when it opens. Esc cancels."
    if a == b:
        return ALREADY_JOINED
    plus, minus = circuit.nodes["+"], circuit.nodes["-"]
    if {a, b} == {plus, minus}:
        if compact:
            return "Short circuit! + to −"
        return "Short circuit! This would join + directly to −. Choose another hole or press Esc."
    if circuit.nodes.get("Z") in (a, b) and {a, b}.intersection((plus, minus)):
        if compact:
            rail = "+" if plus in (a, b) else "−"
            return f"Short circuit! Z to {rail}"
        return "Short circuit! Keep Z (−5 V) separate from both rails. Press Esc to cancel."
    if a in circuit.sources and b in circuit.sources:
        return f"Output conflict. Keep {circuit.sources[a]} and {circuit.sources[b]} on separate connections."
    for contact, other in ((start, end), (end, start)):
        if circuit.net(other) in (plus, minus) or strip(other)[0] == "bus":
            if warning := circuit.supply_caution(contact):
                return warning.line.rsplit(". ", 1)[-1] if compact else warning.message
    if caution := circuit.output_caution(start, end):
        return caution.line.rsplit(". ", 1)[-1] if compact else caution.message
    if note := circuit.button_power_note(start, end, compact=compact):
        return note
    if "4" in circuit.nodes:
        joined = {pin for pin, node in circuit.nodes.items() if node in (a, b)}
        if note := circuit.amplifier_supply_note(joined, proposed=True, compact=compact):
            return note
    rail_note = None
    for part in circuit.parts:
        supply = (("V", "+"), ("G", "-")) if part.is_controller else part.supply
        for pin, rail in supply:
            wrong = minus if rail == "+" else plus
            if {a, b} == {circuit.nodes[pin], wrong}:
                destination = rail_name(circuit.powered_rail(circuit.pins[pin], rail))
                if pin == part.enable:
                    if circuit.wrong_feed(pin, rail):
                        return f"Red + turns NOT off. {circuit.supply_step(pin, rail)}"
                    return f"Red + turns NOT off. Wire {pin} to {destination}."
                if part.enable:
                    return f"NOT needs power. Connect {pin} (P+) to {destination}."
                return f"Wrong rail for {pin}. Connect it to {destination}."
            if circuit.nodes[pin] in (a, b):
                h = end if circuit.nodes[pin] == a else start
                if (strip(h)[0] == "bus" and not circuit.signal_source(circuit.net(h))
                        and not circuit.signal_source(circuit.nodes[pin])):
                    if pin == part.enable and circuit.wrong_feed(pin, rail):
                        return circuit.supply_step(pin, rail)
                    destination = rail_name(circuit.powered_rail(circuit.pins[pin], rail))
                    rail_note = f"{rail_name(h)} has no supply. {pin} needs {destination}."
    for m in circuit.parts:
        if not (m.led or m.ohms or m.label == "Closed switch"):
            continue
        first, second = (circuit.nodes[pin] for pin in m.pins)
        if {first, second} == {a, b}:
            if m.ohms:
                left, right = m.pins
                if compact:
                    return f"Bypasses resistor {left}–{right}."
                return f"This would join {left} and {right}, bypassing the resistor."
            part = "LED" if m.led else "switch"
            if compact:
                return f"Bypasses the {part}."
            return f"This wire would bypass the {part}. Choose another hole or press Esc."
        if m.led and ((first == plus and {a, b} == {second, minus})
                      or (second == minus and {a, b} == {first, plus})):
            if compact:
                return "LED without a resistor."
            return "This would power the LED without a resistor. Add one on either side."
    return rail_note


def rail_readout(circuit, h):
    """Explain the rail tag in the toolbar without guessing the voltage of a signal."""
    return {
        "5 V": "5 V from B1 top +",
        "0 V": "0 V from B1 top −",
        "FREE": "Free rail, no supply",
        "OPEN": "Missing supply from B1",
        "LINK": "Linked holes, no direct supply",
        "!": "Conflicting sources",
        "−5 V": "−5 V from Z",
        "AC": "Wave from W",
    }[circuit.rail_label(h)]


def pin_function(circuit, pin):
    """Use the same signal names and functions as the trainer datasheet."""
    for m in circuit.parts:
        if pin not in m.terminals:
            continue
        if m.ohms:
            return m.product
        if m.label == "Op-amp":
            return {"2": "Inverting input", "3": "Noninverting input", "4": "−5 V supply",
                    "6": "Signal out", "7": "+5 V supply"}.get(pin, "NC · Leave open")
        if pin in ("M", "Z", "W") and not m.op:
            return {"M": "Meter input", "Z": "−5 V supply", "W": "Wave output"}[pin]
        for pad in trainer_pins(m):
            if pad.board == pin:
                if m.is_controller and pin in ("V", "G"):
                    # Keep the printed name distinct from the actual supply reading.
                    return f"{pad.name} · {pad.kind}"
                return f"{pad.name} · {pad.function}" if m.is_controller or m.enable else pad.function
    return ""


def jumper_advice(game, end, *, compact=False):
    """Read the proposed destination without moving either input's cursor."""
    circuit, start = game.wiring_circuit, game.start
    if compact and end == start and not game.moving_wire:
        return None, None  # Enter releases a new jumper at its origin.
    advice = wire_preview(circuit, start, end, compact=compact)
    brief = None
    if game.moving_wire:
        if game.swap_offer and strip(end) == strip(game.swap_offer.second.hole):
            advice = "These outputs would conflict. Use Swap to move both leads together."
        elif end in game.moving_wire:
            advice = wire_controls.wrong_end_note(game) if game.wrong_supply_end else contact_bar.KEEP_WIRE
        elif normalized_wire(start, end) in circuit.wires:
            advice = "That wire already exists. Choose another hole or press Esc."
        elif advice in (None, ALREADY_JOINED) and (loss := game.rail_feed_loss(end)):
            rail, volts = loss
            brief = f"{rail} would lose its {volts} feed."
            advice = f"{brief} Esc keeps the wire."
            if compact:
                brief = f"Cuts {volts} to {rail}"
        elif disconnected := game.same_strip_move_break(end):
            brief = f"Would disconnect {disconnected}."
            advice = f"Same strip. This move breaks the link to {disconnected}. Esc keeps the wire."
    if not advice and (dock := getattr(game, "dock", None)):
        advice = dock.preview(end)
    if not advice and game.pier_preview_conflict(end):
        advice = "Keep these holes apart. Try another contact."
    if not advice and (ohms := safe_passage_preview(circuit, start, end)) is not None:
        goal = sum(part.ohms for part in circuit.lesson.modules)
        if compact:
            advice = f"{ohms:g} Ω • Goal {goal:g} Ω."
        else:
            advice = f"Would light with {ohms:g} Ω. Goal is {goal:g} Ω."
    return advice, brief


def draw_jumper_preview(game, end):
    """Show both ends above the footer without covering the player's terminals."""
    c, circuit, start = game.c, game.wiring_circuit, game.start
    split = bool(c.keyboard_contact and c.wire_drop)
    advice, brief = jumper_advice(game, end, compact=split)
    if c.keyboard_contact:
        click_advice = click_brief = None
        if split:
            click_advice, click_brief = jumper_advice(game, c.wire_drop[0], compact=True)
        contact_bar.preview(game, end, advice, aim_advice=brief, click_advice=click_brief or click_advice)
        return
    notice = game.wire_preview_notice
    accent = GOLD if advice or notice else FOAM
    for x, h in ((28, start), (215, end)):
        text = contact_label(circuit.pins, h)
        if c.small_window:
            board_text.show(c, (x, 678, 150, 34), text, maximum=22, centered=True)
            continue
        size = 16 if font(16).size(text)[0] <= 150 else 14
        face = font(size)
        left = x + max(0, (150 - face.size(text)[0]) // 2)
        c.text(text, left, 695 - face.get_height() // 2, size, WHITE, width=150)
    # Connect the labels without implying that current only flows left to right.
    c.box((185, 693, 20, 4), accent)
    for x in (182, 201):
        c.box((x, 691, 8, 8), accent)
        c.box((x + 2, 693, 4, 4), INK)
    c.box((370, 682, 1, 26), EDGE)
    if advice or notice:
        action = advice or notice
    elif game.moving_wire:
        action = "Click to move this end. Esc cancels."
    elif start[1] != end[1]:
        action = f"Click to link B{start[1]+1} to B{end[1]+1}. Esc cancels."
    else:
        action = "Click to connect. Esc cancels."
    if c.small_window:
        board_text.show(c, (383, 676, 348, 38), action, accent, maximum=22, rows=2)
    elif font(16).size(action)[0] <= 348:
        c.text(action, 383, 685, 16, accent)
    else:
        wrap(c, action, (383, 677, 348, 36), 14, accent, 0)


def contact_keys(g, status, width, reading):
    """Name the socket and show game keycaps below it, outside the wiring area."""
    h = g.c.keyboard_contact
    action = "Start wire"
    if g.start and not g.preview_swap:
        target = g.wiring_circuit.supply_target(g.start)
        next_step = f"Find {g.supply_name(target)}." if target else "Choose the other end."
        if warning := g.wiring_circuit.supply_caution(g.start):
            next_step = warning.message
        if g.pages > 1:
            next_step += " PgUp / PgDn changes boards."
        status = f"From {contact_label(g.pins, g.start)}    •    {next_step}"
    elif g.tips is not None:
        action = "Place black" if g.moving_tip == 1 or g.moving_tip is None and len(g.tips) == 1 else "Place red"
        if len(g.tips) == 2 and g.moving_tip is None:
            tip = g.seated_tip(h)
            action = ("Move red", "Move black")[tip] if tip is not None else "New pair"
        if not g.occupied_tip(h):
            names = rail_readout(g.circuit, h) if strip(h)[0] == "bus" else g.pin_names(g.circuit.probe(h)) or "Free strip"
            status = f"{board.address(h)}    •    {names}"
    contact_bar.aimed(g, status, width, action, reading)


def mounted_tip(g, m):
    """Match a mounted library card to the real button positions and signals."""
    if m.is_button:
        positions = "   ".join(f"{p} {'held' if g.bits[p] else 'up'}" for p in m.pins)
        if g.circuit.short:
            return f"{positions}   •   Check the wiring conflict first."
        if m in g.circuit.unpowered_buttons:
            return f"{positions}   •   No signal. {g.power_note(m.power, '+')}"
        if g.c.board_drawer_open:
            return positions
        return f"{positions}   •   Shift-click a button on the board to hold or release it."
    if not (m.enable or m.op in SWITCHES):
        return part_tip(m, g.circuit)
    if g.circuit.short:
        return f"{m.op}   •   Check the wiring conflict before reading this gate."
    values, supply = gate_values(g, m)
    if m.enable:
        state = inverter_status(g, m, supply)
        bits = tuple("?" if v is None else v for v in values)
        en = g.live.levels.get(m.enable, "?") if g.live else "?"
        power = "5 V" if supply[0] else "off"
        return (f"NOT   •   {state}   •   IN {m.pins[0]} = {bits[0]}   •   OUT {m.pins[-1]} = {bits[1]}"
                f"   •   {m.power} {power}   •   EN {m.enable} = {en}")
    readings = "   ".join(f"{p} = {'?' if v is None else v}" for p, v in zip(m.pins, values, strict=True))
    detail = next((g.power_note(p, rail) for (p, rail), ok in zip(m.supply, supply, strict=True)
                   if not ok), "")
    if not detail:
        missing = [p for p, v in zip(m.pins, values, strict=True) if v is None and p != m.pins[-1]]
        detail = "No signal at " + " or ".join(missing) if missing else OPERATIONS_HELP[m.op]
    rails = f"   •   {m.power} to +, {m.ground} to −" if all(supply) else ""
    return f"{m.op}   •   {readings}{rails}   •   {detail}"


def part_tip(m, circuit=None):
    """Tie the drawing to its real pin names without giving away a solution."""
    if m.enable:
        source = None
        if circuit and not circuit.short and m.enable in circuit.nodes:
            source = circuit.signal_source(circuit.nodes[m.enable])
        control = f"from {source}" if source and source not in ("+", "-") else "on at 0 V"
        return (f"NOT   •   IN {m.pins[0]}   •   OUT {m.pins[-1]}   •   "
                f"P+ {m.power} to red +   •   EN {m.enable} {control}")
    if m.led:
        a, k = m.pins
        name = f"{fixture_name(m)} ({m.label})" if m.fixture else m.label
        return f"{name}  •  Current goes in at {a} (+) and out at {k} (−). Use a series resistor."
    if m.op in OPERATIONS_HELP:
        inputs = " and ".join(m.pins[:-1])
        return f"{m.op}   •   {inputs} in, {m.pins[-1]} out   •   {m.power} to +, {m.ground} to −   •   {OPERATIONS_HELP[m.op]}."
    if m.label == "Op-amp":
        return "AMP   •   Inputs 2 (−) and 3 (+), output 6. Supply 7 with +5 V and 4 with −5 V. Leave NC pins open."
    if m.label == "Meter":
        return "Meter   •   M reads voltage to ground. Choose Probe holes to measure between two points."
    if m.is_controller:
        data = "D2 (I) in" if m.op == "COPY" else "D2 (I) in, D3 (J) block"
        if circuit and circuit.short:
            return "Nano   •   Check the wiring conflict before reading the pins."
        if circuit and circuit.controller_fault and circuit.wrong_feed(*circuit.controller_fault):
            return f"Nano   •   {circuit.supply_step(*circuit.controller_fault)}"
        return f"Nano   •   {data}, D4 (E) out   •   Power in at 5V (V), back through GND (G)."
    if m.label == "D flip-flop":
        return f"Memory   •   Tick copies {m.pins[0]} into {m.pins[1]}. Between ticks, {m.pins[1]} holds its value."
    if m.ohms:
        return f"{m.label}   •   {m.pins[0]} and {m.pins[1]} work either way round. Drag the body to move it."
    return f"{m.product or m.label}     •     {'   '.join(m.terminals)}     •     Drag to move. Right-click to return."


@dataclass(frozen=True)
class InputNotice:
    """Show a board action's feedback without changing saved wiring."""

    since: float
    message: str
    contact: tuple | None = None
    rail: tuple | None = None
    until_input: bool = False
    wire_start: tuple | None = None
    feedback: str | None = None
    moved_plugs: tuple = ()
    hide_with_drawer: bool = False

    def fresh(self, now):
        return 0 <= now - self.since < 2.6

    @property
    def tidy_page(self):
        # Tidy only moves plugs on one board, never the leads between boards.
        if self.moved_plugs:
            return self.moved_plugs[0][1]


class BoardEditor:
    """Handle part placement, wire gestures and editing history on the game board."""

    drawn_mode = None
    copy_notice = None
    dock = None
    moving_wire = None
    swap_offer = None
    case_wire_button = pg.Rect(953, 718, 296, 40)
    drag_threshold_sq = 5**2
    input_y = 514
    allow_marked_input = False

    def __init__(self):
        """Initialize the board viewport, editing tools and transient feedback state."""
        self.view = BoardView()
        self.motion = EditMotion()
        self.short_result = None
        self.input_notice = None
        self.drawn_power = None
        self.drawn_dock_repair = None
        self.tidy_pending_paint = False
        self.tidy_visible = False
        self.probe_pause = None
        self.page_edge = None
        self.pointer = (-1, -1)
        self.row_release = False
        self.inspecting = None
        self.inspect_pin = None
        self.gate_focus = GateFocus()
        self.covered_library = None
        self.signal_at = 0
        self.drew_meter = False
        self.switch_press = None
        self.paused_elapsed = None
        self.replay_gate = None
        self.wire_shapes = {}
        self.bend_tool = None
        self.bend_pending_paint = False
        self.drawn_trace_wire = None

    @property
    def can_reshape(self):
        return (self.mode == self.drawn_mode == "play" and not self.dock and self.tips is None
                and self.moving is None and not (self.start or self.drag or self.view.space or self.view.pan_button
                                               or self.wire_marker or self.bend_tool))

    def reshape_selected(self):
        """Enter route editing without lifting either plug."""
        if not self.can_reshape or not self.selected:
            return
        self.track_gate(None, None)
        self.bend_tool = wire_reshape.Reshape(self, self.selected)
        self.c.targets.clear()

    def reshape_key(self, event):
        if (event.type != pg.KEYDOWN or event.key != pg.K_q or not self.can_reshape
                or getattr(event, "repeat", False)
                or getattr(event, "mod", 0) & (wire_reshape.MODIFIERS | pg.KMOD_SHIFT)):
            return False
        if self.selected is None:
            visible = board.paths(self)
            self.selected = board.wire_at(self, self.pointer) or next(iter(visible), None)
        if self.selected:
            self.reshape_selected()
            return True
        return False

    def controls(self):
        """Start a fresh practice loop without taking ownership of the editor tools."""
        # A release over the example must never drop a real component under it.
        # Keep the preview for a click-to-place after returning.
        self.drag = self.switch_press = None
        self.practice = ProbePractice() if self.tips is not None else WirePractice(self.level.modules)
        self.mode = "controls"
        self.c.targets.clear()

    def accept_event(self, event):
        """Ignore clicks through a closing dialog and abandon interrupted drags."""
        if self.mode == "play" and self.bend_tool:
            if event.type == pg.KEYDOWN or not self.view.event(event, False):
                self.pointer = self.view.pointer()
                self.bend_tool.event(event)
            return False
        if self.bend_pending_paint and event.type in (pg.KEYDOWN, pg.MOUSEBUTTONDOWN, pg.MOUSEWHEEL):
            return False
        if self.reshape_key(event):
            return False
        if event.type == pg.KEYDOWN and replay_controls.key(self, event):
            return False
        if (self.mode == "play" and event.type == pg.MOUSEBUTTONDOWN
                and (self.tidy_pending_paint or getattr(event, "before_tidy_flip", False))
                and (event.button == 3 or event.button == 1 and not self.view.space)
                and board.BOARD.collidepoint(event.pos)):
            return False  # The player pressed on the previous routing.
        self.gate_focus.release_on_move(self, event)
        if event.type == pg.MOUSEBUTTONDOWN or event.type == pg.KEYDOWN and not getattr(event, "repeat", False):
            self.probe_pause = None
        if self.input_notice:
            if (event.type == pg.KEYDOWN and not getattr(event, "repeat", False)
                    and not getattr(event, "mod", 0) & (pg.KMOD_SHIFT | pg.KMOD_CTRL | pg.KMOD_ALT | pg.KMOD_GUI)):
                dismiss = event.key == pg.K_ESCAPE and self.power_aim and not self.start
                self.input_notice = None
                if dismiss:
                    return False
            elif event.type in (pg.MOUSEBUTTONDOWN, pg.WINDOWFOCUSLOST):
                self.input_notice = None
        if self.drag is not None and event.type == pg.MOUSEBUTTONDOWN and event.button != 1:
            # A second mouse button must never delete the part under a held preview.
            if event.button == 3:
                if self.switch_press is not None:
                    self.drag = self.switch_press = None
                else:
                    self.cancel_preview()
            return False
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
        if self.row_release and event.type in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.row_release = False
            if event.type == pg.MOUSEBUTTONUP:
                return False
        if self.mode != "play":
            self.inspecting = None
            self.view.release()
            if event.type in (pg.MOUSEBUTTONDOWN, pg.MOUSEMOTION):
                self.pointer = event.pos
            if self.mode == "controls" and self.practice.event(self.c, event):
                return False
            return True
        if event.type == pg.MOUSEBUTTONDOWN and self.drew_meter and self.tips is None and event.button == 3:
            # A right-click on the old meter frame must never delete a part or wire.
            return False
        if event.type == pg.KEYDOWN and event.key == pg.K_ESCAPE and self.moving_tip is not None:
            self.cancel_tip()
            return False
        old = self.pointer
        handled = self.view.event(event, self.drag is not None)
        self.pointer = self.view.pointer()
        if self.copy_notice and (event.type in (pg.MOUSEBUTTONDOWN, pg.KEYDOWN)
                                 or pg.Vector2(self.copy_notice[0]).distance_squared_to(self.pointer) > self.drag_threshold_sq):
            self.copy_notice = None
        if self.moving is not None and self.alert and self.pointer != old:
            # A rejected drop describes the old position. The preview follows the cursor.
            self.message, self.alert, self.indication = "", False, None
        if handled:
            return False
        if event.type in (pg.WINDOWFOCUSLOST, pg.WINDOWLEAVE):
            self.inspecting = None
        # A mouse move and click can arrive before the next draw. Never pick up
        # or remove a part through the diagram that was visible at the click.
        if self.covered_library and self.covered_library.collidepoint(self.pointer):
            if event.type in (pg.KEYDOWN, pg.MOUSEBUTTONDOWN):
                self.inspecting = None
            if event.type == pg.MOUSEBUTTONDOWN or (event.type == pg.KEYDOWN and event.key in (pg.K_f, pg.K_t)):
                return False
        if self.start and self.alert and event.type == pg.MOUSEMOTION and board.target_at(self, self.pointer)[0]:
            # Once the pointer is back over a socket, show its live preview instead of the body warning.
            self.alert = False
            self.message = ""
            self.indication = None
        if self.tips is not None and self.tip_warning and event.type == pg.MOUSEMOTION:
            h, _ = board.target_at(self, self.pointer)
            if h and not self.occupied_tip(h):
                self.tip_warning = ""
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
            event.type in (pg.WINDOWFOCUSLOST, pg.WINDOWLEAVE)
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
        if self.mode == "controls":
            self.pointer = self.view.pointer()
        if self.mode in ("table", "truth", "firmware", "gates"):
            # A row click must not highlight an unrelated wire underneath the overlay.
            self.row_release = True
            self.pointer = self.view.cursor = (-1, -1)
        self.mode = "play"
        self.c.targets.clear()

    def reset_tools(self, *, keep_inspection=False):
        """Cancel pending edits, probes and fault highlights without changing the build."""
        self.bend_tool = None
        self.bend_pending_paint = False
        self.short_result = None
        self.page_edge = None
        self.input_notice = None
        if not keep_inspection:
            self.inspecting = None
            self.gate_focus.clear()
        self.start = self.selected = self.moving = None
        self.moving_wire = self.wire_trial = None
        self.swap_offer = None
        self.repair_origin = None
        self.wire_return = None
        self.located_end = None
        self.copy_notice = None
        self.view.framed = None
        self.vertical_placement = None  # A replacement can inherit the part's orientation.
        self.motion.turn_at = -1
        self.tips = None
        self.cancel_tip()
        self.manual_reading = None
        self.open_tips = ()
        self.drag = self.switch_press = None
        self.message = ""
        self.alert = False
        self.indication = None
        self.marked_case = None
        self.marked_wire = None
        self.rail_move = None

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
        if not 0 <= page <= self.pages or page == self.page:
            return
        self.short_result = None
        self.page_edge = None
        self.indication = None
        self.alert = False
        if page == self.pages:
            self.record()
            self.pages += 1
        self.view.reset()
        self.inspecting = None
        self.gate_focus.clear()
        self.page = page
        self.drag = self.switch_press = self.selected = None
        self.located_end = None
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

    def supply_name(self, target):
        """Name the separate negative supply without calling it a ground rail."""
        if target == self.pins.get("Z"):
            return f"Z (−5 V) on B{target[1] + 1}"
        return rail_name(target)

    def find_supply(self, target):
        """Reveal a verified supply. Leave the second click to the player."""
        if self.mode != "play" or self.wiring_circuit.supply_target(self.start) != target:
            return
        if target == self.pins.get("Z"):
            i = next(i for i, m in enumerate(self.level.modules) if "Z" in m.pins)
            self.frame_part(i, "Z")
            self.motion.find(self, pg.Rect(board.point(target), (1, 1)).inflate(28, 28))
            self.c.targets.clear()
            return
        if target[1] != self.page:
            self.set_page(target[1])
        self.view.framed = None
        self.view.reveal_area(board.RAIL_PADS[target[3]].inflate(10, 10))
        self.motion.find(self, board.RAIL_PADS[target[3]])
        self.pointer = self.view.pointer()
        self.c.targets.clear()

    def remove(self, wire):
        """Delete an existing jumper as an undoable edit and recompute the circuit."""
        if wire in self.wires:
            marked = wire == self.wire_marker
            before = self.circuit
            self.record()
            del self.wires[wire]
            self.reset_tools()
            self.update()
            if marked:
                a, b = (contact_label(self.pins, h) for h in wire)
                self.message = f"Removed the wire between {a} and {b}. Undo restores it."
            self.short_result = short_result.after_edit(self, before)

    def remove_displayed_wire(self, wire):
        """Ignore stale delete actions if the indicated or selected wire has changed."""
        # Fit replaces this button when a selection or fault is dismissed.
        # Don't let an old click target lift a wire after the player moves on.
        if wire == (self.wire_marker or self.selected):
            self.remove(wire)

    def find_marked_end(self, wire, h):
        """Follow a fault across boards without dismissing it or lifting the probes."""
        if wire != self.wire_marker or wire not in self.wires or h not in wire:
            return
        self.inspecting = self.view.framed = None
        self.mark_jumper(wire, h)
        self.pointer = self.view.pointer()
        self.c.targets.clear()

    def find_end(self, wire):
        """Inspect either contact without starting a move or changing magnification."""
        if (self.mode != "play" or not wire or wire not in self.wires or self.dock or self.tips is not None
                or self.view.space or self.view.pan_button is not None or self.drag is not None):
            return
        if wire == self.wire_marker:
            other = next(h for h in wire if h != self.marked_end)
            self.c.press(WIRE_ENDS[wire.index(other)].center)
            self.find_marked_end(wire, other)
            return
        if wire != self.selected:
            return
        if self.located_end in wire:
            target = next(h for h in wire if h != self.located_end)
        else:
            # If the player can see just one end, show where the wire goes.
            target = next((h for h in wire if h[1] != self.page or
                           not self.view.crop.collidepoint(board.point(h))), wire[0])
        previous = self.page
        self.located_end = target
        self.page = target[1]
        self.inspecting = self.view.framed = None
        self.view.reveal(board.point(target))
        self.pointer = self.view.pointer()
        if previous == self.page:
            self.motion.find(self, pg.Rect(board.point(target), (1, 1)).inflate(32, 32))
        self.c.targets.clear()

    def select_wire(self, wire, *, follow=False, case=None):
        """Keep both plugs seated and use the same inspection controls for either input."""
        self.reset_tools()
        if follow:
            self.set_page(next(end[1] for end in wire if end[1] != self.page))
        self.selected = wire
        self.marked_case = case

    @property
    def wiring_circuit(self):
        """Preview a replacement without counting the connection it would replace."""
        return self.wire_trial if self.moving_wire else self.circuit

    def pier_preview_conflict(self, end):
        """Keep the contact bar and the first scored pier board in agreement."""
        return (getattr(self, "number", None) == 1 and not self.alert and self.tips is None
                and end not in (self.moving_wire or ())
                and pier_wire_conflict(self.wiring_circuit, self.start, end))

    def move_end(self, wire, end, *, marked=False):
        """Keep the opposite contact seated. Commit the replacement wire only on drop."""
        active = self.wire_marker if marked else self.selected
        if (self.mode != "play" or wire != active or wire not in self.wires or end not in wire
                or self.view.space or self.view.pan_button is not None or self.dock or self.tips is not None):
            return
        rail_move = self.rail_move if marked else None
        case = self.marked_case if not marked else None
        origin = self.page, self.view.zoom, self.view.crop.copy(), self.marked_end
        self.reset_tools()
        self.moving_wire = wire
        self.wire_return = origin
        self.marked_case = case
        self.repair_origin = self.circuit if marked else None
        self.rail_move = rail_move
        self.wire_trial = self.evaluate_wiring([w for w in self.wires if w != wire])
        self.lift_end(end)

    def lift_end(self, end):
        """Change the loose end of the same preview. Keep its original return point."""
        wire, case = self.moving_wire, self.marked_case
        self.start = wire[1] if wire[0] == end else wire[0]
        self.message = ""
        self.alert = False
        self.indication = self.swap_offer = self.view.framed = None
        if case and (offer := self.circuit.crossed_leads(case, wire, end)):
            # The table can be reversed even when exchanging these physical holes
            # would disconnect another part. Check the entire proposed circuit.
            swapped = offer.apply(self.wires)
            trial = self.evaluate_wiring(swapped)
            if len(swapped) == len(self.wires) and not (trial.error or trial.bare_leds):
                self.swap_offer = offer
        if self.page != end[1]:
            self.set_page(end[1])
        if swap := self.swap_offer:
            routes = board.wire_paths(self.level.modules, self.slots, self.page, swap.apply(self.wires))
            self.view.reveal_routes(board.point(end), (routes.get(new, ()) for new in swap.changes.values()))
        else:
            self.view.reveal(board.point(end))
        self.pointer = self.view.pointer()
        self.c.targets.clear()

    def other_end(self, wire, held):
        """A stale button must never reverse another move or commit a repair."""
        if (self.mode == "play" and wire and self.moving_wire == wire and held == self.start
                and wire in self.wires and not self.view.space and not self.view.pan_button):
            self.lift_end(held)

    @property
    def wrong_supply_end(self):
        return bool(self.moving_wire and self.rail_move and self.start == self.rail_move[0])

    @property
    def move_destination(self):
        """Only offer a destination already identified by the live wiring guide."""
        if self.moving_wire and not self.wrong_supply_end and not self.swap_offer:
            trial = self.wiring_circuit
            target = trial.supply_target(self.start)
            if target and trial.net(self.moving_end) != trial.net(target):
                return target

    def find_move_socket(self, wire, held, target):
        """Point at an actual socket, leaving the original connection and history alone."""
        if (self.mode != "play" or not target or wire != self.moving_wire or held != self.start
                or target != self.move_destination or self.view.space or self.view.pan_button):
            return
        if self.page != target[1]:
            self.set_page(target[1])
        self.view.framed = None
        self.alert = False
        self.message = ""
        rect = pg.Rect(board.point(target), (1, 1)).inflate(36, 36)
        self.view.reveal_area(rect)
        self.motion.find(self, rect)
        self.pointer = self.view.pointer()
        self.c.targets.clear()

    @property
    def preview_swap(self):
        """Only preview the two replacement paths while pointing at the explicit action."""
        pointer = self.c.contact_pointer if self.c.keyboard_contact else self.pointer
        if self.mode == "play" and self.swap_offer and self.case_wire_button.collidepoint(pointer):
            return self.swap_offer

    def swap_leads(self, offer):
        """Commit one reversible trade. A click on the board still moves only one end."""
        if (self.mode != "play" or offer is not self.swap_offer or not self.moving_wire
                or self.view.space or self.view.pan_button is not None):
            return
        self.record()
        self.wires = offer.apply(self.wires)
        self.reset_tools()
        self.update()
        self.message = f"Swapped {offer.first.pin} and {offer.second.pin}. Undo restores both wires."
        self.c.targets.clear()

    def replaced_wires(self, new):
        """Use the same wire order to route the preview and the actual replacement."""
        return {new if w == self.moving_wire else w: color for w, color in self.wires.items()}

    @property
    def can_tidy(self):
        """Leave a held wire, part, probe or tutorial step alone."""
        return (self.mode == "play" and not self.dock and self.tips is None
                and self.moving is None and not self.start and not self.moving_wire
                and not getattr(self, "missed_tick", None)
                and not self.drag and not self.view.space and not self.view.pan_button
                and any(a[1] == b[1] == self.page for a, b in self.wires))

    def tidy_wires(self):
        """Shorten the visible board in a single undoable edit."""
        if not self.can_tidy:
            return False
        # Keep only an active Find prompt. A grounded or miswired supply
        # needs its own diagnosis, even if its jumper could be shorter.
        guide = self.input_notice if self.power_aim else None
        wires = wire_tidy.compact(self)
        changed = len(self.wires.keys() - wires.keys())
        moved = ()
        if changed:
            # Tidy reserves every original socket. Compare occupied holes
            # because shortening a wire can reverse its stored end order.
            occupied = {h for wire in self.wires for h in wire}
            moved = tuple(h for wire in wires for h in wire if h not in occupied)
            # A checked mistake stays checked. Rebuild its marker against the
            # new sockets instead of pointing at the old end of a jumper.
            case = self.marked_case
            diagnosed = self.alert and self.indication
            self.record()
            self.wires = wires
            self.reset_tools()
            self.update()
            if diagnosed and (case or self.circuit.error or self.circuit.short or self.circuit.bare_leds):
                self.show_fault(case)
            noun = "wire" if changed == 1 else "wires"
            note = f"Tidied {changed} {noun}. Gold marks moved plugs. Ctrl+Z to undo."
            self.tidy_pending_paint = True
            self.c.targets.clear()
        else:
            note = "No shorter layout found on this board."
        if guide and (rail := self.button_rail(guide.contact)):
            self.input_notice = replace(guide, since=self.time, rail=rail, feedback=note, moved_plugs=moved)
        else:
            self.input_notice = InputNotice(self.time, note, moved_plugs=moved)
        return bool(changed)

    def rail_feed_loss(self, target):
        """Find a powered rail a move would strand, even past a junction."""
        fixed, loose = self.start, self.moving_end
        if self.circuit.short or self.circuit.bare_leds:
            return
        crosses_boards = fixed[1] != loose[1]
        trial = self.wiring_circuit
        fixed_net, loose_net, target_net = (trial.net(h) for h in (fixed, loose, target))
        if fixed_net == loose_net:
            return
        before = self.circuit
        for source, volts in (("+", "5 V"), ("-", "0 V")):
            if before.net(fixed) != before.nodes[source]:
                continue
            supply = trial.nodes[source]
            # This drop would join only the fixed and target nets. Compare
            # membership within each snapshot, never their arbitrary roots.
            if fixed_net == supply and target_net != loose_net:
                lost_end, lost_net = loose, loose_net
            elif loose_net == supply and target_net != supply:
                lost_end, lost_net = fixed, fixed_net
            else:
                continue
            if not trial.pin_counts[lost_net]:
                continue
            if crosses_boards and strip(lost_end)[0] == "bus":
                return rail_name(lost_end), volts
            for rail in trial.rail_links.values():
                if (crosses_boards or rail[1] != lost_end[1]) and trial.net(rail) == lost_net:
                    return rail_name(rail), volts

    def same_strip_move_break(self, target):
        """Name the end that would lose its connection to the fixed end."""
        if strip(self.start) == strip(target):
            end = self.moving_end
            trial = self.wiring_circuit
            if trial.net(self.start) != trial.net(end):
                return local_pin(self.pins, end) or board.address(end)

    def finish_move_end(self, h):
        """Replace the selected lead as a single edit, retaining its color and draw order."""
        old = self.moving_wire
        if h in old or old not in self.wires:
            self.cancel_preview()
            return
        new = normalized_wire(self.start, h)
        if new in self.wires:
            self.alert = True
            self.message = "That wire already exists. Choose another hole or press Esc to keep both wires."
            return
        disconnected = self.same_strip_move_break(h)
        self.record()
        self.wires = self.replaced_wires(new)
        self.reset_tools()
        self.update()
        self.message = "Wire moved. Undo puts it back."
        if disconnected:
            self.message = f"Link to {disconnected} opened. Undo restores it."
            self.input_notice = InputNotice(self.time, self.message)
        elif strip(new[0]) == strip(new[1]):
            self.message = "These holes share a strip already. Undo to put the wire back."

    def connect(self, h):
        """Start or finish a jumper and explain any redundant strip connection."""
        self.inspecting = None
        self.indication = None
        self.selected = None
        self.located_end = None
        self.message = ""
        self.alert = False
        if self.moving_wire:
            self.finish_move_end(h)
            return
        self.marked_case = None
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

    def indicate(self, h, advice, *, wire=None, case=None):
        """Keep the marker on the diagnosed board, independent of paid hints."""
        self.marked_wire = wire
        self.marked_case = case
        if h is not None:
            self.page = h[1]
            if self.moving is None:
                self.view.reveal(board.point(h))
            self.indication = (board.point(h), self.time, f"{board.address(h)}   •   {advice}")
        elif self.installing:
            target = board.icon_position(self, board.fault_part(self))
            self.indication = (target, self.time, advice)

    @property
    def marked_hole(self):
        """A selected test can fail at a different terminal from the first failure."""
        if self.indication and self.marked_case:
            return self.pins[self.marked_case.pin]
        return self.circuit.fault_hole

    def show_fault(self, case=None):
        """Guide the player to a wiring fault or to the chosen test case's failing signal."""
        self.reset_tools()
        if self.circuit.failed_cases:
            # Q is stored, so a preview of another memory row must not set the live bits.
            case = case or self.live
            feedback = self.circuit.failed_cases.get(case.inputs, self.circuit.logic_feedback)
            self.message, self.alert = feedback.observation, True
            self.indicate(self.pins[feedback.pin], feedback.clue, case=feedback)
            if self.level.open_gates and (i := board.fault_part(self)) is not None:
                self.inventory_page = board.card_index(self, i) // board.INVENTORY_PAGE
            return
        fault = self.circuit.short
        bare = self.circuit.bare_leds
        if bare and not fault:
            fault = "LED path with no resistor at " + ", ".join(sorted(bare)) + "."
        self.message = fault or self.circuit.error
        self.alert = True
        if self.level.open_gates and (i := board.fault_part(self)) is not None:
            self.inventory_page = board.card_index(self, i) // board.INVENTORY_PAGE
        wire = self.circuit.fault_wire
        if wire:
            self.mark_jumper(wire, self.circuit.fault_hole)
            return
        elif warning := self.circuit.supply_caution(self.circuit.fault_hole):
            advice = warning.message
        elif self.circuit.missing_feed:
            target = self.circuit.powered_rail(self.circuit.fault_hole, self.circuit.missing_feed)
            advice = f"Click the marked rail. Link it to the {rail_name(target)} label."
        elif self.circuit.short and "switch" not in self.circuit.short.lower():
            advice = "These outputs share a strip. Move one part to a different column."
        elif self.circuit.short:
            advice = "The switch joins two power sources. Check the wires on both sides of it."
        elif bare:
            advice = "Put a resistor in series on either side of the LED."
        elif self.circuit.unpowered_buttons and self.circuit.fault_hole == self.pins.get(
            self.circuit.unpowered_buttons[0].power
        ):
            power = self.circuit.unpowered_buttons[0].power
            advice = ("Move the button to a separate strip before adding power."
                      if self.circuit.wrong_feed(power, "+")
                      else self.circuit.supply_step(power, "+") + " Use the 5 V label.")
        elif self.circuit.gate_supply_faults:
            gate = next(iter(self.circuit.gate_supply_faults))
            pin, rail = self.circuit.gate_supply_faults[gate]
            if self.circuit.wrong_feed(pin, rail):
                advice = "Move the gate to a separate strip before connecting the marked pin."
            else:
                advice = ("Power P+ from red +. EN turns the green light on when it receives 0."
                          if gate.enable else "Power the gate from both rails. The marked pin needs its own connection.")
        elif any(m.enable and self.circuit.fault_hole == self.pins[m.enable] for m in self.circuit.blocks):
            advice = "EN at 0 lights the gate green. High or disconnected EN turns the gate off."
        elif self.installing:
            advice = "Pick the marked part, then click a free spot on the board."
        elif (gap := self.circuit.open_gate_path(self.live)) and self.circuit.fault_hole == self.pins[gap[1]]:
            lead = "Green means NOT is enabled." if self.circuit.blocks[0].enable else "The gate is working."
            advice = f"{lead} The resistor is in place. Trace the gap from OUT to the marked pin."
        elif (cells := board.relay_cells(self)) and board.missing_link(self, cells):
            advice = "The red × means the gates are separate. Hover over each input reading to see its source."
        else:
            advice = "Trace the marked contact. Check again after editing."
        self.indicate(self.circuit.fault_hole, advice)

    def rail_repair(self, wire):
        """Recommend the source end only when lifting this jumper isolates a supply or EN."""
        if ((not self.circuit.required_rails and "4" not in self.pins)
                or self.circuit.short or wire != self.circuit.fault_wire):
            return
        trial = self.evaluate_wiring([w for w in self.wires if w != wire])
        sources = {trial.nodes[p] for p in ("+", "-", "Z") if p in trial.nodes}
        for keep, end in (wire, wire[::-1]):
            target = trial.supply_target(keep)
            controlled = self.circuit.enable_fault and trial.signal_source(trial.net(end))
            if target and (trial.net(end) in sources or controlled) and trial.net(end) != trial.net(target):
                return end, target

    def mark_jumper(self, wire, h):
        """Keep the directions relative to the highlighted end of the jumper."""
        self.rail_move = self.rail_repair(wire)
        advice = "Remove wire lifts the marked wire. Undo puts it back."
        if self.rail_move:
            end, target = self.rail_move
            keep = wire[1] if wire[0] == end else wire[0]
            name = local_pin(self.pins, keep) or board.address(keep)
            if name.isdecimal():
                name = f"pin {name}"
            advice = f"Keep {name} in place. Choose {move_label(self.pins, wire, end)}, then click {self.supply_name(target)}."
        elif wire[0][1] != wire[1][1]:
            other = next(end for end in wire if end[1] != h[1])
            advice = f"Other end at {contact_label(self.pins, other)}. Remove wire lifts both ends. Undo puts it back."
        elif not self.dock and not self.circuit.short:
            advice = "Move changes one end. Remove wire lifts both. Undo restores it."
        self.indicate(h, advice, wire=wire)

    def draw_marked_ends(self, wire):
        """Label both physical contacts, even if the player wired through spare holes."""
        for rect, h in zip(WIRE_ENDS, wire, strict=True):
            pos = board.point(h)
            visible = h[1] == self.page and self.indication[0] == pos and self.view.crop.collidepoint(pos)
            label = "Find " + contact_label(self.pins, h)
            if font(14).size(label)[0] > rect.w - 10:
                label = "Find " + board.address(h)
            colors = (GOLD, INK) if visible else (TILE, FOAM)
            wire_controls.repair_key(self.c, rect, label, partial(self.find_marked_end, wire, h), *colors, end=h)
        width = WIRE_ENDS[0].left - 40
        if notice := self.input_message:
            board_text.show(self.c, (32, 676, width, 38), notice, GOLD, maximum=17, rows=2)
            return
        message = self.message or "Choose an end to see it on the board."
        # Keep the cause on the first line and the corrective action on the second.
        for separator in (". ", "! "):
            first, stop, second = message.partition(separator)
            cause = first + stop.rstrip()
            if stop and all(font(14).size(line)[0] <= width for line in (cause, second)):
                board_text.show(self.c, (32, 676, width, 18), cause, RED, 20)
                board_text.show(self.c, (32, 695, width, 18), second, WHITE, 20)
                return
        if font(14).size(message)[0] <= width:
            board_text.show(self.c, (32, 677, width, 36), message, RED, 22)
        else:
            wrap(self.c, message, (32, 677, width, 36), 14, RED, 0)

    def selected_tip(self):
        """Explain the next action without recommending a repair."""
        if CLEAR_WIRES.collidepoint(self.pointer):
            return "Clear takes out every wire. Undo brings them back."
        if end := self.preview_end:
            address = board.address(end)
            if end[1] != self.page:
                return f"Click to go to {address} and lift that end."
            if not self.view.crop.collidepoint(board.point(end)):
                return f"Click to bring {address} into view and lift that end."
            return f"Click to lift the end at {address}. Then pick a new hole."
        escape = "Esc returns to the test." if self.marked_case else "Esc deselects."
        if self.c.wire_zoom_in_big_board:
            escape += " Zoom via Big board [F2]."
        if self.located_end in self.selected:
            return f"Tab finds the other end. {escape}"
        if self.selected[0][1] != self.selected[1][1]:
            return f"Click the number on the wire to follow it. {escape}"
        return f"Tab finds each end. Left or Right lifts one. {escape}"

    def draw_move_ends(self, wire):
        """Offer the two physical contacts, including spare holes and off-board endpoints."""
        c = self.c
        caption = None
        suggested = None
        lead = self.marked_case and self.circuit.case_wire(self.marked_case)
        if lead and not self.located_end:
            caption = "Pick an end"
            if self.circuit.crossed_leads(self.marked_case, wire, lead.hole):
                caption = f"Move {lead.pin} to swap ends."
                suggested = lead.hole
            elif self.circuit.suspect_inputs == [lead.pin]:
                caption = f"Keep {lead.pin}. Move the other end."
                suggested = lead.fixed
        c.button(FIND_END, "Find   [Tab]", partial(self.find_end, wire), TILE, FOAM)
        x = FIND_END.right + 10
        width = WIRE_ENDS[0].left - x - 6
        area = pg.Rect(x, 676, width, 38)
        if notice := self.input_message:
            board_text.show(c, area, notice, GOLD, maximum=20, rows=2)
        elif CLEAR_WIRES.collidepoint(self.pointer):
            board_text.show(c, area, "Clears ALL wires", GOLD, 24, centered=True)
        elif caption and not self.preview_end:
            board_text.show(c, (x, 676, width, 19), caption, MINT, 20, centered=True)
            board_text.show(c, (x, 695, width, 19), "Esc returns to test", WHITE, 19, centered=True)
        else:
            wire_controls.end_preview(self, wire, area)
        self.move_buttons(wire, suggested=suggested)

    @property
    def preview_end(self):
        """Point out the contact a Move button would lift without changing the wiring."""
        wire = self.wire_marker or self.selected
        if self.mode != "play" or not wire or self.dock or self.tips is not None:
            return None
        buttons = MOVE_MARKED if self.wire_marker else WIRE_ENDS
        return next((h for rect, h in zip(buttons, wire, strict=True) if rect.collidepoint(self.pointer)), None)

    @property
    def moving_end(self):
        """Use the same visual cue for the pending and the active move."""
        if self.moving_wire:
            return next(h for h in self.moving_wire if h != self.start)
        return self.preview_end

    def move_buttons(self, wire, *, marked=False, suggested=None):
        """Align a marked wire's Move and Find buttons with the same physical ends."""
        buttons = MOVE_MARKED if marked else WIRE_ENDS
        for i, (rect, end) in enumerate(zip(buttons, wire, strict=True)):
            label = move_label(self.pins, wire, end)
            recommended = end == suggested or (marked and self.rail_move and end == self.rail_move[0])
            colors = (MINT, INK) if recommended else (TILE, MINT if marked else FOAM)
            if self.preview_end == end or (not self.preview_end and self.located_end == end):
                colors = GOLD, INK
            wire_controls.repair_key(self.c, rect, label, partial(self.move_end, wire, end, marked=marked), *colors,
                                     end=end, picture=("lift-left", "lift-right")[i])

    @property
    def wire_marker(self):
        """Expose the diagnostic jumper only while the wiring alert is visible."""
        if self.mode == "play" and self.indication and self.alert:
            return self.marked_wire

    @property
    def marked_end(self):
        """Identify the contact the player last inspected, including a spare hole."""
        if wire := self.wire_marker:
            return next((h for h in wire if h[1] == self.page and board.point(h) == self.indication[0]), None)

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
            self.motion.turn(self)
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
            area = board.mounted_area(self, i)
            if not self.view.crop.contains(area):
                self.view.reveal_area(area)
                self.pointer = self.view.pointer()

    @property
    def can_preview_board(self):
        """A read-only view can leave a diagnosed wire highlighted underneath it."""
        return (self.mode == "play" and self.moving is None and self.drag is None
                and self.view.pan_button is None and not self.selected)

    @property
    def can_frame(self):
        """Do not move a drag target or pan away from a marked jumper."""
        return self.can_preview_board and not self.wire_marker

    def frame_part(self, i, pin=None):
        """Bring a component into view without dropping a wire or a meter tip."""
        zoom = self.view.zoom
        page = board.bay(self.slots[i])[0]
        if page != self.page:
            self.set_page(page)
        if self.start:
            self.message, self.alert, self.indication = "", False, None
        area = board.mounted_area(self, i, show_strips=self.start is not None or self.tips is not None, pin=pin)
        self.view.frame_part(i, area.inflate(18, 18), zoom)
        self.motion.find(self, board.mounted_area(self, i))
        self.pointer = self.view.pointer()

    def close_up(self):
        """Zoom to the component under the cursor or the owner of a labeled pin."""
        if board.BOARD.collidepoint(self.pointer):
            i = board.part_at(self, self.pointer)
            if i is None and (h := board.mounted_contact(self, self.pointer)):
                i = next((j for j, m in enumerate(self.level.modules)
                          if any(self.pins.get(pin) == h for pin in m.terminals)), None)
            if i is not None:
                self.frame_part(i)

    def cancel_move(self):
        """Release the part being carried and clear temporary placement indicators."""
        self.reset_tools()

    def cancel_preview(self):
        """Discard an unfinished gesture without stepping back through saved edits."""
        if self.moving_tip is not None:
            self.cancel_tip()
        elif self.moving_wire:
            wire = self.moving_wire
            page, zoom, crop, focus = self.wire_return
            self.page, self.view.zoom, self.view.crop = page, zoom, crop.copy()
            if self.marked_case:
                self.show_fault(self.marked_case)
            elif self.repair_origin is self.circuit:
                # Restore the same Find button, even after crossing boards.
                self.show_fault()
                if focus and self.wire_marker == wire and focus != self.marked_end:
                    self.view.zoom, self.view.crop = zoom, crop
                    self.mark_jumper(wire, focus)
            else:
                self.cancel_move()
                self.message = "Move canceled. The original wire is still connected."
            self.pointer = self.view.pointer()
            self.c.targets.clear()
        elif self.start or self.moving is not None:
            was_wiring = self.start is not None
            name = "Wire" if was_wiring else "Move"
            self.cancel_move()
            self.message = f"{name} canceled. Your parts and wires are unchanged."
            if was_wiring and self.dock:
                self.input_notice = InputNotice(self.time, self.message)

    def undo_or_cancel(self):
        """Cancel a pending gesture even if the toolbar has not refreshed yet."""
        if self.start or self.moving is not None or self.moving_tip is not None:
            self.cancel_preview()
        else:
            self.history()

    def clear_from_toolbar(self):
        """Ignore a stale Clear click if probes have already taken over its spot."""
        if self.tips is None and self.wires and not self.moving_wire:
            self.clear()

    def is_lit(self, pin):
        """Use trace arrival time during playback and protected LED readings while editing."""
        if self.mode == "flow":
            return pin in self.flow.leds and self.flow_phase >= self.flow.leds[pin]
        reading = self.live or self.circuit
        return pin in reading.lit and pin not in reading.unprotected

    def start_flow(self, sample_time=0, *, show_trace=True):
        """Build the current trace and resolve or show it across board pages."""
        self.flow = trace(self.circuit, self.live, time=sample_time)
        if not show_trace or not self.flow.active:
            self.resolve_check()
            return
        self.mode = "flow"
        self.paused_elapsed = None
        self.replay_gate = None
        self.drawn_pause = None
        self.origin_page = self.page
        self.flow_started = self.time
        self.flow_duration = min(6.0, max(2.4, 0.9 * self.flow.stages))
        self.flow_summary = ""
        if self.c.reduced_motion:
            # The static trace can show the whole lit result when it fits on one board.
            lit_pages = {pin: self.pins[pin][1] for pin in self.flow.leds}
            pages = set(lit_pages.values())
            if len(pages) == 1:
                self.page, = pages
            elif pages:
                self.flow_summary = lit_lamp_summary(self.level, lit_pages)
        else:
            self.page = follow_page(self.flow, self.flow_phase, self.page)

    @property
    def flow_paused(self):
        return self.paused_elapsed is not None

    @property
    def flow_elapsed(self):
        """Keep the replay clock independent of the live circuit and menu clocks."""
        return self.paused_elapsed if self.flow_paused else self.time - self.flow_started

    def toggle_flow(self):
        """Only act on the Pause or Resume control the player has actually seen."""
        if self.mode != "flow" or self.drawn_pause != self.flow_paused:
            return
        if self.flow_paused:
            self.replay_gate = None
            self.flow_started = self.time - self.paused_elapsed
            self.paused_elapsed = None
        else:
            self.paused_elapsed = self.flow_elapsed

    def step_flow(self, direction):
        """Move the playhead only. Never remeasure a probe or run a new trial."""
        if self.mode != "flow" or self.c.reduced_motion:
            return
        phase = min(self.flow_phase, self.flow.stages)
        if (direction < 0 and phase <= 0) or (direction > 0 and phase >= self.flow.stages):
            return
        stops = tuple(self.flow.stops())
        if direction < 0:
            phase = next((p for p in reversed(stops) if p < phase - 1e-6), 0)
        else:
            phase = next((p for p in stops if p > phase + 1e-6), self.flow.stages)
        self.paused_elapsed = phase / self.flow.stages * self.flow_duration
        self.drawn_pause = None  # Wait until this stage and its gates are visible.
        self.replay_gate = None
        self.page = follow_page(self.flow, phase, self.page)

    @property
    def flow_phase(self):
        """Convert elapsed animation time to a fractional circuit stage."""
        if self.c.reduced_motion:
            return self.flow.stages
        return self.flow_elapsed / self.flow_duration * self.flow.stages

    def advance(self, seconds):
        """Tick the editor clock and resolve the circuit check when playback finishes."""
        self.time += seconds
        if self.mode != "flow" or self.flow_paused:
            return
        self.page = follow_page(self.flow, self.flow_phase, self.page)
        # A steady check needs time to read the explanation and reach Pause.
        duration = 4.0 if self.c.reduced_motion else self.flow_duration + .8
        if self.flow_elapsed >= duration:
            self.resolve_check()

    def stop_check(self):
        """Return to the original board page after interrupting a current trace."""
        if self.mode == "flow":
            self.page = self.origin_page
            self.paused_elapsed = None
            self.replay_gate = None
        self.return_to_board()

    def toggle_meter(self):
        """Switch between circuit editing and placing a pair of meter probes."""
        active = self.tips is not None
        self.reset_tools()
        # Clear wires and Clear tips occupy the same spot in different tools.
        self.c.targets.clear()
        if not active:
            self.tips = []

    @property
    def meter_keys_available(self):
        """Don't drop a wire, part or pending pan to open a measurement."""
        return not (self.start or self.selected or self.drag is not None or self.moving is not None
                    or self.view.pan_button is not None or self.view.space)

    def tab_tip(self, focus):
        """Start on the recommended move, then alternate without changing the contacts."""
        if self.moving_tip is not None:
            return 1 - self.moving_tip
        return 1 if focus == "Move black" else 0

    def meter_key(self, key):
        """Use the same probe actions as the toolbar. Keep a lifted tip until placement or Esc."""
        if key == pg.K_TAB and self.tips and len(self.tips) == 2:
            index = self.tab_tip(self.probe_focus)
            self.c.press(MOVE_TIP[index].center)
            self.move_tip(index)
        elif key == pg.K_m or (key == pg.K_s and self.tips and len(self.tips) == 2) or (
                key == pg.K_BACKSPACE and self.tips):
            button = {pg.K_m: self.meter_button, pg.K_s: SWAP_TIPS, pg.K_BACKSPACE: CLEAR_TIPS}[key]
            self.c.press(button.center)
            self.probe_command(key)

    def probe_command(self, key):
        """A click and a key both protect the held reading until the tip is put down."""
        name = {pg.K_m: "Wiring", pg.K_s: "Swap", pg.K_BACKSPACE: "Clear"}[key]
        if self.pause_for_probe(name):
            return
        if key == pg.K_m:
            self.toggle_meter()
        elif key == pg.K_s:
            self.swap_tips()
        elif key == pg.K_BACKSPACE:
            self.clear_tips()

    def pause_for_probe(self, action):
        """Keep the old measurement and the lifted end until placement or cancellation."""
        if self.moving_tip is None:
            return False
        self.probe_pause = action, self.c.animation_time
        return True

    def pause_for_wire(self, action):
        """Leave the first contact in hand until a deliberate drop or cancel."""
        if self.start is None:
            return False
        finish = "Finish moving the wire" if self.moving_wire else "Finish the wire"
        self.input_notice = InputNotice(
            self.time, f"{action} paused. {finish} or press Esc to cancel.", until_input=True, wire_start=self.start
        )
        return True

    @property
    def check_paused(self):
        """Show when an edit must finish before this circuit can run."""
        return self.start is not None or self.moving_tip is not None or self.bend_tool is not None

    @property
    def check_shortcut(self):
        """Advertise Enter only when it can check the displayed board itself."""
        c = self.c
        if (self.mode == "play" and not self.check_paused and self.moving is None
                and not (c.keyboard_contact or self.drag or self.view.space or self.view.pan_button
                         or c.wire_keys or c.board_drawer_open)):
            return "Enter"

    def draw_check_button(self, rect, label):
        """Keep a paused check visible so the player can ask how to resume."""
        if self.check_paused:
            self.c.game_button(rect, label, None if self.bend_tool else self.check, picture="pause", muted=True)
        else:
            self.c.button(rect, label + "   >", self.check, MINT, INK, shortcut=self.check_shortcut)

    def draw_probe_pause(self, width):
        """Point to Cancel move without covering either probe or its voltage."""
        if not self.probe_pause or self.moving_tip is None:
            return False
        c = self.c
        name, start = self.probe_pause
        age = c.animation_time - start
        if not 0 <= age < 1.9:
            return False
        color = ("red", "black")[self.moving_tip]
        button = MOVE_TIP[self.moving_tip].inflate(6, 6)
        pg.draw.rect(c.screen, GOLD, button, 2, border_radius=4)
        if not c.reduced_motion and age < .28:
            board_buttons.rim_flash(c, button, age / .28)
        c.screen.blit(board_buttons.icon("pause"), (32, 686))
        message = f"{name} paused. Place {color} or press Esc to cancel the move."
        board_text.show(c, (62, 676, width - 30, 38), message, GOLD, 20 if c.small_window else 17, rows=2)
        return True

    def clear_tips(self):
        """Lift both probes and discard the measurement from their former positions."""
        if self.tips is None:
            return
        self.cancel_tip()
        self.tips = []
        self.manual_reading = None
        self.open_tips = ()

    def cancel_tip(self):
        """Stop repositioning an individual probe and clear its warning."""
        self.moving_tip = None
        self.probe_pause = None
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
        if (index := self.seated_tip(h)) is not None:
            self.move_tip(index)
            return
        if self.occupied_tip(h):
            self.tip_warning = "A probe is already here. Pick another hole. Holes on the same strip read the same voltage."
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

    def seated_tip(self, h):
        """Recognize the actual attached tip, independent of its offset handle."""
        if self.moving_tip is None and self.tips and len(self.tips) == 2 and h in self.tips:
            return self.tips.index(h)

    def occupied_tip(self, h):
        """Two tips can share a connection, but each needs its own hole."""
        if self.moving_tip is not None:
            return h == self.tips[1 - self.moving_tip]
        return self.tips == [h]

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
        self.motion.board_press()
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
        probe_seat = board.probe_seat_at(self, pos)
        if (
            button == 1
            and i is not None
            and self.level.modules[i].label == "Closed switch"
            and probe_seat is None
            and not self.start
            and self.moving is None
            and self.moving_tip is None
            and not board.target_at(self, pos)[1]
        ):
            # Delay the action until release so moving the switch never changes its state.
            self.switch_press, self.drag = i, pos
            return
        if self.tips is not None:
            if button == 3:
                if self.moving_tip is not None:
                    self.cancel_tip()
                else:
                    self.clear_tips()
            elif (index := board.probe_handle_at(self, pos)) is not None:
                self.move_tip(index)
            elif probe_seat is not None:
                self.touch_meter(probe_seat)
            elif i is not None:
                self.tip_warning = (
                    "Touch a labeled pin or an exposed hole in its strip. The body is insulated."
                )
            elif (h := board.mounted_contact(self, pos)) is not None:
                self.touch_meter(h)
            elif board.rail_gap(pos, self.page):
                self.tip_warning = "No hole here. Touch a square hole or the label at the right end of the rail."
            else:
                self.tip_warning = "Click a hole or a labeled pin to place the probe."
            return
        if button == 3:
            if self.start or self.moving is not None:
                self.cancel_preview()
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
            if self.moving_wire:
                self.alert = True
                self.message = "Click a pin or hole for the new end. Esc keeps the original wire."
                return
            case = self.marked_case if self.selected == wire else None
            if self.alert and self.indication and self.marked_case:
                lead = self.circuit.case_wire(self.marked_case)
                if lead and lead.wire == wire:
                    case = self.marked_case
            follow = board.badge_at(self, wire, pos) and not pg.key.get_mods() & pg.KMOD_SHIFT
            self.select_wire(wire, follow=follow, case=case)
            return
        if i is not None and self.start:
            self.message = "That's the part body. Click a labeled pin or any exposed hole in its strip."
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
            self.indicate(nearest, "These labeled pins are the contacts. Pick the one you want to wire.")
            return
        if i is not None:
            self.pick_part(i)
            return
        if h:
            self.connect(h)
            return
        if nearby := board.rail_gap(pos, self.page):
            if self.start:
                self.message = "No hole here. Your first end is still in place."
                self.alert = True
                self.indicate(nearby, "Choose a square hole or the rail label. Esc cancels.")
            else:
                self.input_notice = InputNotice(self.time, "No hole here. Click a square hole or the rail label.", nearby)
            return
        if self.start:
            origin = contact_label(self.pins, self.start)
            self.input_notice = InputNotice(self.time, f"From {origin}   •   No pin or hole here. Pick the other end.")
            return
        self.reset_tools()

    def power_note(self, pin, rail):
        """Give direct wiring advice in free play. Campaign can offer a clue instead."""
        return self.circuit.supply_step(pin, rail)

    def pin_readout(self, pin):
        """Describe the known live signal at a named terminal."""
        if "Q0" in self.bits and pin.startswith(("D", "Q")):
            for module in self.circuit.parts:
                if module.label == "D flip-flop" and pin in module.pins:
                    return self.memory_readout(module, pin)
        if pin in NANO_NAMES:
            for module in self.circuit.parts:
                if module.is_controller and pin in module.pins:
                    return nano_reading(self, module, pin, detail=True)[0]
        gate = next((m for m in self.circuit.blocks if (m.enable or m.op in SWITCHES) and pin in m.terminals), None)
        if gate and (status := self.gate_pin_status(gate, pin)):
            return status
        if self.live and pin in self.live.levels:
            return "1 High" if self.live.levels[pin] else "0 Low"
        if self.live and (button := self.circuit.idle_button(pin)):
            return f"No signal from {button[0]}. " + self.power_note(button[1], "+")
        return "? No signal" if gate else ""

    def gate_pin_status(self, gate, pin):
        """A button can drive EN low, but never substitutes for a supply rail."""
        if self.circuit.short:
            return "Conflict"
        if pin in self.circuit.required_rails:
            state = power_status(self.circuit, pin)
            if state == "Open":
                return "No power" if pin == gate.power else "No ground"
            if state in ("5 V", "0 V"):
                return state + " rail"
            return "Wrong source" if state == "Wrong" else state
        if pin == gate.enable and self.live and pin in self.live.levels:
            _, supply = gate_values(self, gate)
            return f"{self.live.levels[pin]} · {inverter_status(self, gate, supply)}"
        if pin == gate.pins[-1]:
            _, supply = gate_values(self, gate)
            if all(supply):
                return
            # Another source may still drive this socket while the chip is off.
            value = self.live.levels.get(pin) if self.live else None
            state = "No power" if not supply[0] else "No ground"
            if supply[0] and gate.enable:
                state = "Disabled" if self.live and gate.enable in self.live.levels else "EN unknown"
            if value is None:
                return "? " + state
            signal = "1 High" if value else "0 Low"
            return f"{signal} · {state}"

    def memory_readout(self, module, pin):
        """Separate the live data pin from the stored bit, including a paused pair."""
        d, q = module.pins
        pending = self.next_memory
        if pin == q:
            saved = self.bits[q]
            if self.circuit.short:
                return f"Conflict · Saved {saved}"
            after = "Tick paused" if pending is None else f"Next {pending[q]}"
            return f"Saved {saved} · {after}"
        if self.circuit.short:
            return "? Conflict"
        if button := self.circuit.idle_button(d):
            return f"? {button[0]} has no power"
        data = self.live.levels.get(d) if self.live else None
        if data is None:
            return "? No signal · Tick paused"
        return f"{data} now · Tick paused" if pending is None else f"{data} now · Tick saves it"

    @staticmethod
    def pin_names(names):
        """Keep long lists of electrically connected pins within the status area."""
        listed = " · ".join(names[:8])
        return f"{listed} and {len(names) - 8} more" if len(names) > 8 else listed

    @property
    def can_inspect(self):
        """Check current tools even if the player acts twice between frames."""
        return (self.mode == "play" and self.tips is None and not self.alert and not self.start
                and not self.selected and self.moving is None and self.view.pan_button is None)

    @property
    def inspected_gate(self):
        """Wait for a deliberate hover before opening the switch diagram."""
        if self.inspecting is not None and self.can_inspect and self.time - self.inspect_since >= HOVER_DELAY:
            return self.inspecting

    @property
    def numbered_buttons(self):
        """Match the controls shown on the live diagram, including a disabled NOT."""
        if self.inspected_gate is None:
            return ()
        module = self.level.modules[self.inspected_gate]
        if module.label == "D flip-flop" and self.next_memory is None:
            return ()
        # A button holding EN high must still be able to bring it low again.
        if module.enable:
            return () if self.circuit.short else gate_buttons(self)
        return () if None in gate_values(self, module)[0] else gate_buttons(self)

    def input_rect(self, index):
        return pg.Rect(956 + index * 76, self.input_y, 68, 35)

    @property
    def input_pause(self):
        """Keep a pending edit intact. Parked meter probes still follow the live inputs."""
        if self.mode != "play":
            return ""
        if self.start:
            return "Finish the wire or press Esc."
        if self.moving is not None:
            return "Place the part or press Esc."
        if self.moving_tip is not None:
            return "Place the probe or press Esc."
        if self.selected:
            return "Press Esc to deselect the wire."
        if self.wire_marker and not self.allow_marked_input:
            return "Fix the marked wire first."
        if self.view.pan_button or self.view.space:
            return "Stop panning to use the inputs."
        if self.drag is not None:
            return "Release the part first."
        return ""

    def button_power(self, pin):
        """Name the power pin for this particular input bank."""
        return next((m.power for m in self.circuit.unpowered_buttons if pin in m.pins), None)

    def button_rail(self, h):
        """Offer a real 5 V label only for a bare, isolated button supply."""
        if not h or self.circuit.short or self.circuit.bare_leds:
            return
        for part in self.circuit.unpowered_buttons:
            name = part.power
            if h == self.pins.get(name):
                if not self.circuit.wrong_feed(name, "+") and not self.circuit.spare_rail(name):
                    return self.circuit.supply_target(h)
                break

    @property
    def power_aim(self):
        """Aim in two deliberate steps. Never place a wire or take over another tool."""
        if (self.mode != "play" or self.dock or self.tips is not None or self.selected or self.moving_wire
                or self.drag is not None or self.moving is not None or self.wire_marker or self.alert and self.marked_case
                or self.view.space or self.view.pan_button):
            return
        if self.start:
            return self.button_rail(self.start)
        note = self.input_notice
        if note and note.rail and self.button_rail(note.contact) == note.rail:
            return note.contact

    def find_button_power(self, h):
        """Recheck the suggested pin before revealing it, including after a quick undo."""
        if self.mode != "play" or self.input_pause or self.tips is not None or not self.button_rail(h):
            return
        self.input_notice = None
        if self.page != h[1]:
            self.set_page(h[1])
        self.view.framed = None
        area = pg.Rect(board.point(h), (1, 1)).inflate(38, 38)
        self.view.reveal_area(area)
        self.motion.find(self, area)
        self.pointer = self.view.pointer()
        self.c.targets.clear()

    @property
    def input_message(self):
        """Keep a decision visible while the player is choosing their next action."""
        note = self.input_notice
        if (note and self.mode == "play" and (note.wire_start is None or note.wire_start == self.start)
                and not (note.hide_with_drawer and self.c.board_drawer_open)):
            if note.fresh(self.time):
                if note.tidy_page not in (None, self.page):
                    return f"Tidied Board {note.tidy_page + 1}. Ctrl+Z to undo."
                return note.feedback or note.message
            if note.until_input or note.rail and self.power_aim == note.contact:
                return note.message

    @property
    def wire_preview_notice(self):
        """Keep a paused Run notice while the player aims the same loose end."""
        if self.input_notice and self.input_notice.wire_start is not None:
            return self.input_message

    def input_response(self, pin, *, unavailable=False):
        """Give a rejected shortcut the same physical feedback as a click."""
        if self.mode != "play":
            return
        self.motion.press_input(self, pin)
        self.input_notice = None
        if pause := self.input_pause:
            self.input_notice = InputNotice(self.time, f"{pin} paused. {pause}", self.marked_end)
        elif self.circuit.short:
            self.input_notice = InputNotice(self.time, "Short detected. Check the wiring before testing inputs.")
        elif (power := self.button_power(pin)) and power in self.pins:
            h = self.pins[power]
            target = self.button_rail(h)
            state = f"{pin} has no power." if unavailable else f"{pin} {'held' if self.bits[pin] else 'released'}. No signal."
            page = f" {power} is on B{h[1] + 1}." if h[1] != self.page else ""
            self.input_notice = InputNotice(self.time, f"{state}{page} {self.power_note(power, '+')}", h, target)
        elif unavailable:
            self.input_notice = InputNotice(
                self.time, f"Key paused. Click {pin} in the controls, or Shift-click its board button.",
                hide_with_drawer=True,
            )

    @property
    def switch_pause(self):
        """Keep the diagnosis unless opening the switch itself can clear the fault."""
        if reason := self.input_pause:
            return reason
        if self.circuit.short and (self.switch_open or self.circuit.fault_wire):
            return "Fix the short first."
        if self.switch_open and self.circuit.bare_leds:
            return "Protect the lamp with a resistor first."
        return ""

    def accept_switch(self):
        """Recheck a switch press on release, including clicks on a previous frame."""
        if self.mode != "play" or "S1" not in self.pins:
            return False
        self.input_notice = None
        self.motion.press_input(self, "S1")
        if reason := self.switch_pause:
            self.input_notice = InputNotice(self.time, f"Switch paused. {reason}", self.marked_end)
            return False
        return True

    def accept_input(self, pin):
        """Recheck at press time. Two clicks can arrive before the next draw."""
        if pin not in self.bits or pin not in self.pins or pin.startswith("Q"):
            return False
        if self.mode == "play" and self.input_pause:
            self.input_response(pin)
            return False
        return self.mode in ("play", "table", "selector")

    def input_tip(self):
        """Explain the difference between a key number, a held cap and a live signal."""
        if self.mode != "play" or self.alert or self.c.keyboard_contact or self.pointer[1] < self.input_y:
            return
        for i, pin in enumerate(p for p in self.bits if not p.startswith("Q")):
            if pin not in self.pins or not self.input_rect(i).collidepoint(self.pointer):
                continue
            if self.input_pause:
                return f"{pin} paused. {self.input_pause}"
            if self.circuit.short:
                return "Short detected. Check the wiring before testing inputs."
            keys = self.numbered_buttons
            action = f"Click or press {keys.index(pin) + 1}" if pin in keys else "Click"
            verb = "release" if self.bits[pin] else "hold"
            if power := self.button_power(pin):
                step = self.power_note(power, "+") if power in self.pins else "Place the button first."
                return f"{pin} has no power. {step} Holding {pin} won't send a signal."
            tick = getattr(self, "tick_pulse_at", None)
            if self.message and tick is not None and self.time - tick < TICK_RECEIPT_TIME:
                return  # Leave the latest clock result in the footer while the pointer is parked here.
            return f"{pin} sends {self.bits[pin]}. {action} to {verb} {pin}."

    def track_gate(self, hovered_part, contact=None):
        """Keep the model open on the way to the live buttons, never over the library."""
        if self.gate_focus.follow(self):
            return
        i, pin = hovered_part, None
        self.inspect_pin = None
        if i is None and contact and self.can_inspect:
            i, pin = contact_part(self, contact)
        if i is not None and self.level.modules[i].is_controller:
            self.gate_focus.nano(self, i)
            return
        if not self.can_inspect:
            self.inspecting = None
        elif i is not None and has_diagram(self.level.modules[i]):
            self.inspect_pin = pin
            if self.inspecting != i:
                self.inspecting = i
                self.inspect_since = self.time
            self.inspect_until = self.time + .65
        elif self.inspected_gate is None:
            self.inspecting = None
        elif pg.Rect(943, self.input_y - 12, 317, 59).collidepoint(self.pointer) or board.button_at(self, self.pointer):
            self.inspect_until = self.time + .65
        elif self.time > self.inspect_until or not pg.Rect(18, 292, 1244, 316).collidepoint(self.pointer):
            self.inspecting = None
        self.gate_focus.observe(self, i)

    def inspect_gate(self, *, library_bottom=PANEL.bottom):
        """Mirror the mounted chip's switches or storage cell at a comfortable reading size."""
        self.covered_library = None
        if self.inspected_gate is not None:
            self.covered_library = pg.Rect(PANEL.left, PANEL.top, PANEL.width, library_bottom - PANEL.top)
            module = self.level.modules[self.inspected_gate]
            if module.label == "D flip-flop":
                memory_view(self, module)
            elif module.enable:
                inverter_view(self, module, self.inspect_pin)
            else:
                switch_view(self, module, self.inspect_pin)

    def draw_toolbar(self, hover_target, focus=None, card=None, placement=None, *, replay=None):
        """Draw the active wiring or meter tools and the current interaction prompt."""
        c = self.c
        self.drawn_trace_wire = None
        self.drew_meter = self.tips is not None
        self.drawn_dock_repair = None
        if self.bend_tool:
            self.bend_tool.draw_bar()
            return

        def tool(rect, label, action, *colors, shortcut="", suffix="", muted=False):
            """Match the gold probe guidance to the control the player can use next."""
            caption = label + suffix + (f" [{shortcut}]" if shortcut else "")
            c.button(rect, caption, action, *colors, muted=muted)
            if label == focus and not muted:
                pg.draw.rect(c.screen, GOLD, pg.Rect(rect).inflate(6, 6), 2, border_radius=4)

        if self.start or self.moving is not None or self.moving_tip is not None:
            c.button((18, 625, 76, 35), "Cancel", self.cancel_preview)
        else:
            c.button((18, 625, 76, 35), "Undo", self.undo_or_cancel, muted=not self.past)
        c.button((106, 625, 76, 35), "Redo", partial(self.history, True), muted=not self.future)
        if self.tips is not None:
            c.box((185, 624, 536, 38), SEA, EDGE)
            lifted = self.moving_tip is not None
            if self.tips:
                tool(CLEAR_TIPS, "Clear tips", partial(self.probe_command, pg.K_BACKSPACE), muted=lifted)
            else:
                center(c, "Red first", (243, 643), 16, RED)
            if len(self.tips) == 2:
                tool(SWAP_TIPS, "Swap tips", partial(self.probe_command, pg.K_s), MINT, INK,
                     shortcut="" if lifted else "S", muted=lifted)
                for i, (name, tint) in enumerate((("red", "#ffaba0"), ("black", FOAM))):
                    active = self.moving_tip == i
                    location = f" B{self.tips[i][1] + 1}" if self.pages > 1 else ""
                    tool(
                        MOVE_TIP[i],
                        "Cancel move" if active else f"Move {name}",
                        partial(self.move_tip, i),
                        MINT if active else TILE,
                        INK if active else tint,
                        suffix="" if active else location,
                        shortcut="Tab" if not location and not c.keyboard_contact and i == self.tab_tip(focus) else "",
                    )
            elif focus == "Clear tips" and len(self.tips) == 1:
                center(c, "Clear the red probe to start again.", (518, 642), 16, FOAM)
            else:
                center(c, "Black next", (372, 643), 16, FOAM)
                c.text("Voltage  =  red minus black", 456, 633, 16, WHITE)
        elif self.moving_wire:
            wire_controls.moving(self)
        else:
            c.button(CLEAR_WIRES, "Clear wires", self.clear_from_toolbar, muted=not self.wires)
            if self.wire_marker and not self.dock:
                c.text("Repair", 293, 633, 15, FOAM)
                self.move_buttons(self.wire_marker, marked=True)
            else:
                c.text("Wire color" if not self.selected else "Recolor", 294, 633, 15, FOAM)
                palette(c, 384, 627, self.wires.get(self.selected, self.ink), self.pick_color)
        board_pages.draw(self, tool)
        lamp = None
        idle = self.message or ""
        status = idle
        aim_reading = ""
        probe_status = None
        if self.start:
            origin = contact_label(self.pins, self.start)
            if self.dock:
                status = f"From {origin}"
            elif self.view.crop != board.BOARD:
                status = f"From {origin}    •    Middle-drag to pan or click Fit. Then pick the other end."
            else:
                status = f"From {origin}    •    Pick another pin or hole. Esc cancels."
        if self.selected and self.dock:
            status = "Wire selected. Choose a color, press Delete to remove it or Esc to deselect."
            if self.selected[0][1] != self.selected[1][1]:
                here = next(h for h in self.selected if h[1] == self.page)
                other = next(h for h in self.selected if h != here)
                ends = " to ".join(contact_label(self.pins, h) for h in (here, other))
                status = f"{ends}    •    Click the number to follow. Esc deselects."
        if self.moving is not None:
            status = "Move over the holes. Green means it fits. Click to place or Esc to cancel."
        if self.alert and self.message:
            status = self.message
        if not self.alert and not self.start and not self.selected and self.moving is None:
            h, wire = hover_target
            idx = board.part_at(self, self.pointer)
            if wire or h:
                names = self.circuit.probe(wire[0] if wire else h)
                pin = local_pin(self.pins, h) if h else None
                rail = h and strip(h)[0] == "bus"
                aim_reading = self.circuit.rail_label(h) if rail else ""
                reading_pin = pin if pin in names else names[0] if names else None
                if wire:
                    status = f"Wire    {board.address(wire[0])}  to  {board.address(wire[1])}"
                    if (not c.keyboard_contact and wire_controls.can_offer_trace(self)
                            and not board.badge_at(self, wire, self.pointer)):
                        status = f"Click to select   •   {status}"
                else:
                    status = board.address(h)
                    if rail:
                        status += "    •    " + rail_readout(self.circuit, h)
                        if board.RAIL_PADS[h[3]].collidepoint(self.pointer):
                            status += f"    •    Click for hole {h[2] + 1}"
                if pin in names:
                    names.remove(pin)
                    status += f"    •    {pin}  {pin_function(self.circuit, pin)}"
                # Keep the rating in Aim's two lines when a resistor shares a busy strip.
                if (c.keyboard_contact and pin and len(names) >= 5
                        and any(m.ohms and pin in m.pins for m in self.circuit.parts)):
                    status += f"    •    {len(names)} other pins"
                elif names or not (pin or rail):
                    status += "    •    " + (
                        self.pin_names(names) or ("No pins connected" if wire else "Free strip")
                    )
                if reading_pin and (not rail or aim_reading == "LINK") and (reading := self.pin_readout(reading_pin)):
                    aim_reading = reading
                    status += f"    •    {reading}"
                # Show why a jumper is redundant while the cursor is still on its endpoint.
                jumper = wire or next((w for w in reversed(self.wires) if h in w), None)
                if jumper and strip(jumper[0]) == strip(jumper[1]):
                    status += "    •    Same strip · optional wire"
            elif idx is not None:
                m = self.level.modules[idx]
                if m.led and self.mode == "play" and self.tips is None and self.drag is None:
                    lamp = m
                    status = ""  # Reserve the strip unless a higher priority prompt needs it.
                elif m.label == "Meter" and getattr(self, "number", None) == 5 and self.tips is None:
                    status = "Wire at M. Ground reference is 0 V. Click the case to move the meter."
                else:
                    status = part_tip(m, self.circuit)
            elif (path := board.lamp_path_at(self, self.pointer)) and path.reading.collidepoint(self.pointer):
                status = path.describe(self)
            elif getattr(self, "number", None) in (14, 37, *COVE) and (signal := board.signal_at(self, self.pointer)):
                i, pin = signal
                module = self.level.modules[i]
                levels = self.live.levels if self.live else {}
                if module.is_controller:
                    detail = self.pin_readout(pin)
                    if pin in ("I", "J") and (source := self.circuit.signal_source(self.circuit.nodes[pin])):
                        detail = f"From {source}  ·  {detail}"
                    status = f"{pin}   {pin_function(self.circuit, pin)}    •    {detail}    •    Click to zoom."
                else:
                    values = "   ·   ".join(f"{p} = {levels.get(p, '?')}" for p in module.pins)
                    name = module.op
                    if module.enable:
                        name = "Enabled NOT" if all(gate_values(self, module)[1]) else "Disabled NOT"
                    status = f"{name}    •    {values}    •    Click to zoom."
            elif card is not None and (memory := board.memory_at(self, self.pointer)):
                i, pin = memory
                status = part_tip(self.level.modules[i])
                if pin in self.pins and self.live and not self.circuit.short:
                    value = self.live.levels.get(pin, "?")
                    if pin.startswith("D"):
                        source = source_caption(self.circuit, pin)
                        action = ("Waiting for all D inputs" if self.next_memory is None
                                  else f"Next Tick copies {pin} to Q{pin[1:]}")
                        status = f"{pin} = {value}    •    {source}    •    {action}."
                    else:
                        status = f"{pin} = {value}    •    Stored until the next Tick. Click to zoom."
            elif card is not None and not self.dock:
                copies = board.card_members(self, card)
                first = next((i for i in copies if self.slots[i] is None), card)
                if board.card_finds_part(self, card):
                    first = board.next_copy(self, board.placed_copies(self, card))
                module = self.level.modules[first]
                status = part_tip(module) if self.slots[first] is None else mounted_tip(self, module)
        hovered = hover_target[1]
        if (hovered and hovered != self.selected and not self.alert
                and board.badge_at(self, hovered, self.pointer)):
            ends = " to ".join(contact_label(self.pins, h) for h in hovered)
            status = f"Click to follow {ends}"
            if self.selected:
                status += "    •    A different wire is selected."
        if self.tips is not None:
            prompt = (
                "Click a hole for the red probe.",
                "Now click a hole for the black probe.",
                "Click a hole for a new pair.",
            )[len(self.tips)]
            if self.moving_tip is not None:
                color = ("red", "black")[self.moving_tip]
                prompt = f"Place {color}. Esc cancels."
            elif len(self.tips) == 2 and not hover_target[0]:
                handles = [base for _, _, base in board.probe_badges(self) if base]
                prompt = "Click a probe handle to move it." if len(handles) == 2 else "Use Move red or Move black."
            if focus in ("Move red", "Move black", "Swap tips", "Clear tips"):
                prompt = f"Choose {focus} to adjust the reading."
            elif focus == "Log reading":
                prompt = "Choose Log reading to save this pair."
            if hover_target[0]:
                h = hover_target[0]
                if (index := self.seated_tip(h)) is not None:
                    color, other = (("red", "Black"), ("black", "Red"))[index]
                    prompt = f"Click to move {color}. {other} stays."
                names = (rail_readout(self.circuit, h) if strip(h)[0] == "bus"
                         else self.pin_names(self.circuit.probe(h)) or "Free strip")
                status = f"{prompt}    •    {board.address(h)}    •    {names}"
            elif self.tips:
                positions = (f"{name}  {board.address(h)}" for name, h in zip(("Red", "Black"), self.tips))
                status = "    •    ".join((*positions, prompt))
                # A floating probe automatically outlines Move red/black. Keep that
                # outline and the meter visible, but yield to actual probe interactions.
                if (len(self.tips) == 2 and self.moving_tip is None and not hover_target[1]
                        and focus in (None, "Move red", "Move black")
                        and not any(r.collidepoint(self.pointer) for r in (*MOVE_TIP, CLEAR_TIPS, SWAP_TIPS))):
                    probe_status = status
            else:
                status = prompt + "    •    Esc returns to wiring."
            if focus == "Clear tips" and len(self.tips) == 1:
                status = f"Red on {board.address(self.tips[0])}    •    Choose Clear tips or press Backspace."
            elif hover_target[0] and self.occupied_tip(hover_target[0]):
                color = "red" if self.moving_tip == 0 else "black"
                status = f"This hole holds a probe. Pick a different hole for {color}."
            elif self.tip_warning and not hover_target[0]:
                status = self.tip_warning
            if (index := board.probe_handle_at(self, self.pointer)) is not None:
                color = ("Red", "Black")[index]
                label = f"{color} at {board.address(self.tips[index])}"
                if len(self.tips) == 1:
                    action = "Choose another hole for the black probe."
                elif self.moving_tip == index:
                    action = "Click again to cancel. Both probes stay here."
                else:
                    action = "Click to move this probe. The other tip stays in place."
                status = f"{label}    •    {action}"
        if pin := board.button_at(self, self.pointer):
            action = "release" if self.bits[pin] else "hold"
            state = "held" if self.bits[pin] else "released"
            status = f"Button {pin} is {state}. Shift-click to {action} it."
            if pin in self.circuit.undriven_buttons:
                power = next(m.power for m in self.circuit.unpowered_buttons if pin in m.pins)
                status = f"{pin} is {state} without power. Shift-click to {action}. " + self.power_note(power, "+")
            elif self.tips is None:
                status += " Click or drag to move it."
        elif not self.start and self.moving is None and self.moving_tip is None and not hover_target[1]:
            i = board.part_at(self, self.pointer)
            if i is not None and self.level.modules[i].label == "Closed switch":
                status = self.switch_pause or (
                    "Switch open. Click to close." if self.switch_open else "Switch closed. Click to open."
                )
                if self.tips is None:
                    status += " Drag to move it."
        if status or self.dock or self.start or self.tips is not None:
            c.box((18, 675, 905, 40), SEA, EDGE)
        width = self.gate_focus.draw(self)
        if wire := self.wire_marker or self.selected:
            width = 684
            remove = partial(self.remove_displayed_wire, wire)
            if self.wire_marker:
                rect = wire_controls.REMOVE_MARKED
                label = "Remove wire"
                if self.dock:
                    self.drawn_dock_repair = (self.circuit, wire)
                    label = "Remove [Del]"
                wire_controls.repair_key(c, rect, label, remove, wire_color=board.wire_color(self, wire))
                self.draw_marked_ends(wire)
                if self.tips is not None:
                    pg.draw.rect(c.screen, GOLD, rect.inflate(4, 2), 2, border_radius=4)
                return
            c.button(wire_controls.REMOVE_MARKED, "Remove wire", remove)
            if not self.dock:
                self.draw_move_ends(wire)
                return
        else:
            self.view.controls(c, highlight_fit=focus == "Fit")
            if not self.alert and not self.message and pg.Rect(745, 680, 172, 29).collidepoint(self.pointer):
                status = "Scroll to zoom. Drag with the middle button or Space to pan. Fit resets the view."
                # Undo can return Zoom beneath the stationary pointer that clicked Remove.
                if self.short_result and self.pointer == self.short_result.pointer:
                    idle = status
        if self.alert and self.indication and (feedback := self.marked_case):
            if self.live.inputs != feedback.inputs:
                width = 506
                if "Q0" in self.bits:
                        held = "".join(str(bit) for pin, bit in self.bits.items() if pin.startswith("Q"))
                        c.text(f"Q held at {held}", 548, 685, 15, GOLD)
                else:
                    c.button(TRY_TESTED_INPUTS, "Try tested inputs", partial(self.try_inputs, feedback.inputs),
                             GOLD, INK, shortcut="I")
            c.text(feedback.tested, 32, 677, 14, FOAM, width=width)
            c.text(feedback.result, 32, 694, 16, RED, width=width)
            return
        if self.can_rotate_resistor:
            c.button(ROTATE_RESISTOR, "Rotate   R", self.rotate_resistor)
            width = min(width, ROTATE_RESISTOR.left - 42)
        end = hover_target[0]
        showing_wire_return = c.keyboard_contact and (self.moving_wire or c.wire_drop)
        swapping = self.preview_swap
        if (self.start and end and (end != self.start or showing_wire_return) and not self.alert
                and self.tips is None and not swapping):
            draw_jumper_preview(self, end)
            return
        if self.moving_wire and not self.alert:
            status = "Pick a new pin or hole. Dashes show the proposed route. Esc cancels."
            if self.wrong_supply_end:
                status = wire_controls.wrong_end_note(self)
            elif swapping:
                status = "Preview only. The two gold ends trade places. Blue ends stay put."
        if self.tips is None and not self.moving_wire and self.moving is None and CLEAR_WIRES.collidepoint(self.pointer):
            status = "Remove all wires on every board. Undo restores them." if self.wires else "No wires to clear."
        if self.start and not self.alert and (target := self.wiring_circuit.supply_target(self.start)) and (
                not self.moving_wire or self.move_destination):
            label = self.wiring_circuit.rail_label(target)
            separate = target == self.pins.get("Z")
            pad = pg.Rect(board.point(target), (1, 1)).inflate(30, 30) if separate else board.RAIL_PADS[target[3]]
            if self.power_aim == target:
                c.button(FIND_SUPPLY, "Aim 5 V [J]", partial(self.find_supply, target), GOLD, INK, picture="aim")
                width = FIND_SUPPLY.left - 42
                status = f"From {origin}   •   Connect to {rail_name(target)}. Esc cancels."
            elif self.page != target[1] or not self.view.crop.contains(pad):
                if not self.moving_wire:
                    c.button(FIND_SUPPLY, f"Find {label}", partial(self.find_supply, target), GOLD, INK)
                    width = FIND_SUPPLY.left - 42
                status = f"From {origin}   •   Find {self.supply_name(target)}. Esc cancels."
            elif separate:
                status = f"From {origin}   •   Click the gold Z pin for −5 V. The blue rail is 0 V."
            else:
                status = f"From {origin}   •   Click the gold {label} label on {rail_name(target)}. Esc cancels."
        if self.start and not self.alert and (warning := self.wiring_circuit.supply_caution(self.start)):
            status = warning.message
        if not self.start and (power := self.power_aim):
            pin = local_pin(self.pins, power)
            self.drawn_power = power
            c.button(FIND_POWER, f"Find {pin} [J]", partial(self.find_button_power, power), GOLD, INK, picture="aim")
            board_text.show(c, (32, 676, FIND_POWER.left - 41, 38), self.input_message,
                            GOLD, maximum=17, rows=2)
            return
        color = RED if self.alert else WHITE
        if self.draw_probe_pause(width):
            return
        if c.keyboard_contact and end and not self.alert:
            contact_keys(self, status, width, aim_reading)
            return
        if placement and not self.alert:
            status, color = placement
        if tip := self.input_tip():
            status, color = tip, GOLD if self.input_pause else WHITE
        if notice := self.input_message:
            status, color = notice, GOLD
        if (c.contact_buttons is not None and width >= 700 and not c.keyboard_contact
                and not self.installing and not self.alert and not self.selected and not self.moving_wire
                and self.moving is None and self.drag is None and not self.input_message
                and not self.view.space and not self.view.pan_button):
            contact_bar.offer(self)
            width = 566
            if contact_bar.AIM[pg.K_w].collidepoint(c.contact_pointer):
                status = "Arrows move one hole. Tab jumps to the next pin. Enter places. Esc cancels."
        if replay and width >= 566 and not c.keyboard_contact:
            from battery_quest.island.tick_replay import BOARD

            c.button(BOARD, "Replay Tick [V]", replay, FOAM, INK, picture="play")
            width = BOARD.left - 42
        if lamp and not status:
            board.draw_led_direction(self, lamp, width)
            return
        # Keep the existing socket, tool and probe instructions whenever the player needs them.
        if (self.short_result and not self.alert and not self.input_message and self.mode == "play"
                and status in (idle, probe_status) and short_result.draw(self, width)):
            return
        if c.small_window:
            board_text.show(c, (32, 676, width, 38), status, color, rows=2)
            return
        if font(16).size(status)[0] > width:
            status = status.replace("    •    ", "  •  ")
        if font(14).size(status)[0] > width:
            wrap(c, status, (32, 677, width, 36), 14, color, 0)
        else:
            size = 16 if font(16).size(status)[0] <= width else 14
            c.text(status, 32, 685, size, color, width=width)

    def edit_key(self, event):
        """Handle editing shortcuts and the circuit check command."""
        if event.key in (pg.K_LEFT, pg.K_RIGHT, pg.K_x, pg.K_j):
            if (getattr(event, "repeat", False) or self.view.space or self.view.pan_button
                    or getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_SHIFT | pg.KMOD_ALT | pg.KMOD_GUI)):
                return
            if self.moving_wire:
                if event.key == pg.K_x:
                    self.c.press(wire_controls.OTHER_END.center)
                    self.other_end(self.moving_wire, self.start)
                elif event.key == pg.K_j and (target := self.move_destination):
                    self.c.press(wire_controls.FIND_MOVE.center)
                    self.find_move_socket(self.moving_wire, self.start, target)
            elif (event.key in (pg.K_LEFT, pg.K_RIGHT) and self.tips is None and not self.dock
                  and (wire := self.wire_marker or self.selected)):
                index = int(event.key == pg.K_RIGHT)
                self.c.press((MOVE_MARKED if self.wire_marker else WIRE_ENDS)[index].center)
                self.move_end(wire, wire[index], marked=bool(self.wire_marker))
        elif event.key == pg.K_l and getattr(event, "mod", 0) & pg.KMOD_CTRL:
            if not getattr(event, "repeat", False) and not event.mod & (pg.KMOD_SHIFT | pg.KMOD_ALT | pg.KMOD_GUI):
                self.tidy_wires()
        elif event.key in (pg.K_z, pg.K_y) and getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_GUI):
            if event.key == pg.K_y or event.mod & pg.KMOD_SHIFT:
                self.c.press((139, 642))
                self.history(True)
            else:
                self.c.press((56, 642))
                self.undo_or_cancel()
        elif event.key == pg.K_TAB and self.tips is None and (self.selected or self.wire_marker):
            if (not getattr(event, "repeat", False)
                    and not getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_SHIFT | pg.KMOD_ALT | pg.KMOD_GUI)):
                self.find_end(self.wire_marker or self.selected)
        elif (event.key in (pg.K_m, pg.K_s, pg.K_TAB, pg.K_v, pg.K_UP, pg.K_DOWN)
              or (event.key == pg.K_BACKSPACE and self.tips is not None)):
            modifiers = pg.KMOD_CTRL | pg.KMOD_SHIFT | pg.KMOD_ALT | pg.KMOD_GUI
            if self.meter_keys_available and not getattr(event, "repeat", False) and not getattr(event, "mod", 0) & modifiers:
                self.meter_key(event.key)
        elif event.key == pg.K_DELETE and self.dock and (wire := self.wire_marker):
            # Delete uses the same jumper that was shown on the Remove button.
            if (self.drawn_mode == "play" and self.drawn_dock_repair == (self.circuit, wire)
                    and not (self.start or self.drag or self.moving is not None or self.moving_tip is not None
                             or self.view.space or self.view.pan_button)
                    and not getattr(event, "repeat", False)
                    and not getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_SHIFT | pg.KMOD_ALT | pg.KMOD_GUI)
                    and any(rect == wire_controls.REMOVE_MARKED for rect, _ in self.c.targets)):
                self.c.press(wire_controls.REMOVE_MARKED.center)
                self.remove_displayed_wire(wire)
        elif event.key in (pg.K_DELETE, pg.K_BACKSPACE):
            if self.moving is not None:
                self.put_back(self.moving)
            else:
                self.remove(self.selected)
        elif (event.key == pg.K_f and self.can_frame and not getattr(event, "repeat", False)
              and not getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_SHIFT | pg.KMOD_ALT | pg.KMOD_GUI)):
            self.close_up()
        elif (event.key == pg.K_r and not getattr(event, "repeat", False)
              and not getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_SHIFT | pg.KMOD_ALT | pg.KMOD_GUI)):
            self.rotate_resistor()
        elif event.key in (pg.K_RETURN, pg.K_KP_ENTER) and self.drawn_mode in ("play", "flow"):
            # A canceled pulse still shows the board. A reference covers it.
            self.check()
        elif (event.key in INPUT_KEYS
              and not getattr(event, "repeat", False)
              and not getattr(event, "mod", 0) & (pg.KMOD_CTRL | pg.KMOD_SHIFT | pg.KMOD_ALT | pg.KMOD_GUI)):
            buttons = gate_buttons(self) if self.input_pause else self.numbered_buttons
            number = INPUT_KEYS[event.key]
            if number < len(buttons):
                self.toggle(buttons[number])
            elif not buttons and self.mode == "play" and number < len(placed := gate_buttons(self)):
                self.input_response(placed[number], unavailable=True)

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
