#!/bin/bash
# Bro Virtual Screen session manager
# Usage: vscreen.sh start|stop|status|launch <command...>|shot <file.png>
DIR="$(cd "$(dirname "$0")" && pwd)"
export VSCREEN_DISPLAY="${VSCREEN_DISPLAY:-:99}"
PIDFILE="$DIR/.xvfb${VSCREEN_DISPLAY//:/-}.pid"
LOG="$DIR/xvfb.log"

case "$1" in
  start)
    if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
      echo "already running pid $(cat "$PIDFILE") display $VSCREEN_DISPLAY"; exit 0
    fi
    RES="${2:-1280x800}"
    Xvfb "$VSCREEN_DISPLAY" -screen 0 "${RES}x24" -ac +extension GLX +render -noreset >"$LOG" 2>&1 &
    echo $! > "$PIDFILE"
    sleep 1
    DISPLAY="$VSCREEN_DISPLAY" "$DIR/venv/bin/python" "$DIR/vscreen.py" size && \
      echo "virtual screen up: $VSCREEN_DISPLAY $RES pid $(cat "$PIDFILE")"
    ;;
  stop)
    if [ -f "$PIDFILE" ]; then
      kill "$(cat "$PIDFILE")" 2>/dev/null; rm -f "$PIDFILE"; echo "stopped"
    else echo "not running"; fi
    ;;
  status)
    if [ -f "$PIDFILE" ] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null; then
      echo "running pid $(cat "$PIDFILE") display $VSCREEN_DISPLAY"
      DISPLAY="$VSCREEN_DISPLAY" "$DIR/venv/bin/python" "$DIR/vscreen.py" size
    else echo "not running"; fi
    ;;
  launch)
    shift
    mkdir -p /tmp/xdg-runtime; chmod 700 /tmp/xdg-runtime
    DISPLAY="$VSCREEN_DISPLAY" XDG_RUNTIME_DIR=/tmp/xdg-runtime WAYLAND_DISPLAY= LIBGL_ALWAYS_SOFTWARE=1 nohup "$@" >"$DIR/app.log" 2>&1 &
    echo "$*" >> "$DIR/.launched${VSCREEN_DISPLAY//:/-}.log"
    echo "launched pid $! : $*"
    ;;
  shot)
    DISPLAY="$VSCREEN_DISPLAY" "$DIR/venv/bin/python" "$DIR/vscreen.py" screenshot "$2"
    ;;
  preset)
    case "$2" in
      blender)
        exec "$0" launch "$HOME/workspace/blender/blender-4.5.14-linux-x64/blender" -p 0 0 1920 1080;;
      test)
        exec "$0" launch "$DIR/venv/bin/python" "$DIR/test_app.py";;
      browser)
        for b in chromium chromium-browser google-chrome firefox; do
          command -v $b >/dev/null && exec "$0" launch $b; done
        echo "browser nai ei VM-e (chromium/firefox install nai)"; exit 1;;
      files)
        for f in nautilus thunar pcmanfm dolphin; do
          command -v $f >/dev/null && exec "$0" launch $f; done
        echo "file manager nai ei VM-e"; exit 1;;
      *) echo "preset: blender|test|browser|files"; exit 1;;
    esac;;
  sound-start)
    mkdir -p /tmp/xdg-runtime; chmod 700 /tmp/xdg-runtime
    XDG_RUNTIME_DIR=/tmp/xdg-runtime pulseaudio --start --exit-idle-time=-1 2>/dev/null
    sleep 1
    XDG_RUNTIME_DIR=/tmp/xdg-runtime pactl list short sinks | grep -q "	vscreen	" || \
      XDG_RUNTIME_DIR=/tmp/xdg-runtime pactl load-module module-null-sink sink_name=vscreen sink_properties=device.description=VirtualScreen >/dev/null 2>&1
    XDG_RUNTIME_DIR=/tmp/xdg-runtime pactl list short sinks
    echo "virtual sound chalu: sink vscreen, monitor vscreen.monitor";;
  sound-record)
    XDG_RUNTIME_DIR=/tmp/xdg-runtime PULSE_SERVER=unix:/tmp/xdg-runtime/pulse/native \
      ffmpeg -hide_banner -loglevel error -y -f pulse -i vscreen.monitor -t "${3:-5}" "$2"
    echo "sound recorded $2";;
  live)
    DISPLAY="$VSCREEN_DISPLAY" "$DIR/venv/bin/python" "$DIR/live.py" "${2:-8765}";;
  ctl)
    shift
    DISPLAY="$VSCREEN_DISPLAY" "$DIR/venv/bin/python" "$DIR/vscreen.py" "$@"
    ;;
  *)
    echo "usage: $0 start [1280x800|1920x1080]|stop|status|launch <cmd...>|shot <file>|ctl <vscreen.py args>"; exit 1;;
esac
