"""Battery Life and Power Budget Planner | ENGR 130, Eric Cheung.

AI assistance: OpenAI Codex generated this code from the submitted proposal.
The student is responsible for reviewing, testing, and disclosing that assistance.
"""

import argparse
import csv
from datetime import datetime
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

from power_model import Component, Supply, compare_scenarios


HERE = Path(__file__).resolve().parent
EXAMPLE = HERE / "components.csv"
FIELDS = ["component", "active_ma", "sleep_ma", "baseline_duty", "alternative_duty"]
DEFAULT_TARGET_H = 96


def read_inputs(path):
    """Read one component per CSV row and build the two operating schedules."""
    baseline, alternative = [], []
    with path.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source, strict=True)
        headers = reader.fieldnames or []
        if len(headers) != len(FIELDS) or set(headers) != set(FIELDS):
            raise ValueError("Expected these CSV column names: " + ", ".join(FIELDS))
        for row in reader:
            if None in row or any(value is None or not value.strip() for value in row.values()):
                raise ValueError(f"CSV row {reader.line_num}: supply a value in each of the five columns.")
            name = row["component"].strip()
            try:
                active, sleep, duty_a, duty_b = (float(row[field]) for field in FIELDS[1:])
            except ValueError as error:
                raise ValueError(f"CSV row {reader.line_num} ({name}): check currents and duty cycles.") from error
            baseline.append(Component(name, active, sleep, duty_a))
            alternative.append(Component(name, active, sleep, duty_b))
    return baseline, alternative


def ask_number(label, default, maximum=None):
    """Prompt until a positive finite value is entered; Enter keeps the default."""
    while True:
        entry = input(f"  {label} [{default:g}]: ").strip()
        try:
            value = float(entry) if entry else default
            if isfinite(value) and value > 0 and (maximum is None or value <= maximum):
                return value
        except ValueError:
            pass
        limit = f" and at most {maximum:g}" if maximum is not None else ""
        print(f"  Enter a finite number greater than zero{limit}.")


def ask_supply(label, defaults):
    """Read the pack and converter assumptions for one design."""
    print(f"\n{label} supply (press Enter to accept each value)")
    return Supply(
        ask_number("Pack capacity (mAh)", defaults.capacity_mah),
        ask_number("Nominal pack voltage (V)", defaults.battery_v),
        ask_number("Regulated rail voltage (V)", defaults.rail_v),
        ask_number("Converter efficiency (0 to 1)", defaults.efficiency, maximum=1),
    )


def print_comparison(results):
    """Show runtime, target status, and the largest load for each design."""
    print(f"\nTarget: {results[0].target_h:g} hours")
    for case in results:
        runtime = f"{case.runtime_h:.2f} h" if isfinite(case.runtime_h) else "no finite depletion time (zero load)"
        status = "MEETS target" if case.runtime_h >= case.target_h else "MISSES target"
        print(f"{case.name}: {case.usable_wh:.3f} Wh / {case.load_w:.4f} W -> {runtime} | {status}")
        if case.load_w > 0:
            largest = max(case.power_w, key=case.power_w.get)
            share = 100 * (case.power_w[largest] / case.load_w)
            print(f"  Largest load: {largest} ({share:.1f}% of load power)")
    first, second = results
    if isfinite(first.runtime_h) and isfinite(second.runtime_h):
        print(f"Estimated runtime change (Alternative - Baseline): {second.runtime_h - first.runtime_h:+.2f} h")


