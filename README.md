# Signal Island · Battery Quest

The ferry needs a light to find its way home. Join Tralalero Tralala, a shark in three blue sneakers, and wire the dock lantern in a pixel-art puzzle adventure. You’ll go from your first wire to raising a drawbridge and building a beacon that remembers a signal.

Connect two points on the breadboard and see what changes. Flip a switch, follow a signal, or check your circuit to find a loose connection. Fix it and test again to open the next stop. The first puzzle teaches the controls, so you can start without electronics experience or hardware.

[Install and play](#install-and-play) · [Light the dock lantern](#light-the-dock-lantern) · [What you can play](#what-you-can-play) · [Player guide](docs/player-guide.md)

![The first puzzle on the breadboard. A dashed wire runs from the red power row toward a gold ring beside the resistor. The dock lantern is still dark.](assets/signal-island-first-wire.png)

## Install and play

These steps use Python 3.12. Clone this repository or use GitHub’s **Code → Download ZIP** and extract it. Open a terminal in the folder that contains `main.py`.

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

## Light the dock lantern

1. Choose **Campaign**, select **Tutorial** on the [pier map](assets/signal-island-start.png), then choose **Play**. Use **Skip story** to go straight to the board.
2. The parts are ready for you. Follow the gold rings to connect three wires. For each wire, click a marked pin or hole for the first end, then another for the second. Use **Undo** if you want to try a connection again.
3. When the lantern lights, choose **Check circuit**. Watch the game trace the path, or press **Space** to go straight to the result. Choose **Level 1** to keep playing.

Press **F1** to practice on a separate board and **Esc** to return to your circuit. If a later circuit check offers **Explain**, you can open it for a clue. Use the gear on Home or the map for **Reduced motion**.

## What you can play

- **Campaign** has 45 story levels. Light buoys at the pier, work out which switches open a lock in Logic Grove, and build circuits that remember signals on the way to Aurora Atoll. The optional Pier Labs give you more dock repairs. In Meter Bay, use probes to measure voltage and see how a signal changes over time.
- **Dock Inspection** is an optional challenge in the **Two keys** lesson. Choose which key settings to test, compare two dock doors, and try a repair.
- **Battery Watch** is a challenge you can open from Home. Schedule flashes from two beacons so every boat can cross and the battery lasts until dawn.
- **Logic board** lets you experiment with switches, lamps, and logic gates. In **Sandbox**, build your own battery-powered circuits and compare estimated runtimes.
- **FPGA Practice** on the campaign map opens Signal Deck, where you solve logic and clock puzzles. Choose **Workshop** to program and test a simulated logic board.

See the [player guide](docs/player-guide.md) for keyboard controls, practice boards, and help with each mode.

Created by Eric Cheung for ENGR 130 with assistance from OpenAI Codex. Press Start 2P is distributed under the [SIL Open Font License](assets/OFL.txt).
