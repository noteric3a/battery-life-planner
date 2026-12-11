# Battery Quest

A Pygame battery-life workbench for choosing a battery for a circuit. Place real components on a breadboard, select your battery and target runtime, and watch Matplotlib plot the remaining usable energy as the test runs.

## Run it

Use Python 3.10 or newer. In the repository folder on macOS or Linux, run

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

On this Mac, double-click **Run Planner.command** after setup. On Windows, use `.venv\Scripts\python.exe` for the install and launch commands. The Pygame dependency is the community edition, imported as `pygame`.

On a first launch, choose **Campaign**, **Sandbox**, or **Characters**. Campaign opens to the island map automatically on later launches. Select **Home** on the map to switch modes. **Characters** introduces each world's guide and what they teach.

Use the gear next to **Home** on the campaign map to set **Reduced motion**, **Confirm result shortcuts**, or **Entry animations** before starting a level.

## Signal Island

The full runthrough shows a Sandbox battery test and every Campaign and lab stage. [Video chapters](docs/signal-island-walkthrough.md)

Choose **Campaign** on the home screen, then select the tutorial marker on the pier. Tralalero Tralala, a shark in three blue sneakers, needs your help bringing a ferry home. On the practice board, click a hole to see its five connected contacts. Choose **Bridge gap** to join both sides of that column, then try a neighboring column.

Select an unlocked stop to preview its goal. Press the triangular **Play** button or use **Enter** to start. Choose **Cancel** to stay on the map. The gear lets you change **Entry animations** and use **Confirm result shortcuts** to control the popup for Next and Replay on result screens.

Each world has its own scene transition. A wave washes over the Pier, leaves sweep across Logic Grove, stage curtains close and open in Clockwork Hall, and an oscilloscope trace rises through Meter Bay. **Reduced motion** skips these wipes.

Build a dock light with the shark in six short steps. Pick a resistor and a red LED from the **Parts library** on the right. Drag each part to free holes or click its card and then the board. The gold outline suggests one spot. You can choose another. Try **Undo** and **Redo**, hover over a pin to trace its strip, then follow the gold rings to wire the light.

The LED lights up as soon as the circuit works. Choose **Check circuit** to watch the current flow and finish the tutorial. You can use **Skip setup** to place the remaining parts, skip individual practice steps, or open **Controls** for an illustrated guide. Practice is free. Select the tutorial marker again to replay it.

**Ask for a hint** and your guide walks in beside the board. Spoken lines type into the bubble while the rest of the scene dims. The first hint gives a clue. The second shows which pins to connect. Use **Pause** to keep a tip on screen, **Next** to read another step, or **Got it** to go back to building. **Hear guide** replays the current advice. Press **Esc** to dismiss a hint early. With reduced motion enabled, the guide stays still and shows the whole line immediately.

![The pier map with a main route and five optional labs](assets/signal-island.png)

The tutorial leads into **40 story levels**. Five optional pier labs and 20 Meter Bay labs bring the total to **65 scored challenges**. Your earlier builds and stars stay with their original puzzles. If you reached a later puzzle in an older save, you can return to the new stops for more stars.

| Destination | What you build |
| --- | --- |
| The pier · levels 1–6 | An LED loop, a switched lamp, independent parallel branches and a voltage divider |
| Sandbox · available from the start | Freeform breadboards, the full component library, battery testing and a separate logic board |
| The pier · five optional labs after level 6 | A series-parallel light, a 1 V divider, a signal mixer, a balanced bridge and an eight-pin voltage follower |
| Logic Grove · levels 7–26 | Start with a button and an LED. Combine gate answers, repair a mooring signal, route calls, and build a half adder and a voting circuit. |
| Clockwork Hall · levels 27–31 | Power a microcontroller, load a program for the exit sign, and decide which stage signals can raise the curtain. |
| Memory Stage · levels 32–40 | Store one bit, make a light toggle, pass a signal between two bits and build the lighthouse finite state machine. |
| Meter Bay · 20 measurement labs | Use a digital multimeter and an oscilloscope on prewired circuits, from a 5 V supply to a low-pass filter |

Scroll down or drag the scrollbar to explore later stops in each world. The map brings the active or next level into view when you return from a level.

After level 6, take the **Ferry to Logic Grove** on the map or follow the gold trail to the five pier labs. The first crossing to Logic Grove, Clockwork Hall and Meter Bay includes a welcome from that world's guide. Choose **Continue** or **Skip** to land early. The game saves your welcomes so later trips use a brief ferry animation. **Reduced motion** shows a still welcome on the first visit and makes return trips immediate. Switch off **Entry animations** to travel instantly.

After level 28, choose **Ferry to Meter Bay** on the victory screen to start measuring. Return to Clockwork Hall to continue with the memory levels. **Up next** points to the next unfinished story level and offers any remaining pier labs after the lighthouse. Choose a completed stop on the map to replay it.

**Repair or build.** Open a pier lab and choose **Repair a board** to troubleshoot a circuit the crew left behind. Choose **Start empty** to design your own. Both routes accept equivalent wiring and use the same star rules. The **Lab drawing** stays available as you work. A glowing LED can hide a broken parallel path, so trace each branch by hovering over its holes.

