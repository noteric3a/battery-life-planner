"""Free coaching for a failed campaign check or an open meter probe."""

import pygame as pg

from battery_quest.common import board_buttons, board_text
from battery_quest.common.console import INK, MINT, TILE, WHITE
from battery_quest.island import guide_buttons, island_board as board
from battery_quest.island.island_hint import EXPLAIN
from battery_quest.island.probe_hint import PROBES, open_contact


def marked_contact(game):
    """A checked contact on this board stays marked when the camera moves."""
    if (game.mode != "play" or not game.number or not game.alert or not game.indication
            or game.missed_tick or game.start or game.moving is not None or game.tips is not None):
        return
    if getattr(game, "mooring_reading", None) and game.marked_case and game.wire_marker:
        # The move marks the loose end. Explain illustrates the receiver.
        target = game.pins[game.marked_case.pin]
        if target[1] == game.page:
            return target
    target = game.reviewed_hole or (game.marked_hole if game.marked_case or game.pier_checked else None)
    if target and game.page == target[1] and game.indication[0] == board.point(target):
        return target


def checked_contact(game):
    """A guide can only point at a contact inside the painted board."""
    target = marked_contact(game)
    if target and game.view.crop.collidepoint(board.point(target)):
        return target


def review_target(game):
    """Use the active tool to choose the contact for Find or Explain."""
    if game.tips is not None:
        return open_contact(game, include_hidden=True)
    return marked_contact(game)


def explain_label(game):
    """Name the probe by color or the exact checked pin or hole."""
    target = review_target(game)
    if target and not game.view.crop.collidepoint(board.point(target)):
        if game.tips:
            color = PROBES[game.tips.index(target)][0]
            return f"Find {color.lower()}"
        address = board.address(target).partition(" / ")[2]
        pin = next((name for name, h in game.pins.items() if h == target), address)
        return f"Find {pin}"
    return "Explain"


def review_button(game, rect, *, action=None, hot=None, accent=True):
    """Keep the H key and the free label legible on all three board layouts."""
    c = game.c
    pressed = c.press_point and EXPLAIN.collidepoint(c.press_point)
    age = c.press_age if pressed else -1
    fill, ink = (MINT, INK) if accent else (TILE, WHITE)
    if action is not None:
        c.game_button(EXPLAIN, "", action, fill, ink)
    else:
        board_buttons.draw(c, rect, "", fill, ink, hot=hot, age=age)
    depth = board_buttons.face_depth(None if c.reduced_motion else age)
    area = rect.inflate(-16, -10).move(0, depth - 1)
    cap = guide_buttons.keycap("H")
    if cap.get_height() > area.h:
        cap = pg.transform.scale_by(cap, area.h / cap.get_height())
    c.screen.blit(cap, cap.get_rect(midright=area.midright))
    area.width -= cap.get_width() + 4
    board_text.show(c, area, f"{explain_label(game)} · Free", ink, 24, centered=True)


def lessons(game, target):
    """Explain the result and one way to investigate it without supplying a layout."""
    circuit = game.circuit
    pin = next((name for name, h in game.pins.items() if h == target), board.address(target))
    if circuit.short:
        return (
            "Check found two signals sharing a path that should keep them separate.",
            "Contacts on the same strip already share a signal, even without a jumper.",
            "Follow the marked strip and its wires. Look for where the two paths first meet.",
        )
    if circuit.bare_leds:
        return (
            "Check found a lamp path without a resistor in it.",
            "A resistor limits current when it sits in the same path as the lamp.",
            "Trace the path through the marked lamp. Can current get around its resistor?",
        )
    if game.marked_case:
        return (
            game.marked_case.result,
            "The output follows the signals reaching the parts. Compare this row with the target.",
            "Choose one failing row. Change one input and follow its signal toward the output.",
        )
    if circuit.memory_bypass:
        return (
            "The saved bit goes from Q0 back to D0. Tick keeps the same bit.",
            "Follow the path into D0. Does it go through the NOT gate?",
            "For the lamp to alternate, D0 must be the opposite of Q0 before each Tick.",
        )
    if pin.startswith("D") and pin[1:].isdigit() and "Q0" in game.bits:
        return (
            f"Check stopped at {pin}, a memory input.",
            "Tick stores the signal arriving at that input. An open input gives Tick nothing to store.",
            "Trace the marked input back toward its signal. Look for a break, then check again.",
        )
    if circuit.missing_feed or circuit.gate_supply_faults or circuit.unpowered_buttons:
        return (
            "Check found a supply problem at the marker.",
            "A gate or button needs a complete power path before its output can carry a signal.",
            "Follow the marked supply path. Check where the jumper and its strip actually lead.",
        )
    if (clue := game.logic_check) and clue.unwired and target == circuit.fault_hole:
        enable = clue.gate.enable
        return (
            f"No wire reaches {enable} (EN). {clue.gate.power} still powers NOT.",
            "EN needs a definite signal before OUT can send a bit.",
            f"Start a wire at {enable}. What signal should EN get?",
        )
    if circuit.floating_input and game.pins[circuit.floating_input] == target:
        return (
            f"Check found that {pin} has no definite signal.",
            "An open input is neither zero nor one. A gate needs definite signals to do its job.",
            "Follow the connections at the marker. Look for the point where the signal path stops.",
        )
    if game.checked_optical_parallel:
        return (
            "Your two resistors share both ends. Each branch can feed the emitter.",
            "A series circuit lights it too. Which layout stays lit if one resistor opens?",
            "On the board, choose Compare paths [B]. Try opening either resistor.",
        )
    if game.checked_buoy_banks:
        return (
            "Both buoys share the same two resistors.",
            "Can a break at one resistor turn off just one buoy?",
            "On the board, choose Try a break [B]. Test either resistor in the copy.",
        )
    if game.marked_wire:
        repair = game.pier_fix
        if game.number == 4 and repair and repair.split and game.marked_wire == repair.wire:
            return (
                "Both buoys light on one loop. A break in that loop turns both off.",
                "Each buoy needs its own path. A break in one path leaves the other buoy lit.",
                "On the board, choose Try a break [B]. What stays lit if you open one resistor?",
            )
        if (game.number == 3 and game.marked_wire == circuit.fault_wire
                and circuit.nodes.get("S1") == circuit.nodes.get("S2") == circuit.net(game.marked_wire[0])):
            return (
                "Opening the switch breaks one path. Why can the lamp still light?",
                "A second path joins the same switch contacts. Current can go around the gap.",
                "Trace the marked jumper. Change one connection, then try the switch again.",
            )
        return (
            "Check marked one end of a jumper that affects the result.",
            "A jumper joins whole strips. Its effect depends on every part connected to either strip.",
            "Trace both ends before moving anything. Try one change, then check the result again.",
        )
    if (game.number == 6 and len(circuit.parts) == len(circuit.lesson.modules)
            and circuit.lit and circuit.single_chain()):
        return (
            "Both resistors sit on one path through the lit coral. In series, their resistance adds.",
            "In parallel, the paths split before the resistors and join again afterward.",
            "On the board, choose Try a break [B]. What stays lit if you open one resistor?",
        )
    if any(part.ohms and pin in part.pins for part in circuit.parts):
        return (
            f"Check marked {pin}, one end of a resistor.",
            "Current needs a complete path through both ends of the resistor.",
            "Trace the strip at the marker. Then follow the path from the other end of this resistor.",
        )
    return (
        "Check marked a place to start tracing the circuit.",
        "A working path has to continue through each part. Nearby contacts do not always share a strip.",
        "Follow the marked connection one part at a time. Look for a gap or an unexpected turn.",
    )
