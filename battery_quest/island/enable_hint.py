"""Compare the enable pin with power and data on a checked NOT gate."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, RED, TILE, WHITE
from battery_quest.common.wiring import strip
from battery_quest.island.gate_display import TRACE, moving_bit
from battery_quest.island.gate_hint_output import draw_output
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_parts import CHIP_COLORS, ENABLED, symbol
from battery_quest.island.practice_choice import choose, draw_choice


OPTIONS = tuple(pg.Rect(148, 188 + 106 * i, 249, 64) for i in range(3))
SOURCES = (pg.Rect(430, 197, 108, 46), pg.Rect(430, 303, 108, 46), pg.Rect(593, 293, 126, 49))
ENABLE_Y, DATA_Y = 386, 317
POWER_INK = "#ff9a86"


def disabled_gate_at(game, target):
    """Identify the powered NOT at Check's marker even if IN is also open."""
    circuit, pins = game.circuit, game.pins
    if (not target or circuit.fault_hole != target or circuit.short or circuit.bare_leds
            or circuit.gate_supply_faults or circuit.unpowered_buttons or not game.live):
        return
    matches = []
    for gate in circuit.blocks:
        if gate.op != "NOT" or not gate.enable or gate.enable not in pins:
            continue
        if circuit.enable_fault and circuit.enable_fault[0] != gate.enable:
            continue
        terminal = pins[gate.enable]
        marked_wire = circuit.fault_wire and target in circuit.fault_wire and strip(target) == strip(terminal)
        marked_rail = circuit.missing_feed == "-" and circuit.net(target) == circuit.nodes[gate.enable]
        if target == terminal or marked_wire or marked_rail:
            matches.append(gate)
    if len(matches) != 1:
        return
    gate = matches[0]
    if circuit.nodes.get(gate.power) != circuit.nodes.get("+"):
        return
    if any(row.levels.get(gate.enable) != 0 for row in circuit.rows):
        return gate


def enable_at(game, target):
    """Only offer the practice when a real test row can supply its input."""
    if game.marked_case or not (gate := disabled_gate_at(game, target)):
        return
    circuit = game.circuit
    # A button can enable the chip in the live row but disable it during Check.
    for row in (game.live, *circuit.rows):
        signal, en = (row.levels.get(pin) for pin in (gate.pins[0], gate.enable))
        if signal in (0, 1) and en in (None, 1):
            example = ""
            if row.inputs != game.live.inputs:
                inputs = zip(circuit.lesson.inputs.split(), row.inputs, strict=True)
                example = " with " + ", ".join(f"{pin}={value}" for pin, value in inputs)
            return EnablePractice(gate, signal, en, example, unwired=circuit.unwired(gate.enable))


