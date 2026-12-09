# Battery Quest

A Pygame battery-life workbench for comparing two operating schedules. Place real components on a breadboard, select a battery for each scenario, and watch Matplotlib plot the remaining usable energy as the test runs.

## Run it

Use Python 3.10 or newer. In the repository folder on macOS or Linux, run

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

On this Mac, double-click **Run Planner.command** after setup. On Windows, use `.venv\Scripts\python.exe` for the install and launch commands. The Pygame dependency is the community edition, imported as `pygame`.

## Try a circuit

1. Drag a part from the catalog onto the breadboard. Its pins snap to holes. Drag its body to move it. Clicking the catalog item and then a location also places it. Use **>** beside **Board** for another 30-column board.
2. Hover over a pin to see its name. Click the starting pin or hole, then the destination. The gold outline shows the five connected holes in that column and bank. The center channel separates rows A–E from F–J. The upper red and blue rails supply power and return across all pages. Both lower rails start isolated and can be fed with jumpers.
3. The starter Pico drives the Kingbright LED from **GP15** to **A** through the modeled series resistor. **K** returns to ground. Right-click the green jumper to unplug it, then reconnect GP15 to A to include the LED's duty-cycle draw again. Press **Esc** to cancel an unfinished jumper. A lead attached directly to a pin follows the part. A lead attached to a breadboard hole stays there.
4. Drag a **Bosch BME280** or **TI TMP117** to four free columns. These bare chips appear on virtual four-pin I²C carriers. Connect Pico **3V3 OUT → VDD**, **GND → GND**, **GP4 → SDA**, and **GP5 → SCL**. Select the sensor body to see its power and data status. Its supply current counts even if the data lines are still open. **SDA/SCL wired** means the two signals reach distinct GPIOs on the same powered controller. Firmware configures those GPIOs and the model assumes the required bus pull-ups and sensor configuration.
5. Select a part body and choose **Edit load** to set current, voltage and duty cycle. **Pinout** enlarges a controller. Clicking a header label there starts a jumper and returns you to the breadboard.
6. Choose a pack for each scenario under **Battery setup**, then click **Run test**. The twelve-second animation shows simulated hours. **Export results** saves a report and chart after the run. **Save board** stores positions, pin and hole endpoints, load profiles, and battery settings in `results/breadboard.json`. Previous saves reopen with their original parallel loads and switch states translated to jumpers.

![Pico GPIO driving an LED and connected to a four-pin sensor carrier on the solderless breadboard](assets/wired-breadboard.png)

## Product presets

| Part | What the preset represents | Manufacturer reference |
| --- | --- | --- |
| Raspberry Pi Pico SC0915 | Original RP2040 board. The preset uses 5 V USB-active BOOTSEL and dormant measurements at 25 °C. | [Pico product](https://www.raspberrypi.com/products/raspberry-pi-pico/) · [Datasheet, Fig. 2 and Tables 3–4](https://datasheets.raspberrypi.com/pico/pico-datasheet.pdf) |
| Arduino Nano Classic A000005 | Classic Mini-B board with ATmega328P. Both states start at the published 19 mA board consumption. Enter measured sleep current to model a reduction. | [Arduino store](https://store.arduino.cc/products/arduino-nano) · [Pinout](https://docs.arduino.cc/resources/pinouts/A000005-full-pinout.pdf) |
| Espressif ESP32-DevKitC V4 | The WROOM-32E variant with 38 header positions and one 5 V indicator. The 100 mA active and 10 mA idle values are editable workload assumptions at the 5 V input. | [Espressif hardware guide](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32/esp32-devkitc/user_guide.html) |
| Bosch BME280 | Bare sensor. Active corresponds to the complete 1 Hz humidity, pressure, and temperature schedule. | [Bosch product specifications](https://www.bosch-sensortec.com/en/products/environmental-sensors/humidity-sensors-bme280) |
| TI TMP117 | Bare sensor. The preset uses the typical 1 Hz conversion schedule and shutdown current. | [TI product specifications](https://www.ti.com/product/TMP117) |
| Kingbright WP7113ID | Red LED branch with current limiting, modeled at the 10 mA optical test point. | [Kingbright product page](https://www.kingbrightusa.com/product.asp?catalog_name=LED&product_id=WP7113ID) |

Three Adafruit 3.7 V lithium-polymer packs supply the battery presets. The selectable capacities are [500 mAh, #1578](https://www.adafruit.com/product/1578), [2000 mAh, #2011](https://www.adafruit.com/product/2011), and [2500 mAh, #328](https://www.adafruit.com/product/328). Battery selection fills in capacity and nominal voltage. Efficiency and rail voltage describe your converter.

## KiCad import

Use **Import KiCad**, or drop a file on the workbench. `.kicad_pcb`, KiCad XML netlists (`.xml`), and KiCad netlists (`.net`, XML or S-expression) open directly. Native `.kicad_sch` import uses `kicad-cli sch export netlist` to resolve sheets and component instances. Put KiCad CLI on PATH or use the standard macOS KiCad installation. An exported netlist also works on a computer without KiCad. Try `examples/sensor-node.net` for a three-part example.

The import preview shows the part count and how many need current data before replacing the breadboard. The app matches values and aliases to product profiles and retains reference designators. For an unknown part, choose **Edit load** to assign a preset or enter currents. Unplug parts you intend to exclude. The import uses a component inventory. Review which loads are powered, their input voltages, and whether another preset already includes their consumption. Imported parts start with editable power jumpers. The workbench resolves connectivity through the placed pins, breadboard strips, and jumpers. Electrical draw still comes from each profile’s input voltage and current schedule. Firmware behavior, pin voltage limits, and I²C timing require separate hardware checks.

## How the calculation works

For each component, average milliamps are `active × duty + sleep × (1 − duty)`. Multiply average amps by the component's input voltage to get watts. A blank component voltage uses the scenario's default rail. Sum watts across the connected parts, then calculate

```text
usable Wh = battery V × capacity mAh / 1000 × converter efficiency
runtime h = usable Wh / total load W
remaining Wh = max(0, usable Wh − load W × elapsed h)
```

A single effective conversion efficiency covers all modeled rails. The breadboard is a power-budget view. Duty schedules, efficiency, and load currents stay constant throughout a run. Temperature, cutoff voltage, battery aging, and regulator quiescent draw can affect hardware runtime. For an ideal zero-current load the graph stays flat and JSON records a null runtime.

## Code and checks

`power_model.py` contains the calculation. `breadboard.py` uses the powered references from `wiring.py` to build baseline and alternative lists and calls the same model for both. `components.json` is the component dictionary. `hardware.json` holds the physical pin rows, LEDs, and battery products. UI actions call named handlers in `game.py` and `dialogs.py`. The GUI and headless demo share the graph and reporting code in `charts.py`.

```sh
.venv/bin/python -m unittest -v
.venv/bin/python main.py --demo
```

The headless demo preserves the original 7.4 V, 2200 mAh comparison from `examples/original-demo.json`. The 20% and 5% radio duty cycles produce **86.19 h** and **154.23 h**, respectively, against the 96 h target. For the four-hour hand check, a 1000 mAh, 10 V pack at 80% efficiency supplies 8 Wh. A constant 400 mA load on 5 V uses 2 W.

The board illustrations are original component-side diagrams based on the linked pinouts. Press Start 2P is distributed under the SIL Open Font License in `assets/OFL.txt`. OpenAI Codex assisted with the application and tests for this ENGR 130 project.
