# Application data

| File | What it controls |
| --- | --- |
| [components.json](components.json) | Part names, electrical profiles, default operating schedules and product references for the library. |
| [hardware.json](hardware.json) | Pin layouts, logic devices, board dimensions and battery pack specifications used by the circuit model. |
| [theme.json](theme.json) | Font, colors, field alignment and borders for the planner's Pygame GUI controls. |

Keep these files as standard JSON. The app locates them through [paths.py](../battery_quest/paths.py). Player progress and saved circuits belong in the output directory, separate from these defaults.
