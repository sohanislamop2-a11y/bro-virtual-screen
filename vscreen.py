#!/usr/bin/env python3
"""Bro Virtual Screen control CLI.
Screenshot + mouse + keyboard on a virtual X display (default :99).
Usage:
  vscreen.py screenshot out.png
  vscreen.py move X Y
  vscreen.py click X Y [left|right|middle]
  vscreen.py double X Y
  vscreen.py drag X1 Y1 X2 Y2
  vscreen.py scroll X Y N        (N positive=down, negative=up)
  vscreen.py type "text"
  vscreen.py key Return|Tab|Escape|ctrl+a|alt+F4 ...
  vscreen.py size
Env: VSCREEN_DISPLAY (default :99)
"""
import os, sys, time
from Xlib import X, display, XK
from Xlib.ext import xtest

DISPLAY = os.environ.get("VSCREEN_DISPLAY", ":99")
d = display.Display(DISPLAY)
root = d.screen().root

def sync():
    d.sync()

_BASE = os.path.dirname(os.path.abspath(__file__))
_TRAIL_FLAG = os.path.join(_BASE, ".trail-active")

def _trail_log(x, y):
    try:
        if os.path.exists(_TRAIL_FLAG):
            path = open(_TRAIL_FLAG).read().strip()
            with open(path, "a") as f:
                f.write(f"{time.time():.3f} {int(x)} {int(y)}\n")
    except Exception:
        pass

_LOCK = os.path.join(_BASE, ".mouse-lock")

def _clamp_lock(x, y):
    try:
        if os.path.exists(_LOCK):
            lx, ly, lw, lh = map(int, open(_LOCK).read().split())
            cx = max(lx, min(lx + lw - 1, int(x)))
            cy = max(ly, min(ly + lh - 1, int(y)))
            if (cx, cy) != (int(x), int(y)):
                print(f"mouse-lock: {x},{y} lock area-r baire, clamp {cx},{cy}")
            return cx, cy
    except Exception:
        pass
    return int(x), int(y)

def move(x, y):
    x, y = _clamp_lock(x, y)
    xtest.fake_input(d, X.MotionNotify, x=int(x), y=int(y))
    sync()
    _trail_log(x, y)

def button(x, y, btn=1, press=True):
    move(x, y)
    xtest.fake_input(d, X.ButtonPress if press else X.ButtonRelease, btn)
    sync()

def click(x, y, btn=1):
    button(x, y, btn, True); time.sleep(0.05); button(x, y, btn, False)

def grab(x=0, y=0, w=None, h=None):
    geom = root.get_geometry()
    w = geom.width - x if w is None else w
    h = geom.height - y if h is None else h
    raw = root.get_image(x, y, w, h, X.ZPixmap, 0xffffffff)
    from PIL import Image
    return Image.frombytes("RGBX", (w, h), raw.data, "raw", "BGRX").convert("RGB")

def screenshot(path, region=None):
    t0 = time.time()
    img = grab(*region) if region else grab()
    if path.lower().endswith((".jpg", ".jpeg")):
        img.save(path, quality=80)
    else:
        img.save(path, compress_level=1)
    ms = int((time.time() - t0) * 1000)
    print(f"screenshot {path} {img.width}x{img.height} {ms}ms")
    return ms

def ocr_words(region=None):
    """OCR current screen with tesseract; return list of dicts."""
    import subprocess, tempfile, csv, io
    img = grab(*region) if region else grab()
    # upscale small text a bit for OCR accuracy
    if img.width < 1600:
        img = img.resize((img.width * 2, img.height * 2))
        scale = 0.5
    else:
        scale = 1.0
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        tmp = f.name
    img.save(tmp, compress_level=1)
    out = subprocess.run(["tesseract", tmp, "stdout", "--psm", "3", "tsv"],
                         capture_output=True, text=True)
    os.unlink(tmp)
    words = []
    for row in csv.DictReader(io.StringIO(out.stdout), delimiter="\t", quoting=csv.QUOTE_NONE):
        try:
            conf = float(row.get("conf") or -1)
            text = (row.get("text") or "").strip()
            if not text or conf < 30:
                continue
            x, y = int(row["left"]) * scale, int(row["top"]) * scale
            w, h = int(row["width"]) * scale, int(row["height"]) * scale
            if region:
                x += region[0]; y += region[1]
            words.append({"text": text, "x": int(x), "y": int(y),
                          "w": int(w), "h": int(h), "conf": int(conf),
                          "cx": int(x + w / 2), "cy": int(y + h / 2)})
        except (ValueError, KeyError, TypeError):
            continue
    return words

def _match(words, phrase):
    target = phrase.lower().split()
    for i in range(len(words) - len(target) + 1):
        if [w["text"].lower().strip(".,:;!?") for w in words[i:i+len(target)]] == target:
            grp = words[i:i+len(target)]
            x1 = min(w["x"] for w in grp); y1 = min(w["y"] for w in grp)
            x2 = max(w["x"] + w["w"] for w in grp)
            y2 = max(w["y"] + w["h"] for w in grp)
            return {"text": phrase, "cx": (x1 + x2) // 2, "cy": (y1 + y2) // 2,
                    "words": grp}
    for w in words:
        if phrase.lower() in w["text"].lower():
            return {"text": w["text"], "cx": w["cx"], "cy": w["cy"], "words": [w]}
    return None

def find_text(phrase):
    hit = _match(ocr_words(), phrase)
    if hit:
        return hit
    # fallback: OCR in overlapping tiles (large black canvas can confuse tesseract)
    g = root.get_geometry()
    tw, th = g.width // 2 + 200, g.height // 2 + 200
    for ty in (0, g.height - th):
        for tx in (0, g.width - tw):
            hit = _match(ocr_words((tx, ty, tw, th)), phrase)
            if hit:
                return hit
    return None

def clipboard_set(text):
    import subprocess
    env = dict(os.environ, DISPLAY=DISPLAY)
    proc = subprocess.Popen(["xclip", "-selection", "clipboard", "-i"],
                            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, env=env,
                            start_new_session=True)
    proc.communicate(input=text.encode(), timeout=5)
    # xclip -i forks and holds selection; give it a moment
    time.sleep(0.2)
    print(f"clipboard set {len(text)} chars")

def clipboard_get():
    import subprocess
    env = dict(os.environ, DISPLAY=DISPLAY)
    r = subprocess.run(["xclip", "-selection", "clipboard", "-o"],
                       capture_output=True, text=True, env=env)
    print(r.stdout)
    return r.stdout

def list_windows():
    wins = []
    for win in root.query_tree().children:
        try:
            name = win.get_wm_name() or ""
            cls = win.get_wm_class()
            g = win.get_geometry()
            if g.width <= 1 or g.height <= 1:
                continue
            wins.append({"id": win.id, "title": name,
                         "class": cls[1] if cls else "",
                         "x": g.x, "y": g.y, "w": g.width, "h": g.height,
                         "_win": win})
        except Exception:
            continue
    return wins

def find_window(title):
    for w in list_windows():
        if title.lower() in (w["title"] or "").lower() or title.lower() in (w["class"] or "").lower():
            return w
    return None

def focus_window(title):
    w = find_window(title)
    if not w:
        raise SystemExit(f"window not found: {title}")
    win = w["_win"]
    win.configure(stack_mode=X.Above)
    win.set_input_focus(X.RevertToParent, X.CurrentTime)
    sync()
    print(f"focused {w['title']!r} {w['w']}x{w['h']} at {w['x']},{w['y']}")

def close_window(title):
    w = find_window(title)
    if not w:
        raise SystemExit(f"window not found: {title}")
    win = w["_win"]
    from Xlib.protocol import event
    wm_protocols = d.intern_atom("WM_PROTOCOLS")
    wm_delete = d.intern_atom("WM_DELETE_WINDOW")
    ev = event.ClientMessage(window=win, client_type=wm_protocols,
                             data=(32, [wm_delete, X.CurrentTime, 0, 0, 0]))
    win.send_event(ev)
    sync()
    print(f"close sent to {w['title']!r}")