**Read the meter.** In level 5, tap the lower resistor in the lesson to change its value. Watch the meter move from half the supply to two thirds. On your board, the meter and the larger display beside it show the same voltage. **OPEN** means the probes lack a reference, **SHORT** flags a short circuit, and **0.00 V** is a measured zero.

**Take a measurement.** Choose **Probe holes**, click a hole for the red lead, then one for the black lead. The meter shows red minus black. Once the circuit works, gold rings mark a strip you can use. Choose **Move red** or **Move black** to change one contact while keeping the other fixed. Press **Esc** to cancel a move or, when no move is pending, resume wiring.

In **Tide sensor**, open **Lab drawing** and move the black lead from ground to +5 V. The voltage at M stays 1 V above ground, but the meter now reads −4 V. On your board, **Swap tips** reverses the sign. In **Balance bridge** and **Echo station**, either probe order works. Measure across the two indicated points. Two tips on the same strip also read zero and won’t count.

In **Radio mixer**, the drawing lets you compare the input and output at their highest and lowest points. On your board, hover over the scope to inspect a voltage. Click the gold ring at the crest, then the trough, to record both readings. If you are probing other contacts, choose **Return to lab meter** first. Practice on the drawing is free and leaves the board measurements to you.

**Follow a signal.** Open **Lesson** or **Lab drawing** to watch a circuit in slow motion. Yellow follows current or a high signal. Cyan shows logic zero. In **Mini datasheet**, select a part and try its inputs. For a flip-flop, change D and press **Tick** to see when Q changes. Practice leaves your board and score alone.

When current passes through a resistor, an orange zigzag follows it and a few pixels of heat rise from the part. The resistor converts electrical energy to heat. The same current enters and leaves it. The glow illustrates this process without measuring temperature.

In the later Logic Grove lessons, follow a signal through several gates. A dot splits the signal between paths. Wires that cross with a gap stay separate. In **Cargo count**, read the lights from L1 to L0. L1 counts twos and L0 counts ones, so `10` means two crates.

**Watch the clock.** In Memory Stage, press **Tick** to send one pulse. The green arrow marks the rising edge, when the clock goes from 0 to 1. Each flip-flop copies D into Q at that instant. Try changing D and watch Q hold its value until the next tick. Both flip-flops in a two-bit circuit sample together.

**Follow a signal on your own board.** In guided levels, the mint outline shows which control to try next once the wiring works. In the memory levels, changing a button can change D, the next value. Press **Tick** to copy D into Q, the stored value that drives the lights. At the lighthouse, watch both bits move together from `01` to `10`.

**Solve a milestone.** Every fifth story level is Hard, and every tenth is Super hard. Super hard levels open with one problem brief. Use **Add gate** on logic milestones to choose any of the six gates and add copies as needed. The circuit checker accepts a safe circuit when its outputs match every case.

**Compare amplifier outputs.** In **Pier Lab 5 → Echo Station**, trace the yellow 2.50 V input and purple output. The lab uses a 1× voltage follower, so both read 2.50 V. Choose **Try 1.5× gain** to see the feedback resistors raise the output to 3.75 V. **Show lab circuit** returns to the original drawing. These markers illustrate signal direction. The ideal amplifier inputs draw no current.

**Meet your guides.** Tralalero Tralala leads the island’s pier challenges. Strawberry Elephant teaches logic gates in the berry forest of **Logic Grove**. Ballerina Coppachina introduces controllers and clocked memory in the mechanical theater of **Clockwork Hall**. In **Meter Bay**, Triple T teaches measurement from a neon rooftop lab.

Your guide walks on screen to introduce the lesson. Select **Try it** to open the practice circuit. The guide gives one short cue for the current activity. Use **Next** to advance, **Back** to revisit the previous activity, and **Go to board** to finish. **Review explanation** brings the guide back, then returns you to the same exercise. Choose **Skip explanation** to go straight to the activity, or **I already know this** to skip the lesson from its first activity. **Reduced motion** shows the guide in place.

In **First signal**, disconnect and reconnect the lead to compare a defined 0 V with a floating terminal marked **?**. In **Two keys**, Strawberry Elephant introduces the truth table with a practice gate. Click a row to set A and B and watch the lamp. On the board, the truth table lets you compare the target lamp with your circuit’s result. **Story**, **Lesson**, **Mini datasheet** and **Lab drawing** are free to revisit. The one-page references use the trainer’s pin names.

**Build and explore.** Drag a part from the library or click its card and then the board. Matching parts share a card with the number left. Each placement selects the next copy. Click another card whenever you want to switch parts. The preview shows exactly where the pins will land in rows A–J. Green means it fits. Red crosses mean another part is in the way. Two-row chips span the center gap. **Place all** arranges the remaining parts for you.

**Flip a switch.** Click the switch itself to open or close it. Drag its body to move it without changing its state. Click the round pins to wire it.

**Wire the board.** Click two round contacts or exposed holes. Jumpers turn at right angles and use clear lanes beside parts and other wires where space allows. A gap at a crossing shows that the wires pass over one another. Each numbered column connects A–E together and F–J together. The center gap separates those groups. Two pins on the same strip already share a connection, so you can save a jumper by placing them there. Hover to trace the connection. The top rails of board 1 supply +5 V and ground. Add boards with **+** and switch boards between endpoint clicks for a jumper that crosses boards. Click the number on a jumper to follow it to the other board. Shift-click to select it without changing boards.

