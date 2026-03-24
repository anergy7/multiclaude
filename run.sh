#!/bin/bash
# Launch MultiClaude TUI
cd "$(dirname "$0")"
source .venv/bin/activate
python -m multiclaude.app
