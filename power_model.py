"""Battery Life and Power Budget Planner | ENGR 130, Eric Cheung.

AI assistance: OpenAI Codex generated this implementation from the proposal.
"""

from dataclasses import dataclass
from math import inf, isfinite


@dataclass
class Component:
    name: str
    active_ma: float
    sleep_ma: float
    duty: float  # Fraction of time active, from 0 to 1.


@dataclass
class Supply:
    capacity_mah: float = 2200
    battery_v: float = 7.4
    rail_v: float = 5.0
    efficiency: float = 0.90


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

    def remaining_wh(self, hours):
        """Estimated usable energy left after a specified time."""
        return max(0.0, self.usable_wh - self.load_w * hours)


def validate_inputs(supply, components, target_h):
    """Check input units and ranges before doing any power calculations."""
    positive_values = {
        "Capacity (mAh)": supply.capacity_mah,
        "Battery voltage (V)": supply.battery_v,
        "Regulated rail voltage (V)": supply.rail_v,
        "Target runtime (h)": target_h,
    }
    for label, value in positive_values.items():
        if not isfinite(value) or value <= 0:
            raise ValueError(f"{label} must be a finite number greater than zero.")
    if not 0 < supply.efficiency <= 1:
        raise ValueError("Efficiency must be a fraction greater than 0 and at most 1 (e.g., 0.90).")
    if not components:
        raise ValueError("Include at least one component in the CSV.")
    seen = set()
    for part in components:
        if not part.name.strip() or part.name.casefold() in seen:
            raise ValueError(f"Each component needs a unique, nonempty name. Check {part.name!r}.")
        seen.add(part.name.casefold())
        for current in (part.active_ma, part.sleep_ma):
            if not isfinite(current) or current < 0:
                raise ValueError(f"{part.name}: currents must be finite and nonnegative (mA).")
        if not 0 <= part.duty <= 1:
            raise ValueError(f"{part.name}: duty cycle must be a fraction from 0 to 1.")


def calculate_power(components, rail_v):
    """Return a load-side average power in watts for each component."""
    power_w = {}
    for part in components:
        average_ma = part.active_ma * part.duty + part.sleep_ma * (1 - part.duty)
        power_w[part.name] = (average_ma / 1000) * rail_v
    return power_w


def estimate_runtime(supply, load_w):
    """Return usable watt-hours and hours to depletion for a constant average load."""
    nominal_wh = (supply.capacity_mah / 1000) * supply.battery_v
    usable_wh = nominal_wh * supply.efficiency
    if not isfinite(usable_wh) or usable_wh <= 0 or not isfinite(load_w) or load_w < 0:
        raise ValueError("Energy or load is outside the supported numerical range.")
    if load_w == 0:
        return usable_wh, inf  # The ideal model has no self-discharge or idle converter loss.
    runtime_h = usable_wh / load_w
    if not isfinite(runtime_h) or runtime_h <= 0:
        raise ValueError("Calculated runtime is outside the supported numerical range.")
    return usable_wh, runtime_h


def compare_scenarios(inputs, target_h):
    """Evaluate each (name, supply, components) configuration against the same goal."""
    results = []
    for name, supply, components in inputs:
        validate_inputs(supply, components, target_h)
        powers = calculate_power(components, supply.rail_v)
        load_w = sum(powers.values())
        usable_wh, runtime_h = estimate_runtime(supply, load_w)
        results.append(Estimate(name, supply, components, powers, load_w, usable_wh, runtime_h, target_h))
    return results
