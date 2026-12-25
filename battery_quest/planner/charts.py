"""One Matplotlib energy plot for both the live display and the final report."""

import json
from dataclasses import asdict
from datetime import datetime
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from battery_quest.planner.battery_packs import pack_name
from calculations import watts_to_milliwatts

INK = "#142639"
TEXT = "#e5ede8"
MUTED = "#c8d9e2"
COLORS = ("#64dec0", "#ffbf70")


class EnergyChart:
    """Plot usable energy over time for the selected and recommended packs."""

    def __init__(self, results, size=(626, 315)):
        """Set up the energy axes, target marker and initial traces."""
        self.results = results
        # Retain both report entries but draw an already-selected recommendation once.
        self.series = results
        if (len(results) == 2 and results[0].supply == results[1].supply
                and results[0].load_w == results[1].load_w):
            self.series = results[:1]
        # Stop playback when the last pack empties. A zero load has no depletion point.
        target = results[0].target_h
        self.horizon = max((r.runtime_h for r in self.series if isfinite(r.runtime_h)), default=target)
        self.figure = Figure(figsize=(size[0] / 100, size[1] / 100), dpi=100, facecolor=INK)
        self.canvas = FigureCanvasAgg(self.figure)
        self.figure.subplots_adjust(left=.15, bottom=.18, right=.96, top=.91)
        ax = self.axes = self.figure.subplots()
        ax.set_facecolor(INK)
        # Leave room around depletion points without extending the simulated time.
        energy = max(r.usable_wh for r in results)
        show_target = target <= self.horizon * 1.5
        span = max(self.horizon, target) if show_target else self.horizon
        ax.set(xlim=(0, span * 1.08), ylim=(-.04 * energy, 1.08 * energy))
        ax.set_xlabel("Simulated time (h)", color=MUTED, fontsize=11)
        ax.set_ylabel("Usable energy (Wh)", color=MUTED, fontsize=11)
        ax.tick_params(colors=MUTED, labelsize=10, length=0, pad=6)
        ax.spines[:].set_color("#456072")
        ax.grid(color="#304858", linewidth=.7)
        if show_target:
            ax.axvline(target, color=MUTED, ls="--", linewidth=1)
            ax.annotate("Target", (target, 1), xycoords=("data", "axes fraction"),
                        xytext=(0, 4), textcoords="offset points", ha="center", color=TEXT, fontsize=10)
        else:
            ax.annotate(f"Target {target:g} h →", (1, 1), xycoords="axes fraction",
                        xytext=(0, 4), textcoords="offset points", ha="right", color=TEXT, fontsize=10)
        self.lines = [
            ax.plot([], [], color=color, lw=2.8, ls=style, solid_capstyle="round", markevery=[1])[0]
            for _, color, style in zip(self.series, COLORS, ("-", "--"))
        ]
        self.update(0)

    def time_at(self, x, y):
        """Read a time from Matplotlib display pixels inside the plotting area."""
        if not self.axes.bbox.contains(x, y):
            return None
        transform = self.axes.transData
        hours, _ = transform.inverted().transform((x, y))
        # Snap within two pixels so exact target and depletion times are reachable.
        nearest = min(self.landmarks(), key=lambda t: abs(t - hours))
        snap_x, _ = transform.transform((nearest, 0))
        return nearest if abs(snap_x - x) <= 2 else hours

    def landmarks(self):
        """Return exact visible times, merging a goal and cutoff that coincide."""
        marks = {0.0, self.results[0].target_h, self.horizon}
        marks.update(case.runtime_h for case in self.series)
        return sorted(t for t in marks if t <= self.axes.get_xlim()[1])

    def update(self, hours):
        """Advance the plotted traces up to each pack's depletion time."""
        for case, line in zip(self.series, self.lines):
            end = min(hours, case.runtime_h)
            line.set_data([0, end], [case.usable_wh, case.remaining_wh(end)])
            line.set_marker("o" if hours >= case.runtime_h else "None")
        self.canvas.draw()


def report(case):
    """Collect serializable per-load readings and battery fit results."""
    data = asdict(case)
    if not isfinite(case.runtime_h):
        data["runtime_h"] = None
    data["components"] = {p.name: {**asdict(p), "average_ma": p.average_ma(),
                                   "input_v": p.rail_v or case.supply.rail_v}
                          for p in case.components}
    data.update(meets_target=case.runtime_h >= case.target_h, meets_requirements=case.fit_status == "Meets target",
                remaining_wh_at_target=case.remaining_wh(case.target_h))
    return data


def save_comparison(results, path):
    """Show both the energy forecast and the largest contributors to the budget."""
    chart = EnergyChart(results)
    chart.update(chart.horizon)
    fig = chart.figure
    fig.set_size_inches(12, 4.8)
    energy = fig.axes[0]
    energy.set_position((.08, .15, .39, .72))
    energy.set_title("Remaining usable energy", color=TEXT, pad=24)
    for case, line in zip(chart.series, chart.lines):
        label = "Your battery (recommended)" if len(chart.series) < len(results) else case.name
        line.set_label(f"{label} · {pack_name(case.supply)}")
    energy.legend(facecolor=INK, labelcolor=TEXT)
    loads = fig.add_axes((.69, .15, .28, .72), facecolor=INK)
    names = sorted(results[0].power_w, key=lambda n: max(r.power_w[n] for r in results), reverse=True)[:10]
    powers_mw = [watts_to_milliwatts(results[0].power_w[name]) for name in names]
    loads.barh(range(len(names)), powers_mw, color=COLORS[0])
    loads.set_yticks(range(len(names)), [n[:26] for n in names])
    loads.invert_yaxis()
    loads.tick_params(colors=MUTED, labelsize=9)
    loads.spines[:].set_color("#456072")
    loads.set_title("Largest loads", color=TEXT, pad=24)
    loads.set_xlabel("Average power (mW)", color=MUTED)
    fig.savefig(path, dpi=140)


def export_results(results, output_dir):
    """Publish the JSON report and comparison plot together in a new folder."""
    output_dir.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output_dir) as temp:
        folder = Path(temp) / "report"
        folder.mkdir()
        data = {r.name: report(r) for r in results}
        if len(results) == 1:
            data["Recommended"] = {"product": None, "fit_status": "No catalog pack qualifies"}
        (folder / "results.json").write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
        save_comparison(results, folder / "comparison.png")
        name = datetime.now().strftime("run-%Y%m%d-%H%M%S") + "-" + uuid4().hex[:6]
        destination = output_dir / name
        folder.rename(destination)
    return destination


def runtime_text(hours):
    """Format a runtime in hours or label a load that never drains the pack."""
    if not isfinite(hours):
        return "No depletion"
    return f"{hours:,.2f} h"
