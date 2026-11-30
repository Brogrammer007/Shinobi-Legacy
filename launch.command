#!/bin/bash
# Shinobi Legacy · local launcher for macOS/Linux
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 not found. Install it with: brew install python"
  read -n 1 -s -r -p "Press any key to close..."
  exit 1
fi
python3 runtime/launch.py "$@"
echo
echo "Shinobi Legacy is running. You can close this window."
