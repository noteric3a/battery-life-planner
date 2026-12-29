"""Interactive controls for the campaign and Sandbox breadboards."""

from battery_quest.common.console import INK, MINT, WHITE
from battery_quest.island.gate_focus import has_diagram
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center, stars, wrap
from battery_quest.island.island_route import COVE, SINGLE_MEMORY


def draw_controls(g, *, sandbox=False):
    """Offer a safe two-contact exercise alongside the current board's controls."""
    c = g.c
    c.board_buttons = True
    c.box((76, 46, 1128, 692), SEA, FOAM)
    c.box((77, 47, 1126, 6), MINT)
    if g.tips is not None:
        c.text("Hand probes", 110, 84, 23, SUN, True)
        c.text("Practice only    •    Red minus black", 468, 83, 18, FOAM)
        c.button((967, 70, 202, 46), "Back [Esc]", g.back, MINT, INK, picture="back")
        g.practice.draw(c, g.pointer, g.back)
        return
    c.text("Board controls", 110, 84, 23, SUN, True)
    for i, (key, label) in enumerate((
        ("F2", "Guide"), ("F3", "Parts"), ("F4", "Tasks" if not sandbox else "Readings"),
        ("F5", "Tools"), ("C", "Wire color"), ("W", "Aim wire"),
    )):
        x, y = 480 + 155 * (i % 3), 67 + 32 * (i // 3)
        c.box((x, y, 39, 25), DEEP, EDGE)
        center(c, key, (x + 20, y + 13), 15, MINT, True)
        c.text(label, x + 47, y + 2, 16, FOAM)
    c.button((967, 70, 202, 46), "Back [Esc]", g.back, MINT, INK, picture="back")
    g.practice.draw(c, g.pointer, g.back)
    placement = "Drag parts to holes. R turns resistors. Right-click to return a part."
    if sandbox or any(m.label == "Closed switch" for m in g.level.modules):
        placement += " Click a switch to flip it."
    if sandbox or any(m.is_button for m in g.level.modules):
        placement += " Use the input buttons or Shift-click a button on the board."
    if not sandbox and (g.level.open_gates or g.level.programmable):
        placement += " G compares gates." if g.level.open_gates else " P compares programs."
    elif not sandbox and g.number in (1, 2, 4, 6, 21):
        placement += " Once all paths work, B lets you try a break. Click a resistor to open or reconnect it."
    close_up = "F zooms to a part. Scroll to zoom. Pan with middle-drag or Space + drag. Fit resets."
    if sandbox:
        close_up += " Point at a part and press D to try a copy."
    elif "Q0" in g.bits:
        close_up += " Point at a memory chip and press D to practice. T ticks the clock."
    elif any(has_diagram(m) for m in g.level.modules):
        close_up += " Hover over a gate pin to see its signal. Press D to try a copy."
    if not sandbox and g.bits and "Q0" not in g.bits:
        keys = ", ".join(f"{j} for {pin}" for j, pin in enumerate(g.bits, 1))
        close_up += f" Press {keys}."
    if sandbox or "M" in g.level.pins:
        close_up += " M opens hand probes."
        if not sandbox and "W" in g.level.pins:
            close_up += " Up holds the crest. Down holds the trough."
        elif not sandbox and len(g.probes) > 1:
            close_up += " V takes the next meter reading."
    connect = "Click two pins or holes to wire. Aim [W]: Tab for pins, arrows for holes, Enter to pick. Esc cancels."
    if sandbox:
        connect += " T opens the truth table. Choose a row with Up or Down and press Enter."
    else:
        if "Q1" in g.bits:
            connect += " Click D or Q to find a chip. Click a lamp in Now or After Tick to trace it."
        elif g.number in COVE:
            connect += " Click a reading like D2 (I) to find its pin."
        elif g.number in SINGLE_MEMORY:
            connect += " Click D0 or Q0 on the card to find that pin."
        else:
            connect += " While wiring, click a placed card to find its pins."
    boards = "Only B1 starts with 5 V and 0 V. Add a board with +. "
    if sandbox or g.level.table:
        boards += "Join matching rail labels across boards. Find 5 V or Find 0 V reveals a hidden supply."
    else:
        boards += "Switch boards while holding a wire. Each five-hole strip ends at the center gap."
    edit = ("Right-click a wire to remove it. Click it or both ends to select it. Choose Move, then pick a new hole. "
            "Esc cancels. Undo restores the wire.")
    if not sandbox and not g.number:
        edit = ("Click a wire or click its two ends again. Pick a color or choose Remove wire. "
                "Esc brings back the zoom buttons. Undo reverses an edit.")
    if g.practice.repair:
        connect = "In the repair, click two empty holes. W starts Aim. Arrows move, Tab crosses the gap and Enter picks."
        edit = "Click either plug to move it. Z lifts the last end. Press Z again to cancel. R clears the practice wire."
    sections = (
        ("Place and move parts", placement),
        ("Connect two points", connect),
        ("Edit a wire", edit),
        ("Look closer", close_up),
        ("Connect boards", boards),
    )
    for i, (title, text) in enumerate(sections):
        y = 145 + 99 * i
        c.text(title, 619, y, 16, MINT, True)
        wrap(c, text, (619, y + 25, 549, 67), 17, WHITE, 3)
    c.box((110, 646, 1059, 67), DEEP, EDGE)
    if g.practice.repair:
        wrap(c, "Locks mark occupied holes. Try as many repairs as you like. Esc returns to your board unchanged.",
             (134, 656, 1010, 49), 17, FOAM, 4)
        return
    if sandbox or not g.number:
        note = (
            "A gold lock marks a held button. F2 shows the side panel and the live readings. "
            "Run circuit traces your wiring. V rechecks your last probe positions. Sandbox autosaves."
            if sandbox
            else "The tutorial is for practice. Follow the gold rings to connect the resistor and LED. "
            "Choose Check circuit to trace the current and see what to fix. No stars are at stake."
        )
        wrap(
            c,
            note,
            (134, 656, 1010, 49),
            17,
            FOAM,
            4,
        )
        return
    stars(c, 183, 678, 18, 3)
    wrap(
        c,
        "Check and Explain [H] are free. Extra wires cost half a star and each paid hint costs one. "
        "You always earn at least one star. Look for a free shorter-route preview at the end.",
        (266, 656, 880, 49),
        17,
        FOAM,
        4,
    )
