#!/bin/bash
# Automated core test: start, screenshot, click, type, click-text, stop.
cd "$(dirname "$0")"
PASS=0; FAIL=0
check() { if [ "$1" -eq 0 ]; then echo "PASS $2"; PASS=$((PASS+1));
          else echo "FAIL $2"; FAIL=$((FAIL+1)); fi; }
./vscreen.sh start 1280x800 >/dev/null 2>&1; check $? "start"
./vscreen.sh preset test >/dev/null 2>&1; sleep 2
./vscreen.sh shot proof/test-system.png >/dev/null 2>&1; check $? "screenshot"
[ -s proof/test-system.png ]; check $? "screenshot file"
./vscreen.sh ctl click 640 124 >/dev/null 2>&1; check $? "click"
./vscreen.sh ctl click 640 185 >/dev/null 2>&1
./vscreen.sh ctl type "Test123" >/dev/null 2>&1; check $? "type"
timeout 60 ./vscreen.sh ctl click-text "CLICK ME" >/dev/null 2>&1; check $? "click-text"
./vscreen.sh ctl health >/dev/null 2>&1; check $? "health"
./vscreen.sh ctl close "Bro Virtual Screen Test" >/dev/null 2>&1
sleep 1
echo "test system: PASS=$PASS FAIL=$FAIL"
[ "$FAIL" -eq 0 ]
