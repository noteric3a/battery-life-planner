"""Triple t's walkthrough of the live battery picker and runtime test."""

from math import sin, tau

import pygame as pg

from battery_quest.planner.battery_packs import pack_name, packs_for
from battery_quest.workbench.battery_view import PACK_ACTION
from calculations import nominal_energy_wh, watts_to_milliwatts
from battery_quest.planner.charts import runtime_text
from battery_quest.common.console import GOLD, INK, LINE, MINT, MUTED, WHITE
from battery_quest.workbench.tutorial import sprite


class PowerGuide:
    """Walk through choosing a pack, running a test and comparing results."""

    def __init__(self, app):
        """Set up the lesson sequence from choosing a pack to comparing results."""
        self.app = app
        self.time = 0
        self.read_at = None
        self.steps = (self.pick, self.run, self.watch, self.runtime, self.loads, self.compare)
        self.step = 0

    def advance(self, seconds):
        """Accumulate animation time for the guide."""
        self.time += seconds

    @property
    def comparing(self):
        """Identify the final step where the player can apply a recommendation."""
        return self.step == len(self.steps) - 1

    def event(self, event):
        """Dispatch lesson clicks and remember the time inspected on the chart."""
        if event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            self.app.canvas.hit(event.pos)
            self.app.canvas.targets.clear()
        if event.type == pg.MOUSEMOTION and self.steps[self.step] == self.runtime:
            hours = self.app.hover_hours()
            if hours is not None:
                self.read_at = hours

    def pack_selected(self):
        """Advance from choosing a pack to the test prompt."""
        self.step = 1

    def start(self):
        """Apply the previewed pack and begin the guided simulation."""
        app = self.app
        if app.pack_key != pack_name(app.supply):
            app.choose_pack(app.pack_key, packs_for(app.supply)[app.pack_key])
        app.start_test()
        if not app.chart:
            self.leave()
            return
        self.step = 2
        app.notice = "Use Pause to study the graph. Changing playback speed has no effect on battery life."

    def results_ready(self):
        """Introduce the runtime calculation using the finished simulation."""
        self.step = 3
        case = self.app.chart.results[0]
        self.app.notice = (
            f"Runtime = usable energy ÷ average power. Your battery provides {case.usable_wh:.3f} Wh "
            f"and the circuit draws {case.load_w:.4f} W on average."
        )

    def next_step(self):
        """Move to the next explanation and reset the load list."""
        self.step += 1
        self.app.breakdown_page = 0

    def leave(self):
        """Release tutorial controls and hand the current project back to the player."""
        app = self.app
        app.lesson = None
        app.canvas.targets.clear()
        if app.view == "batteries":
            app.back()
            return
        app.notice = "Explore the graph or return to the workbench to try a different circuit."

    def draw_pack_action(self):
        """Offer the test button once the player has chosen a pack."""
        c = self.app.canvas
        if self.step == 0:
            c.text("Select a pack above", PACK_ACTION.x + 15, PACK_ACTION.y + 9, 16, MUTED)
            return
        c.button(PACK_ACTION, "Run test  >", self.start, MINT, INK)

    def pick(self):
        """Introduce watt-hours and peak current before battery selection."""
        return (
            "Choose a battery",
            "Compare stored energy in watt-hours (Wh). Each pack must also handle peak current.",
            f"Click any pack in the library. Can you find one that lasts {self.app.target:g} hours?",
            (32, 176, 270, 512),
            "Skip step",
            self.pack_selected,
        )

    def run(self):
        """Explain how to test the highlighted pack or choose another."""
        app = self.app
        pack = packs_for(app.supply)[app.pack_key]
        energy = nominal_energy_wh(pack["capacity_mah"], pack["battery_v"])
        efficiency = app.supply.efficiency
        return (
            "Run the simulation",
            f"{app.pack_key} stores {energy:g} Wh. At {efficiency:.0%} efficiency, the circuit gets {energy * efficiency:.2f} Wh.",
            "Click Run test below the packs, or select a different battery first.",
            PACK_ACTION,
            "Skip step",
            self.start,
        )

    def watch(self):
        """Describe the changing energy trace during playback."""
        chart = self.app.chart
        message = "The mint line shows your pack. It reaches zero when the battery runs out."
        if len(chart.series) > 1:
            message = "Mint tracks your pack. Gold tracks my pick. Each line ends when that pack runs out."
        prompt = f"Time runs left to right. The vertical dashed line marks your {self.app.target:g} h goal."
        if self.app.target > chart.axes.get_xlim()[1]:
            prompt = f"The arrow points to your {self.app.target:g} h goal beyond the end of the graph."
        return (
            "Watch the energy drop",
            message,
            prompt,
            (24, 169, 641, 466),
            "Skip playback",
            self.app.finish_playback,
        )

    def runtime(self):
        """Explain the runtime margin and energy at the hovered hour."""
        case = self.app.chart.results[0]
        margin = case.runtime_h - case.target_h
        outcome = f"{abs(margin):.2f} h " + ("short" if margin < 0 else "to spare")
        prompt = "Hover over the graph to read the energy remaining at any hour."
        label = "Skip step"
        if self.read_at is not None:
            left = case.remaining_wh(self.read_at)
            prompt = f"At {runtime_text(self.read_at)}, your battery has {left:.3f} Wh left ({left / case.usable_wh:.1%})."
            label = "Next  >"
        return (
            "Read your runtime",
            f"Your pack lasts {runtime_text(case.runtime_h)} against a {case.target_h:g} h goal. That's {outcome}.",
            prompt,
            (681, 169, 295, 157),
            label,
            self.next_step,
        )

    def loads(self):
        """Identify the largest load and its share of total power."""
        case = self.app.chart.results[0]
        name = max(case.power_w, key=case.power_w.get)
        power = case.power_w[name]
        return (
            "Find the biggest load",
            f"{name} draws {watts_to_milliwatts(power):.3g} mW, about {power / case.load_w:.0%} of the average load.",
            "The biggest loads come first. Reducing their power draw can extend runtime.",
            (992, 169, 264, 326),
            "Next  >",
            self.next_step,
        )

    def compare(self):
        """Explain the recommendation or why no listed pack qualifies."""
        chart = self.app.chart
        summary = "No listed pack meets both the runtime goal and the peak current requirement."
        action = "Try a larger pack or external power. Battery fit shows the limits for each pack."
        if len(chart.results) > 1:
            choice = chart.results[1]
            summary = f"{pack_name(choice.supply)} meets the {choice.target_h:g} h goal and peak current with the fewest Wh."
            action = "Click Use recommended battery to switch, or Finish to keep yours."
            if len(chart.series) == 1:
                action = "You already picked it! Both estimates match, so you see one line."
        return "Compare batteries", summary, action, (681, 507, 575, 128), "Finish", self.leave

    def draw(self):
        """Show the current lesson beside the highlighted application control."""
        c = self.app.canvas
        title, message, prompt, focus, action, callback = self.steps[self.step]()
        # Leave the live battery gauge and gear visible above the real controls.
        c.box((0, 0, 1110, 88), "#1f3952")
        c.box((0, 0, 105, 159), "#1f3952")
        bob = 0 if c.reduced_motion else round(5 * abs(sin(tau * self.time / 2.4)))
        c.screen.blit(sprite("point", False), (15, 22 - bob))
        c.text("triple t", 126, 15, 16, GOLD, True)
        c.text(title, 292, 15, 16, WHITE, True)
        for i in range(len(self.steps)):
            c.box((765 + 36 * i, 20, 30, 8), MINT if i <= self.step else LINE)
        c.text(message, 126, 51, 17, WHITE, width=865)
        c.text(prompt, 126, 122, 16, MINT, width=796)
        pg.draw.rect(c.screen, GOLD, pg.Rect(focus).inflate(8, 8), 3, border_radius=5)
        primary = action in ("Next  >", "Finish")
        x = 1109 if self.comparing else 934
        c.button((x, 111, 147, 40), action, callback, MINT if primary else LINE, INK if primary else WHITE)
        if not self.comparing:
            c.button((1096, 111, 160, 40), "Skip tutorial", self.leave)
