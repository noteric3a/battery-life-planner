"""One Meter Bay attempt. The solver and marking use the same breadboard nets."""

from battery_quest.common.wiring import Connections, strip
from battery_quest.meter_bay.bench_board import pad
from battery_quest.meter_bay.bench_lessons import LABS
from battery_quest.meter_bay.bench_meter import Reading, current_connection_fault, measure

SCALES = (0.1, 0.2, 0.5, 1, 2, 5)
MODE_NAMES = {"V": "DC volts (V)", "Ω": "resistance (Ω)", "mA": "current (mA)", "Scope": "Scope"}


def shifted_scale(scale, step):
    """Return the next time scale without stepping beyond the dial's limits."""
    index = SCALES.index(scale) + step
    return SCALES[max(0, min(index, len(SCALES) - 1))]


class Experiment:
    """Track the current instrument, probes, readings and remaining lab tasks."""

    def __init__(self, number, *, rig=None):
        """Set up the numbered lab and capture its starting settings for draft tracking."""
        self.number = number
        self.lab = LABS[number - 1]
        self.rig = self.lab.rig if rig is None else rig
        self.index = self.hints = 0
        self.history = []
        self.previous = []
        self.last_miss = None
        self.last_choice = None
        self.show_reference = True
        self.saved_signal = None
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

    @property
    def checked_pair(self):
        """Keep a rejected measurement through a canceled move, only for this exact setup."""
        return self.last_miss is not None and self.last_miss == (self.index, self.settings())

    def check_pair(self, *, for_log=False):
        """Recompute feedback from the circuit. This alone never logs a reading."""
        self.message = self.guidance(for_log=for_log)
        self.last_miss = (self.index, self.settings()) if self.message and self.black else None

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
        if not self.guided or self.setup_correction():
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

    @property
    def scope_ground_misplaced(self):
        """The scope needs a grounded black tip before it can read any signal."""
        return self.mode == "Scope" and self.black is not None and self.net(self.black) != self.net("-")

    @property
    def scope_reversed(self):
        """Recognize when swapping will put the scope's black lead on ground."""
        if not self.scope_ground_misplaced or not self.red:
            return False
        return (self.net(self.red) == self.net("-")
                and self.net(self.black) in {self.net(name) for name in "+" + self.rig.points})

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
        if self.scope_ground_misplaced:
            if self.scope_reversed:
                return Reading(
                    None, "V", "The scope tips are reversed. Choose Swap tips to put black on ground."
                )
            reason = ("Black is on an unused strip." if self.net(self.black) not in {self.net(p) for p in "+" + rig.points}
                      else "The black scope tip needs a ground connection.")
            return Reading(None, "V", f"{reason} Choose Move black and touch the − rail or a connected strip.")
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

    @property
    def pause_reason(self):
        """A held trace or lifted probe temporarily locks the instrument settings."""
        if self.moving:
            return f"Place the {self.moving} tip or press Esc to keep both probes where they are."
        if self.frozen and not self.logged:
            return "The trace is frozen. Press Space or choose Resume before changing the setup."

    @property
    def blocked_edit(self):
        """Distinguish a refused edit from a quiz, hint or measurement warning."""
        return bool(self.message and self.message == self.pause_reason)

    def move_pending(self):
        """The pair stays live until a drop or an explicit cancellation."""
        if self.moving:
            self.message = self.pause_reason
            return True
        return False

    def can_edit(self):
        """Protect a probe move from clicks just as we do from keyboard shortcuts."""
        if self.logged:
            return False
        if reason := self.pause_reason:
            self.message = reason
            return False
        self.message = ""
        return True

    def can_move(self):
        """Check that editing is allowed and the current probes are safe to move."""
        if not self.can_edit():
            return False
        if self.powered and self.mode == "mA":
            self.message = "Turn power off before moving the current probes."
            if self.current_step() == "log":
                self.message += " To keep this reading, choose Log reading."
            return False
        return True

    def cancel_move(self):
        """Deselect a tip without disturbing its contact or the reading."""
        if self.moving:
            self.moving = None
            self.message = ""

    @property
    def movable_pair(self):
        """Only offer the two move controls when both probes are free to move."""
        return self.black is not None and self.probes_free

    @property
    def probes_free(self):
        """Keep positioning and previews subject to the same instrument locks."""
        return not (self.logged or self.frozen or (self.powered and self.mode == "mA"))

    @property
    def next_tip(self):
        """Name the probe being aimed without detaching a working pair."""
        if self.probes_free and (self.moving or not self.black):
            return self.moving or ("black" if self.red else "red")

    def move_tip(self, color):
        """Select a probe for one click. Until placement the original pair still measures."""
        if color not in ("red", "black") or not self.black:
            return
        cancel = self.moving == color
        self.cancel_move()
        if not cancel and self.can_move():
            self.moving = color

    def probe(self, h):
        """Move the selected tip or place a red and black pair in distinct holes."""
        moving = self.moving
        self.cancel_move()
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
        """A deliberate Clear tips click also releases a selected grip."""
        self.cancel_move()
        if self.can_move():
            self.red = self.black = None

    def swap(self):
        """Reverse a placed pair of probes without changing the measured points."""
        if self.can_move() and self.black:
            keep_midpoint = self.checked_pair and self.halfway_upper_span
            self.red, self.black = self.black, self.red
            if keep_midpoint:
                self.message = "Red is on B. Choose Move black and find ground."

    def select(self, mode):
        """Change instruments or modes and lift the tips when the current socket changes."""
        if not self.can_edit() or mode == self.mode:
            return
        if mode == "Scope" and self.number < 16:
            return
        socket_change = "mA" in (mode, self.mode)
        if self.powered and socket_change:
            self.message = "Switch power off before changing to or from mA. It acts like a wire."
            return
        if mode == "Ω" and self.powered:
            self.message = "Turn power off first. An ohmmeter uses its own test current."
            return
        keep_pair = mode == "mA" and self.black and not self.current_error()
        self.mode = mode
        if socket_change and self.red and not keep_pair:
            self.red = self.black = None
            action = self.setup_correction() or "Place red first, then black."
            self.message = "Changing the current socket lifts the tips. " + action

    def power(self):
        """Toggle the supply after checking resistance mode and the current path."""
        if self.moving and self.mode == "mA" and not self.powered and (error := self.current_error()):
            self.message = f"{error} Press Esc to keep the tips in place."
            return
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
        """Step through the scope time scales and report whether the dial moved."""
        scale = shifted_scale(self.scale, step)
        if self.scale != scale and self.can_edit():
            self.scale = scale
            return True
        return False

    def generator(self):
        """Switch the signal generator between 100 Hz and 2 kHz."""
        if self.can_edit():
            self.frequency = 2000 if self.frequency == 100 else 100

    def freeze(self):
        """Hold a valid scope trace or release it for live measurements."""
        if self.move_pending() or self.logged or self.mode != "Scope":
            return
        self.message = ""
        reading = self.read()
        if not reading or reading.error:
            self.message = (
                reading.error if reading else "Place red on the signal and black on ground before freezing."
            )
            return
        self.frozen = not self.frozen

    def guidance(self, reading=None, *, for_log=False):
        """Explain the next correction, including when to resume a frozen trace."""
        reason = self._correction(reading, for_log=for_log)
        if reason and self.frozen:
            return "Press Resume first. " + reason
        return reason

    def setup_correction(self):
        """Describe the next setup change before guiding probe placement."""
        return self.setup_step()[1]

    def setup_step(self):
        """Return a usable control and its instruction, including after a reload."""
        task = self.task
        if task.mode == "mA" and (self.mode != "mA" or self.linked):
            if self.powered:
                return "power", "Switch off the supply before fitting the current meter."
            if self.linked:
                return "link", "Power is off. Now open the link so the meter can replace the jumper."
            return "mA", "The link is open. Select mA on the meter to measure current."
        if self.mode != task.mode:
            if self.powered and self.mode == "mA":
                return "power", "Power off before switching away from mA."
            if self.powered and task.mode == "Ω":
                return "power", "Switch off the supply first. Then select " + MODE_NAMES[task.mode] + "."
            if self.mode == "Scope":
                return "V", "Return to Meter for a DC reading."
            return task.mode, "Select " + MODE_NAMES[task.mode] + " on the instrument."
        if task.mode == "V" and self.rig.gap and not self.linked:
            if self.powered:
                return "power", "Switch the circuit supply off. Then close the link."
            return "link", "Close the link to complete the circuit. Then switch the supply on."
        if self.black is not None and task.mode in ("V", "Scope") and not self.powered:
            return "power", "Use the power switch to turn the circuit supply on. Then check the reading."
        return None, ""

    def current_step(self):
        """Resolve the next action for a pair of probes replacing an open jumper."""
        if self.mode != "mA" or self.task.mode != "mA" or self.linked or not self.black:
            return None
        if self.matches(self.task.pair):
            return "log" if self.powered else "power"
        if self.matches(self.task.pair[::-1]):
            return "power" if self.powered else "swap"
        # Keep a correctly seated tip, even on another hole on the same net.
        a, b = map(self.net, self.task.pair)
        if self.net(self.red) == a:
            return "black"
        if self.net(self.black) == b:
            return "red"
        return "clear"

    @property
    def filter_input(self):
        """Recognize the generator side of the filter, even on an equivalent pair of contacts."""
        return (self.number == 20 and self.mode == "Scope" and self.powered
                and self.black is not None and self.matches("A-"))

    @property
    def halfway_upper_span(self):
        """Find the upper resistor span even on holes that share its nets."""
        return (self.number == 3 and self.mode == "V" and self.red is not None
                and self.black is not None and self.matches("AB"))

    def probe_step(self):
        """Keep a useful contact on a guided reading, including either end of a resistor."""
        if self.filter_input:
            return "red"
        if not (self.guided or self.saved_signal) or not self.red or self.setup_correction():
            return None
        if not self.black:
            return None if not self.guided or self.next_pad() else "clear"
        return self.probe_adjustment()

    def probe_adjustment(self):
        """Find which probe can be kept, without disclosing the new contact."""
        if self.matches(self.task.pair):
            return None
        if self.matches(self.task.pair[::-1]) or self.halfway_upper_span:
            return "swap"
        a, b = map(self.net, self.task.pair)
        red, black = self.net(self.red), self.net(self.black)
        if red == a or (self.mode == "Ω" and red == b):
            return "black"
        if black == b or (self.mode == "Ω" and black == a):
            return "red"
        return "clear"

    def move_help(self, color):
        """Explain the indicated move using the actual two nets and the mode's polarity."""
        action = f"Choose Move {color} and touch"
        if self.moving:
            action = f"Touch {color} to" if self.moving == color else f"Press Tab for {color} and touch"
        if color == "red" and self.filter_input:
            return f"A shows the input before the resistor. Keep black on ground. {action} B for the output."
        if color == "red" and self.number == 19 and self.saved_signal:
            reason = "You already recorded A." if self.matches("A-") else "Both tips are on ground."
            return f"{reason} Keep black. {action} B to compare the tap."
        fixed = "black" if color == "red" else "red"
        a, b = self.task.pair
        target = a if color == "red" else b
        if self.mode == "Ω":
            kept = self.black if color == "red" else self.red
            target = b if self.net(kept) == self.net(a) else a
        why = "A strip or jumper joins both tips. " if self.net(self.red) == self.net(self.black) else ""
        name = {"+": "the red + rail", "-": "the blue − rail"}.get(target, target)
        return f"{why}Keep {fixed} in place. {action} {name}."

    def resistance_miss(self, reading):
        """Explain an incorrect span without giving away the missing test point."""
        if self.net(self.red) == self.net(self.black):
            reason = "A strip or jumper joins both tips. No resistor in between."
        elif self.number == 9:
            if self.index:
                if reading.test_flow[0]:
                    reason = "Just the first resistor. Include the fork too."
                else:
                    reason = "Just the fork. Include the first resistor too."
            elif reading.test_flow[1]:
                reason = "Leave out the first resistor to measure the fork alone."
            else:
                reason = "Only the first resistor is active. Look for current in both branches."
        elif self.number in (7, 10):
            if self.task.pair == "AC":
                reason = "Only one resistor carries test current. Span the full chain."
            elif all(reading.test_flow):
                reason = "Both resistors are active. Measure just the second."
            else:
                reason = "That is the first resistor. The goal is the second one."
        else:
            reason = "Follow the cyan path between your tips."
        return self.adjustment_note(reason)

    def adjustment_note(self, reason):
        """Name the control that keeps a useful contact without giving away a new one."""
        step = self.probe_adjustment()
        if step == "clear":
            return reason + " Choose Clear tips."
        fixed = "red" if step == "black" else "black"
        return f"{reason} Keep {fixed}. Choose Move {step}."

    def scaling_trace(self, reading):
        """Only compare time windows once the scope is on the requested signal."""
        return bool(self.task.scale and self.mode == "Scope" and self.powered and not self.logged
                    and not self.moving and reading and not reading.error and reading.amplitude
                    and reading.frequency and self.matches(self.task.pair)
                    and (not self.task.hz or self.task.hz == reading.frequency))

    def timebase_note(self, reading):
        """Relate the current waveform to the horizontal time scale."""
        period_ms = 1000 / reading.frequency
        period = f"One cycle takes {period_ms:g} ms."
        if self.scale != self.task.scale:
            target = 10 * self.task.scale
            if target == 2 * period_ms:
                period += f" Two take {target:g} ms."
            arrow, button, direction = (
                ("Right", ">", "increase") if self.scale < self.task.scale else ("Left", "<", "decrease")
            )
            return (f"{period} The grid shows {10 * self.scale:g} ms. "
                    f"Use {arrow} arrow or click {button} on Scope to {direction} ms/div.")
        return f"{period} The trace fits. Press Freeze, then Log reading."

    def _correction(self, reading, *, for_log=False):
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
            if (self.mode == "Ω" and not reading.fault_tip and self.rig.gap
                    and not self.linked and self.net("+") in (self.net(self.red), self.net(self.black))):
                return "OL. The open link isolates the + rail. Move the tip on + to the resistor network."
            return reading.error
        if not self.matches(task.pair):
            if self.mode != "mA" and (step := self.probe_step()) in ("red", "black"):
                return self.move_help(step)
            if self.mode == "Ω":
                return self.resistance_miss(reading)
            if self.mode == "V" and not self.matches(task.pair[::-1]):
                if self.net(self.red) == self.net(self.black):
                    return self.adjustment_note("A strip or jumper joins both tips.")
                if self.halfway_upper_span:
                    return "Both halves drop 2.50 V. Swap tips to put red on B. Then move black to ground."
                return self.adjustment_note("That voltage is across a different part of the circuit.")
            if self.net(self.red) == self.net(self.black):
                return "A strip or jumper joins both tips. Move one tip to the other side of the part."
            if self.matches(task.pair[::-1]):
                if self.mode == "mA":
                    if for_log and self.number == 13 and reading.value < 0:
                        return "This log needs current entering red. Power down, choose Swap tips, then power on."
                    return f"{reading.value:.2f} mA. Current enters black. Power down, choose Swap tips, then power on."
                return "The tips are reversed. Choose Swap tips or press S to flip the sign."
            return "That reading is from a different part of the circuit. Follow the connected strips or ask for a hint."
        if task.hz and self.frequency != task.hz:
            return f"Set the generator to {task.hz:,} Hz. The generator changes the signal itself."
        if task.scale and self.scale != task.scale:
            return self.timebase_note(reading)
        if task.freeze and not self.frozen:
            return "Press Freeze to hold the waveform, then log it."
        return ""

    def log(self):
        """Record a valid measurement once, using peak-to-peak voltage for scope traces."""
        if self.logged:
            return
        if self.move_pending():
            return
        self.check_pair(for_log=True)
        if self.message:
            return
        reading = self.read()
        self.history.append(self.value_label(reading))

    def value_label(self, reading):
        """Use the same precision and units on the big board and in the notebook."""
        label = f"{reading.value:.2f} {reading.unit}"
        if self.mode == "Ω" and round(reading.value, 2) >= 1000:
            label = f"{reading.value / 1000:.2f} kΩ"
        if self.mode == "Scope":
            if not reading.amplitude or not reading.frequency:
                return f"{reading.value:.2f} V DC"
            label = f"{reading.amplitude * 2:.2f} Vpp  ·  {reading.frequency:g} Hz"
        return label

    def advance(self):
        """Save the logged setup and prepare probes and hints for the next task."""
        if not self.logged or self.index + 1 == len(self.lab.tasks):
            return
        self.previous.append(self.settings())
        if self.lab.tasks[self.index + 1].mode == "Scope":
            # Recomputed on draft replay, never parsed from the rounded notebook label.
            self.saved_signal = self.read()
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
        if self.logged:
            return
        if not self.guidance():
            self.message = ("Back at the bench, press Esc to keep both tips. Then choose Log reading. No star spent."
                            if self.moving else "I can use that reading. Press Log reading. No star spent.")
            return
        self.count_hint()
        if self.moving and not self.setup_correction():
            color = self.probe_adjustment()
            if color in ("red", "black"):
                self.message = self.move_help(color)
                return
        self.setup_hint()
        if self.moving:
            self.message = "Back at the bench, press Esc to keep both tips. " + self.message

    def setup_hint(self):
        """Explain the changes needed at the meter or on the board."""
        task = self.task
        a, b = task.pair.replace("-", "−")
        if task.mode == "mA":
            step = self.current_step()
            if step == "swap" or (step == "power" and self.powered):
                prefix = "Power down first. " if self.powered else ""
                self.message = f"{prefix}Choose Swap tips for red on {a} and black on {b}. Then turn power on."
            elif step == "power":
                self.message = f"Red is connected to {a} and black to {b}. Turn power on, then choose Log reading."
            elif step in ("red", "black"):
                target, keep = (a, "black") if step == "red" else (b, "red")
                self.message = f"Keep {keep} in place. Choose Move {step} and touch {target}. Then turn power on."
            elif self.mode == "mA" and self.red and not self.black and not self.linked:
                self.message = self.probe_prompt()
            else:
                steps = []
                if self.powered:
                    steps.append("Turn power off.")
                if self.linked:
                    steps.append("Open the link.")
                if self.mode != "mA":
                    steps.append("Choose mA.")
                if step == "clear":
                    steps.append("Choose Clear tips.")
                steps.append(f"I put red on {a}, black on {b}. Turn power on.")
                self.message = " ".join(steps)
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
        elif task.scale:
            self.message = self.scale_hint(a, b)
        else:
            steps = []
            if self.frozen:
                steps.append("Press Resume.")
            if self.mode != "Scope":
                steps.append("Choose Scope.")
            if not self.powered:
                steps.append("Turn power on.")
            steps.append(f"Red on {a}, black on {b}.")
            if task.freeze:
                steps.append("Press Freeze.")
            self.message = " ".join(steps)

    def scale_hint(self, red, black):
        """Coach the first missing step, leaving the time setting to the student."""
        if self.mode != "Scope":
            return "Choose Scope. It shows how the voltage changes over time."
        if not self.powered:
            return "Turn the supply on so the scope can see the wave."
        thaw = "Press Resume first. " if self.frozen else ""
        if not self.black or not self.matches(self.task.pair):
            return thaw + f"Check the signal first. I use red on {red} and black on {black} or a connected strip."
        if self.task.hz and self.frequency != self.task.hz:
            return thaw + f"Set the generator to {self.task.hz:,} Hz. That changes the wave itself."
        if self.scale == self.task.scale:
            return "The wave fits. Press Freeze to hold it, then log your reading."
        return (f"ms/div means milliseconds per square. Ten squares at {self.scale:g} ms "
                f"give me {10 * self.scale:g} ms.")
