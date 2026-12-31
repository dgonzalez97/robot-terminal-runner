#!/bin/bash
set -e

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

rm -f "$SCRIPT_DIR/output.xml" "$SCRIPT_DIR/log.html" "$SCRIPT_DIR/report.html"
rm -f "$SCRIPT_DIR/tmux_output.log"