def plot_results(results, path):
    """Save the remaining-energy curves and a component-by-component power comparison."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    first, second = results
    target = first.target_h
    # Constant average load gives a straight line until depletion, then zero.
    horizon = max([target] + [r.runtime_h for r in results if isfinite(r.runtime_h)])
    names = list(first.power_w)
    positions = list(range(len(names)))
    fig, (energy, loads) = plt.subplots(1, 2, figsize=(11, max(4.5, len(names) * 0.45 + 2)),
                                       layout="constrained")
    try:
        for case, color, offset in zip((first, second), ("#21618c", "#c6531d"), (-0.2, 0.2)):
            if isfinite(case.runtime_h):
                times = [0, case.runtime_h, horizon]
                remaining = [case.usable_wh, 0, 0]
            else:
                times, remaining = [0, horizon], [case.usable_wh, case.usable_wh]
            energy.plot(times, remaining, color=color, linewidth=2.5, label=case.name)
            loads.barh([y + offset for y in positions], [case.power_w[n] * 1000 for n in names],
                       height=0.36, color=color, label=case.name)
        energy.axvline(target, color="#555555", linestyle="--", label=f"{target:g} h target")
        energy.set(title="Estimated usable energy remaining", xlabel="Time (h)", ylabel="Energy (Wh)",
                   xlim=(0, horizon), ylim=(0, max(r.usable_wh for r in results) * 1.08))
        energy.legend()
        energy.grid(axis="y", alpha=0.22)
        loads.set(title="Average component power", xlabel="Power on regulated rail (mW)",
                  yticks=positions, yticklabels=names)
        loads.set_xlim(left=0)
        loads.invert_yaxis()
        loads.legend()
        fig.savefig(path, dpi=150)
    finally:
        plt.close(fig)


def export_results(results, output_dir):
    """Write the supply assumptions, component inputs, results, and chart for this run."""
    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_dir) as scratch:
        folder = Path(scratch) / "results"
        folder.mkdir()
        with (folder / "scenario_summary.csv").open("w", newline="", encoding="utf-8") as out:
            writer = csv.writer(out)
            writer.writerow(["scenario", "capacity_mah", "battery_v", "rail_v", "efficiency", "target_h",
                             "usable_wh", "load_w", "runtime_h", "meets_target", "remaining_wh_at_target"])
            for r in results:
                s = r.supply
                writer.writerow([r.name, s.capacity_mah, s.battery_v, s.rail_v, s.efficiency, r.target_h,
                                 r.usable_wh, r.load_w, r.runtime_h, r.runtime_h >= r.target_h,
                                 r.remaining_wh(r.target_h)])
        with (folder / "component_budget.csv").open("w", newline="", encoding="utf-8") as out:
            writer = csv.writer(out)
            writer.writerow(["scenario", "component", "active_ma", "sleep_ma", "duty", "average_ma", "power_w"])
            for r in results:
                for part in r.components:
                    watts = r.power_w[part.name]
                    writer.writerow([r.name, part.name, part.active_ma, part.sleep_ma, part.duty,
                                     (watts / r.supply.rail_v) * 1000, watts])
        try:
            plot_results(results, folder / "comparison.png")
        except ModuleNotFoundError as error:
            if error.name != "matplotlib":
                raise
            print("CSV export only. To generate the chart, install matplotlib in your Python environment.")
        destination = output_dir / datetime.now().strftime("run-%Y%m%d-%H%M%S-%f")
        folder.rename(destination)
    print(f"Results saved to {destination}")
    return destination


def run(custom, output_dir):
    """Build the two designs from the example or from user-supplied inputs."""
    path = EXAMPLE
    if custom:
        entry = input(f"Component CSV path [example: {EXAMPLE.name}]: ").strip()
        if entry:
            path = Path(entry).expanduser()
    baseline, alternative = read_inputs(path)
    supply_a = Supply()
    supply_b = Supply()
    target = DEFAULT_TARGET_H
    if custom:
        target = ask_number("Required runtime (h)", target)
        supply_a = ask_supply("Baseline", supply_a)
        supply_b = ask_supply("Alternative", supply_a)
    cases = [("Baseline", supply_a, baseline), ("Alternative", supply_b, alternative)]
    results = compare_scenarios(cases, target)
    print_comparison(results)
    export_results(results, output_dir)


def main():
    """Run once in demo mode or keep the interactive comparison menu open."""
    parser = argparse.ArgumentParser(description="Compare two battery-powered designs on one regulated rail.")
    parser.add_argument("--demo", action="store_true", help="run the included example and exit")
    parser.add_argument("--output-dir", type=Path, default=HERE / "results", help="parent folder for saved runs")
    args = parser.parse_args()
    print("Battery Life and Power Budget Planner")
    print("Estimates use average load and constant converter efficiency.")
    while True:
        choice = "1" if args.demo else input("\n[1] Example (Enter)   [2] Custom comparison   [q] Quit: ").strip().lower()
        if choice == "q":
            return
        if choice not in ("", "1", "2"):
            print("Choose 1, 2, or q.")
            continue
        try:
            run(choice == "2", args.output_dir.expanduser())
        except (OSError, ValueError, csv.Error) as error:
            if args.demo:
                parser.exit(1, f"Could not complete comparison: {error}\n")
            print(f"Could not complete comparison: {error}")
        if args.demo:
            return


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nPlanner closed.")
