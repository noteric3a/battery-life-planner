#!/bin/sh
# Open the interactive planner from Finder or pass command-line arguments.
cd "$(dirname "$0")" || exit 1
for python in .venv/bin/python ../../work/planner-env/bin/python; do
    if [ -x "$python" ]; then
        exec "$python" main.py "$@"
    fi
done
exec python3 main.py "$@"