**Look closer.** Scroll over a contact to zoom, or use the magnifying glasses below the board. Hold the middle mouse button or Space and drag to pan. Choose **Fit** to see the whole board again. You can keep a wire attached at one end while you move the view. If wires overlap, click both ends of the one you want, then choose **Remove wire**. Press **F1** for the illustrated guide in any level or on the Logic board.

**Check your circuit.** Choose **Check circuit** or press Enter for a slow replay of your wiring. Gold follows current and high signals. Cyan shows logic zero. Each LED lights as the trace reaches it on a complete path with a series resistor. The trace follows jumpers across boards and uses the current switch settings. Reduced motion shows steady highlights. Press Space to skip playback or Esc to return to wiring. Checks are free. If the circuit has a fault, your guide points to the connection to inspect.

**Fix a wiring mistake.** A lit LED means current can flow. Check the goal too. For example, two LEDs can light in one loop even when the challenge asks for separate branches. If a wire creates a short or bypasses a part, look for the dotted outline. Choose **Remove marked wire** to lift that jumper, or **Undo** to put it back. This also works on the Logic board when two sources are shorted together.

**Hold a button.** In a level or on the Logic board, **Shift-click** a button on the breadboard to hold it down. A gold lock marks each held button. Try holding A and B together on an AND gate, then Shift-click either one again to release it. You can also change those same inputs from the side panel.

**Test a button combination.** Open **Truth table / live test** or **Testbench** to compare the target with your board. Choose **Run all cases** to watch each combination and, for clocked puzzles, each stored state. The test leaves the live board settings intact. Choose a row to try its buttons together. A **?** means the signal is missing. A **!** marks an LED path without a series resistor. In levels 32–40, use the buttons above the table. **Live** marks the current state. **Next** marks where your wiring will take you when you press **Tick**.

**Finish the challenge.** The level goal is the first row of the checklist and gets a check when the wiring meets it. For a demonstration, set the highlighted inputs and click its checkbox or **Check task** to run it. A clock or meter task is checked after the required tick or reading. Once all tasks are checked, use the finish button. A minimum-wire solution goes straight to victory. With extra wires, choose **Keep editing** to try a shorter route or **Finish level** to save your score.

**Edit and score.** Choose a wire swatch before wiring, or select an existing wire to recolor it. Shift-click near an endpoint to select the wire. Right-click a wire to remove it, or a part to return it to inventory. Moving a part leaves its jumpers in their original holes. Three stars require a minimum-wire solution with no hints. Each new hint costs one star, and using extra wires costs half a star once. Wire length and board count do not affect the score. Every completed challenge earns at least one star. Best scores and unlocked stops are saved in `results/signal-island.json`, separately from your planner board.

**Resume or replay a build.** The tutorial, main levels and optional pier labs save circuits in `results/signal-drafts.json`. Green arrows mark unfinished builds. Select the saved stop and press **Play** to reopen its parts, jumpers, wire colors, hints and completed checks. Undo history starts fresh when you reopen a saved build. To begin with an empty board, choose **Start over** on the map and confirm. Your best score stays saved.

**Victory screen.** Your score saves before the stars land. Choose Map, Replay, or the next stop immediately. Click the background or press Space or Enter to skip the celebration. Reduced motion shows the result right away. The tutorial awards a checkmark and unlocks level 1.

**If a save fails**, keep the game open and choose **Retry save** on the victory screen, on the Logic board or at the top left of any map. A new unlock works immediately in this session. The game keeps your completed circuit or logged readings until it saves your score. If you close the game before saving, reopen the last saved draft and finish it again.

The trainer uses ideal sources, a high-impedance meter and a simplified voltage follower. LED brightness indicates a conducting path. Wire **PWR** on the button bank to the top red **+** rail. Pressed buttons then send 5 V, and released buttons return to 0 V. For every logic gate, wire **VCC** to the top red rail and **GND** to the top blue rail. **Mini datasheet** shows the matching board labels, such as **N+** and **N−** for the NOT gate. In its lesson, connect the rails and toggle A to see it select the output voltage. Controllers run the fixed behavior shown on their datasheets. Use the manufacturer’s pinout for physical hardware.

### Sandbox

Choose **Sandbox** from Home or the Campaign map. Place multiple copies of any catalog component or add a **Custom** load. You can build across multiple breadboards, choose a battery, and run a runtime test without clearing any campaign levels. **Save board** writes your project to `results/breadboard.json` and Sandbox opens it on your next visit. If you close the game with edits pending, choose **Save and quit**, **Keep editing** or **Quit without saving**.

#### Logic board

Choose **Logic board** in Sandbox to try logic examples, explore truth tables, or continue an earlier free build. This board autosaves in `results/sandbox.json`. Use **< Sandbox** to return to the battery-testing breadboard.

**Explore a part.** Open **Datasheets** in the Parts library, right-click a library card, or point at a placed part and press **D** to see its exact pin labels. Each page has a separate working example. Toggle the switch to break the current path, compare LED colors and resistor values, or choose a truth table row to try a gate. Gold marks current or a high signal. Low signals stay still at 0 V. Give each placed gate its own VCC and GND connections. Press **Esc** to return to your build with your wires and probes in place.

