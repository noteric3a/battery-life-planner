#!/bin/sh
# Launch from the project folder so Finder and the terminal use the same environment.
cd "$(dirname "$0")" || exit 1
if [ -x .venv/bin/python ]; then
    exec .venv/bin/python main.py "$@"
fi
exec python3 main.py "$@"
