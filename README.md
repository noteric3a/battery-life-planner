# Battery Quest · Signal Island

Help Tralalero Tralala bring the ferry home in a pixel-art puzzle adventure about building circuits. Start by lighting a dock lantern. Then wire a drawbridge, figure out which switches open a gate, and build a beacon that remembers a signal. The game teaches you how to use the breadboard as you play. No electronics experience or hardware is needed.

[Install and play](#install-and-play) · [Start your first puzzle](#start-your-first-puzzle) · [Player guide](docs/player-guide.md)

![The tutorial highlights where a jumper connects a resistor to the dock lantern.](assets/first-jumper.png)

## What you can play

- **Campaign** takes you through 45 story levels, from the pier to Aurora Atoll. Place parts, connect their pins with wires called jumpers, and test your circuit. Earn stars as you get each device working. Explore five optional Pier Labs or use meter probes to see what’s happening in a circuit in the 20 Meter Bay labs.
- **Battery Watch** is a short challenge you can open from Home. Time the flashes from two beacons so every boat makes it through and the battery lasts until dawn.
- **Logic board** is a place to experiment with switches, lamps, and logic gates. Use **Sandbox** to build your own battery-powered circuits and compare how long the battery is estimated to last.
- **FPGA practice** on the campaign map lets you try programmable logic by choosing how a circuit responds to different inputs.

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

## Start your first puzzle

1. Choose **Campaign** from Home. On the pier map, select **Tutorial**, then choose **Play** in the preview.
2. Follow the tutorial to place the parts. To connect a jumper, click a marked pin or hole for each end.
3. When the lantern lights, choose **Check circuit**. Try **Undo** if you make a mistake, or open **Explain** when it appears for a clue.

Use **F1** on the board to practice the controls. Choose **Resume** in a stop’s preview to pick up a saved build. Use the gear on Home or the map to turn on **Reduced motion**. See the [player guide](docs/player-guide.md) for keyboard controls and help with each mode.

Created by Eric Cheung for ENGR 130 with assistance from OpenAI Codex. Press Start 2P is distributed under the [SIL Open Font License](assets/OFL.txt).
