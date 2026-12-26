"""Short, free coaching for a failed campaign check."""

from battery_quest.island import island_board as board


def checked_contact(game):
    """Keep the explanation tied to the actual marked connection."""
    if (game.mode != "play" or not game.number or not game.alert or not game.indication
            or game.missed_tick or game.start or game.moving is not None or game.tips is not None):
        return
    target = game.reviewed_hole or (game.marked_hole if game.marked_case or game.pier_checked else None)
    if (target and game.page == target[1] and game.indication[0] == board.point(target)
            and game.view.crop.collidepoint(game.indication[0])):
        return target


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
            "An output depends on the signals reaching its gate. A missing signal is different from zero.",
            "Choose one failing row. Change one input and follow its signal toward the output.",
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
    if circuit.floating_input and game.pins[circuit.floating_input] == target:
        return (
            f"Check found that {pin} has no definite signal.",
            "An open input is neither zero nor one. A gate needs definite signals to do its job.",
            "Follow the connections at the marker. Look for the point where the signal path stops.",
        )
    if game.marked_wire:
        return (
            "Check marked one end of a jumper that affects the result.",
            "A jumper joins whole strips. Its effect depends on every part connected to either strip.",
            "Trace both ends before moving anything. Try one change, then check the result again.",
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