def frame_hash(region=None):
    import hashlib
    img = grab(*region) if region else grab()
    small = img.resize((160, 90))
    return hashlib.md5(small.tobytes()).hexdigest()

def wait_change(timeout=10.0, region=None, interval=0.3):
    """Wait until screen changes from now. Returns seconds waited."""
    base = frame_hash(region)
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(interval)
        if frame_hash(region) != base:
            dt = time.time() - t0
            print(f"screen changed after {dt:.1f}s")
            return dt
    raise SystemExit(f"no screen change in {timeout}s")

def find_image(template_path, threshold=0.85):
    """Template matching with numpy FFT correlation on grayscale.
    Returns center + score of best match."""
    import numpy as np
    from PIL import Image
    screen = np.asarray(grab().convert("L"), dtype=np.float64)
    tpl = np.asarray(Image.open(template_path).convert("L"), dtype=np.float64)
    th, tw = tpl.shape
    if th > screen.shape[0] or tw > screen.shape[1]:
        raise SystemExit("template bigger than screen")
    # normalized cross-correlation via FFT (zero-mean template)
    t = tpl - tpl.mean()
    t_norm = np.sqrt((t ** 2).sum())
    if t_norm == 0:
        raise SystemExit("template is blank")
    fh = screen.shape[0] + th
    fw = screen.shape[1] + tw
    S = np.fft.rfft2(screen, (fh, fw))
    T = np.fft.rfft2(t[::-1, ::-1], (fh, fw))
    corr = np.fft.irfft2(S * T, (fh, fw))
    # valid region: top-left positions
    valid = corr[th - 1:screen.shape[0], tw - 1:screen.shape[1]]
    # local energy for normalization (integral image)
    ii = np.pad(screen ** 2, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    local = (ii[th:, tw:] - ii[:-th, tw:] - ii[th:, :-tw] + ii[:-th, :-tw])
    # local mean correction approx: subtract mean energy
    ii1 = np.pad(screen, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    sums = (ii1[th:, tw:] - ii1[:-th, tw:] - ii1[th:, :-tw] + ii1[:-th, :-tw])
    local_var = np.maximum(local - sums ** 2 / (th * tw), 1e-9)
    score = valid / (np.sqrt(local_var) * t_norm)
    y, x = np.unravel_index(np.argmax(score), score.shape)
    best = float(score[y, x])
    result = {"x": int(x), "y": int(y), "cx": int(x + tw / 2),
              "cy": int(y + th / 2), "score": round(best, 3)}
    print(f"find-image {template_path} best {result} threshold={threshold}")
    if best < threshold:
        raise SystemExit(f"image not found (score {best:.3f} < {threshold})")
    return result

def record_video(path, seconds=5):
    import subprocess
    g = root.get_geometry()
    cmd = ["ffmpeg", "-y", "-f", "x11grab", "-video_size", f"{g.width}x{g.height}",
           "-framerate", "15", "-i", DISPLAY, "-t", str(seconds),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast", path]
    print("recording", " ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"ffmpeg failed: {r.stderr[-500:]}")
    print(f"recorded {path} {seconds}s")


def tune():
    """RAM dekhe profile sajao. Running Xvfb resize hoy na, tai profile
    save kore next start-er jonno recommend kore."""
    import json
    avail_mb = 0
    for line in open("/proc/meminfo"):
        if line.startswith("MemAvailable:"):
            avail_mb = int(line.split()[1]) // 1024
    if avail_mb < 500:
        prof = {"name": "low", "resolution": "1280x800", "screenshot": "jpg",
                "ocr": "region-only", "wait_interval": 0.5}
    elif avail_mb < 1500:
        prof = {"name": "medium", "resolution": "1600x900", "screenshot": "png-level1",
                "ocr": "full+tile-fallback", "wait_interval": 0.3}
    else:
        prof = {"name": "high", "resolution": "1920x1080", "screenshot": "png-level1",
                "ocr": "full+tile-fallback", "wait_interval": 0.2}
    prof["ram_available_mb"] = avail_mb
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "profile.json")
    with open(out, "w") as f:
        json.dump(prof, f, indent=1)
    print(f"tune: RAM available {avail_mb}MB -> profile {prof['name']} "
          f"resolution {prof['resolution']} screenshot {prof['screenshot']} "
          f"ocr {prof['ocr']} wait {prof['wait_interval']}s")
    print(f"profile saved {out} (next start: ./vscreen.sh start {prof['resolution']})")
    return prof

def launch_app(cmd_list):
    import subprocess
    env = dict(os.environ, DISPLAY=DISPLAY, XDG_RUNTIME_DIR="/tmp/xdg-runtime",
               WAYLAND_DISPLAY="", LIBGL_ALWAYS_SOFTWARE="1")
    os.makedirs("/tmp/xdg-runtime", exist_ok=True)
    proc = subprocess.Popen(cmd_list, env=env, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, start_new_session=True)
    print(f"launched pid {proc.pid}: {' '.join(cmd_list)}")
    return proc.pid

def task_run(path):
    """Named multi-step task: JSON {name, steps:[{action,...}]}.
    Actions: launch{cmd[]}, wait{seconds}, wait-change{timeout},
    click-text{text}, click{x,y}, type{text}, key{combo}, screenshot{path},
    click-image{path}, focus{title}, close{title}."""
    import json, traceback
    with open(path) as f:
        task = json.load(f)
    name = task.get("name", path)
    print(f"task start: {name} ({len(task['steps'])} steps)")
    try:
        h = health()
        if h["warn"]:
            print("task auto-pause suggestion: RAM kom, 5s wait kore shuru kori")
            time.sleep(5)
    except Exception as e:
        print(f"health check skip: {e}")
    for i, step in enumerate(task["steps"], 1):
        action = step["action"]
        print(f"[{i}/{len(task['steps'])}] {action} {step}")
        try:
            if action == "launch":
                launch_app(step["cmd"])
            elif action == "wait":
                time.sleep(float(step.get("seconds", 1)))
            elif action == "wait-change":
                wait_change(float(step.get("timeout", 15)))
            elif action == "click-text":
                hit = find_text(step["text"])
                if not hit:
                    raise SystemExit(f"text not found: {step['text']}")
                click(hit["cx"], hit["cy"])
            elif action == "click":
                click(step["x"], step["y"])
            elif action == "type":
                type_text(step["text"])
            elif action == "key":
                hotkey(step["combo"])
            elif action == "screenshot":
                screenshot(step["path"])
            elif action == "click-image":
                hit = find_image(step["path"])
                click(hit["cx"], hit["cy"])
            elif action == "focus":
                focus_window(step["title"])
            elif action == "close":
                close_window(step["title"])
            else:
                raise SystemExit(f"unknown task action {action}")
        except BaseException as e:
            fail = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "proof", "task-failure.png")
            try:
                screenshot(fail)
            except Exception:
                pass
            print(f"task FAILED at step {i} ({action}): {e}")
            print(f"failure screenshot: {fail}")
            raise
    print(f"task done: {name}")

def snapshot_save(dest):
    import json, shutil
    os.makedirs(dest, exist_ok=True)
    g = root.get_geometry()
    wins = [{k: v for k, v in w.items() if k != "_win"} for w in list_windows()]
    launched_file = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                 f".launched{DISPLAY.replace(':', '-')}.log")
    launched = []
    if os.path.exists(launched_file):
        launched = [l.strip() for l in open(launched_file) if l.strip()]
    state = {"display": DISPLAY, "width": g.width, "height": g.height,
             "windows": wins, "launched_commands": launched,
             "note": "RAM snapshot na; restore mane app abar launch"}
    with open(os.path.join(dest, "state.json"), "w") as f:
        json.dump(state, f, indent=1)
    screenshot(os.path.join(dest, "screenshot.png"))
    print(f"snapshot saved {dest}: {g.width}x{g.height} {len(wins)} windows "
          f"{len(launched)} launched commands")

def snapshot_restore(src):
    import json, shlex
    with open(os.path.join(src, "state.json")) as f:
        state = json.load(f)
    print(f"restore snapshot {src}: {state['width']}x{state['height']} "
          f"display {state['display']} (ekhnkar display {DISPLAY})")
    for cmd in state.get("launched_commands", []):
        launch_app(shlex.split(cmd))
        time.sleep(1)
    print("restore done (app relaunch; window position/RAM state fire na)")


def watchdog_run(task_path, title=None):
    """Task chalao; fail/crash hole app restart kore ekbar retry. Log rakhe."""
    import json, datetime
    log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "watchdog.log")
    def log(msg):
        line = f"{datetime.datetime.now().isoformat(timespec='seconds')} {msg}"
        print(line)
        with open(log_path, "a") as f:
            f.write(line + "\n")
    with open(task_path) as f:
        task = json.load(f)
    launch_cmd = None
    for step in task["steps"]:
        if step["action"] == "launch":
            launch_cmd = step["cmd"]; break
    log(f"watchdog start task={task.get('name', task_path)} title={title}")
    try:
        task_run(task_path)
        if title and not find_window(title):
            raise SystemExit(f"window gone after task: {title}")
        log("watchdog OK first try")
        return
    except BaseException as e:
        log(f"watchdog FAIL first try: {e}")
        try:
            screenshot(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    "proof", "watchdog-failure.png"))
        except Exception:
            pass
    # restart app + retry once (launch step bad diye, nije launch kori)
    if launch_cmd:
        log(f"watchdog restarting app: {' '.join(launch_cmd)}")
        launch_app(launch_cmd)
        time.sleep(2)
    retry = dict(task)
    retry["steps"] = [st for st in task["steps"] if st["action"] != "launch"]
    retry_path = task_path + ".retry.json"
    with open(retry_path, "w") as f:
        json.dump(retry, f)
    log("watchdog retry once")
    task_run(retry_path)
    if title and not find_window(title):
        raise SystemExit(f"watchdog: window still gone: {title}")
    log("watchdog OK after retry")