**Keep a circuit to try again.** Choose **Recent** and **Save a copy** before experimenting. Sandbox also saves a copy before opening an example, starting a new build or switching to a different circuit. To pick up where you left off, choose **Recent** and open the matching preview. Copies keep every board, wire color, switch and button state. They survive a restart. The six most recent distinct circuits live in `results/sandbox-recent.json`. Older copies roll off as new ones take their place. **Undo** and **Redo** work within the current session.

On a blank board, **Try Level 5 divider** opens a working circuit with the probes already reading 2.50 V. Drop a 680 Ω resistor on R1 to see the midpoint fall to 1.63 V. Try 220 Ω to raise it to 3.00 V. The probes stay put when you swap parts and undo or redo the change.

**Can the divider light an LED?** With both 330 Ω resistors in place, add a blue LED. Wire A1 to T1 and K1 to the top minus rail. Run the circuit. Current still flows through both resistors, but the 2.50 V midpoint is below the blue LED’s 3.20 V threshold. Probe A1 and K1, then drop a red LED onto the blue one. It lights and draws current, pulling the midpoint down to about 1.90 V.

**Try two LEDs in series.** Start with the same two resistors. Add a red LED and a green one. Wire T1 to A1, K1 to A2, and K2 to the top minus rail. Choose **Run circuit**, then **Probe A1 to K2** to compare the available 2.50 V with the 3.90 V the LEDs need together. The middle junction has no fixed voltage while both LEDs are off. Swap R1 for 220 Ω and R2 for 1 kΩ to light both LEDs without moving a wire.

Drag parts onto the board, add another board with **+**, and click two contacts to wire them. On board 1 you can click the round red and blue supply terminals directly. Other boards have independent rails. Hover over a pin or jumper to see its voltage relative to ground and trace connected pins in green. At a crossing, click the center of a hole to start wiring, or Shift-click the jumper to recolor it.

Wire each button’s power terminal (**A+**, **B+**, and so on) to the top red rail on board 1. The corresponding letter is its signal output. Shift-click the button face to hold or release it.

Choose **Probe V** to compare two points. Click red first, then black. Try keeping black on the top minus rail and choosing **Move red** to compare voltages across the board. **Move black** changes the reference. **Swap tips** reverses the measurement. Right-click the board to cancel a move or clear the pair. Press **Esc** to cancel a move or return to wiring.

**Swap a part.** Select a different resistor, LED or two-input gate from the library. Drop it onto a gold outline to keep the existing pins and wires. Drop on free holes instead to add another part.

**Run circuit** replays the current inputs and points out wiring faults. If an LED branch is unfinished, the shark points to the loose leg or resistor pin, even when another LED already lights up. It also checks other button combinations for an LED path missing a resistor, even when the LED is off. With the switch open, it checks whether closing it would short the rails or bypass a resistor. Your inputs stay as you set them. **Examples** loads one of five working circuits. **Undo** restores the previous build during the session.

- **Lamp and switch** shows how a switch opens a current path through an LED and a series resistor.
- **Two-button AND** shows both button supplies wired to the red rail at **A+** and **B+**. Turn on both buttons under **Live inputs** to light the LED.
- **Voltage divider** uses two equal resistors. Choose **Probe V**, then click T1 and the top minus rail to read 2.50 V. Swap the probes to read −2.50 V.
- **Balanced bridge** connects two dividers through a fifth resistor. Probe R5 and T5 to see 0 V. Swap the resistor at R1 for 220 Ω and run again. Try 680 Ω to reverse the current through the bridge.
- **Half adder** counts how many buttons are on. XOR lights the red LED for one. AND lights the green LED for two. Read green then red as two binary digits, just like the lights in **Cargo count**.

Place a button or switch, then choose **Generate truth table** under **Live inputs**. Each row shows the gates and LEDs for one combination of your placed inputs. For **SW**, 0 is open and 1 is closed. Choose a row to try it on the board. **Undo** reverses that change in one step.

The 5 V trainer marks LED branch estimates with ≈. It models each conducting LED with its catalog forward drop and 1 Ω of internal resistance. It leaves readings unavailable on floating or unresolved branches. A build supports one switch, four input buttons, and up to 35 each of LEDs, resistors and logic gates.

If the Logic board cannot open a saved build, it keeps the original file untouched until your first edit. It then copies the original to a separate `sandbox-*.bak` file before saving the new build. If the backup fails, the original stays in place and the Logic board shows **Unsaved**.

### Meter Bay

Choose **Campaign → Meter Bay**. The first lab is open from the start. Triple T introduces one measurement at a time, then asks you to interpret your readings. The circuits arrive wired so you can focus on the instruments.

Green play markers show unfinished experiments. Choose **Resume** to pick up where you stopped, even after closing the game. On launch, Campaign can focus an unfinished Meter Bay lab. A saved circuit build takes priority. Each lab saves its probe positions, instrument settings, logged readings and hint costs in `results/meter-drafts.json`. **Replay** reopens that setup so you can take the last reading again. To begin a fresh attempt, choose **Start over** on the lab’s victory screen.

Yellow pulses show current in a complete circuit. With the supply off, a resistance measurement sends a small test current from the meter, shown in cyan. The animation is slowed down for clarity. Read the oscilloscope for actual timing.

In introductory experiments and after a hint, a gold ring suggests a probe position. For resistance you can start at either end, even on a different strip connected by a jumper. For voltage and current, the order of the tips determines the sign.

