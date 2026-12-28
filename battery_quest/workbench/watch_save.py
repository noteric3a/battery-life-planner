"""Store the chosen Battery Watch route and each route's planned flashes."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from battery_quest.workbench.watch_plan import EAST, FERRY, PRACTICE, REEF, WEST


WATCH_PLANS = "watch-plans.json"
ROUTES = {"ferry": FERRY, "reef": REEF, "flash": PRACTICE}


def load(path, drafts):
    """Restore valid plans and let each schedule recompute its forecast from dusk."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return FERRY, False
    if not isinstance(data, dict):
        return FERRY, False
    plans = data.get("plans")
    if isinstance(plans, dict):
        for key, route in ROUTES.items():
            plan = plans.get(key)
            if (isinstance(plan, list) and len(plan) == route.length
                    and all(type(mask) is int and 0 <= mask <= (WEST | EAST) for mask in plan)):
                drafts[route].apply(tuple(plan))
    return (REEF if data.get("route") == "reef" else FERRY), data.get("testing") is True


def save(path, drafts, route, testing):
    """Commit only draft choices, without storing calculated results or history."""
    data = {
        "route": "reef" if route == REEF else "ferry",
        "testing": testing,
        "plans": {key: drafts[scenario].plan for key, scenario in ROUTES.items()},
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as folder:
        pending = Path(folder) / path.name
        pending.write_text(json.dumps(data) + "\n", encoding="utf-8")
        pending.replace(path)
