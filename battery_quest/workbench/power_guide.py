"""Triple t's walkthrough of the live battery picker and runtime test."""

from math import sin, tau

import pygame as pg

from battery_quest.common.console import GOLD, INK, LINE, MINT, MUTED, WHITE
from battery_quest.planner.battery_packs import pack_name, packs_for
from battery_quest.planner.charts import runtime_text
from battery_quest.workbench.battery_view import PACK_ACTION
from battery_quest.workbench.tutorial import sprite
from calculations import nominal_energy_wh, watts_to_milliwatts

LEAVE = pg.Rect(1096, 111, 160, 40)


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
        if event.type == pg.MOUSEMOTION:
            self.record_reading()

    def record_reading(self):
        """The guided reading may come from the pointer, a key point or the arrow keys."""
        if self.steps[self.step] == self.runtime:
            hours = self.app.hover_hours()
            if hours is not None:
                self.read_at = hours

    def prompt_rect(self):
        return pg.Rect(1109 if self.comparing else 934, 111, 147, 40)

    def action_label(self):
        return self.steps[self.step]()[4].removesuffix("  >")

    def advance_prompt(self):
        """Use the same Next, Skip or Finish action as the highlighted button."""
        self.app.canvas.press(self.prompt_rect().center)
        self.steps[self.step]()[5]()
        self.app.canvas.targets.clear()

    def dismiss(self):
        """End the guide without applying an unconfirmed preview or recommendation."""
        self.app.canvas.press((self.prompt_rect() if self.comparing else LEAVE).center)
        self.leave()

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
        app.notice = "Space pauses the test. Tab jumps to a cutoff or the goal. Use Left / Right to check nearby times."

    def results_ready(self):
        """Introduce the runtime calculation using the finished simulation."""
        self.step = 3
        self.record_reading()
        case = self.app.chart.results[0]
        self.app.notice = (
            f"I’ve got {case.usable_wh:.3f} usable Wh and an average draw of {case.load_w:.4f} W. "
            f"I divide the watt-hours by the watts to get hours."
        )

    def next_step(self):
        """Move to the next explanation and reset the load list."""
        self.step += 1
        self.app.breakdown_page = 0
        self.app.read_hour = None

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
            c.text("Enter   Pick current pack", PACK_ACTION.x + 9, PACK_ACTION.y + 9, 16, MINT)
            return
        c.button(PACK_ACTION, "Run test [Enter]", self.start, MINT, INK, picture="bolt")

    def pick(self):
        """Introduce watt-hours and peak current before battery selection."""
        return (
            "Choose a battery",
            "Watt-hours tell me what’s stored. Peak current tells me what the pack needs to deliver at once.",
            f"I need {self.app.target:g} hours. Click a pack or use Up / Down to preview it. Esc leaves the guide.",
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
            f"{app.pack_key} holds {energy:g} Wh. At {efficiency:.0%} efficiency I get {energy * efficiency:.2f} Wh at the circuit.",
            "Use Up / Down to compare packs. Press Enter or click Run test to use the previewed pack.",
            PACK_ACTION,
            "Skip step",
            self.start,
        )

    def watch(self):
        """Describe the changing energy trace during playback."""
        chart = self.app.chart
        message = "Mint is your pack. I follow that line to zero. That’s when the usable energy runs out."
        if len(chart.series) > 1:
            message = "Your pack in mint. My pick in gold. I read each line until it hits zero."
        prompt = f"Hours across the bottom. I put the dashed mark at your {self.app.target:g} h goal."
        if self.app.target > chart.axes.get_xlim()[1]:
            prompt = f"I marked {self.app.target:g} h with the arrow off the end of the graph."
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
        prompt = "Hover, press Tab or use Left / Right to see how much energy is left at any hour."
        label = "Skip step"
        if self.read_at is not None:
            left = case.remaining_wh(self.read_at)
            prompt = f"At {runtime_text(self.read_at)}, your battery has {left:.3f} Wh left ({left / case.usable_wh:.1%})."
            label = "Next  >"
        return (
            "Read your runtime",
            f"I get {runtime_text(case.runtime_h)} against a {case.target_h:g} h goal. That’s {outcome}.",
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
            f"{name} draws {watts_to_milliwatts(power):.3g} mW. I get about {power / case.load_w:.0%} of the average from that one part.",
            "Need more runtime? That’s where I’d start trimming the draw.",
            (992, 169, 264, 326),
            "Next  >",
            self.next_step,
        )

    def compare(self):
        """Explain the recommendation or why no listed pack qualifies."""
        chart = self.app.chart
        summary = "These packs come up short on runtime or peak current. I’d check the Battery fit numbers."
        action = "I’d try a larger pack or external power. Check the runtime and peak current again."
        if len(chart.results) > 1:
            choice = chart.results[1]
            summary = f"I’d use {pack_name(choice.supply)}. It covers {choice.target_h:g} h and peak current with the fewest Wh."
            action = "Click Use recommended to switch packs, or Finish to keep yours."
            if len(chart.series) == 1:
                action = "Same pack I’d pick. I put both estimates on one line."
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
        c.text("Triple T", 126, 15, 16, GOLD, True)
        c.text(title, 292, 15, 16, WHITE, True)
        progress = c.menu.slide(c, "power lesson", self.step)
        for i in range(len(self.steps)):
            c.box((765 + 36 * i, 20, 30, 8), MINT if i <= self.step else LINE)
        c.box((765 + round(36 * progress), 31, 30, 3), GOLD)
        c.text(message, 126, 51, 17, WHITE, width=865)
        c.text(prompt, 126, 122, 16, MINT, width=796)
        pg.draw.rect(c.screen, GOLD, pg.Rect(focus).inflate(8, 8), 3, border_radius=5)
        primary = action in ("Next  >", "Finish")
        c.button(self.prompt_rect(), action.removesuffix("  >"), callback,
                 MINT if primary else LINE, INK if primary else WHITE,
                 picture="finish" if self.comparing else "play" if primary else None)
        if not self.comparing:
            c.button(LEAVE, "Skip tutorial", self.leave)
