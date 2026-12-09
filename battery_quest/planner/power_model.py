"""Battery Life and Power Budget Planner | ENGR 130, Eric Cheung.

AI assistance: OpenAI Codex helped implement the battery model and workbench.
"""

from dataclasses import dataclass
from math import isfinite

from calculations import (
    average_current_ma,
    milliamps_to_amps,
    power,
    remaining_energy_wh,
    runtime_hours,
    total_power,
    usable_energy_wh,
)


def positive(label, value):
    """Reject nonfinite and nonpositive measurements with a labeled error."""
    if not isfinite(value) or value <= 0:
        raise ValueError(f"{label} must be finite and greater than zero.")


@dataclass(frozen=True)
class Component:
    """Describe a single electrical load for the runtime calculation."""

    name: str
    active_ma: float
    sleep_ma: float
    duty: float
    rail_v: float | None = None  # Use the scenario rail when unspecified.

    def validate(self):
        """Check the load name, currents, duty fraction and optional rail voltage."""
        if not self.name.strip():
            raise ValueError("Enter a component name.")
        if any(not isfinite(i) or i < 0 for i in (self.active_ma, self.sleep_ma)):
            raise ValueError("Currents must be finite and at least zero (mA).")
        if not 0 <= self.duty <= 1:
            raise ValueError("Duty cycle must be between 0 and 100%.")
        if self.rail_v is not None:
            positive("Component rail voltage", self.rail_v)

    def average_ma(self):
        """Weight active and sleep currents by the duty fraction."""
        return average_current_ma(self.active_ma, self.sleep_ma, self.duty)


@dataclass(frozen=True)
class Supply:
    """Capture pack capacity, voltages and conversion efficiency."""

    capacity_mah: float = 2200
    battery_v: float = 7.4
    rail_v: float = 5.0
    efficiency: float = 0.90
    product: str | None = None

    def validate(self):
        """Check pack and rail ratings and constrain conversion efficiency."""
        positive("Capacity", self.capacity_mah)
        positive("Battery voltage", self.battery_v)
        positive("Default rail voltage", self.rail_v)
        if not 0 < self.efficiency <= 1:
            raise ValueError("Efficiency must be greater than 0 and at most 100%.")


@dataclass
class Estimate:
    """Report a simulated load's power demand and expected runtime."""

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
        """Return usable energy at the requested time, clamped at depletion."""
        if hours >= self.runtime_h:
            return 0.0
        return remaining_energy_wh(self.usable_wh, self.load_w, hours)


def calculate_power(components, rail_v):
    """Average power of each load at its input rail in watts."""
    powers = {}
    for part in components:
        current_a = milliamps_to_amps(part.average_ma())
        powers[part.name] = power(current_a, part.rail_v or rail_v)
    return powers


def estimate_runtime(supply, load_w):
    """Convert the pack rating to usable energy and hours at constant load."""
    usable_wh = usable_energy_wh(supply.capacity_mah, supply.battery_v, supply.efficiency)
    positive("Usable energy", usable_wh)
    if not isfinite(load_w) or load_w < 0:
        raise ValueError("Load power is outside the supported range.")
    hours = runtime_hours(usable_wh, load_w)
    if load_w > 0:
        positive("Runtime", hours)
    return usable_wh, hours


def estimate(name, supply, components, target_h):
    """Validate one configuration and aggregate its per-component power budget."""
    positive("Target hours", target_h)
    supply.validate()
    if not components:
        raise ValueError("Connect both jumpers on at least one load.")
    if len({p.name.casefold() for p in components}) != len(components):
        raise ValueError("Each component needs a unique name.")
    for part in components:
        part.validate()
    powers = calculate_power(components, supply.rail_v)
    load_w = total_power(powers.values())
    usable_wh, hours = estimate_runtime(supply, load_w)
    return Estimate(name, supply, components, powers, load_w, usable_wh, hours, target_h)


def compare_scenarios(inputs, target_h):
    """Evaluate each named supply and load schedule against the shared goal."""
    return [estimate(name, supply, parts, target_h) for name, supply, parts in inputs]
