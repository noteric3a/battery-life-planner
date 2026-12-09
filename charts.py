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

from battery_packs import pack_name
from calculations import watts_to_milliwatts

INK = "#142639"
TEXT = "#e5ede8"
MUTED = "#aab9bf"
COLORS = ("#64dec0", "#ffbf70")


class EnergyChart:
    def __init__(self, results, size=(626, 315)):
        self.results = results
        self.horizon = max([results[0].target_h] + [r.runtime_h for r in results if isfinite(r.runtime_h)])
        self.figure = Figure(figsize=(size[0] / 100, size[1] / 100), dpi=100, facecolor=INK)
        self.canvas = FigureCanvasAgg(self.figure)
        self.figure.subplots_adjust(left=.13, bottom=.19, right=.96, top=.91)
        ax = self.figure.subplots()
        ax.set_facecolor(INK)
        ax.set(xlim=(0, self.horizon), ylim=(0, max(r.usable_wh for r in results) * 1.08))
        ax.set_xlabel("Simulated time (h)", color=MUTED, fontsize=9)
        ax.set_ylabel("Usable energy (Wh)", color=MUTED, fontsize=9)
        ax.tick_params(colors=MUTED, labelsize=8, length=0, pad=5)
        ax.spines[:].set_color("#456072")
        ax.grid(color="#304858", linewidth=.7)
        ax.axvline(results[0].target_h, color=MUTED, ls="--", linewidth=1)
        ax.annotate("target", (results[0].target_h, 1), xycoords=("data", "axes fraction"),
                    xytext=(-3, 3), textcoords="offset points", ha="right", color=MUTED, fontsize=8)
        self.lines = [ax.plot([], [], color=color, lw=2.8, ls=style, solid_capstyle="round")[0]
                      for _, color, style in zip(results, COLORS, ("-", "--"))]
        self.update(0)

    def update(self, hours):
        for case, line in zip(self.results, self.lines):
            # Include the instant of depletion, even when a frame skips over it.
            times = [0, min(hours, case.runtime_h), hours]
            line.set_data(times, [case.remaining_wh(t) for t in times])
        self.canvas.draw()


def report(case):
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
    energy.set_position((.08, .15, .39, .75))
    energy.set_title("Remaining usable energy", color=TEXT)
    for case, line in zip(results, chart.lines):
        line.set_label(f"{case.name} · {pack_name(case.supply)}")
    energy.legend(facecolor=INK, labelcolor=TEXT)
    loads = fig.add_axes((.69, .15, .28, .75), facecolor=INK)
    names = sorted(results[0].power_w, key=lambda n: max(r.power_w[n] for r in results), reverse=True)[:10]
    powers_mw = [watts_to_milliwatts(results[0].power_w[name]) for name in names]
    loads.barh(range(len(names)), powers_mw, color=COLORS[0])
    loads.set_yticks(range(len(names)), [n[:26] for n in names])
    loads.invert_yaxis()
    loads.tick_params(colors=MUTED, labelsize=8)
    loads.spines[:].set_color("#456072")
    loads.set_title("Largest loads", color=TEXT)
    loads.set_xlabel("Average power (mW)", color=MUTED)
    fig.savefig(path, dpi=140)


def export_results(results, output_dir):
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
    if not isfinite(hours):
        return "No depletion"
    return f"{hours:,.2f} h"
