#!/bin/bash
# Bro Virtual Screen — onno Linux computer-e SSH diye chalano.
# Config: remote.conf (remote.conf.example dekhe banau)
#   REMOTE_HOST=192.168.1.50
#   REMOTE_USER=sohan
#   REMOTE_KEY=~/.ssh/id_ed25519
#   REMOTE_DIR=~/virtual-screen
# Onno computer-e age: Xvfb, python3, ei folder copy, venv banano lagbe.
# Usage:
#   ./remote.sh dry-run start 1280x800     # command dekhabe, chalabe na
#   ./remote.sh start 1280x800
#   ./remote.sh shot proof/remote.png      # screenshot ene local-e save
#   ./remote.sh ctl click-text "Save"
#   ./remote.sh stop
DIR="$(cd "$(dirname "$0")" && pwd)"
[ -f "$DIR/remote.conf" ] && . "$DIR/remote.conf"
REMOTE_HOST="${REMOTE_HOST:-}"
REMOTE_USER="${REMOTE_USER:-$(whoami)}"
REMOTE_KEY="${REMOTE_KEY:-$HOME/.ssh/id_ed25519}"
REMOTE_DIR="${REMOTE_DIR:-~/virtual-screen}"
DRY=0
[ "$1" = "dry-run" ] && { DRY=1; shift; }

if [ -z "$REMOTE_HOST" ] && [ "$DRY" = 0 ]; then
  echo "REMOTE_HOST set nai. remote.conf banau: host IP, user, key path lagbe."
  echo "Onno computer-e SSH chalu + ei folder copy thakte hobe."
  exit 1
fi
SSH=(ssh -i "$REMOTE_KEY" -o ConnectTimeout=8 -o BatchMode=yes "$REMOTE_USER@${REMOTE_HOST:-EXAMPLE_HOST}")

run_remote() {
  local cmd="$1"
  if [ "$DRY" = 1 ]; then
    echo "DRY-RUN: ${SSH[*]} \"$cmd\""
  else
    "${SSH[@]}" "$cmd"
  fi
}

case "$1" in
  start) run_remote "cd $REMOTE_DIR && ./vscreen.sh start ${2:-1280x800}";;
  stop) run_remote "cd $REMOTE_DIR && ./vscreen.sh stop";;
  status) run_remote "cd $REMOTE_DIR && ./vscreen.sh status";;
  ctl) shift; run_remote "cd $REMOTE_DIR && ./vscreen.sh ctl $*";;
  shot)
    if [ "$DRY" = 1 ]; then
      echo "DRY-RUN: ${SSH[*]} \"cd $REMOTE_DIR && ./vscreen.sh shot /tmp/remote-shot.png\""
      echo "DRY-RUN: scp -i $REMOTE_KEY $REMOTE_USER@${REMOTE_HOST:-EXAMPLE_HOST}:/tmp/remote-shot.png $2"
    else
      "${SSH[@]}" "cd $REMOTE_DIR && ./vscreen.sh shot /tmp/remote-shot.png" && \
      scp -i "$REMOTE_KEY" "$REMOTE_USER@$REMOTE_HOST:/tmp/remote-shot.png" "$2" && \
      echo "screenshot saved $2"
    fi;;
  *) echo "usage: $0 [dry-run] start|stop|status|shot <file>|ctl <args>"; exit 1;;
esac
