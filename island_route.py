"""Separate permanent save keys from the order and numbers shown to players."""

# Keys 0–20 and 21–25 are the original story and optional labs. Inserting a
# lesson in the trail must never turn an old saved board into another puzzle.
PIER = tuple(range(7))
PIER_LABS = tuple(range(21, 26))
LAGOON = (26, 7, 8, 27, 28, 29, 30, 31, 9, 10, 11, 32, 33, 34, 12, 35, 13, 36, 37, 14)
COVE = (15, 38, 16, 39, 17)
MEMORY = (40, 18, 41, 19, 42, 43, 44, 45, 20)
STORY = PIER + LAGOON + COVE + MEMORY
ROUTES = (PIER + PIER_LABS, LAGOON, COVE + MEMORY)
TOTAL_STARS = (len(STORY) - 1 + len(PIER_LABS)) * 3


def is_lab(i):
    return i in PIER_LABS


def is_memory(i):
    return i in MEMORY


def display_number(i):
    return PIER_LABS.index(i) + 1 if is_lab(i) else STORY.index(i)


def region(i):
    return next(j for j, route in enumerate(ROUTES) if i in route)


def previous_stop(i):
    if is_lab(i):
        return PIER[-1] if i == PIER_LABS[0] else i - 1
    return STORY[STORY.index(i) - 1] if i else None


def next_stop(i):
    path = PIER_LABS if is_lab(i) else STORY
    return None if i == path[-1] else path[path.index(i) + 1]


def current_stop(best):
    # Returning players can carry on from their furthest win. Earlier new
    # lessons stay playable for real stars, and are offered after the finale.
    reached = max((j for j, i in enumerate(STORY) if i in best), default=-1)
    if reached + 1 < len(STORY):
        return STORY[reached + 1]
    return next((i for i in STORY if i not in best), STORY[-1])
