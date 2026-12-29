# Battery Quest · Signal Island

**Wire up an island in a pixel-art circuit puzzle game.** The ferry is counting on its dock lantern to find the way home. Join Tralalero Tralala, the italian brainrot shark, and get the island's circuits working again.

[Install and play](#install-and-play) · [Start the tutorial](#start-the-tutorial) · [Player guide](docs/player-guide.md)

![The first dock lantern puzzle. A dashed wire shows where the player is about to connect the red power row.](assets/signal-island-first-wire.png)

## How a puzzle plays

Click one pin or hole to start a wire, then click a second to connect it. Flip a switch and watch what changes on the board. A dock lock might open when either key is turned, even though the job calls for both. Use **Check circuit** to test your work, then move a wire or use **Undo** and try again.

The tutorial teaches wiring one connection at a time. Everything runs on a simulated board, so you can start without electronics experience or hardware.

## Explore the island

- **Campaign.** Light the first lantern at the pier, check radio messages in Logic Grove, protect a greenhouse pump in Clockwork Hall, and build a ferry-pass reader in Aurora Atoll. [Find circuits with real jobs](docs/player-guide.md#circuits-with-real-jobs).
- **Measurements.** Try a cargo scale in the Balance bridge drawing in Pier bonus level 4. Across 20 Meter Bay levels, place two probes on the board to measure voltage and track down faults.
- **Dock Inspection and Battery Watch.** Open **Dock Inspection** from the **Two keys** lesson and pick the switch settings that reveal which door is wired incorrectly. Choose **Battery Watch** on Home to plan beacon flashes for passing boats and make the battery last until dawn.
- **Free building.** Use **Logic Board** to experiment with switches and gates. In **Sandbox**, build battery-powered circuits and compare how long they can run. Open **FPGA Practice** from the campaign map for Signal Deck puzzles, then choose **Workshop** to program a simulated logic board.

## Install and play

Install [Python 3.12](https://www.python.org/downloads/). On GitHub, choose **Code → Download ZIP** and extract the files, or clone the repository. Open a terminal in the folder containing `main.py`.

### Windows

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

After setup, you can also double-click **Play Signal Island.cmd**.

### macOS and Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python main.py
```

## Start the tutorial

1. Choose **Campaign** on Home. Select **Tutorial** on the [pier map](assets/signal-island-start.png), choose **Play Tutorial**, then choose **Play**. Use **Skip Story** to go straight to the board.
2. Follow the gold rings to place your first wires. Use **Undo** to take back your last wire.
3. Choose **Check circuit** once the lantern lights to open **Spare Lantern**. Use one wire between two empty holes. **Show strip** outlines the holes that share a connection.
4. When the spare lantern lights, choose **Finish tutorial**, then **Level 1**.

On a campaign board, press **F1** for a practice circuit and **Esc** to return. For keyboard wiring, press **W** to aim, use the arrow keys to move between holes, and press **Enter** to place each wire end. Press **Esc** to leave Aim before using **Enter** to check the circuit. Turn on **Reduced motion** from the gear on Home or the map.
