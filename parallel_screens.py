#!/usr/bin/env python3
"""Parallel screens task: duita display-te alada app, alternating sequence.
:99 1280x800 test app, :100 800x600 test app. RAM-aware chhoto size."""
import os, subprocess, time
BASE = os.path.dirname(os.path.abspath(__file__))

def run(display, *args):
    env = dict(os.environ, VSCREEN_DISPLAY=display)
    print(f"[{display}] {' '.join(args)}")
    r = subprocess.run([os.path.join(BASE, "vscreen.sh")] + list(args),
                       env=env, capture_output=True, text=True, cwd=BASE)
    print(r.stdout.strip())
    if r.returncode != 0:
        print(r.stderr.strip())
    return r

def main():
    for disp, res in [(":99", "1280x800"), (":100", "800x600")]:
        run(disp, "start", res)
        run(disp, "preset", "test")
    time.sleep(3)
    # alternating sequence
    run(":99", "ctl", "click-text", "CLICK ME")
    run(":100", "ctl", "click", "400", "140")
    run(":99", "ctl", "type", "Screen 99")
    run(":100", "ctl", "type", "Screen 100")
    run(":99", "shot", "proof/parallel-99.png")
    run(":100", "shot", "proof/parallel-100.png")
    run(":99", "ctl", "health")
    print("parallel screens task done: proof/parallel-99.png proof/parallel-100.png")

if __name__ == "__main__":
    main()
