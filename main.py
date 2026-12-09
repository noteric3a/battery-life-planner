"""Battery Life and Power Budget Planner | ENGR 130, Eric Cheung.

AI assistance: OpenAI Codex helped implement this application.
"""

import argparse
from pathlib import Path

from battery_quest.planner.battery_packs import pack_name
from battery_quest.paths import ROOT
from battery_quest.planner.breadboard import demo_board, load_catalog, simulate
from battery_quest.planner.charts import export_results, runtime_text
from battery_quest.planner.power_model import Supply


def main():
    """Launch the interactive planner or export a headless example run."""
    parser = argparse.ArgumentParser(description="Battery life and power budget planner")
    parser.add_argument("--demo", action="store_true", help="export the example without opening a window")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    output_dir = args.output_dir.expanduser()
    if args.demo:
        results = simulate(demo_board(load_catalog(ROOT / "examples/original-demo.json")), Supply(product="Spektrum 2S"), 96)
        for case in results:
            status = "MEETS" if case.runtime_h >= case.target_h else "MISSES"
            print(f"{case.name} · {pack_name(case.supply)} · {runtime_text(case.runtime_h)} | {status} target")
        if len(results) == 1:
            print("No catalog battery meets the runtime and current requirements.")
        print(f"Results saved to {export_results(results, output_dir)}")
        return
    from battery_quest.workbench.game import play
    play(load_catalog(), output_dir)


if __name__ == "__main__":
    main()
