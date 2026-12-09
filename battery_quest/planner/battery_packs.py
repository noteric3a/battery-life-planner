"""Battery selection and current-rating checks for a fixed circuit load."""

from dataclasses import dataclass, replace

from battery_quest.common.wiring import BATTERIES
from battery_quest.planner.power_model import Supply, estimate, estimate_runtime
from calculations import battery_current_ma, nominal_energy_wh, peak_current_ma, power, total_power


@dataclass(frozen=True)
class Fit:
    """Summarize a pack's runtime and current capability for a given load."""

    hours: float
    peak_ma: float | None
    status: str


def assess(pack, case):
    """Check runtime and peak demand against the pack's continuous rating."""
    supply = Supply(pack["capacity_mah"], pack["battery_v"], case.supply.rail_v, case.supply.efficiency)
    _, hours = estimate_runtime(supply, case.load_w)
    # Allow simultaneous active loads, using sleep for a schedule that never wakes.
    peak_mw = total_power(
        power(peak_current_ma(p.active_ma, p.sleep_ma, p.duty), p.rail_v or supply.rail_v)
        for p in case.components
    )
    peak = (
        battery_current_ma(peak_mw, pack["cutoff_v"], supply.efficiency)
        if pack.get("cutoff_v") and pack.get("continuous_ma")
        else None
    )
    status = "Meets target"
    if hours < case.target_h:
        status = "Too little energy"
    if peak is None and hours >= case.target_h:
        status = "Verify discharge rating"
    if peak is not None and peak > pack["continuous_ma"]:
        status = "Exceeds current rating"
    return Fit(hours, peak, status)


def pack_name(supply):
    """Recognize a preset only while its capacity and voltage still match."""
    pack = BATTERIES.get(supply.product, {})
    if (pack.get("capacity_mah"), pack.get("battery_v")) == (supply.capacity_mah, supply.battery_v):
        return supply.product
    return "Custom pack"


def packs_for(supply):
    """Include a custom supply alongside the catalog choices."""
    packs = dict(BATTERIES)
    packs.setdefault(
        pack_name(supply), {"capacity_mah": supply.capacity_mah, "battery_v": supply.battery_v}
    )
    return packs


def compare_batteries(supply, parts, target):
    """Compare the chosen battery with the lowest-energy pack that qualifies."""
    chosen = estimate("Your battery", supply, parts, target)
    chosen.fit_status = assess(packs_for(supply)[pack_name(supply)], chosen).status
    eligible = [
        (name, pack) for name, pack in BATTERIES.items() if assess(pack, chosen).status == "Meets target"
    ]
    if not eligible:
        return [chosen]
    # The least nominal energy that meets both constraints. Prefer the user's pack on a tie.
    name, pack = min(
        eligible,
        key=lambda item: (
            nominal_energy_wh(item[1]["capacity_mah"], item[1]["battery_v"]),
            item[0] != pack_name(supply),
            item[0],
        ),
    )
    recommended = replace(
        supply, product=name, capacity_mah=pack["capacity_mah"], battery_v=pack["battery_v"]
    )
    candidate = estimate("Recommended", recommended, parts, target)
    candidate.fit_status = "Meets target"
    return [chosen, candidate]