| Labs | What to try |
| --- | --- |
| 1–5 · Voltage | Read the supply, reverse the tips, then measure how a divider splits the voltage. |
| 6–10 · Resistance | Disconnect power, select **Ω** and compare individual resistors with series and parallel paths. Identify an unlabeled resistor. |
| 11–15 · Current | With power off, open the indicated link. Select **mA**, put the tips across the gap and restore power. Compare branch and total currents. |
| 16–20 · Oscilloscope | Switch to **Scope**. Compare the DC average with a live trace, adjust **ms/div** and freeze a cycle. Test a filter at 100 Hz and 2,000 Hz. |

Hover over a hole to see which other holes connect to it through strips and jumpers. In **Two paths**, try hovering over A. The green rings also mark D and the positive rail. All three share a connection.

Click a hole for red, then another for black. To keep the black reference in place while checking several points, choose **Move red** and click the new hole. **Move black** works the same way. Esc cancels a move. Right-click clears both tips. Switch off power before moving a current probe.

**Log reading** records the measurement and explains it. **Field guide** and retries are free. Each new hint costs one star, with a minimum of one star for a completed lab. Best scores are stored separately in `results/meter-bay.json`.

The **Field guide** shows probes, voltage, resistance, and current on example circuits. Select a tab to watch the connections and readings change. Choose **Replay demo** to start the example again, or **Next action** to step through still images with reduced motion. **Ask Triple T** replays his explanation. The example leaves your real lab settings and readings alone.

Triple T walks you through connecting the scope and recording your first waveform. The **Scope** tab in the **Field guide** shows where the probes go and marks period and peak-to-peak voltage on a large trace. On the bench, hover over the wave to see time and voltage. **Freeze** holds the trace. Choose **Resume** before adjusting the time scale or moving the probes. When you log a trace, Triple T explains the measured swing and period.

These instruments use ideal components. Switching off disconnects the source. The current meter acts as a wire and the simulation blocks unsafe connections. The scope shows steady-state sine waves at a fixed 1 V per division, so you can compare signal heights directly.

## Try a circuit

1. Open **Sandbox**. Use **Clear board** to start a new circuit or **Wiring guide** to follow Triple T through a guided build.
2. Pick a category or click **Search parts** (Ctrl/Cmd+F). Try `74HC08`, `OLED`, `humidity` or `4.7k`. Scroll over the list to change pages. Hover to see part stats, then drag a part to the board or click its entry and a location. Two small parts can use the same connected strip through separate holes.
3. Click two pins or holes to wire them. Five holes in a column connect on each side of the center channel. Hover over a lead to highlight it. Choose a swatch for new jumpers or right-click a lead and choose **Change color** to recolor it. **Auto** restores electrical coloring. Pin jumpers follow a moved or rotated component. Hole jumpers stay in place.
4. **Power supplies** opens a diagram of the selected breadboard. Click its top or bottom rails to see the battery pack and regulated output for your circuit. **Power these rails** connects positive and ground. Choose **3.3 V**, **5 V**, or **Use setup defaults**. Outputs share the selected battery and return.
   **+ Rails** adds a separate 30-column breadboard to the same workbench. Each breadboard has independent strips and rail pairs. Wire between boards or assign another output. **− Rails** removes the selected board and asks first if it contains parts, jumpers or an output. Scroll to zoom at the pointer and hold the wheel while dragging to pan. **Fit boards** returns to the overview.
5. Select a body to **Edit load** or inspect a controller's **Pinout**. Right-click for copy, cut, delete and replace. Replace detaches the old footprint's jumpers. Use **Rotate** to turn to the next orientation that fits. Resistors show their five-band value on the board and in the library. Hover or select one to read the colors in order. Shift-drag or use **Box select** to select multiple parts. Delete removes the selection. Ctrl/Cmd+Z undoes, Ctrl/Cmd+Shift+Z redoes and Ctrl/Cmd+V pastes.
6. To wire a BME280 yourself, connect Pico **3V3 OUT** to **VDD**, **GND** to **GND**, **GP4** to **SDA** and **GP5** to **SCL**. Its power contributes to the estimate once its supply and return are connected. Its inspector reports whether the two data signals reach distinct GPIOs on a powered controller.
7. Use **Battery setup** to choose your pack, rail, efficiency and runtime target. The circled **i** explains how the recommended battery is selected. **Run test** checks the entire design and identifies a missing ground, open branch, short, conflicting supplies or insufficient LED drive voltage. The powered count on the workbench is local to the selected board. The graph includes all boards and lists each load's average milliwatts.
8. Hover anywhere inside the graph to see each battery's remaining Wh and percentage of its starting usable energy. The guide snaps to the target and each depletion point. During playback, **Forecast** marks readings ahead of the animation.
9. Use **2× speed** to finish the animation sooner. The results explain which battery meets your runtime and current requirements with the fewest watt-hours. Click **Use recommended battery** to apply it directly. **Battery fit** compares the full catalog and indicates when a larger pack or external supply is needed. **Battery overview** also opens the product diagrams and datasheets before a test. **Save board** stores the complete editable design in `results/breadboard.json`. **Export results** saves the report and plot.

![Component library, rail feeds and GPIO jumpers in the breadboard editor](assets/wired-breadboard.png)

