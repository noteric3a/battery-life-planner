"""Save attempts, scores and the completed builds that can be replayed."""

import json


def write_progress(path, data):
    """Save campaign data and report whether the write succeeded."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(data), encoding="utf-8")
        temp.replace(path)
        return True
    except OSError:
        return False


def save_attempt(drafts, number, data):
    """Save edited work while keeping unchanged replays marked as complete."""
    previous = drafts.entries.get(number)
    finished = drafts.completed.get(number)
    if previous is None and finished is not None:
        unchanged = data is not None and {**data, "completed": True} == finished
    else:
        unchanged = previous == data
    if not unchanged:
        drafts.completed.pop(number, None)
        # Order by last edit, so returning to an older build makes it easy to find again.
        drafts.entries.pop(number, None)
        if data is not None:
            drafts.entries[number] = data
    if not unchanged or drafts.error:
        drafts.flush()


def record_win(game, build):
    """Keep the best star rating and retain the actual board or instrument setup."""
    number = game.number
    game.best[number] = max(game.rating, game.best.get(number, 0))
    if build is not None:
        game.drafts.completed[number] = {**build, "completed": True}
    game.pending_wins[number] = game.drafts.entries.get(number)
    retry_save(game)


def retry_save(game):
    """A later win can save several scores. Never erase a newer replay."""
    if not game.save_error and not game.pending_wins:
        return
    drafts = game.drafts
    if game.pending_wins:
        if not write_progress(game.path, game.best):
            game.save_error = "Win not saved. Retry before closing the game."
            if drafts.error:
                drafts.flush()
            return
        for number, completed in game.pending_wins.items():
            if completed is not None and drafts.entries.get(number) is completed:
                del drafts.entries[number]
        game.pending_wins.clear()
    drafts.flush()
    game.save_error = "Score saved. Could not save the finished setup." if drafts.error else ""


def retry_progress_save(game):
    """Retry failed progress writes and report whether the work is saved."""
    if game.save_error:
        retry_save(game)
    elif game.drafts.error:
        game.drafts.flush()
    return not (game.save_error or game.drafts.error)
