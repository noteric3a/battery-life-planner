"""Battery Life and Power Budget Planner | ENGR 130, Eric Cheung.

AI assistance: OpenAI Codex helped implement the battery model and workbench.
"""

from dataclasses import dataclass
from math import inf, isfinite


def positive(label, value):
    if not isfinite(value) or value <= 0:
        raise ValueError(f"{label} must be finite and greater than zero.")


@dataclass(frozen=True)
class Component:
    name: str
    active_ma: float
    sleep_ma: float
    duty: float
    rail_v: float | None = None  # Use the scenario rail when unspecified.

    def validate(self):
        if not self.name.strip():
            raise ValueError("Enter a component name.")
        if any(not isfinite(i) or i < 0 for i in (self.active_ma, self.sleep_ma)):
            raise ValueError("Currents must be finite and at least zero (mA).")
        if not 0 <= self.duty <= 1:
            raise ValueError("Duty cycle must be between 0 and 100%.")
        if self.rail_v is not None:
            positive("Component rail voltage", self.rail_v)

    def average_ma(self):
        return self.active_ma * self.duty + self.sleep_ma * (1 - self.duty)


@dataclass(frozen=True)
class Supply:
    capacity_mah: float = 2200
    battery_v: float = 7.4
    rail_v: float = 5.0
    efficiency: float = 0.90
    product: str | None = None

    def validate(self):
        positive("Capacity", self.capacity_mah)
        positive("Battery voltage", self.battery_v)
        positive("Default rail voltage", self.rail_v)
        if not 0 < self.efficiency <= 1:
            raise ValueError("Efficiency must be greater than 0 and at most 100%.")


@dataclass
class Estimate:
    name: str
    supply: Supply
    components: list[Component]
    power_w: dict[str, float]
    load_w: float
    usable_wh: float
    runtime_h: float
    target_h: float
    fit_status: str = ""

    def remaining_wh(self, hours):
        return max(0.0, self.usable_wh - self.load_w * hours)


def calculate_power(components, rail_v):
    """Average power of each load at its input rail in watts."""
    return {p.name: p.average_ma() / 1000 * (p.rail_v or rail_v) for p in components}


def estimate_runtime(supply, load_w):
    usable_wh = supply.capacity_mah / 1000 * supply.battery_v * supply.efficiency
    positive("Usable energy", usable_wh)
    if not isfinite(load_w) or load_w < 0:
        raise ValueError("Load power is outside the supported range.")
    if load_w == 0:
        return usable_wh, inf
    hours = usable_wh / load_w
    positive("Runtime", hours)
    return usable_wh, hours


def estimate(name, supply, components, target_h):
    positive("Target hours", target_h)
    supply.validate()
    if not components:
        raise ValueError("Connect both jumpers on at least one load.")
    if len({p.name.casefold() for p in components}) != len(components):
        raise ValueError("Each component needs a unique name.")
    for part in components:
        part.validate()
    powers = calculate_power(components, supply.rail_v)
    load_w = sum(powers.values())
    usable_wh, hours = estimate_runtime(supply, load_w)
    return Estimate(name, supply, components, powers, load_w, usable_wh, hours, target_h)


def compare_scenarios(inputs, target_h):
    return [estimate(name, supply, parts, target_h) for name, supply, parts in inputs]
