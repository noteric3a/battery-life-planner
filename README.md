# Battery Quest · Signal Island

The ferry needs a light to find its way home. Join Tralalero Tralala, a shark in three blue sneakers, and wire the dock lantern in this pixel-art puzzle game. You’ll raise a drawbridge, open a lock with two keys, and build a beacon that remembers a signal.

Click two pins or holes to place a wire. Flip a switch and watch the circuit respond. If a lamp stays dark, check the circuit for a clue, change your wiring, and try again. The first puzzle teaches the controls, and all the parts are on screen. You can start without electronics experience or hardware.

[Install and play](#install-and-play) · [Wire your first circuit](#your-first-circuit) · [Player guide](docs/player-guide.md)

![The dock lantern puzzle. A dashed wire runs from the red power row toward the gold ring beside the resistor. The lantern is still dark.](assets/signal-island-first-wire.png)

## Your first circuit

1. Choose **Campaign** on Home. On [the pier map](assets/signal-island-start.png), select **Tutorial** and choose **Play Tutorial**, then **Play** on the preview. Choose **Skip Story** to start wiring right away.
2. Follow the gold rings. Click one marked pin or hole to start a wire, then click another to connect it. The lantern lights when all three connections form a loop. Use **Undo** to take back a wire.
3. Choose **Check circuit** to watch the game trace the loop. Choose **Level 1** on the result screen to keep playing.

Press **F1** for an extra practice board and **Esc** to return to your circuit. You can turn on **Reduced motion** from the gear on Home or the map.

## Explore Signal Island

- **Campaign** has 45 story levels. Start with lamps and switches at the pier, work out which signals open a lock in Logic Grove, and build memory circuits in Clockwork Hall and Aurora Atoll. Optional Pier Labs offer more repairs, and Meter Bay gives you probes to measure voltage and see how signals change.
- **Dock Inspection** is an optional challenge inside the **Two keys** lesson. Pick which key settings to test, compare how two dock doors behave, and try a repair.
- **Battery Watch** is on Home. Schedule flashes from two beacons so every boat can cross and the battery lasts until dawn.
- Open **Logic Board** from Home or the campaign map to try switches and logic gates. Choose **Sandbox** on Home to build battery-powered circuits and compare their estimated runtimes.
- **FPGA Practice** on the campaign map opens Signal Deck. Solve logic and clock puzzles or choose **Workshop** to program and test a simulated logic board.

## Install and play

Install [Python 3.12](https://www.python.org/downloads/). On GitHub, choose **Code → Download ZIP**, extract the files, and open a terminal in the folder that contains `main.py`. The same commands work if you cloned the repository.

**Windows**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

After setup, you can also double-click **Play Signal Island.cmd**.

**macOS and Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

The [player guide](docs/player-guide.md) covers keyboard controls, practice circuits, and help for each mode.

Created by Eric Cheung for ENGR 130 with assistance from OpenAI Codex. Press Start 2P is distributed under the [SIL Open Font License](assets/OFL.txt).
