"""State for a two-input FPGA practice board with a clocked output."""

from dataclasses import dataclass, field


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
    def dirty(self) -> bool:
        return self.draft != self.active

    def flip(self, index: int) -> None:
        """Toggle input 0 (A) or input 1 (B)."""
        self.inputs ^= 0b10 >> index

    def edit(self, row: int) -> None:
        """Toggle the draft result for this row."""
        self.draft ^= 1 << row

    def load(self) -> None:
        """Program the draft and retain checks for rows whose output stayed the same."""
        changed = self.active ^ self.draft
        self.tested = {row for row in self.tested if not (changed & (1 << row))}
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