class EnablePractice:
    """The example has fixed power and independently adjustable IN and EN."""

    def __init__(self, gate, data, en, example, *, unwired):
        self.gate, self.data, self.en = gate, data, en
        self.changed = None
        self.visible = False
        self.choice = None
        if unwired:
            fault = f"No wire reaches {gate.enable} (EN)."
            followup = f"Back on your board, start a wire at {gate.enable}."
        else:
            fault = (f"{gate.enable} has no signal at the marked connection." if en is None
                     else f"Check found {gate.enable} high in a test{example}.")
            followup = f"Back on your board, follow {gate.enable} from the marker."
        self.lines = (
            f"{fault} {gate.power} still powers NOT.",
            "Try EN Low, EN High, and Flip IN. When can OUT send a bit?",
            f"{followup} What voltage enables NOT?",
        )

    @property
    def output(self):
        return 1 - self.data if self.en == 0 else None

    def reply(self):
        out = self.gate.pins[-1]
        if self.en is None:
            return Reaction(f"EN has no signal. The gate has power, but we can't tell what {out} sends.", "?")
        if self.en == 1:
            return Reaction(f"High EN disables NOT. {out} is disconnected even with power at {self.gate.power}.", "!")
        if self.output == 0:
            return Reaction(f"Low EN enables NOT. IN is high, so {out} sends a real 0 V.")
        return Reaction(f"Low EN enables NOT. IN is low, so {out} sends a 1.")

    def event(self, c, page, event):
        if page != 1 or (choice := choose(event, OPTIONS, SOURCES)) is None:
            return False
        if choice < 2:
            self.en = choice
        else:
            self.data ^= 1
        self.choice = choice
        self.changed = c.animation_time
        c.press(OPTIONS[choice].center)
        return True

    def draw(self, c, page, age):
        if page != 1:
            self.visible = False
            return False
        if not self.visible:
            self.visible = True
            self.changed = c.animation_time
        elapsed = None if c.reduced_motion else c.animation_time - self.changed
        c.box((109, 75, 1062, 489), DEEP, MINT)
        c.box((117, 83, 1046, 473), SEA, EDGE)
        c.text("Power and enable", 148, 113, 22, SUN, True)
        c.text("Practice only  /  Your board stays put", 739, 114, 20, WHITE)
        c.box((141, 155, 999, 3), EDGE)
        c.box((413, 173, 720, 356), "#0e3b45", EDGE)
        self._wires(c, elapsed)
        self._gate(c, elapsed)
        for i, title in enumerate(("EN Low · 0 V", "EN High · 5 V", "Flip IN")):
            draw_choice(c, OPTIONS[i], i + 1, title, GOLD if i == self.en else TILE,
                        contact=SOURCES[i], picture="swap" if i == 2 else None)
        return True

    def _wires(self, c, elapsed):
        for i, source in enumerate(SOURCES[:2]):
            c.box(source, DEEP, MINT if i == self.en else EDGE)
            c.box(source.inflate(-8, -8), "#1e6693" if not i else "#a8444b")
            center(c, f"{5 * i} V", source.center, 22, WHITE, True)
            pg.draw.circle(c.screen, TRACE[i] if i == self.en else EDGE, source.midright, 6)
        data = self.gate.pins[0]
        port = SOURCES[2]
        c.box(port, DEEP, TRACE[self.data])
        center(c, f"{data} (IN)", (port.centerx, 304), 21, WHITE)
        center(c, self.data, (port.centerx, 329), 20, TRACE[self.data], True)
        data_path = (port.midright, (756, DATA_Y))
        _lead(c, data_path, TRACE[self.data])

        if self.en is None:
            tip = (567, ENABLE_Y)
            _lead(c, ((488, ENABLE_Y), (527, ENABLE_Y)), EDGE)
            pg.draw.circle(c.screen, EDGE, (527, ENABLE_Y), 8, 3)
            _dashes(c, tip[0], 756, ENABLE_Y)
            pg.draw.circle(c.screen, DEEP, tip, 9)
            pg.draw.circle(c.screen, TRACE[None], tip, 8, 3)
            if elapsed is not None and elapsed < .31:
                pg.draw.circle(c.screen, SUN, tip, 16 + round(24 * elapsed), 2)
        else:
            start = SOURCES[self.en].midright
            path = (start, (556, start[1]), (556, ENABLE_Y), (756, ENABLE_Y))
            _lead(c, path, TRACE[self.en])
            if self.choice != 2 and elapsed is not None and elapsed < .4:
                moving_bit(c.screen, path, self.en, elapsed / .4, stop=11, size=6)
        if self.choice == 2 and elapsed is not None and elapsed < .34:
            moving_bit(c.screen, data_path, self.data, elapsed / .34, size=5)
        c.box((595, 348, 126, 34), DEEP, TRACE[self.en])
        mark = "?" if self.en is None else self.en
        center(c, f"{self.gate.enable} (EN)  {mark}", (658, 365), 20, WHITE)

    def _gate(self, c, elapsed):
        enabled = self.en == 0
        color = ENABLED if enabled else RED
        c.box((735, 233, 185, 179), DEEP, color)
        c.box((740, 238, 175, 169), "#081e2d", EDGE)
        c.box((745, 244, 165, 27), SEA)
        center(c, "NOT", (827, 258), 21, CHIP_COLORS["NOT"], True)
        power = self.gate.power
        _lead(c, ((826, 225), (826, 244)), POWER_INK)
        c.box((726, 187, 202, 38), DEEP, POWER_INK)
        center(c, f"Power  {power}   5 V", (827, 205), 22, WHITE)
        art = pg.transform.scale_by(symbol("NOT"), 8)
        if not enabled:
            art.set_alpha(115)
        c.screen.blit(art, art.get_rect(center=(825, DATA_Y)))
        _lead(c, ((735, DATA_Y), (766, DATA_Y)), TRACE[self.data])
        if self.en is None:
            _dashes(c, 735, 768, ENABLE_Y)
        else:
            _lead(c, ((735, ENABLE_Y), (768, ENABLE_Y)), TRACE[self.en])
        pg.draw.circle(c.screen, color, (786, ENABLE_Y), 7)
        state = {None: "Waiting", 0: "Enabled", 1: "Disabled"}[self.en]
        center(c, state, (852, ENABLE_Y), 23, WHITE)
        out = self.output
        if out is None:
            _dashes(c, 884, 928, DATA_Y)
            _dashes(c, 946, 966, DATA_Y)
        else:
            path = ((884, DATA_Y), (966, DATA_Y))
            _lead(c, path, TRACE[out])
            if elapsed is not None and .4 <= elapsed < .78:
                moving_bit(c.screen, path, out, (elapsed - .4) / .38, size=6)
        cause = "EN open" if self.en is None else "EN high"
        draw_output(c, self.gate.pins[-1], out, cause, elapsed, arrival=.78, y=DATA_Y)
        note = {None: "EN is open. Give it a 0 or 1 to see what OUT does.",
                0: "EN is low. The powered gate sends the opposite of IN.",
                1: "EN is high. The powered gate stops driving OUT."}[self.en]
        c.box((428, 471, 687, 42), DEEP, EDGE)
        center(c, note, (772, 492), 20, FOAM)


def _lead(c, path, color):
    pg.draw.lines(c.screen, DEEP, False, path, 10)
    pg.draw.lines(c.screen, color, False, path, 5)


def _dashes(c, left, right, y):
    for x in range(left, right, 10):
        c.box((x, y - 2, min(6, right - x), 4), TRACE[None])
