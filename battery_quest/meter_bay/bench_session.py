"""One Meter Bay attempt. The solver and marking use the same breadboard nets."""

from battery_quest.common.wiring import Connections, strip
from battery_quest.meter_bay.bench_board import pad
from battery_quest.meter_bay.bench_lessons import LABS
from battery_quest.meter_bay.bench_meter import Reading, current_connection_fault, measure

SCALES = (0.1, 0.2, 0.5, 1, 2, 5)
MODE_NAMES = {"V": "DC volts (V)", "Ω": "resistance (Ω)", "mA": "current (mA)", "Scope": "Scope"}


class Experiment:
    """Track the current instrument, probes, readings and remaining lab tasks."""

    def __init__(self, number):
        """Set up the numbered lab and capture its starting settings for draft tracking."""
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
        self.moving = None  # A pending click never changes a saved reading.
        self.scale = 0.1 if number == 17 else 0.2
        self.frequency = self.rig.hz
        self.frozen = False
        self.message = ""
        self.tried_hint = False
        self.reconnect()
        self.initial = self.settings()

    def settings(self):
        """Snapshot instrument settings and exact probe holes for replay."""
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
        """Return the measurement requested at the current step."""
        return self.lab.tasks[self.index]

    @property
    def logged(self):
        """Tell whether the current reading is already in the lab notebook."""
        return len(self.history) > self.index

    def reconnect(self):
        """Rebuild the electrical nets from fixed jumpers and the optional link."""
        self.nets = Connections()
        links = list(self.rig.links)
        if self.linked:
            links.append(self.rig.gap)
        for a, b in links:
            self.nets.join(strip(pad(a)), strip(pad(b)))

    def net(self, contact):
        """Resolve a pad name or board contact to its connected strip group."""
        if isinstance(contact, str):
            contact = pad(contact)
        return self.nets.root(strip(contact))

    def matches(self, pair):
        """Compare probe nets in order, allowing reversed tips for resistance."""
        actual = (self.net(self.red), self.net(self.black))
        target = tuple(map(self.net, pair))
        return actual == target or (self.mode == "Ω" and actual == target[::-1])

    @property
    def guided(self):
        """Reveal probe targets in introductory labs or after a hint."""
        return self.number in (1, 2, 6, 11, 16) or self.tried_hint

    def next_pad(self):
        """Suggest a contact only when it can complete the requested measurement."""
        if not self.guided or self.setup_correction() or (self.mode == "mA" and self.linked):
            return None
        a, b = self.task.pair
        if self.black and not self.moving:
            return None
        if not self.red:
            return a
        fixed = self.red
        if self.moving == "red":
            a, b = b, a
            fixed = self.black
        if self.net(fixed) == self.net(a):
            return b
        if self.mode == "Ω" and self.net(fixed) == self.net(b):
            return a
        return None

    def probe_prompt(self):
        """Explain where the next probe goes using the available level of guidance."""
        if correction := self.setup_correction():
            return correction
        if not self.guided:
            return "Click for the black tip. Right-click the board to start over."
        target = self.next_pad()
        if target:
            name = target.replace("-", "−")
            if self.mode == "Ω":
                return f"Touch black to {name} or a connected strip. A resistor reads the same in either direction."
            return f"Place black on {name} or a connected strip. The gold ring marks one option."
        a, b = self.task.pair.replace("-", "−")
        if self.mode == "Ω":
            return f"Red is outside the requested pair. Choose Clear tips and start at {a} or {b}."
        return f"Choose Clear tips and start with red on {a}. The direction matters for this reading."

    def resistor_branches(self):
        """Map each resistor to its two electrical nets and resistance in ohms."""
        return [(self.net(a), self.net(b), r) for a, b, r in self.rig.resistors]

    def current_error(self):
        """Explain why the ammeter cannot safely replace the missing link."""
        fault = self.current_fault()
        return fault.error if fault else ""

    def current_fault(self):
        """Carry the current setup diagnostic and its probe, when one is at fault."""
        if not self.black:
            return Reading(None, "mA", "Place both tips in the open path before turning power on.")
        red, black = self.net(self.red), self.net(self.black)
        rails = {self.net("+"), self.net("-")}
        if {red, black} != rails:
            if not self.rig.gap:
                return Reading(None, "mA", "This board has no current link. Use V or Ω to measure across parts.")
            if self.linked:
                return Reading(None, "mA", "Open the link first. The meter needs to take the jumper's place.")
        if fault := current_connection_fault(red, black, self.resistor_branches(), rails):
            return fault
        if {red, black} != set(map(self.net, self.rig.gap)):
            return Reading(None, "mA", "These points do not bridge the gap. Put one tip at each end of the dashed link.")
        return None

    def read(self):
        """Measure the connected tips, returning no reading until both are placed."""
        if not self.red or not self.black:
            return None
        rig = self.rig
        plus, minus = self.net("+"), self.net("-")
        if plus == minus and self.powered:
            return Reading(None, self.mode, "Supply short. Turn off power and check the wiring.")
        if self.mode == "mA" and not self.powered:
            if fault := self.current_fault():
                return fault
            if self.matches(rig.gap[::-1]):
                message = "Current will enter black first, so the reading will be negative. Choose Swap tips for positive current."
                return Reading(None, "mA", message)
            return Reading(None, "mA", "The meter bridges the gap. Turn power on to read the current.")
        if self.mode == "Scope" and self.net(self.black) != minus:
            if self.net(self.black) not in {self.net(p) for p in "+" + rig.points}:
                return Reading(
                    None, "V", "Black is on an unused strip. Move black to ground and red to the signal."
                )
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
        """Cancel pending moves and block changes to logged or frozen readings."""
        self.moving = None
        if self.logged:
            return False
        if self.frozen:
            self.message = "The trace is frozen. Press Resume before changing settings or moving a probe."
            return False
        self.message = ""
        return True

    def can_move(self):
        """Check that editing is allowed and the current probes are safe to move."""
        if not self.can_edit():
            return False
        if self.powered and self.mode == "mA":
            self.message = "Turn power off before moving the current probes."
            return False
        return True

    def cancel_move(self):
        """Deselect a tip without disturbing its contact or the reading."""
        if self.moving:
            self.moving = None
            self.message = ""

    def move_tip(self, color):
        """Select a probe for one click. Until placement the original pair still measures."""
        cancel = self.moving == color
        if color in ("red", "black") and self.black and self.can_move() and not cancel:
            self.moving = color

    def probe(self, h):
        """Move the selected tip or place a red and black pair in distinct holes."""
        moving = self.moving
        if not self.can_move():
            return
        if moving:
            other = "red" if moving == "black" else "black"
            if h == (self.red if other == "red" else self.black):
                self.moving = moving
                self.message = f"That hole holds {other}. Pick a different hole for {moving}."
                return
            if moving == "red":
                self.red = h
            else:
                self.black = h
        elif self.red is None or self.black is not None:
            self.red, self.black = h, None
        elif self.red == h:
            self.message = "That hole already holds red. Pick a different hole for black."
        else:
            self.black = h

    def clear(self):
        """Lift both probes when the current setup allows it."""
        if self.can_move():
            self.red = self.black = None

    def swap(self):
        """Reverse a placed pair of probes without changing the measured points."""
        if self.can_move() and self.black:
            self.red, self.black = self.black, self.red

    def select(self, mode):
        """Change instruments or modes and lift the tips when the current socket changes."""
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
        keep_pair = mode == "mA" and self.black and not self.current_error()
        if "mA" in (mode, self.mode) and self.red and not keep_pair:
            self.red = self.black = None
            self.message = "Changing the current socket lifts the tips. Place red first, then black."
        self.mode = mode

    def power(self):
        """Toggle the supply after checking resistance mode and the current path."""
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
        """Open or close the removable jumper with power off, then rebuild the nets."""
        if not self.can_edit() or not self.rig.gap:
            return
        if self.powered:
            self.message = "Switch off the supply before moving the link."
            return
        self.linked = not self.linked
        self.reconnect()

    def cycle_scale(self, step=1):
        """Step through the scope time bases, wrapping at either end."""
        if self.can_edit():
            self.scale = SCALES[(SCALES.index(self.scale) + step) % len(SCALES)]

    def generator(self):
        """Switch the signal generator between 100 Hz and 2 kHz."""
        if self.can_edit():
            self.frequency = 2000 if self.frequency == 100 else 100

    def freeze(self):
        """Hold a valid scope trace or release it for live measurements."""
        self.moving = None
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

    def guidance(self, reading=None):
        """Explain the next correction, including when to resume a frozen trace."""
        reason = self._correction(reading)
        if reason and self.frozen:
            return "Press Resume first. " + reason
        return reason

    def setup_correction(self):
        """Identify the next setup change before guiding probe placement."""
        task = self.task
        if task.mode == "mA" and (self.mode != "mA" or not self.black):
            if self.powered:
                return "Switch off the supply before fitting the current meter."
            if self.linked:
                return "Power is off. Now open the link so the meter can replace the jumper."
            if self.mode != "mA":
                return "The link is open. Select mA on the meter to measure current."
        if self.mode != task.mode:
            if self.powered and self.mode == "mA":
                return "Power off before switching away from mA."
            if self.powered and task.mode == "Ω":
                return "Switch off the supply first. Then select " + MODE_NAMES[task.mode] + "."
            if self.mode == "Scope":
                return "Return to Meter for a DC reading."
            return "Select " + MODE_NAMES[task.mode] + " on the instrument."
        if task.mode == "V" and self.rig.gap and not self.linked:
            if self.powered:
                return "Switch the circuit supply off. Then close the link."
            return "Close the link to complete the circuit. Then switch the supply on."
        if self.black is not None and task.mode in ("V", "Scope") and not self.powered:
            return "Use the power switch to turn the circuit supply on. Then choose Log reading."
        return ""

    def _correction(self, reading):
        """Return the first unmet condition for logging the requested reading."""
        task = self.task
        if correction := self.setup_correction():
            return correction
        if self.mode == "mA" and not self.red:
            return (
                "Bridge the dashed gap. Put red where current enters the meter and black where it leaves."
            )
        if self.black is None:
            return self.probe_prompt() if self.red else "Click a red test point, then a black reference."
        if reading is None:
            reading = self.read()
        if reading.error:
            return reading.error
        if not self.matches(task.pair):
            if self.net(self.red) == self.net(self.black):
                return "A strip or jumper joins both tips. Move one tip to the other side of the part."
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
        """Record a valid measurement once, using peak-to-peak voltage for scope traces."""
        if self.logged:
            return
        if self.moving:
            self.message = (
                f"Place the {self.moving} tip or press Esc to keep the old position before logging."
            )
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
        """Save the logged setup and prepare probes and hints for the next task."""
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
        """Charge at most one hint per task and two per lab."""
        if not self.tried_hint:
            self.hints = min(2, self.hints + 1)
        self.tried_hint = True

    def hint(self):
        """Describe the required setup and waive the hint cost for a ready reading."""
        self.moving = None
        if self.logged:
            return
        if not self.guidance():
            self.message = "I can use that reading. Press Log reading. No star spent."
            return
        self.count_hint()
        task = self.task
        a, b = task.pair.replace("-", "−")
        if task.mode == "mA":
            link = "Open the link" if self.linked else "Leave the link open"
            self.message = f"Turn power off. {link}. Choose mA. I put red on {a}, black on {b}. Turn power on."
        elif task.mode == "Ω":
            self.message = f"Turn power off. Choose Ω. I put a tip on {a} and a tip on {b}. Either color works."
            if self.mode == "Ω" and self.red and not self.black:
                self.message = self.probe_prompt()
        elif task.mode == "V":
            steps = []
            if self.frozen:
                steps.append("Press Resume.")
            open_link = self.rig.gap and not self.linked
            power_down = self.powered and (self.mode == "mA" or open_link)
            if power_down:
                steps.append("Turn power off.")
            if self.mode != "V":
                steps.append("Choose Meter, then V." if self.mode == "Scope" else "Choose V.")
            if open_link:
                steps.append("Close the link.")
            if not self.powered or power_down:
                steps.append("Turn power on.")
            steps.append(f"I put red on {a}, black on {b}. Black is my reference.")
            self.message = " ".join(steps)
        else:
            steps = []
            if self.frozen:
                steps.append("Press Resume.")
            if self.mode != "Scope":
                steps.append("Choose Scope.")
            if not self.powered:
                steps.append("Turn power on.")
            steps.append(f"I use red on {a}, black on {b}.")
            if task.hz:
                steps.append(f"Set Generator to {task.hz:,} Hz.")
            if task.scale:
                steps.append(f"Use {task.scale:g} ms/div.")
            if task.freeze:
                steps.append("Press Freeze.")
            self.message = " ".join(steps)