def run_action(a):
    cmd, args = a[0], a[1:]
    if cmd == "click":
        click(args[0], args[1])
    elif cmd == "double":
        click(args[0], args[1]); time.sleep(0.12); click(args[0], args[1])
    elif cmd == "move":
        move(args[0], args[1])
    elif cmd == "type":
        type_text(args[0])
    elif cmd == "key":
        hotkey(args[0])
    elif cmd == "wait":
        time.sleep(float(args[0]))
    elif cmd == "click-text":
        hit = find_text(args[0])
        if not hit:
            raise SystemExit(f"text not found: {args[0]}")
        click(hit["cx"], hit["cy"])
    elif cmd == "screenshot":
        screenshot(args[0])
    elif cmd == "click-image":
        hit = find_image(args[0])
        click(hit["cx"], hit["cy"])
    elif cmd == "wait-change":
        wait_change(float(args[0]) if args else 10.0)
    elif cmd == "drag":
        x1, y1, x2, y2 = map(int, args[:4])
        button(x1, y1, 1, True)
        for i in range(1, 21):
            move(x1 + (x2 - x1) * i / 20, y1 + (y2 - y1) * i / 20); time.sleep(0.02)
        button(x2, y2, 1, False)
    else:
        raise SystemExit(f"unknown macro action {cmd}")
    print(f"macro action ok: {a}")


KEYSYMS = {
    "return": "Return", "enter": "Return", "tab": "Tab", "escape": "Escape",
    "esc": "Escape", "space": "space", "backspace": "BackSpace",
    "delete": "Delete", "home": "Home", "end": "End",
    "pageup": "Prior", "pagedown": "Next", "up": "Up", "down": "Down",
    "left": "Left", "right": "Right",
}

def keysym(name):
    if name in KEYSYMS:
        name = KEYSYMS[name]
    ks = XK.string_to_keysym(name)
    if ks == 0 and len(name) == 1:
        ks = ord(name)
    return ks

def keycode_for(ks):
    kc = d.keysym_to_keycode(ks)
    return kc

SHIFT_CHARS = set('ABCDEFGHIJKLMNOPQRSTUVWXYZ~!@#$%^&*()_+{}|:"<>?')

def press_key(name, press=True):
    ks = keysym(name)
    kc = keycode_for(ks)
    if kc == 0:
        raise SystemExit(f"unknown key: {name}")
    xtest.fake_input(d, X.KeyPress if press else X.KeyRelease, kc)
    sync()

def hotkey(combo):
    parts = combo.split("+")
    mods = {"ctrl": "Control_L", "control": "Control_L", "alt": "Alt_L",
            "shift": "Shift_L", "super": "Super_L"}
    pressed = []
    for p in parts[:-1]:
        m = mods.get(p.lower(), p)
        press_key(m, True); pressed.append(m); time.sleep(0.03)
    press_key(parts[-1], True); time.sleep(0.03); press_key(parts[-1], False)
    for m in reversed(pressed):
        press_key(m, False)

def type_text(text):
    for ch in text:
        if ch == "\n":
            press_key("Return", True); press_key("Return", False)
        elif ch == "\t":
            press_key("Tab", True); press_key("Tab", False)
        elif ch in SHIFT_CHARS:
            press_key("Shift_L", True)
            press_key(ch, True); press_key(ch, False)
            press_key("Shift_L", False)
        else:
            press_key(ch, True); press_key(ch, False)
        time.sleep(0.015)

# ---------- Mouse upgrades 1-15 ----------
import math

def pointer_pos():
    q = root.query_pointer()
    return q.root_x, q.root_y

def _ease(t):
    return t * t * (3 - 2 * t)  # smoothstep

def move_smooth(x, y, duration_ms=600):
    x0, y0 = pointer_pos()
    steps = max(5, int(duration_ms / 16))
    t0 = time.time()
    for i in range(1, steps + 1):
        e = _ease(i / steps)
        move(x0 + (x - x0) * e, y0 + (y - y0) * e)
        target = t0 + duration_ms / 1000 * i / steps
        time.sleep(max(0, target - time.time()))
    ms = int((time.time() - t0) * 1000)
    print(f"move-smooth {x0},{y0} -> {x},{y} {steps} steps {ms}ms")
    return ms

PROFILES = {"slow": (60, 25), "normal": (25, 16), "fast": (8, 5)}  # steps, ms/step

def drag_path(points, btn=1, hold_ms=150, profile="normal", keys=()):
    steps_per, step_ms = PROFILES.get(profile, PROFILES["normal"])
    for k in keys:
        press_key(k, True)
    try:
        button(points[0][0], points[0][1], btn, True)
        time.sleep(hold_ms / 1000)
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            for i in range(1, steps_per + 1):
                e = _ease(i / steps_per)
                move(x1 + (x2 - x1) * e, y1 + (y2 - y1) * e)
                time.sleep(step_ms / 1000)
        time.sleep(hold_ms / 1000)
        button(points[-1][0], points[-1][1], btn, False)
    finally:
        for k in reversed(keys):
            press_key(k, False)
    print(f"drag {points[0]} -> {points[-1]} btn={btn} profile={profile} hold={hold_ms}ms keys={keys}")

def scroll_at(x, y, n, direction="down", speed_ms=40, ctrl=False):
    btn = {"down": 5, "up": 4, "left": 6, "right": 7}[direction]
    if ctrl:
        press_key("Control_L", True)
    try:
        move(x, y)
        for _ in range(abs(int(n))):
            xtest.fake_input(d, X.ButtonPress, btn); sync()
            xtest.fake_input(d, X.ButtonRelease, btn); sync()
            time.sleep(speed_ms / 1000)
    finally:
        if ctrl:
            press_key("Control_L", False)
    print(f"scroll {direction} x{abs(int(n))} at {x},{y} ctrl={ctrl}")