On an ESP32-DevKitC V4, connect a regulated 3.3 V output to **3V3 + GND**, or a nominal 5 V output to **5V + GND**. Use one power input at a time. A blank output voltage follows your configured rail. An explicit voltage under **Power supplies** overrides that default. Both battery estimates use the same regulated rails. Direct 3V3 power enables GPIOs while the board's 5 V indicator stays dark. The model accepts 3.0–3.6 V for direct module power and treats 5 V ±5% as a nominal 5 V header supply. The ESP32 preset currents are editable estimates. [Espressif power supply options](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32/esp32-devkitc/user_guide.html#power-supply-options)

### Guided build and settings

In the **Wiring guide**, drag each part to the glowing outline, or click the card and then the outline. Triple t points to the next contact and bounces gently while waiting. Click the two marked contacts in either order to add a jumper. The gold ring shows the next click. The panel on the left lists both pin names and hole locations. Press **Esc** to cancel the first click. A wrong click gives a hint and leaves the circuit unchanged.

The supply leads come preconnected. You add 25 jumpers across two boards. The OLED shares the sensor's breadboard strips, so it needs no jumpers. **Skip wire** finishes one jumper. **Skip wiring** finishes the current part's remaining connections. **Skip step** places and wires a part, and **Skip tutorial** finishes the whole design and opens it in the editor.

The eight steps cover every library category. On the first board, a Pico shares an I²C bus with a sensor, display and clock. On the second, a 74HC86 XOR gate drives an LED through a resistor, and a fan draws power from the rails.

