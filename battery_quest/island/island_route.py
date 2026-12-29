"""Separate permanent save keys from the order and numbers shown to players."""

# Keys 0–20 and 21–25 are the original story and optional labs. Inserting a
# lesson in the trail must never turn an old saved board into another puzzle.
PIER = tuple(range(7))
PIER_LABS = tuple(range(21, 26))
LAGOON = (26, 7, 8, 27, 28, 29, 30, 31, 9, 10, 11, 32, 33, 34, 12, 35, 13, 36, 37, 14)
COVE = (15, 38, 16, 39, 17)
SINGLE_MEMORY = (40, 18, 41, 19, 42)
PAIR_MEMORY = (43, 44, 45, 20)
MEMORY = SINGLE_MEMORY + PAIR_MEMORY
AURORA = (46, 47, 48, 49, 50)
STORY = PIER + LAGOON + COVE + MEMORY + AURORA
# Meter Bay (world 3) owns a separate lab map and independent save keys.
ROUTES = (PIER + PIER_LABS, LAGOON, COVE + MEMORY, (), AURORA)
WORLDS = ("The pier", "Logic Grove", "Clockwork Hall", "Meter Bay", "Aurora Atoll")
TOTAL_STARS = (len(STORY) - 1 + len(PIER_LABS)) * 3
METER_DEPARTURE = 38  # The Exit sign checkpoint precedes the memory chapter.
INVERTER_PAIRS = (11, 32, 33)  # AND or OR with a single NOT, in either order.
DUAL_LAMPS = (35, 13, 36)  # The three combinational builds with separate L1 and L0 branches.


def is_lab(i):
    """Identify stops on the optional measurement route."""
    return i in PIER_LABS


def is_memory(i):
    """Check whether a stop belongs to the memory chapter."""
    return i in MEMORY


def display_number(i):
    """Convert a stable stop ID to its number within the story or lab sequence."""
    return PIER_LABS.index(i) + 1 if is_lab(i) else STORY.index(i)


def difficulty(i):
    """Mark every fifth story stop and reserve the highest difficulty for every tenth."""
    if i is None or i == 0 or is_lab(i):
        return ""
    number = display_number(i)
    if number % 10 == 0:
        return "Super hard"
    return "Hard" if number % 5 == 0 else ""


def region(i):
    """Find the island whose route contains this campaign stop."""
    return next(j for j, route in enumerate(ROUTES) if i in route)


def stop_name(i):
    """Format a saved stop ID as a tutorial, story level or Pier bonus level."""
    if is_lab(i):
        return f"Pier bonus level {display_number(i)}"
    return f"Level {display_number(i)}" if i else "Tutorial"


def chapter(i):
    """Distinguish Memory Stage from the rest of Clockwork Hall."""
    return "Memory Stage" if is_memory(i) else WORLDS[region(i)]


def previous_stop(i):
    """Find the prerequisite stop, including the branch from the pier into labs."""
    if is_lab(i):
        return PIER[-1] if i == PIER_LABS[0] else i - 1
    return STORY[STORY.index(i) - 1] if i else None


def next_stop(i):
    """Follow the chosen route to the next challenge, stopping at its end."""
    path = PIER_LABS if is_lab(i) else STORY
    return None if i == path[-1] else path[path.index(i) + 1]


def current_stop(best):
    """Recommend the next story stop, revisiting any gaps once the end is reached."""
    # Returning players can carry on from their furthest win. Earlier new
    # lessons stay playable for real stars, and are offered after the finale.
    reached = max((j for j, i in enumerate(STORY) if i in best), default=-1)
    # A legacy lighthouse save may predate the intermediate lessons.
    if reached == STORY.index(MEMORY[-1]):
        return next((i for i in STORY if i not in best), AURORA[0])
    if reached + 1 < len(STORY):
        return STORY[reached + 1]
    return next((i for i in STORY if i not in best), STORY[-1])
