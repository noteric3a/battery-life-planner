# Signal Island · Aurora Atoll playthrough

The full run takes 66 minutes and 41 seconds. It starts with the gallery and a Sandbox battery test, then plays the tutorial, 45 story levels, five optional Pier bonus levels, and 20 Meter Bay levels. Open the MP4 chapter menu or use the times below. The [December 10 recording](signal-island-walkthrough.md) covers the earlier campaign.

This silent recording uses the game's own controls with a temporary player profile. It demonstrates manual placement in the tutorial, Light the pier, Ferry bell and One ticket. The driver wires each circuit through clicks, performs the required observations, logs the meter readings and checks the resulting scores. It shortens optional dialogue and practice and accelerates the current trace during checks.

## Replay and verification

The chapter times below belong to this archived recording. The index uses the current level names. The older recording may show the original labels. The [recording instructions](player-guide.md#record-a-walkthrough) explain how to make a fresh playthrough. Each recording creates its own chapter list beside the MP4.

From the repository root with the game dependencies installed, run the following on Windows.

```powershell
.\.venv\Scripts\python.exe -m unittest discover
.\.venv\Scripts\python.exe tools/playthrough.py
```

The second command checks the current route through the game. To capture a new MP4, install the optional encoder and pass an output path. A successful run replaces the requested file and its matching chapter index after validating the video stream. Use a distinct name if you want to keep the original.

```powershell
.\.venv\Scripts\python.exe -m pip install imageio-ffmpeg
.\.venv\Scripts\python.exe tools/playthrough.py --video ..\Signal-Island-Playthrough.mp4
```

## Chapters

- `00:00`  Home and guides
- `00:14`  Sandbox • battery test and NOT with enable
- `06:15`  Tutorial • Your first circuit
- `07:30`  Level 1 • Light the pier
- `08:39`  Level 2 • Safe passage
- `09:22`  Level 3 • Drawbridge
- `10:07`  Level 4 • Twin buoys
- `11:10`  Level 5 • Half tide
- `11:44`  Level 6 • Coral fork
- `12:15`  Pier bonus level 1 • Reef lights
- `12:48`  Pier bonus level 2 • Tide sensor
- `13:47`  Pier bonus level 3 • Radio mixer
- `14:41`  Pier bonus level 4 • Balance bridge
- `15:54`  Pier bonus level 5 • Echo station
- `16:38`  Level 7 • First signal
- `17:31`  Level 8 • Night watch
- `18:44`  Level 9 • Two keys
- `19:30`  Level 10 • Ferry bell
- `20:43`  Level 11 • One ticket
- `21:58`  Level 12 • Mooring repair
- `22:53`  Level 13 • Quiet water
- `23:37`  Level 14 • Harbor relay
- `24:57`  Level 15 • Distress call
- `25:47`  Level 16 • Odd one out
- `26:37`  Level 17 • Fog warning
- `27:21`  Level 18 • Empty berth
- `28:18`  Level 19 • Tide lock
- `29:08`  Level 20 • Flag match
- `29:51`  Level 21 • Storm veto
- `30:44`  Level 22 • Two beacons
- `31:24`  Level 23 • Cargo count
- `32:56`  Level 24 • Split channel
- `33:52`  Level 25 • Crew vote
- `35:05`  Level 26 • Choose a route
- `36:07`  Level 27 • Boot camp
- `37:04`  Level 28 • Exit sign
- `38:07`  Level 29 • Harbor master
- `39:09`  Level 30 • Curtain call
- `39:46`  Level 31 • Radio relay
- `40:35`  Level 32 • Freeze frame
- `41:22`  Level 33 • Keep a bit
- `41:58`  Level 34 • Backbeat
- `42:37`  Level 35 • Blink buoy
- `43:20`  Level 36 • Pause button
- `44:16`  Level 37 • Duet
- `45:19`  Level 38 • Echo step
- `46:25`  Level 39 • Carry the beat
- `47:26`  Level 40 • Lighthouse FSM
- `48:09`  Level 41 • Comet trail
- `49:19`  Level 42 • First light
- `50:09`  Level 43 • SOS cache
- `51:10`  Level 44 • Polar orbit
- `52:25`  Level 45 • Aurora launch
- `54:25`  Homecoming
- `54:47`  Meter Bay level 1 • First volts
- `55:35`  Meter Bay level 2 • Backwards
- `55:58`  Meter Bay level 3 • Halfway
- `56:26`  Meter Bay level 4 • Split the drop
- `57:00`  Meter Bay level 5 • Sensor check
- `57:35`  Meter Bay level 6 • Power down
- `58:13`  Meter Bay level 7 • In a row
- `58:37`  Meter Bay level 8 • Two paths
- `59:00`  Meter Bay level 9 • The fork
- `59:31`  Meter Bay level 10 • Lost label
- `60:08`  Meter Bay level 11 • Bridge the gap
- `60:47`  Meter Bay level 12 • Open the loop
- `61:24`  Meter Bay level 13 • Return trip
- `61:51`  Meter Bay level 14 • Branch patrol
- `62:18`  Meter Bay level 15 • Power audit
- `63:01`  Meter Bay level 16 • First wave
- `63:55`  Meter Bay level 17 • Count cycles
- `64:22`  Meter Bay level 18 • Hidden ripple
- `64:50`  Meter Bay level 19 • Signal splitter
- `65:22`  Meter Bay level 20 • Filter test
- `66:21`  All challenges complete
