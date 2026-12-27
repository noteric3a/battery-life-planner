"""State for a two-input FPGA practice board with a clocked output."""

from dataclasses import dataclass, field


def jk_sample(inputs: int, q: int) -> int:
    """Read J, K and the old Q together on a rising edge."""
    j, k = divmod(inputs, 2)
    return (j & (1 - q)) | ((1 - k) & q)


def sample_bit(kind: str, inputs: int, q: int) -> int:
    """Use the same rising-edge rules in Clock Lab and its single-tick experiments."""
    if kind == "D":
        return inputs
    if kind == "T":
        return q ^ inputs
    if kind == "JK":
        return jk_sample(inputs, q)
    raise ValueError(kind)


@dataclass
class Board:
    """Use A and B as the row number, with A as the most significant bit."""

    inputs: int = 0
    draft: int = 0
    active: int = 0
    q: int = 0
    tested: set[int] = field(default_factory=set)

    @property
    def live(self) -> int:
        return (self.active >> self.inputs) & 1

    @property
    def draft_changes(self) -> int:
        """Bit mask of rows whose draft and programmed outputs differ."""
        return self.active ^ self.draft

    @property
    def dirty(self) -> bool:
        return bool(self.draft_changes)

    @property
    def checks_to_clear(self) -> set[int]:
        """Previously checked rows that would lose their result on Load."""
        changed = self.draft_changes
        return {row for row in self.tested if changed & (1 << row)}

    def flip(self, index: int) -> None:
        """Toggle input 0 (A) or input 1 (B)."""
        self.inputs ^= 0b10 >> index

    def edit(self, row: int) -> None:
        """Toggle the draft result for this row."""
        self.draft ^= 1 << row

    def load(self) -> None:
        """Program the draft and retain checks for rows whose output stayed the same."""
        self.tested = self.tested - self.checks_to_clear
        self.active = self.draft

    def tick(self) -> None:
        """Store the current programmed result at the rising edge."""
        self.q = self.live

    def check(self, target: int) -> bool:
        """Check the programmed row against the target truth-table mask."""
        self.tested.add(self.inputs)
        expected = (target >> self.inputs) & 1
        return self.live == expected

    def matched(self, target: int) -> set[int]:
        """Return the rows already checked that match the target mask."""
        different = self.active ^ target
        return {row for row in self.tested if not (different & (1 << row))}


@dataclass(frozen=True)
class PulseEdge:
    """A single observed rising edge, kept even when the plot scrolls past it."""

    inputs: int
    live: int
    before: int
    saved: int


@dataclass
class PulseTrial:
    """Compare a caught pulse with one entirely between rising clock edges."""

    phase: str = "catch"
    samples: list[tuple[str, int, int]] = field(default_factory=lambda: [("Start", 0, 0)])
    caught: PulseEdge | None = None
    missed: PulseEdge | None = None

    def observe(self, action: str, board: Board) -> None:
        """Record the real circuit after each switch or tick, independent of paint time."""
        self.samples.append((action, board.live, board.q))
        del self.samples[:-7]  # Six visible actions and the state entering the graph.
        if self.phase == "catch" and action == "Tick" and board.q and self.caught is None:
            self.caught = PulseEdge(board.inputs, board.live, self.samples[-2][2], board.q)
        if self.phase == "catch" and board.q and not board.live:
            self.phase = "clear"
        elif self.phase == "clear" and action == "Tick" and not board.live:
            self.phase = "pulse"
        elif self.phase == "pulse" and board.live:
            self.phase = "sample"
        elif self.phase == "sample" and action == "Tick":
            self.phase = "clear" if board.q else "won"
            if self.phase == "won":
                self.missed = PulseEdge(board.inputs, board.live, self.samples[-2][2], board.q)