![triple t pointing to the sensor's VDD pin while wiring the first board](assets/guided-build.png)

After the last wire, click **Choose battery**. Select any pack to see how much energy reaches the circuit after conversion losses. Click **Run test** to use that pack. Triple t explains the graph as it runs. You can pause, change speed or use **Skip playback** to jump to the completed graph.

Hover over the graph to check remaining Wh and percent at a particular time. Click **Next** to see the largest load and its share of the total, then compare your battery with the recommendation. **Finish** keeps your choice. **Use recommended battery** switches packs and updates the results. If no pack qualifies, triple t explains the shortfall. You can skip the walkthrough at any time without losing the circuit.

![triple t walking through the battery runtime and remaining energy](assets/guided-runtime.png)

The **gear** opens settings for part labels, pin hints, wire highlights, 2× playback and reduced motion. Reduced motion keeps triple t still and disables button animations. Settings save automatically in `results/settings.json` and apply across designs.

### Series and parallel branches

Each numbered strip connects a–e on one side and f–j on the other. The center trench separates the two halves. Place leads in different holes of one strip to connect them directly. Hover over a hole or preview a placement to see the contacts it shares. Extra jumpers on a strip are allowed.

Use jumpers or choose **Wire in series** for resistors and discrete LEDs, or **Wire in parallel** for two-terminal parts. Then click the second part. Verify the outer supply and return. For parallel LEDs, each anode goes to the same drive net and each cathode returns to ground through its own current limiter. The two currents add. An LED placed one hole row below another on the same pair of five-hole strips already shares those two nets.

In series, current passes through every component once. Two red Kingbright LEDs at their typical 1.9 V drop, with a 330 Ω series resistor on 5 V, draw approximately **3.64 mA** when active. That chain needs more voltage than a 3.3 V Pico GPIO supplies. The planner checks the sum of the forward drops and reports the affected LED references.

The steady-state model handles independent parallel branches and chains of resistors and forward-facing LEDs in either order. Each branch with an explicit resistor uses its total resistance and the source voltage. LED-only chains assume an implicit current limiter set to the lowest configured LED current. Series LEDs share the lowest active-duty fraction, assuming overlapping on-times. Capacitors are open circuits in the steady-state model. Branched networks with floating internal junctions, such as multiple LEDs sharing a single ballast resistor, require a separate circuit analysis.

### Try a 74HC logic circuit

Choose **Sandbox → Logic → Try XOR** on a fresh board. The 74HC86 drives a green LED through 1 kΩ. Select the chip and open **Pinout** to see each gate's inputs and output. The first gate starts with 1A HIGH and 1B LOW. Remove the jumper from 1A to the positive rail and connect 1A to ground. The two inputs now match, so 1Y goes LOW and the LED stops drawing current. [TI SN74HC86 datasheet](https://www.ti.com/lit/ds/symlink/sn74hc86.pdf)

![The 74HC86 pinout with all four XOR gate states](assets/logic-pinout.png)

Drag any **Logic** chip onto the breadboard. Its two rows snap across the center gap. The dot marks pin 1. Connect pin 14 to VCC and pin 7 to ground, then wire inputs to ground, a matching HIGH rail or a gate output. Tie unused inputs to a defined level. Hover over pins for live values or click a pin in **Pinout** to start a wire. A **?** marks an unresolved level. A connected output with unresolved inputs blocks the test.

The model evaluates static HIGH and LOW levels and cascaded gates. It uses matching supply voltages for HIGH and 0 V for LOW. A GPIO acting as a source uses the controller's logic voltage. The 74HC14 is a static inverter here. Propagation delay, hysteresis, switching transients, output current limits and firmware timing need separate checks. The editable 2 µA budget represents an idle package. Adjust **Edit load** for switching activity. Each **Pinout** page links to the corresponding TI datasheet. [TI SN74HC14 datasheet](https://www.ti.com/lit/ds/symlink/sn74hc14.pdf)

## Product presets

The 83 presets are stored in [components.json](data/components.json). Each entry has a product reference and describes the operating assumptions behind its current estimate. Update active current, idle current and duty cycle to match your measurements. Peripheral modules use simplified carrier headers for wiring and power estimates. Check the exact breakout's pin order, voltage limits and driver requirements before building a physical circuit.

| Library category | Parts | Examples |
| --- | ---: | --- |
| Boards | 5 | Pico, Pico W, Pico 2, Arduino Nano Classic, ESP32-DevKitC V4 |
| Sensors | 18 | SHT31-D humidity, SCD-30 CO2, MPU6050 motion, BH1750 light, INA219 current, VL53L0X distance |
| LEDs | 7 | Red, green, yellow, blue, white, infrared and one addressable RGB pixel |
| Passives | 23 | 18 resistor values from 10 Ω to 1 MΩ and five ceramic capacitors from 1 to 100 nF |
| Modules | 8 | ADC, DAC, real-time clocks, GPS, LoRa, Bluetooth LE and microSD |
| Displays | 3 | SSD1306 OLED, four-digit seven-segment display and 8×8 LED matrix |
| Outputs | 7 | Two servos, DC motor, vibration motor, cooling fan, buzzer and relay |
| Logic | 12 | 74HC00, 02, 04, 08, 10, 11, 14, 20, 21, 27, 32 and 86 |

| Part | What the preset represents | Manufacturer reference |
| --- | --- | --- |
| Raspberry Pi Pico SC0915 | Original RP2040 board. The preset uses 5 V USB-active BOOTSEL and dormant measurements at 25 °C. | [Pico product](https://www.raspberrypi.com/products/raspberry-pi-pico/) · [Datasheet, Fig. 2 and Tables 3–4](https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf) |
| Arduino Nano Classic A000005 | Classic Mini-B board with ATmega328P. Both states start at the published 19 mA board consumption. Enter measured sleep current to model a reduction. | [Arduino store](https://store.arduino.cc/products/arduino-nano) · [Pinout](https://docs.arduino.cc/resources/pinouts/A000005-full-pinout.pdf) |
| Espressif ESP32-DevKitC V4 | The WROOM-32E variant with 38 header positions and one 5 V indicator. The 100 mA active and 10 mA idle values are editable workload assumptions at the 5 V input. | [Espressif hardware guide](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32/esp32-devkitc/user_guide.html) |
| Bosch BME280 | Bare sensor. Active corresponds to the complete 1 Hz humidity, pressure, and temperature schedule. | [Bosch product specifications](https://www.bosch-sensortec.com/en/products/environmental-sensors/humidity-sensors-bme280) |
| TI TMP117 | Bare sensor. The preset uses the typical 1 Hz conversion schedule and shutdown current. | [TI product specifications](https://www.ti.com/product/TMP117) |
| Kingbright WP7113ID | Red LED branch with current limiting, modeled at the 10 mA optical test point. | [Kingbright product page](https://www.kingbrightusa.com/product.asp?catalog_name=LED&product_id=WP7113ID) |

Select **Edit load** on a resistor to enter another resistance. The color bands update to match the new value. [Green LED datasheet](https://www.kingbrightusa.com/images/catalog/SPEC/WP7113GD.pdf) · [Vishay MRS25 datasheet](https://www.vishay.com/docs/28724/mrs16m25.pdf) · [KEMET C315C104K5R5TA](https://search.kemet.com/component-documentation/download/specsheet/C315C104K5R5TA)

The library includes three Adafruit 3.7 V lithium-polymer packs. The selectable capacities are [500 mAh, #1578](https://www.adafruit.com/product/1578), [2000 mAh, #2011](https://www.adafruit.com/product/2011), and [2500 mAh, #328](https://www.adafruit.com/product/328). Battery selection fills in capacity and nominal voltage. Efficiency and rail voltage describe your converter. Battery fit uses nominal energy for runtime and checks simultaneous active draw at the cell's discharge cutoff against the published continuous current. The datasheets list 500 mA, 2000 mA and 1500 mA respectively. Custom packs need a verified discharge rating. [500 mAh datasheet](https://cdn-shop.adafruit.com/product-files/1578/Datasheet.pdf) · [2000 mAh datasheet](https://cdn-shop.adafruit.com/datasheets/LiIon2000mAh37V.pdf) · [2500 mAh datasheet](https://cdn-shop.adafruit.com/product-files/328/LP785060+2500mAh+3.7V+20190510.pdf)

Two Spektrum 2200 mAh LiPo options are available in Battery setup and Battery overview. The 2S SmartFit (SPMX-3209) is 7.4 V nominal and stores 16.28 Wh. The 3S Smart G2 (SPMX223S30) is 11.1 V nominal and stores 24.42 Wh. Both list 30C discharge. The peak-current estimate uses a planning cutoff of 3.0 V per cell. Set the regulated output separately to match the circuit. [Spektrum 2S specifications](https://www.spektrumrc.com/product/spektrum-7.4v-2200mah-2s-30c-smart-g2-lipo-battery-ic2-smartfit-case/SPMX-3209.html) · [Spektrum 3S specifications](https://www.spektrumrc.com/product/spektrum-11.1v-2200mah-3s-30c-smart-g2-lipo-battery-ic3/SPMX223S30.html) · [LiPo cutoff guidance](https://www.spektrumrc.com/on/demandware.static/Sites-spektrum-us-Site/Sites-horizon-master/default/Manuals/EFL-LiPoSafetyWarnings.pdf)


The [Spektrum 3S Pro SPMXB3S68](https://www.spektrumrc.com/product/spektrum-11.1v-6800mah-3s-120c-smart-g2-pro-basher-lipo-battery-ic5/SPMXB3S68.html) stores 75.48 Wh at 11.1 V and 6800 mAh. With the tutorial's 600.93 mW load and 90% efficiency, the 2200 mAh 3S pack lasts an estimated 36.57 hours and the 6800 mAh 3S pack lasts 113.04 hours. The fan alone uses 500 mW. The load breakdown shows the largest loads first.

During playback, the header battery tracks your selected pack. The graph marks each depletion time and playback ends when the last pack runs out. If the target is far beyond both runtimes, an arrow marks the off-screen target. A zero-watt circuit runs to the target with no energy loss in this model.

## KiCad import

Use **Import KiCad**, or drop a file on the workbench. `.kicad_pcb`, KiCad XML netlists (`.xml`), and KiCad netlists (`.net`, XML or S-expression) open directly. Native `.kicad_sch` import uses `kicad-cli sch export netlist` to resolve sheets and component instances. Put KiCad CLI on PATH or use the standard macOS KiCad installation. An exported netlist also works on a computer without KiCad. Try `examples/sensor-node.net` for a three-part example.

The import preview shows the part count and how many need current data before replacing the breadboard. The app keeps each reference and matches supported chips to their catalog artwork and current profiles, including common 74HC order codes. Other ICs get a chip icon based on the schematic symbol, package or reference. Use **Set current** to open the next part that needs current values before a runtime test. To edit a specific part, select it and choose **Edit load**. These chips use two virtual power terminals for the battery test. Remove parts you intend to exclude from the GUI test. The import uses a component inventory. Review which loads are powered, their input voltages, and whether another preset already includes their consumption. Imported parts start with editable power jumpers on outputs grouped by their profile voltages. The workbench resolves connectivity through the placed pins, breadboard strips, and jumpers. Electrical draw still comes from each profile’s input voltage and current schedule. Firmware behavior, pin voltage limits, and I²C timing require separate hardware checks.

## How the calculation works

For each component, average milliamps are `active × duty + sleep × (1 − duty)`. Multiply average amps by the voltage of the connected input net to get watts. A regulated output with a blank voltage uses the configured default rail. Load profile voltages are used for imported inventories and headless comparisons. Sum watts across the connected parts, then calculate

```text
usable Wh = battery V × capacity mAh / 1000 × converter efficiency
runtime h = usable Wh / total load W
remaining Wh = max(0, usable Wh − load W × elapsed h)
```

A single effective conversion efficiency covers all modeled rails. The breadboard is a power-budget view. Duty schedules, efficiency, and load currents stay constant throughout a run. Temperature, cutoff voltage, battery aging, and regulator quiescent draw can affect hardware runtime. For an ideal zero-current load the graph stays flat and JSON records a null runtime.

## Code and checks

[`calculations.py`](calculations.py) contains the ECE 20001 circuit equations and battery formulas. Each function takes numerical inputs and returns one value. For example, use `P = I × V` to find the power drawn by a 400 mA load on a 5 V rail.

```python
from calculations import power

watts = power(0.4, 5.0)  # 2.0 W
```

| Folder | What you’ll find |
| --- | --- |
| [Common](battery_quest/common/) | Board geometry, wiring, series branches, logic and shared drawing tools |
| [Planner](battery_quest/planner/) | Power estimates, pack selection, charts, KiCad import and saved board formats |
| [Workbench](battery_quest/workbench/) | The editor, dialogs, settings and Triple T’s planner tutorial |
| [Signal Island](battery_quest/island/) | Campaign levels, guides, hint visits, board interactions and animations |
| [Meter Bay](battery_quest/meter_bay/) | Measurement labs, instruments and recorded observations |
| [Sandbox](battery_quest/sandbox/) | Free play, example circuits, reference sheets and saved experiments |
| [Tests](tests/) | Regression tests grouped by feature |
| [Data](data/) | Component profiles, hardware definitions and interface theme |
| [Assets](assets/) and [examples](examples/) | Sprites, screenshots, fonts and example circuits |

[main.py](main.py) launches the workbench or the headless demo. Both share the [power model](battery_quest/planner/power_model.py) and [reporting code](battery_quest/planner/charts.py). The [board model](battery_quest/planner/breadboard.py) builds one load schedule using each powered component. The [battery selector](battery_quest/planner/battery_packs.py) chooses the lowest nominal energy that meets the target runtime and rated continuous current. Ties favor the user’s pack. Older saves use their Baseline battery and duty cycles.

```sh
.venv/bin/python -m unittest -v
.venv/bin/python main.py --demo
```

The headless demo runs one load schedule at 20% radio duty. It compares your 7.4 V, 2200 mAh battery with a catalog recommendation for a 96-hour target. For the four-hour hand check, a 1000 mAh, 10 V pack at 80% efficiency supplies 8 Wh. A constant 400 mA load on 5 V uses 2 W.

The board illustrations are original component-side diagrams based on the linked pinouts. Press Start 2P is distributed under the SIL Open Font License in `assets/OFL.txt`. OpenAI Codex assisted with the application and tests for this ENGR 130 project.