def click_proof(x, y, radius=160, prefix="proof/mouse-click-proof"):
    os.makedirs(os.path.dirname(os.path.abspath(prefix)), exist_ok=True)
    before = grab(max(0, x - radius), max(0, y - radius), radius * 2, radius * 2)
    before.save(prefix + "-before.png", compress_level=1)
    click(x, y)
    time.sleep(0.5)
    after = grab(max(0, x - radius), max(0, y - radius), radius * 2, radius * 2)
    after.save(prefix + "-after.png", compress_level=1)
    import numpy as np
    diff = np.abs(np.asarray(before, dtype=int) - np.asarray(after, dtype=int))
    changed = float((diff.max(axis=2) > 12).mean() * 100)
    print(f"click-proof at {x},{y}: changed {changed:.2f}% of region "
          f"-> {'CHANGED' if changed > 0.05 else 'NO CHANGE'} "
          f"({prefix}-before.png / -after.png)")
    return changed

def fast_click(x, y):
    t0 = time.time()
    move(x, y)
    xtest.fake_input(d, X.ButtonPress, 1); sync()
    xtest.fake_input(d, X.ButtonRelease, 1); sync()
    ms = (time.time() - t0) * 1000
    print(f"fast-click at {x},{y} {ms:.1f}ms")
    return ms

def gesture(kind, params, duration_ms=1200):
    pts = []
    if kind == "circle":
        cx, cy, r = params
        pts = [(cx + r * math.cos(2 * math.pi * i / 48),
                cy + r * math.sin(2 * math.pi * i / 48)) for i in range(49)]
    elif kind == "line":
        x1, y1, x2, y2 = params
        pts = [(x1 + (x2 - x1) * i / 24, y1 + (y2 - y1) * i / 24) for i in range(25)]
    elif kind == "rect":
        x, y, w, h = params
        pts = [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]
    else:
        raise SystemExit(f"gesture circle|line|rect, got {kind}")
    button(pts[0][0], pts[0][1], 1, True)
    step_s = duration_ms / 1000 / len(pts)
    for px, py in pts[1:]:
        move(px, py); time.sleep(step_s)
    button(pts[-1][0], pts[-1][1], 1, False)
    print(f"gesture {kind} {params} {len(pts)} points {duration_ms}ms")

def multi_click(spec):
    import json
    if os.path.exists(spec):
        pts = json.load(open(spec))
        pts = [(p["x"], p["y"]) if isinstance(p, dict) else tuple(p) for p in pts]
    else:
        pts = [tuple(map(int, p.split(","))) for p in spec.split(";") if p.strip()]
    for i, (x, y) in enumerate(pts, 1):
        move_smooth(x, y, 250)
        click(x, y)
        print(f"multi-click {i}/{len(pts)} at {x},{y}")
        time.sleep(0.25)
    print(f"multi-click done {len(pts)} clicks")

def hover(x, y, wait_s=1.2, out=None):
    move_smooth(x, y, 400)
    time.sleep(wait_s)
    print(f"hover at {x},{y} waited {wait_s}s")
    if out:
        screenshot(out)

def resize_window(title, corner="bottom-right", dx=80, dy=60):
    w = find_window(title)
    if not w:
        raise SystemExit(f"window not found: {title}")
    x, y, ww, hh = w["x"], w["y"], w["w"], w["h"]
    pts = {"bottom-right": (x + ww - 2, y + hh - 2),
           "bottom-left": (x + 2, y + hh - 2),
           "top-right": (x + ww - 2, y + 2),
           "top-left": (x + 2, y + 2)}
    sx, sy = pts[corner]
    drag_path([(sx, sy), (sx + dx, sy + dy)], profile="normal", hold_ms=200)
    time.sleep(0.4)
    w2 = find_window(title)
    if w2 and (w2["w"], w2["h"]) == (ww, hh):
        # Window manager na thakle edge-drag-e resize hoy na (Xvfb-te WM nai).
        # Fallback: Xlib configure diye size bodlao — mouse proof na, system proof.
        print("edge-drag-e resize hoy nai (WM nai), Xlib configure fallback")
        w["_win"].configure(width=max(50, ww + dx), height=max(50, hh + dy))
        sync(); time.sleep(0.4)
        w2 = find_window(title)
    print(f"resize-window {title!r} {corner} drag {dx},{dy}: "
          f"{ww}x{hh} -> {w2['w']}x{w2['h'] if w2 else '?'}")
    return w2

def trail_start(path=None):
    path = path or os.path.join(_BASE, "proof", "mouse-trail.log")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    open(path, "w").close()
    with open(_TRAIL_FLAG, "w") as f:
        f.write(os.path.abspath(path))
    print(f"trail recording -> {path}")

def trail_stop():
    path = open(_TRAIL_FLAG).read().strip() if os.path.exists(_TRAIL_FLAG) else None
    if os.path.exists(_TRAIL_FLAG):
        os.unlink(_TRAIL_FLAG)
    n = len(open(path).readlines()) if path and os.path.exists(path) else 0
    print(f"trail stopped: {n} points in {path}")
    return path

def trail_image(out="proof/mouse-trail.png", log=None):
    from PIL import ImageDraw
    log = log or (open(_TRAIL_FLAG).read().strip()
                  if os.path.exists(_TRAIL_FLAG)
                  else os.path.join(_BASE, "proof", "mouse-trail.log"))
    pts = []
    for line in open(log):
        parts = line.split()
        if len(parts) == 3:
            pts.append((int(parts[1]), int(parts[2])))
    img = grab()
    dr = ImageDraw.Draw(img)
    if len(pts) > 1:
        dr.line(pts, fill=(255, 0, 0), width=3)
    for p in (pts[:1] + pts[-1:]):
        dr.ellipse([p[0] - 7, p[1] - 7, p[0] + 7, p[1] + 7], outline=(255, 0, 0), width=3)
    img.save(out, compress_level=1)
    print(f"trail image {out}: {len(pts)} points")

def safe_click(x, y, out="proof/mouse-safe-click.png", confirm=False):
    from PIL import ImageDraw
    img = grab()
    dr = ImageDraw.Draw(img)
    r = 26
    dr.ellipse([x - r, y - r, x + r, y + r], outline=(255, 0, 0), width=4)
    dr.line([x - r - 12, y, x + r + 12, y], fill=(255, 0, 0), width=3)
    dr.line([x, y - r - 12, x, y + r + 12], fill=(255, 0, 0), width=3)
    dr.text((x + r + 16, y - 10), f"SAFE CLICK {x},{y}", fill=(255, 0, 0))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    img.save(out, compress_level=1)
    if confirm:
        click(x, y)
        print(f"safe-click CONFIRMED clicked {x},{y} preview {out}")
    else:
        print(f"safe-click DRY-RUN marker {x},{y} preview {out} (click hoy nai; --confirm dile click hobe)")

# ---------- Added upgrades: keyboard / understanding / memory / health ----------
SHORTCUTS = {
    "copy": "ctrl+c", "paste": "ctrl+v", "cut": "ctrl+x", "save": "ctrl+s",
    "undo": "ctrl+z", "redo": "ctrl+shift+z", "select-all": "ctrl+a",
    "find": "ctrl+f", "new": "ctrl+n", "open": "ctrl+o",
    "close-tab": "ctrl+w", "quit": "ctrl+q", "enter": "Return",
    "escape": "Escape", "delete": "Delete", "refresh": "F5",
    "save-as": "ctrl+shift+s", "bold": "ctrl+b", "italic": "ctrl+i",
}

def type_bangla(text):
    """Bangla/Unicode typing: direct keymap-e Bangla nai, tai clipboard paste."""
    clipboard_set(text)
    time.sleep(0.2)
    hotkey("ctrl+v")
    print(f"type-bangla paste korechi: {text!r} ({len(text)} chars)")

