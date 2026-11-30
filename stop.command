#!/bin/bash
# Shinobi Legacy · stop local server (macOS/Linux)
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
python3 runtime/launch.py --stop
echo
echo "Server stopped. You can close this window."
