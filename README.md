# Battery Life and Power Budget Planner

On this Mac, double-click **Run Planner.command** in Finder. Press **Enter** for the example or **2** to compare your own designs. Each completed run prints the path to a new folder containing the scenario summary, component power budget, and comparison chart.

From a terminal in this folder, run the example with:

```sh
./"Run Planner.command" --demo
```

On another computer, run `python3 main.py` with Python 3.10 or newer. For plots, install `matplotlib` in the same environment. The console and CSV exports use only the standard library.

## Change the design

Copy `components.csv`, keep its column headings, and enter one component per row. In menu option **2**, enter the path to your copy. Enter active and sleep current in **mA at the regulated rail**. Each duty cycle is the fraction of time that component is active. For example, `0.20` is 20%. Two components may run simultaneously.

Enter the **whole pack’s** rated capacity and nominal voltage, the rail voltage, converter efficiency as a fraction, and a shared runtime target. Alternative supply settings default to the baseline values so you can isolate one change. The example uses a 7.4 V, 2200 mAh pack and a 5 V rail from the proposal. The component currents, 90% efficiency, and 96-hour target are illustrative.

## Walk through one comparison

1. **Average the current.** The example radio draws 102 mA active and 2 mA asleep. At 20% duty, it averages `102 × 0.20 + 2 × 0.80 = 22 mA`. At 5% duty, it averages 7 mA.
2. **Calculate load power.** The other two parts draw 12 mA on average together. The baseline therefore uses `5 V × 0.034 A = 0.170 W`. The alternative uses 0.095 W.
3. **Estimate usable energy.** Both designs start with `7.4 V × 2.2 Ah × 0.90 = 14.652 Wh` available to the load.
4. **Divide Wh by W.** The baseline lasts about 86.19 h and misses 96 h. The alternative lasts about 154.23 h and meets the target. The two curves start together because the pack and efficiency are the same. The lower load gives the alternative a shallower slope.

The model assumes steady duty cycles and constant efficiency. It omits battery aging, temperature, voltage cutoff, self-discharge, and converter idle current. With zero load, the CSV reports `inf` for runtime and the energy plot stays flat.

## Find the code

- `main.py` reads the two schedules, asks for settings, and writes `scenario_summary.csv`, `component_budget.csv`, and `comparison.png`.
- `power_model.py` validates the settings, calculates each part’s average power, sums the loads, and estimates runtime. Both designs go through the same calculation.

```mermaid
flowchart TD
    CSV["Component CSV"] --> Read["read_inputs"]
    Read --> Compare["compare_scenarios"]
    Settings["Supply settings and target hours"] --> Compare
    Compare --> Validate["validate_inputs for each design"]
    Validate --> Power["calculate_power for each component"]
    Power --> Runtime["estimate_runtime from total load and usable energy"]
    Runtime --> Results["Baseline and alternative estimates"]
    Results --> Print["print_comparison and target check"]
    Results --> Export["export_results writes both CSVs"]
    Export --> Plot["plot_results saves the comparison chart"]
```

To run the eight validation checks, install Matplotlib in the active environment and run `python3 -m unittest -v test_planner`. The checks cover the example run, the four-hour hand calculation, zero load, duty-cycle limits, input errors, and exported files.

## Reproduce the proposal’s 4-hour check

Make a CSV with the same headings and one row: `Test load,400,400,1,1`. Choose option **2**. Use a target of **4 h**, a capacity of **1000 mAh**, a pack voltage of **10 V**, a rail voltage of **5 V**, and an efficiency of **0.8**. Accept the same values for the alternative. Each result should show **8 Wh / 2 W = 4 h**, exactly meeting the target.

Then change both currents to zero to see the zero-load case, or change one duty cycle to `1.2` to see input validation.

## AI assistance

OpenAI Codex generated this implementation and the illustrative component data from the submitted proposal. For the project’s AI attribution statement, record your prompt, which code you kept or changed, and the tests you personally ran.
