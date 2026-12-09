"""One Meter Bay attempt. The solver and marking use the same breadboard nets."""

from bench_board import pad
from bench_lessons import LABS
from bench_meter import Reading, current_connection_error, measure
from wiring import Connections, strip

SCALES = (0.1, 0.2, 0.5, 1, 2, 5)
MODE_NAMES = {"V": "DC volts (V)", "Ω": "resistance (Ω)", "mA": "current (mA)", "Scope": "Scope"}


class Experiment:
    def __init__(self, number):
        self.number = number
        self.lab = LABS[number - 1]
        self.rig = self.lab.rig
        self.index = self.hints = 0
        self.history = []
        self.previous = []
        self.mode = "V"
        self.powered = number != 11
        self.linked = bool(self.rig.gap) and number != 11
        self.red = self.black = None
        self.scale = 0.1 if number == 17 else 0.2
        self.frequency = self.rig.hz
        self.frozen = False
        self.message = ""
        self.tried_hint = False
        self.reconnect()
        self.initial = self.settings()

    def settings(self):
        # Keep the actual contacts, including equivalent holes on a shared strip.
        return {
            "mode": self.mode,
            "powered": self.powered,
            "linked": self.linked,
            "red": list(self.red) if self.red else None,
            "black": list(self.black) if self.black else None,
            "scale": self.scale,
            "frequency": self.frequency,
            "frozen": self.frozen,
            "tried_hint": self.tried_hint,
        }

    @property
    def task(self):
        return self.lab.tasks[self.index]

    @property
    def logged(self):
        return len(self.history) > self.index

    def reconnect(self):
        self.nets = Connections()
        links = list(self.rig.links)
        if self.linked:
            links.append(self.rig.gap)
        for a, b in links:
            self.nets.join(strip(pad(a)), strip(pad(b)))

    def net(self, contact):
        if isinstance(contact, str):
            contact = pad(contact)
        return self.nets.root(strip(contact))

    def matches(self, pair):
        actual = (self.net(self.red), self.net(self.black))
        target = tuple(map(self.net, pair))
        return actual == target or (self.mode == "Ω" and actual == target[::-1])

    def resistor_branches(self):
        return [(self.net(a), self.net(b), r) for a, b, r in self.rig.resistors]

    def current_error(self):
        if not self.black:
            return "Place both tips in the open path before turning power on."
        red, black = self.net(self.red), self.net(self.black)
        rails = {self.net("+"), self.net("-")}
        if {red, black} != rails:
            if not self.rig.gap:
                return "This board has no current link. Use V or Ω to measure across parts."
            if self.linked:
                return "Open the link first. The meter needs to take the jumper's place."
        problem = current_connection_error(red, black, self.resistor_branches(), rails)
        if problem:
            return problem
        if {red, black} != set(map(self.net, self.rig.gap)):
            return "These points do not bridge the gap. Put one tip at each end of the dashed link."
        return ""

    def read(self):
        if not self.red or not self.black:
            return None
        rig = self.rig
        plus, minus = self.net("+"), self.net("-")
        if plus == minus and self.powered:
            return Reading(None, self.mode, "Supply short. Turn off power and check the wiring.")
        if self.mode == "mA" and not self.powered:
            return Reading(
                None,
                "mA",
                self.current_error() or "The meter bridges the gap. Turn power on to read the current.",
            )
        if self.mode == "Scope" and self.net(self.black) != minus:
            if self.net(self.red) == minus:
                return Reading(
                    None, "V", "The scope tips are reversed. Choose Swap tips to put black on ground."
                )
            return Reading(None, "V", "Clip the scope ground to the − rail or a strip wired to it.")
        capacitor = None
        if rig.capacitor:
            a, b, farads = rig.capacitor
            capacitor = (self.net(a), self.net(b), farads)
        return measure(
            self.mode,
            self.net(self.red),
            self.net(self.black),
            self.resistor_branches(),
            {plus: rig.volts, minus: 0},
            powered=self.powered,
            wave=(plus, 2, self.frequency) if self.frequency else None,
            capacitor=capacitor,
        )

    def can_edit(self):
        if self.logged:
            return False
        if self.frozen:
            self.message = "The trace is frozen. Press Resume before changing settings or moving a probe."
            return False
        self.message = ""
        return True

    def can_move(self):
        if not self.can_edit():
            return False
        if self.powered and self.mode == "mA":
            self.message = "Turn power off before moving the current probes."
            return False
        return True

    def probe(self, h):
        if not self.can_move():
            return
        if self.red is None or self.black is not None:
            self.red, self.black = h, None
        elif self.red == h:
            self.message = "That hole already holds red. Pick a different hole for black."
        else:
            self.black = h

    def clear(self):
        if self.can_move():
            self.red = self.black = None

    def swap(self):
        if self.can_move() and self.black:
            self.red, self.black = self.black, self.red

    def select(self, mode):
        if not self.can_edit() or mode == self.mode:
            return
        if mode == "Scope" and self.number < 16:
            return
        if self.powered and "mA" in (mode, self.mode):
            self.message = "Switch power off before changing to or from mA. It acts like a wire."
            return
        if mode == "Ω" and self.powered:
            self.message = "Turn power off first. An ohmmeter uses its own test current."
            return
        if "mA" in (mode, self.mode):
            self.red = self.black = None
        self.mode = mode

    def power(self):
        if not self.can_edit():
            return
        if not self.powered and self.mode == "Ω":
            self.message = "Choose V or mA before switching the supply back on."
            return
        if not self.powered and self.mode == "mA":
            self.message = self.current_error()
            if self.message:
                return
        self.powered = not self.powered

    def link(self):
        if not self.can_edit() or not self.rig.gap:
            return
        if self.powered:
            self.message = "Switch off the supply before moving the link."
            return
        self.linked = not self.linked
        self.reconnect()

    def cycle_scale(self, step=1):
        if self.can_edit():
            self.scale = SCALES[(SCALES.index(self.scale) + step) % len(SCALES)]

    def generator(self):
        if self.can_edit():
            self.frequency = 2000 if self.frequency == 100 else 100

    def freeze(self):
        if self.logged or self.mode != "Scope":
            return
        self.message = ""
        reading = self.read()
        if not reading or reading.error:
            self.message = (
                reading.error if reading else "Place red on the signal and black on ground before freezing."
            )
            return
        self.frozen = not self.frozen

    def guidance(self):
        reason = self._correction()
        if reason and self.frozen:
            return "Press Resume first. " + reason
        return reason

    def _correction(self):
        task = self.task
        if self.mode != task.mode:
            if self.powered and self.mode == "mA":
                return "Power off before switching away from mA."
            if self.powered and task.mode in ("Ω", "mA"):
                return "Switch off the supply first. Then select " + MODE_NAMES[task.mode] + "."
            if self.mode == "Scope":
                return "Return to Meter for a DC reading."
            return "Select " + MODE_NAMES[task.mode] + " on the instrument."
        if task.mode == "mA" and self.linked and not self.black:
            return "Turn power off and open the link. The meter must replace the jumper."
        if task.mode == "V" and self.rig.gap and not self.linked:
            return "Switch off and close the link for a complete circuit before measuring voltage."
        if self.black is None:
            return (
                "Click a red test point, then a black reference."
                if not self.red
                else "Click a hole to place the black probe."
            )
        reading = self.read()
        if reading.error:
            return reading.error
        if not self.matches(task.pair):
            if self.matches(task.pair[::-1]):
                if self.mode == "mA":
                    return "Power down, swap the probes, then power on. The meter reads positive current from red to black."
                return "The tips are reversed. Swap them for the requested direction."
            return "That reading is from a different part of the circuit. Follow the connected strips or ask for a hint."
        if task.hz and self.frequency != task.hz:
            return f"Set the generator to {task.hz:,} Hz. The generator changes the signal itself."
        if task.scale and self.scale != task.scale:
            return f"The screen spans {10 * self.scale:g} ms. Adjust ms/div to fit the requested cycles, then Freeze."
        if task.freeze and not self.frozen:
            return "Press Freeze to hold the waveform, then log it."
        return ""

    def log(self):
        if self.logged:
            return
        self.message = self.guidance()
        if self.message:
            return
        reading = self.read()
        label = f"{reading.value:.2f} {reading.unit}"
        if self.mode == "Ω" and round(reading.value, 2) >= 1000:
            label = f"{reading.value / 1000:.2f} kΩ"
        if self.mode == "Scope":
            label = f"{reading.amplitude * 2:.2f} Vpp  ·  {reading.frequency:g} Hz"
        self.history.append(label)

    def advance(self):
        if not self.logged or self.index + 1 == len(self.lab.tasks):
            return
        self.previous.append(self.settings())
        self.index += 1
        self.message = ""
        self.frozen = False
        self.tried_hint = False
        if self.task.mode != self.mode and "mA" in (self.task.mode, self.mode):
            self.red = self.black = None

    def count_hint(self):
        if not self.tried_hint:
            self.hints = min(2, self.hints + 1)
        self.tried_hint = True

    def hint(self):
        if self.logged:
            return
        if not self.guidance():
            self.message = "You're ready! Choose Log reading to record this measurement. No star spent."
            return
        self.count_hint()
        task = self.task
        a, b = task.pair.replace("-", "−")
        self.message = f"Choose {MODE_NAMES[task.mode]}. Put red on {a} and black on {b}."
        if task.mode == "mA":
            link = "Open the link" if self.linked else "Leave the link open"
            self.message = f"Power off. {link}, select mA, bridge red {a} to black {b}, then power on."
        if task.mode == "Ω":
            self.message = f"Power off. Choose Ω and touch the two strips at {a} and {b}."
        if task.mode == "V" and self.mode == "Scope":
            self.message = ("Press Resume. " if self.frozen else "") + (
                f"Choose Meter for DC voltage. With power on, put red on {a} and black on {b}."
            )
        if task.mode == "Scope":
            steps = []
            if self.frozen:
                steps.append("Press Resume.")
            if self.mode != "Scope":
                steps.append("Choose Scope.")
            if not self.powered:
                steps.append("Turn power on.")
            steps.append(f"Red on {a}, black on {b}.")
            if task.hz:
                steps.append(f"Set the generator to {task.hz:,} Hz.")
            if task.scale:
                steps.append(f"Use {task.scale:g} ms/div.")
            if task.freeze:
                steps.append("Press Freeze.")
            self.message = " ".join(steps)