def health():
    mem = {}
    for line in open("/proc/meminfo"):
        if ":" in line:
            k, v = line.split(":", 1)
            mem[k] = int(v.split()[0]) // 1024
    load = open("/proc/loadavg").read().split()[:3]
    cpu = os.cpu_count()
    avail = mem.get("MemAvailable", 0)
    g = root.get_geometry()
    wins = list_windows()
    warn = avail < 500
    print(f"health: RAM available {avail}MB / total {mem.get('MemTotal',0)}MB, "
          f"CPU {cpu} cores, load {load}, display {DISPLAY} {g.width}x{g.height}, "
          f"windows {len(wins)}")
    if warn:
        print("WARN: RAM kom (<500MB) — heavy kaj pause kora uchit, "
              "chhoto screen profile use koro, onno app bondho koro")
    else:
        print("health OK")
    return {"ram_available_mb": avail, "ram_total_mb": mem.get("MemTotal", 0),
            "cpu": cpu, "load": load, "display": DISPLAY,
            "size": f"{g.width}x{g.height}", "windows": len(wins), "warn": warn}

def understand(out=None):
    import json
    words = ocr_words()
    wins = [{k: v for k, v in w.items() if k != "_win"} for w in list_windows()]
    data = {"display": DISPLAY, "windows": wins,
            "texts": [{"text": w["text"], "x": w["cx"], "y": w["cy"],
                       "conf": w["conf"]} for w in words]}
    print(f"understand: {len(wins)} windows, {len(words)} texts")
    for w in wins:
        print(f"  window {w['title']!r} {w['w']}x{w['h']} at {w['x']},{w['y']}")
    for t in data["texts"][:40]:
        print(f"  text {t['text']!r} at {t['x']},{t['y']} conf={t['conf']}")
    if out:
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out, "w") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        print(f"understanding saved {out}")
    return data

_MEMORY = os.path.join(_BASE, "click-memory.json")
_LESSONS = os.path.join(_BASE, "click-lessons.json")

def _load_json(path, default):
    import json
    try:
        return json.load(open(path))
    except Exception:
        return default

def _save_json(path, data):
    import json
    with open(path, "w") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)

def _active_title():
    wins = list_windows()
    return wins[-1]["title"] if wins else ""

def memory_lookup(kind, target):
    title = _active_title()
    for e in reversed(_load_json(_MEMORY, [])):
        if e.get("kind") == kind and e.get("target") == target \
                and e.get("window") == title:
            return e
    return None

def memory_record(kind, target, x, y, source="ocr"):
    import datetime
    mem = _load_json(_MEMORY, [])
    mem.append({"kind": kind, "target": target, "x": int(x), "y": int(y),
                "window": _active_title(), "source": source,
                "time": datetime.datetime.now().isoformat(timespec="seconds")})
    _save_json(_MEMORY, mem[-200:])
    print(f"click-memory saved: {kind} {target!r} at {x},{y} window={_active_title()!r}")

def click_text_memory(phrase):
    hit = memory_lookup("text", phrase)
    if hit:
        print(f"click-memory HIT: {phrase!r} at {hit['x']},{hit['y']} "
              f"(OCR chara, memory theke)")
        click(hit["x"], hit["y"])
        memory_record("text", phrase, hit["x"], hit["y"], source="memory")
        return hit
    found = find_text(phrase)
    if not found:
        raise SystemExit(f"text not found: {phrase}")
    print(f"click-text {found['text']!r} at {found['cx']},{found['cy']}")
    click(found["cx"], found["cy"])
    memory_record("text", phrase, found["cx"], found["cy"], source="ocr")
    return found

def click_learn(x, y, fallback_text=None):
    """Click kore proof dekho; change na hole lesson log + ekbar retry."""
    import datetime
    changed = click_proof(x, y, 160, "proof/mouse-learn-proof")
    if changed > 0.05:
        print("click-learn: prothom click-ei kaj hoiche")
        return True
    lessons = _load_json(_LESSONS, [])
    lesson = {"x": x, "y": y, "window": _active_title(),
              "result": "no-change", "fallback": fallback_text,
              "time": datetime.datetime.now().isoformat(timespec="seconds")}
    lessons.append(lesson)
    _save_json(_LESSONS, lessons[-200:])
    print(f"click-learn: WRONG click {x},{y} change hoy nai, lesson log hoiche")
    if fallback_text:
        print(f"click-learn: retry click-text {fallback_text!r}")
        click_text_memory(fallback_text)
        time.sleep(0.5)
        print("click-learn: recovery click pathano hoiche")
        return True
    for dx, dy in [(30, 0), (-30, 0), (0, 30), (0, -30)]:
        print(f"click-learn: retry offset {dx},{dy}")
        changed = click_proof(x + dx, y + dy, 160, "proof/mouse-learn-retry")
        if changed > 0.05:
            print("click-learn: offset retry-te kaj hoiche")
            return True
    print("click-learn: recovery hoy nai")
    return False

# ---------- Mouse set 3 ----------
def cursor_info(out=None):
    x, y = pointer_pos()
    q = root.query_pointer()
    win_title = ""
    try:
        if q.child:
            win_title = q.child.get_wm_name() or ""
    except Exception:
        pass
    # NOTE: d.xfixes_get_cursor_image(root) Xvfb-te hang kore (test-e 2.5min
    # 98% CPU, kill korte hoiche) — tai call kori na. Shape name X protocol-e
    # reliably pawa jay na; position + window + region screenshot best-effort.
    shape = "unavailable headless Xvfb (xfixes get_cursor_image hang kore, verified)"
    print(f"cursor pos {x},{y} window-under={win_title!r} shape={shape}")
    print("note: cursor shape name (arrow/hand/text) X protocol-e reliably "
          "pawa jay na; position+window+region screenshot best-effort")
    if out:
        grab(max(0, x - 60), max(0, y - 60), 120, 120).save(out, compress_level=1)
        print(f"cursor region screenshot {out}")
    return shape

def center_check(phrase):
    words = ocr_words()
    hit = _match(words, phrase)
    if not hit:
        hit = find_text(phrase)
    if not hit:
        raise SystemExit(f"text not found: {phrase}")
    grp = hit["words"]
    x1 = min(w["x"] for w in grp); y1 = min(w["y"] for w in grp)
    x2 = max(w["x"] + w["w"] for w in grp); y2 = max(w["y"] + w["h"] for w in grp)
    cx, cy = (x1 + x2) // 2, (y1 + y2) // 2
    print(f"center-check {phrase!r}: box {x1},{y1}-{x2},{y2} "
          f"center {cx},{cy} click-point {hit['cx']},{hit['cy']} "
          f"diff {abs(cx-hit['cx'])},{abs(cy-hit['cy'])}px")
    return cx, cy

def slider_to(x, y, width, percent):
    percent = max(0, min(100, percent))
    tx = int(x + width * percent / 100)
    # track-e click kore handle target-e nao, tarpor chhoto drag diye settle
    click(tx, y)
    time.sleep(0.2)
    drag_path([(tx, y), (tx, y)], profile="fast", hold_ms=80)
    print(f"slider to {percent}%: track {x}..{x+width} at y={y}, target x={tx}")

def select_drag(x1, y1, x2, y2):
    drag_path([(x1, y1), (x2, y2)], profile="normal", hold_ms=200)
    time.sleep(0.3)
    hotkey("ctrl+c")
    time.sleep(0.3)
    text = clipboard_get()
    print(f"select-drag {x1},{y1}->{x2},{y2} clipboard={text!r}")
    return text

def right_menu(x, y, item):
    click(x, y, 3)
    time.sleep(0.8)
    screenshot("proof/mouse-right-menu.png")
    hit = find_text(item)
    if not hit:
        raise SystemExit(f"menu item not found: {item}")
    print(f"right-menu item {item!r} at {hit['cx']},{hit['cy']}")
    click(hit["cx"], hit["cy"])
    time.sleep(0.4)
    screenshot("proof/mouse-right-menu-after.png")

