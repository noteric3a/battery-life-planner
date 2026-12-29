"""A one-board selector built from the lesson's stock parts and jumpers."""

from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole, normalized_wire
from battery_quest.island.island_circuit import Circuit, pin_holes


SELECTOR_STOP = 14


_SLOTS = (
    (0, 4, 2),   # A, B and C buttons
    (0, 6, 6),   # NOT, below C
    (0, 10, 2),  # AND for A
    (0, 15, 2),  # AND for B
    (0, 20, 2),  # OR combines the selected paths
    (0, 24, 7),  # Signpost lamp
    (0, 26, 3),  # Series resistor
)

# Each end is a physical column and row on board 0. The plugs leave all the
# named pads exposed, including the four distinct connections on the NOT gate.
_JUMPERS = (
    ((2, 1), (8, 1)),    # A to P1
    ((4, 0), (15, 0)),   # B to T2
    ((5, 7), (6, 1)),    # C to N1
    ((6, 0), (13, 0)),   # C to T1
    ((7, 7), (10, 1)),   # N to P2
    ((12, 1), (18, 1)),  # P to O1
    ((17, 0), (20, 0)),  # T to O2
    ((22, 1), (23, 8)),  # O to L
    ((24, 2), (25, 8)),  # R1 to K
    ((28, TOP_MINUS), (28, 0)),  # Ground to R2
    ((3, TOP_PLUS), (3, 0)),     # Power to PWR
    ((0, TOP_PLUS), (6, 7)),     # Power to N+
    ((0, TOP_MINUS), (8, 7)),    # Ground to N- (EN)
    ((9, TOP_PLUS), (9, 0)),     # Power to P+
    ((10, TOP_MINUS), (11, 0)),  # Ground to P-
    ((14, TOP_PLUS), (14, 0)),   # Power to T+
    ((16, TOP_MINUS), (16, 0)),  # Ground to T-
    ((19, TOP_PLUS), (19, 0)),   # Power to O+
    ((21, TOP_MINUS), (21, 0)),  # Ground to O-
)


def install(g):
    """Place the working selector on a fresh Choose a route attempt."""
    g.slots = list(_SLOTS)
    g.wires = dict.fromkeys(_jumpers(), "Auto")
    g.bits.update(A=0, B=0, C=0)
    g.update()


def _jumpers():
    return tuple(normalized_wire(hole(0, *a), hole(0, *b)) for a, b in _JUMPERS)


def service_circuit(lesson, grounded=None):
    """Isolate a data lead from its button before wiring its gate end to 0 V."""
    pins = pin_holes(lesson, _SLOTS)
    wires = list(_jumpers())
    if grounded:
        index, gate = {"A": (0, "P1"), "B": (1, "T2")}[grounded]
        wires[index] = normalized_wire(pins["-"], pins[gate])
    return Circuit(lesson, pins, wires)
