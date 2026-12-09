"""ECE 20001 circuit equations and battery-energy calculations for the planner."""

from collections.abc import Iterable
from math import inf


def milliamps_to_amps(current_ma: float) -> float:
    """Convert current from mA to A."""
    return current_ma / 1000


def watts_to_milliwatts(power_w: float) -> float:
    """Convert power from W to mW."""
    return power_w * 1000


def power(current: float, voltage_v: float) -> float:
    """P = I × V. Use amps for watts or milliamps for milliwatts."""
    return current * voltage_v


def total_power(powers: Iterable[float]) -> float:
    """P_total = P1 + P2 + ... with all load powers in the same unit."""
    return sum(powers)


def average_current_ma(active_ma: float, sleep_ma: float, duty: float) -> float:
    """I_avg = D × I_active + (1 − D) × I_sleep, where D is the active fraction (0 to 1)."""
    return active_ma * duty + sleep_ma * (1 - duty)


def peak_current_ma(active_ma: float, sleep_ma: float, duty: float) -> float:
    """Return the largest current in mA among the states the load actually enters."""
    if duty == 0:
        return sleep_ma
    if duty == 1:
        return active_ma
    return max(active_ma, sleep_ma)


def series_resistance_ohms(resistances_ohms: Iterable[float]) -> float:
    """R_total = R1 + R2 + ... for resistors in series."""
    return sum(resistances_ohms)


def series_voltage_drop_v(drops_v: Iterable[float]) -> float:
    """V_total = V1 + V2 + ... for voltage drops along a series path."""
    return sum(drops_v)


def voltage_headroom_v(source_v: float, forward_drop_v: float) -> float:
    """Kirchhoff's voltage law gives the voltage left after the LEDs' forward drops."""
    return source_v - forward_drop_v


def ohms_law_current_ma(voltage_v: float, resistance_ohms: float) -> float:
    """I = V / R. Multiply by 1000 to express the current in mA."""
    return voltage_v * 1000 / resistance_ohms


def voltage_divider_v(applied_v: float, resistance_ohms: float, total_ohms: float) -> float:
    """V_drop = V_applied × R / R_total for one resistor in a series divider."""
    return applied_v * resistance_ohms / total_ohms


def nominal_energy_wh(capacity_mah: float, battery_v: float) -> float:
    """E = Q × V. Convert the battery capacity from mAh to Ah to get Wh."""
    return capacity_mah / 1000 * battery_v


def usable_energy_wh(capacity_mah: float, battery_v: float, efficiency: float) -> float:
    """Return nominal Wh times the converter efficiency, expressed as a fraction."""
    return nominal_energy_wh(capacity_mah, battery_v) * efficiency


def runtime_hours(usable_wh: float, load_w: float) -> float:
    """t = E / P in hours. A zero-watt load has infinite ideal runtime."""
    if load_w == 0:
        return inf
    return usable_wh / load_w


def remaining_energy_wh(usable_wh: float, load_w: float, elapsed_h: float) -> float:
    """E_left = E_initial − P × t, bounded at zero once the battery is depleted."""
    return max(0.0, usable_wh - load_w * elapsed_h)


def battery_current_ma(load_mw: float, battery_v: float, efficiency: float) -> float:
    """I_battery = P_load / (V_battery × efficiency). Milliwatts and volts give mA."""
    return load_mw / (battery_v * efficiency)
