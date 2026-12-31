#!/bin/bash
set -e

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROBOT="$SCRIPT_DIR/../venv/bin/robot"
if [[ ! -x "$ROBOT" ]]; then
    ROBOT=robot
fi

exec "$ROBOT" --outputdir "$SCRIPT_DIR" "$SCRIPT_DIR/tmux_robot_test.robot"