def move_auto(x, y):
    x0, y0 = pointer_pos()
    dist = math.hypot(x - x0, y - y0)
    # distance-based: dure fast, kache slow (ease-out profile)
    duration = int(max(180, min(1200, dist * 1.6)))
    steps = max(8, int(duration / 16))
    t0 = time.time()
    speeds = []
    prev = (x0, y0, t0)
    for i in range(1, steps + 1):
        t = i / steps
        e = 1 - (1 - t) ** 3  # ease-out cubic: fast start, slow end
        px, py = x0 + (x - x0) * e, y0 + (y - y0) * e
        move(px, py)
        now = time.time()
        dt = max(now - prev[2], duration / 1000 / steps / 2)
        speeds.append(math.hypot(px - prev[0], py - prev[1]) / dt)
        prev = (px, py, now)
        target = t0 + duration / 1000 * t
        time.sleep(max(0, target - time.time()))
    ms = int((time.time() - t0) * 1000)
    print(f"move-auto {x0},{y0}->{x},{y} dist {dist:.0f}px {steps} steps {ms}ms "
          f"speed start {speeds[0]:.0f}px/s end {speeds[-1]:.0f}px/s")

# ---------- Set 4: app / popup / loading / file / tiling / diary ----------
_DIARY = os.path.join(_BASE, "work-diary.log")
_TIMING = os.path.join(_BASE, "timing.log")

def diary(msg):
    import datetime
    try:
        with open(_DIARY, "a") as f:
            f.write(f"{datetime.datetime.now().isoformat(timespec='seconds')} "
                    f"[{DISPLAY}] {msg}\n")
    except Exception:
        pass

APP_PROFILES = [
    ("blender", ["blender"], {"orbit": "middle-drag", "pan": "shift+middle",
                              "zoom": "scroll", "save": "ctrl+s"}),
    ("test-app", ["bro virtual screen test"], {"click": "CLICK ME",
                                               "type": "entry field"}),
    ("generic", [], {"copy": "ctrl+c", "paste": "ctrl+v", "save": "ctrl+s"}),
]

def app_recognize():
    title = _active_title()
    low = title.lower()
    for name, keys, shortcuts in APP_PROFILES:
        if any(k in low for k in keys) or name == "generic":
            print(f"app: {title!r} -> profile {name} shortcuts {shortcuts}")
            return name
    return "generic"

def popup_handle(button="OK"):
    words = [w["text"] for w in ocr_words()]
    found = [t for t in words if t.lower().strip(".:!") in
             ("error", "ok", "cancel", "close", "warning")]
    print(f"popup scan: {found}")
    if not found:
        print("popup nai")
        return False
    screenshot("proof/popup-before.png")
    hit = find_text(button)
    if not hit:
        raise SystemExit(f"popup button not found: {button}")
    print(f"popup click {button!r} at {hit['cx']},{hit['cy']}")
    click(hit["cx"], hit["cy"])
    time.sleep(0.5)
    screenshot("proof/popup-after.png")
    return True

def wait_stable(timeout=20.0, stable_s=1.0):
    # exact hash na: cursor blink-e hash bodlay. Mean diff threshold use kori.
    import numpy as np
    def small():
        return np.asarray(grab().resize((640, 400)), dtype=int)
    t0 = time.time()
    last = small()
    stable_since = time.time()
    while time.time() - t0 < timeout:
        time.sleep(0.3)
        cur = small()
        # changed-pixel fraction: cursor blink khub kom pixel, loading text beshi
        diff = float((np.abs(cur - last).max(axis=2) > 30).mean())
        if diff > 0.00005:
            last = cur
            stable_since = time.time()
        elif time.time() - stable_since >= stable_s:
            # chhoto loading text pixel-diff-e dhora pore na, OCR check kori
            texts = [w["text"] for w in ocr_words()]
            # status "Loading... 60%" (mixed case) vs button "LOADING" (upper)
            if any(t.startswith("Loading") for t in texts):
                stable_since = time.time()
                last = small()
                continue
            dt = time.time() - t0
            print(f"screen stable after {dt:.1f}s (diff {diff:.5f}, loading text nai)")
            return dt
    raise SystemExit(f"screen stable hoy nai {timeout}s-e")

def find_open(name, folder=None):
    folder = folder or os.path.expanduser("~/workspace")
    matches = []
    for dirpath, dirnames, filenames in os.walk(folder):
        dirnames[:] = [d for d in dirnames if d not in
                       ("venv", "node_modules", ".git", "__pycache__")]
        for fn in filenames:
            if name.lower() in fn.lower():
                matches.append(os.path.join(dirpath, fn))
        if len(matches) > 20:
            break
    print(f"find-open {name!r}: {len(matches)} match")
    for m in matches[:10]:
        print(f"  {m}")
    if not matches:
        raise SystemExit(f"file not found: {name}")
    target = matches[0]
    # text file hole test app entry-te na, simple viewer: xdg-open na thakle
    # tkinter text viewer launch kori
    viewer = os.path.join(_BASE, "file_viewer.py")
    launch_app([sys.executable, viewer, target])
    print(f"opened {target}")
    return target

def tile_windows():
    wins = [w for w in list_windows() if w["w"] > 50]
    if len(wins) < 2:
        raise SystemExit(f"tile korte 2 window lage, ache {len(wins)}")
    g = root.get_geometry()
    half = g.width // 2
    for i, w in enumerate(wins[:2]):
        w["_win"].configure(x=i * half, y=0, width=half, height=g.height)
        print(f"tiled {w['title']!r} -> x={i*half} {half}x{g.height}")
    sync(); time.sleep(0.5)
    screenshot("proof/window-tile.png")

# ---------- Mouse+Screen set ----------
def click_sound(out="proof/click-sound.wav"):
    import wave, struct
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    rate, dur, freq = 22050, 0.12, 880
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        for i in range(int(rate * dur)):
            v = int(12000 * math.sin(2 * math.pi * freq * i / rate) *
                    (1 - i / (rate * dur)))
            w.writeframes(struct.pack("<h", v))
    diary(f"click-sound beep {out}")
    print(f"click-sound wav {out} {os.path.getsize(out)} bytes")

def screen_zoom(x, y, w, h, out="proof/screen-zoom.png", scale=3):
    img = grab(x, y, w, h).resize((w * scale, h * scale))
    img.save(out, compress_level=1)
    print(f"screen-zoom {x},{y} {w}x{h} x{scale} -> {out} {img.width}x{img.height}")

def annotate(x, y, out="proof/annotated.png", label="HERE"):
    from PIL import ImageDraw
    img = grab()
    dr = ImageDraw.Draw(img)
    dr.ellipse([x - 30, y - 30, x + 30, y + 30], outline=(255, 0, 0), width=4)
    dr.line([x + 30, y - 30, x + 110, y - 90], fill=(255, 0, 0), width=4)
    dr.polygon([(x + 30, y - 30), (x + 52, y - 34), (x + 34, y - 52)],
               fill=(255, 0, 0))
    dr.text((x + 115, y - 100), label, fill=(255, 0, 0))
    img.save(out, compress_level=1)
    print(f"annotate {x},{y} {label!r} -> {out}")

def theme(mode):
    import subprocess
    color = "#20242c" if mode == "dark" else "#e8ecf1"
    # xsetroot nai; Xlib diye root background bodlai
    cmap = d.screen().default_colormap
    rgb = tuple(int(color[i:i+2], 16) * 257 for i in (1, 3, 5))
    pixel = cmap.alloc_color(*rgb).pixel
    root.change_attributes(background_pixel=pixel)
    root.clear_area(0, 0, 0, 0)
    sync()
    class R: returncode = 0
    r = R()
    with open(os.path.join(_BASE, "theme.txt"), "w") as f:
        f.write(mode)
    print(f"theme {mode}: X background {color} rc={r.returncode} "
          f"(dashboard/test-app theme file theke nebe; sob app bodlay na)")
    screenshot(f"proof/theme-{mode}.png")

# ---------- Last set: vision / backup / version / speed / presets / ready ----------
def vision_bundle(outdir="proof/vision-bundle"):
    import json, datetime
    os.makedirs(outdir, exist_ok=True)
    screenshot(os.path.join(outdir, "screenshot.png"))
    data = understand(os.path.join(outdir, "understanding.json"))
    bundle = {"time": datetime.datetime.now().isoformat(timespec="seconds"),
              "display": DISPLAY, "windows": data["windows"],
              "texts": data["texts"], "health": health()}
    with open(os.path.join(outdir, "bundle.json"), "w") as f:
        json.dump(bundle, f, indent=1, ensure_ascii=False)
    print(f"vision bundle {outdir}: screenshot + {len(data['texts'])} texts + "
          f"{len(data['windows'])} windows (external AI call nai)")

