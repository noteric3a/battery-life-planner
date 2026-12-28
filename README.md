# Battery Quest · Signal Island

Signal Island is a pixel-art electronics puzzle adventure. Help Tralalero Tralala bring the ferry home by fixing dock lights, beacons, and control circuits. Start with a lamp and a jumper, then work your way up to logic gates, clocks, and memory.

[Install and play](#install-and-play) · [Make your first circuit](#make-your-first-circuit) · [Player guide](docs/player-guide.md)

![The first circuit tutorial with a resistor, a lantern, and a loose jumper ready to connect.](assets/first-jumper.png)

## Install and play

Use Python 3.10 or newer. Clone or download this repository, then open a terminal in its folder.

**Windows**

```powershell
py -3 -m venv .venv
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

## Make your first circuit

1. Choose **Campaign** from Home. On the pier map, select **Tutorial**, then **Play tutorial**.
2. Place the parts the guide asks for. Click one marked pin or hole to pick up a jumper, then click another contact to plug in the loose end.
3. Light the lantern and choose **Check circuit**. Follow the marked contact or open **Explain** if the circuit needs a repair.

The tutorial walks you through each connection. Use **Esc** to cancel a loose wire or **Ctrl+Z** (**Cmd+Z** on macOS) to undo an edit.

| On a Campaign board | Control |
| --- | --- |
| Connect a jumper | Click two contacts, or press **W** to aim. Move with the arrows or **Tab**, then press **Enter** at each end. |
| Pick up a part | Open **Parts [F3]** and choose a card. |
| See the goal and what you’ve checked | Open **Tasks [F4]**. |
| Look up or practice a control | Open **Controls [F1]**. |
| See the library and live readings beside the board | Switch to **Guide [F2]**. |

Choose **Resume** on the map to pick up a saved build. Use the gear on Home or the map to turn on **Reduced motion**.

## Signal Island

**Campaign** has 45 story levels across five worlds, from the pier to Aurora Atoll. Repair signals, build circuits to match a goal, and earn stars. Take a side trip to the five Pier Labs or use a meter to investigate circuits in the 20 Meter Bay labs. Open **FPGA practice [F]** from the map to try programmable logic and visit Signal Yard.

**Battery Watch [W]** on Home is a short puzzle about timing. Plan flashes from two beacons, guide every boat, and save a charge for dawn.

**Logic board [L]** is a free-build space for lamps, switches and gates. **Sandbox** on Home opens the battery workbench, where you can build with a larger parts library and compare estimated runtime under different loads.

## Guides and reference

- [Player guide](docs/player-guide.md) for controls, repair examples, and the battery and logic boards.
- [Record a playthrough](docs/player-guide.md#record-a-walkthrough) for a chaptered tour on a fresh profile.
- [Battery model](docs/player-guide.md#how-the-calculation-works) for the assumptions behind runtime estimates.
- [Project and test reference](docs/player-guide.md#code-and-checks) and [game design notes](docs/signal-island-design.md).

Created by Eric Cheung for ENGR 130 with assistance from OpenAI Codex. Press Start 2P is distributed under the [SIL Open Font License](assets/OFL.txt).
