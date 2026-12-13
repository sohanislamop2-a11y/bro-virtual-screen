#!/bin/bash
# Stop live view + tunnel + virtual screen
DIR="$(cd "$(dirname "$0")" && pwd)"
pkill -f "cloudflared tunnel" 2>/dev/null
pkill -f "bore local 8765" 2>/dev/null
pkill -f "live.py 8765" 2>/dev/null
pkill -f "test_app.py" 2>/dev/null
"$DIR/vscreen.sh" stop
echo "live view bondho"