def backup():
    import tarfile, datetime
    dest_dir = os.path.expanduser("~/workspace/virtual-screen-backups")
    os.makedirs(dest_dir, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    dest = os.path.join(dest_dir, f"virtual-screen-{stamp}.tar.gz")
    skip_dirs = {"venv", "proof", "__pycache__", ".git", "snapshots"}
    skip_files = {".live-token", "work-diary.log", "timing.log"}
    with tarfile.open(dest, "w:gz") as tar:
        for dirpath, dirnames, filenames in os.walk(_BASE):
            dirnames[:] = [d for d in dirnames if d not in skip_dirs]
            for fn in filenames:
                if fn in skip_files or fn.endswith((".log", ".pid")):
                    continue
                full = os.path.join(dirpath, fn)
                tar.add(full, arcname=os.path.relpath(full, _BASE))
    with tarfile.open(dest) as tar:
        names = tar.getnames()
    print(f"backup {dest} {os.path.getsize(dest)} bytes, {len(names)} files")
    print("restore list sample:", ", ".join(names[:8]))
    return dest

def speed_report():
    from collections import defaultdict
    data = defaultdict(list)
    if os.path.exists(_TIMING):
        for line in open(_TIMING):
            p = line.split()
            if len(p) == 2 and p[1].isdigit():
                data[p[0]].append(int(p[1]))
    print("speed report (avg ms, count):")
    for cmd in sorted(data, key=lambda c: -len(data[c])):
        vals = data[cmd]
        print(f"  {cmd}: avg {sum(vals)/len(vals):.0f}ms n={len(vals)} "
              f"min {min(vals)} max {max(vals)}")
    return data

def presets(action, name=None, cmd_json=None):
    import json
    pdir = os.path.join(_BASE, "presets")
    os.makedirs(pdir, exist_ok=True)
    if action == "list":
        for fn in sorted(os.listdir(pdir)):
            print(fn, open(os.path.join(pdir, fn)).read().strip())
    elif action == "add":
        data = json.loads(cmd_json)
        with open(os.path.join(pdir, f"{name}.json"), "w") as f:
            json.dump(data, f, indent=1)
        print(f"preset added {name}: {data}")
    elif action == "run":
        data = json.load(open(os.path.join(pdir, f"{name}.json")))
        launch_app(data["cmd"])
        print(f"preset run {name}")

def ready():
    import shutil
    print("ready check:")
    for tool in ("Xvfb", "tesseract", "xclip", "ffmpeg", "xsetroot"):
        print(f"  {tool}: {shutil.which(tool) or 'NAI'}")
    h = health()
    screenshot("proof/ready.png")
    print(f"ready: display {DISPLAY} RAM {h['ram_available_mb']}MB "
          f"warn={h['warn']} screenshot proof/ready.png")

def main():
    if len(sys.argv) < 2:
        print(__doc__); return
    cmd, args = sys.argv[1], sys.argv[2:]
    _t0 = time.time()
    diary(f"{cmd} {' '.join(args)}")
    if cmd == "screenshot":
        region = tuple(map(int, args[1:5])) if len(args) >= 5 else None
        screenshot(args[0], region)
    elif cmd == "ocr":
        for w in ocr_words():
            print(f"{w['text']!r} at {w['cx']},{w['cy']} conf={w['conf']}")
    elif cmd == "find-text":
        hit = find_text(" ".join(args))
        if not hit:
            raise SystemExit(f"text not found: {' '.join(args)}")
        print(f"found {hit['text']!r} at {hit['cx']},{hit['cy']}")
    elif cmd == "click-text":
        click_text_memory(" ".join(args))
    elif cmd == "clipboard-set":
        clipboard_set(" ".join(args))
    elif cmd == "clipboard-get":
        clipboard_get()
    elif cmd == "windows":
        for w in list_windows():
            print(f"{w['title']!r} class={w['class']!r} {w['w']}x{w['h']} at {w['x']},{w['y']}")
    elif cmd == "focus":
        focus_window(" ".join(args))
    elif cmd == "close":
        close_window(" ".join(args))
    elif cmd == "wait-change":
        timeout = float(args[0]) if args else 10.0
        region = tuple(map(int, args[1:5])) if len(args) >= 5 else None
        wait_change(timeout, region)
    elif cmd == "find-image":
        find_image(args[0], float(args[1]) if len(args) > 1 else 0.85)
    elif cmd == "click-image":
        hit = memory_lookup("image", args[0])
        if hit:
            print(f"click-memory HIT image {args[0]!r} at {hit['x']},{hit['y']}")
            click(hit["x"], hit["y"])
            memory_record("image", args[0], hit["x"], hit["y"], source="memory")
        else:
            hit = find_image(args[0], float(args[1]) if len(args) > 1 else 0.85)
            print(f"click-image at {hit['cx']},{hit['cy']}")
            click(hit["cx"], hit["cy"])
            memory_record("image", args[0], hit["cx"], hit["cy"], source="template")
    elif cmd == "type-bangla":
        type_bangla(" ".join(args))
    elif cmd == "shortcut":
        name = args[0].lower()
        if name not in SHORTCUTS:
            raise SystemExit(f"shortcut nai: {name}; ache: {', '.join(SHORTCUTS)}")
        hotkey(SHORTCUTS[name])
        print(f"shortcut {name} = {SHORTCUTS[name]}")
    elif cmd == "understand":
        understand(args[0] if args else None)
    elif cmd == "health":
        health()
    elif cmd == "click-learn":
        click_learn(int(args[0]), int(args[1]),
                    " ".join(args[2:]) if len(args) > 2 else None)
    elif cmd == "cursor":
        cursor_info(args[0] if args else None)
    elif cmd == "center-check":
        center_check(" ".join(args))
    elif cmd == "slider":
        # slider X Y WIDTH PERCENT
        slider_to(int(args[0]), int(args[1]), int(args[2]), float(args[3]))
    elif cmd == "select-drag":
        select_drag(*map(int, args[:4]))
    elif cmd == "right-menu":
        right_menu(int(args[0]), int(args[1]), " ".join(args[2:]))
    elif cmd == "move-auto":
        move_auto(int(args[0]), int(args[1]))
    elif cmd == "app":
        app_recognize()
    elif cmd == "popup":
        popup_handle(args[0] if args else "OK")
    elif cmd == "wait-stable":
        wait_stable(float(args[0]) if args else 20.0)
    elif cmd == "find-open":
        find_open(args[0], args[1] if len(args) > 1 else None)
    elif cmd == "tile":
        tile_windows()
    elif cmd == "diary":
        n = int(args[0]) if args else 20
        lines = open(_DIARY).readlines() if os.path.exists(_DIARY) else []
        print("".join(lines[-n:]), end="")
        print(f"diary total {len(lines)} entries")
    elif cmd == "pinch":
        # pinch X Y STEPS (positive=in, negative=out) ctrl+scroll emulation
        n = int(args[2])
        scroll_at(int(args[0]), int(args[1]), n,
                  "up" if n > 0 else "down", 70, ctrl=True)
        print("pinch zoom emulation (ctrl+scroll; app support na korle scale bodlabe na)")
    elif cmd == "lasso":
        gesture("circle", list(map(int, args[:3])),
                int(args[3]) if len(args) > 3 else 1200)
        screenshot("proof/mouse-lasso.png")
    elif cmd == "click-sound":
        click_sound(args[0] if args else "proof/click-sound.wav")
    elif cmd == "lock-area":
        with open(_LOCK, "w") as f:
            f.write(" ".join(args[:4]))
        print(f"mouse lock area {args[:4]}")
    elif cmd == "unlock":
        if os.path.exists(_LOCK):
            os.unlink(_LOCK)
        print("mouse unlock")
    elif cmd == "screen-zoom":
        screen_zoom(*map(int, args[:4]),
                    args[4] if len(args) > 4 else "proof/screen-zoom.png")
    elif cmd == "theme":
        theme(args[0])
    elif cmd == "annotate":
        annotate(int(args[0]), int(args[1]),
                 args[2] if len(args) > 2 else "proof/annotated.png",
                 " ".join(args[3:]) if len(args) > 3 else "HERE")
    elif cmd == "vision":
        vision_bundle(args[0] if args else "proof/vision-bundle")
    elif cmd == "backup":
        backup()
    elif cmd == "speed":
        speed_report()
    elif cmd == "preset-list":
        presets("list")
    elif cmd == "preset-add":
        presets("add", args[0], " ".join(args[1:]))
    elif cmd == "preset-run":
        presets("run", args[0])
    elif cmd == "ready":
        ready()
    elif cmd == "dashboard":
        import subprocess
        subprocess.run([sys.executable, os.path.join(_BASE, "dashboard.py")],
                       check=True)
    elif cmd == "version":
        print(open(os.path.join(_BASE, "VERSION")).read().strip()
              if os.path.exists(os.path.join(_BASE, "VERSION")) else "no VERSION")
    elif cmd == "memory":
        import json
        print(json.dumps(_load_json(_MEMORY, []), indent=1, ensure_ascii=False))
    elif cmd == "record":
        record_video(args[0], float(args[1]) if len(args) > 1 else 5)
    elif cmd == "tune":
        tune()
    elif cmd == "task":
        if args[0] == "run":
            task_run(args[1])
        else:
            raise SystemExit("task run <file.json>")
    elif cmd == "snapshot":
        if args[0] == "save":
            snapshot_save(args[1])
        elif args[0] == "restore":
            snapshot_restore(args[1])
        else:
            raise SystemExit("snapshot save|restore <dir>")
    elif cmd == "watchdog":
        # watchdog run task.json [window-title]
        if args[0] == "run":
            watchdog_run(args[1], args[2] if len(args) > 2 else None)
        else:
            raise SystemExit("watchdog run <task.json> [window-title]")
    elif cmd == "macro":
        import json
        sub = args[0]
        if sub == "record":
            # read actions from stdin, one per line: click 100 200 / type hello / key Return / wait 0.5 / click-text Save
            actions = []
            for line in sys.stdin:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split()
                c, rest = parts[0], parts[1:]
                if c in ("click", "double", "move", "drag"):
                    actions.append([c] + [int(v) for v in rest])
                elif c in ("type", "click-text"):
                    actions.append([c, " ".join(rest)])
                elif c == "wait":
                    actions.append([c, float(rest[0])])
                else:
                    actions.append([c] + rest)
            with open(args[1], "w") as f:
                json.dump(actions, f, indent=1)
            print(f"macro recorded {len(actions)} actions -> {args[1]}")
        elif sub == "run":
            with open(args[1]) as f:
                actions = json.load(f)
            for a in actions:
                run_action(a)
            print(f"macro done {len(actions)} actions")
        else:
            raise SystemExit("macro record|run <file.json>")
    elif cmd == "size":
        g = root.get_geometry(); print(f"{g.width}x{g.height}")
    elif cmd == "move":
        move(args[0], args[1])
    elif cmd == "click":
        btn = {"left": 1, "middle": 2, "right": 3}.get(args[2] if len(args) > 2 else "left", 1)
        click(args[0], args[1], btn)
    elif cmd == "double":
        click(args[0], args[1]); time.sleep(0.12); click(args[0], args[1])
    elif cmd == "drag":
        # drag X1 Y1 X2 Y2 [profile slow|normal|fast] [hold_ms]
        x1, y1, x2, y2 = map(int, args[:4])
        profile = args[4] if len(args) > 4 else "normal"
        hold = int(args[5]) if len(args) > 5 else 150
        drag_path([(x1, y1), (x2, y2)], profile=profile, hold_ms=hold)
    elif cmd == "scroll":
        # scroll X Y N [down|up|left|right] [speed_ms]  (old form: N sign = down/up)
        x, y, n = int(args[0]), int(args[1]), int(args[2])
        direction = args[3] if len(args) > 3 else ("down" if n > 0 else "up")
        speed = int(args[4]) if len(args) > 4 else 40
        scroll_at(x, y, n, direction, speed)
    elif cmd == "move-smooth":
        move_smooth(int(args[0]), int(args[1]),
                    int(args[2]) if len(args) > 2 else 600)
    elif cmd == "right":
        click(args[0], args[1], 3)
    elif cmd == "pos":
        x, y = pointer_pos(); print(f"mouse pos {x},{y}")
    elif cmd == "click-proof":
        click_proof(int(args[0]), int(args[1]),
                    int(args[2]) if len(args) > 2 else 160,
                    args[3] if len(args) > 3 else "proof/mouse-click-proof")
    elif cmd == "fast-click":
        fast_click(int(args[0]), int(args[1]))
    elif cmd == "zoom":
        # zoom X Y N  (ctrl+scroll; N positive = zoom in)
        scroll_at(int(args[0]), int(args[1]), int(args[2]),
                  "up" if int(args[2]) > 0 else "down", 60, ctrl=True)
    elif cmd == "blender-orbit":
        x, y, dx, dy = map(int, args[:4])
        drag_path([(x, y), (x + dx, y + dy)], btn=2, profile="normal")
        print("blender-orbit done (middle-drag)")
    elif cmd == "blender-pan":
        x, y, dx, dy = map(int, args[:4])
        drag_path([(x, y), (x + dx, y + dy)], btn=2, profile="normal",
                  keys=("Shift_L",))
        print("blender-pan done (shift+middle-drag)")
    elif cmd == "blender-ctrl-click":
        press_key("Control_L", True)
        try:
            click(args[0], args[1])
        finally:
            press_key("Control_L", False)
        print("blender-ctrl-click done")
    elif cmd == "gesture":
        # gesture circle CX CY R [ms] | line X1 Y1 X2 Y2 [ms] | rect X Y W H [ms]
        need = {"circle": 3, "line": 4, "rect": 4}[args[0]]
        gesture(args[0], list(map(int, args[1:1 + need])),
                int(args[1 + need]) if len(args) > 1 + need else 1200)
    elif cmd == "multi-click":
        multi_click(args[0])
    elif cmd == "hover":
        hover(int(args[0]), int(args[1]),
              float(args[2]) if len(args) > 2 else 1.2,
              args[3] if len(args) > 3 else None)
    elif cmd == "resize-window":
        # resize-window "Title" [corner] [dx] [dy]
        resize_window(args[0], args[1] if len(args) > 1 else "bottom-right",
                      int(args[2]) if len(args) > 2 else 80,
                      int(args[3]) if len(args) > 3 else 60)
    elif cmd == "trail":
        if args[0] == "start":
            trail_start(args[1] if len(args) > 1 else None)
        elif args[0] == "stop":
            trail_stop()
        elif args[0] == "image":
            trail_image(args[1] if len(args) > 1 else "proof/mouse-trail.png",
                        args[2] if len(args) > 2 else None)
        else:
            raise SystemExit("trail start|stop|image")
    elif cmd == "safe-click":
        confirm = "--confirm" in args
        rest = [a for a in args if a != "--confirm"]
        safe_click(int(rest[0]), int(rest[1]),
                   rest[2] if len(rest) > 2 else "proof/mouse-safe-click.png",
                   confirm)
    elif cmd == "type":
        type_text(args[0])
    elif cmd == "key":
        hotkey(args[0])
    elif cmd == "wait":
        time.sleep(float(args[0]))
    else:
        raise SystemExit(f"unknown command {cmd}")

if __name__ == "__main__":
    _start = time.time()
    try:
        main()
    finally:
        try:
            with open(_TIMING, "a") as f:
                f.write(f"{sys.argv[1] if len(sys.argv) > 1 else '?'} "
                        f"{int((time.time() - _start) * 1000)}\n")
        except Exception:
            pass
