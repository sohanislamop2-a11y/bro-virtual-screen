# Bro Virtual Screen 🖥️

Virtual screen mane computer-er vitore ekta nakol screen (1280x800), jeta Bro screenshot diye dekhte pare, mouse-keyboard diye chalate pare. Eta sudhu ei machine-er virtual display (:99) — tomar phone ba asol computer na, tai safe.

## Ki ki ache
- `vscreen.sh` — session start/stop/status, app launch, screenshot, control
- `vscreen.py` — mouse/keyboard/screenshot CLI (Python Xlib)
- `venv/` — python-xlib + pillow
- `test_app.py` — test window
- `proof/` — proof screenshot (before/after click, Blender GUI)

## Commands
```bash
cd ~/workspace/virtual-screen
./vscreen.sh start                                  # screen chalu
./vscreen.sh status
./vscreen.sh launch ~/workspace/blender/blender-4.5.14-linux-x64/blender -p 0 0 1280 800
./vscreen.sh shot proof/shot.png                    # screenshot
./vscreen.sh ctl click 640 400                      # mouse click
./vscreen.sh ctl double 640 400
./vscreen.sh ctl click 640 400 right
./vscreen.sh ctl drag 100 100 500 400
./vscreen.sh ctl scroll 640 400 5                   # niche scroll
./vscreen.sh ctl type "Hello Sohan!"
./vscreen.sh ctl key ctrl+a
./vscreen.sh ctl key Return
./vscreen.sh stop                                   # screen bondho
```

## Proof (2026-12-13 test)
- Test app: button click-e "Click hoiche! Count: 2", keyboard-e "Sohan 3D Model!" type — proof/01-before.png, proof/02-after.png
- Blender 4.5.14 GUI virtual screen-e khuleche, Continue button-e mouse click kaj koreche — proof/03-blender.png, proof/04-blender-after-click.png
- Blender khulte XDG_RUNTIME_DIR + WAYLAND_DISPLAY khali + LIBGL_ALWAYS_SOFTWARE=1 lage (vscreen.sh launch-e set kora ache). Na hole Wayland crash kore.

## Limit — shotti kotha
- Slow: prottek click-er por screenshot dekhe next step, manush-er moto fast na. Chhoto button/menu khujte vul hote pare.
- RAM kom (7.8GB shared, majhe majhe matro ~300MB free): Blender GUI khulle machine slow hoy, boro scene/render-e atke jete pare. Ekbare ekta heavy kaj.
- GPU nai: OpenGL software rendering (llvmpipe), viewport slow, Eevee chole na (libEGL nai).
- Sculpting/realistic mukh: mouse chalano geleo haater feel nai, tai realistic likeness ekhono kothin. Photo theke AI 3D-i realistic-er best rasta.
- Code (bpy) diye model banano ekhono fast ar nirbhorjoggo; virtual screen holo GUI dorkar hole backup rasta.

## Upgrade 2026-12-13 (aro powerful)
- Boro screen: `./vscreen.sh start 1920x1080` (default 1280x800)
- Lekha dekhe click (OCR tesseract): `./vscreen.sh ctl click-text "CLICK ME"`, `ctl ocr`, `ctl find-text "File"`
  - Boro screen-e tile OCR fallback ache. Blender menu "File" click-text diye khuleche.
- Fast screenshot: PNG compress_level=1 (save 23ms -> 15ms), JPG quality80 (5ms), region: `ctl screenshot out.png X Y W H`
- Clipboard: `ctl clipboard-set "text"`, `ctl clipboard-get` (xclip), paste ctrl+v kaj koreche
- Macro: `printf 'click-text CLICK ME\ntype Hello\n' | ./vscreen.sh ctl macro record macro.json` tarpor `ctl macro run macro.json`
- Window: `ctl windows`, `ctl focus "title"`, `ctl close "title"`

## Next-level 6 (2026-12-13)
1. Live view (LOCAL only): `./vscreen.sh live 8765` -> http://127.0.0.1:8765/ screenshot refresh page.
   Phone theke dekhte hole tunnel/hosting + auth lagbe, user approval chara public kora hobe na.
2. Screen change wait: `ctl wait-change 15` — screen bodlalei fire ashe (test: 2.2s-e change dhoreche)
3. Icon/button khuje click: `ctl click-image proof/template-click-me.png` (numpy template match, score 1.0 test)
4. App preset: `./vscreen.sh preset blender|test` — browser/file manager ei VM-e nai, preset bolbe nai
5. Video record: `ctl record proof/out.mp4 5` (ffmpeg x11grab, 1920x1080 15fps H264 test proof/14-record-test.mp4)
6. Blender MCP combine: addon install kora `~/.config/blender/4.5/scripts/addons/blender_mcp.py`
   - GUI virtual screen-e Blender + `mcp_start.py` diye server 127.0.0.1:9876
   - `python3 mcp_client.py get_scene_info` / `execute_code "..."` round-trip test sofol (MCPTestCube banano)
   - Workflow: fast kaj bpy/MCP code diye, visual check virtual screen screenshot diye, GUI button lagle click-text

## Level-3 6 (2026-12-13)
1. Dual screen: `VSCREEN_DISPLAY=:100 ./vscreen.sh start 800x600` — alada screen, alada control (test proof/17)
2. Sound: `./vscreen.sh sound-start` (PulseAudio null sink vscreen), `./vscreen.sh sound-record out.wav 5`
   Test: 880Hz tone record, mean -28dB (proof/18-sound-test.wav)
3. Auto task: `ctl task run task-test.json` — JSON steps launch/wait/wait-change/click-text/type/screenshot,
   log + fail hole proof/task-failure.png. Magic AI planning na, sajano step thikmoto chalano.
4. Session snapshot: `ctl snapshot save snapshots/test-100`, `ctl snapshot restore snapshots/test-100`
   RAM snapshot na — app abar launch hoy, window position/state fire na.
5. Auto speed tune: `ctl tune` — RAM dekhe profile (low/medium/high) profile.json-e save,
   next start-er resolution suggest kore. Cholti screen resize hoy na.
6. Live view lock: token chara 401. Token file `virtual-screen/.live-token` (chmod 600).
   Page: http://127.0.0.1:8765/?token=<token> — token chat-e pathano hoy na.

## Level-4 (1,3,5 — 2,4,6 bad user-er kothay)
1. Phone control: live page-ei screenshot-e tap=click, type box, Enter/Esc button.
   `./vscreen.sh live 8765` -> http://127.0.0.1:8765/?token=<token>
   LIMIT: server local (127.0.0.1) only. Phone theke sorasori VM-e dhoka jabe na;
   safest rasta holo private tunnel (Tailscale type) ba auth-soho hosting — user approval
   chara public kora hobe na. Local test: curl click/type 200, token chara 401 (proof/21).
3. Auto error fix watchdog: `ctl watchdog run task.json "Window Title"`
   Task fail/app crash hole screenshot + log (watchdog.log), app restart, ekbar retry.
   Test: majh-task-e app kill -> restart -> retry sofol (proof/22).
5. Onno computer join: `remote.sh` + `remote.conf.example`
   `./remote.sh dry-run start 1280x800` command dekhay. Asol chalate lagbe onno
   Linux computer-er IP, SSH user, key, ar sekhane Xvfb+python+ei folder copy.
   Second machine nai bole dry-run test-i hoiche, asol connect test hoy nai.

## Mouse 1-15 + added sets (v1.1-v1.5, 2026-12-13)
- Smooth move `ctl move-smooth X Y MS`, drag profiles slow/normal/fast + hold,
  scroll up/down/left/right + speed, `zoom`/`pinch` ctrl+scroll, double/right,
  `pos`, `click-proof` before/after diff, Blender orbit/pan/ctrl-click
  (viewport proof proof/mouse-blender-orbit.png), `fast-click` ms measure,
  `gesture circle|line|rect`, `multi-click "x,y;x,y"`, `hover` tooltip,
  `resize-window` (WM nai bole edge-drag fail -> Xlib configure fallback,
  700x680->760x720 proof), `trail start|stop|image` (321 points),
  `safe-click` dry-run marker + `--confirm`.
- Keyboard: `type-bangla` clipboard paste (আমার নাম সোহান verified clipboard),
  `shortcut copy|paste|save|undo|select-all|...`.
- `understand out.json` OCR+windows, click memory (repeat OCR chara HIT),
  `click-learn` wrong click lesson + recovery, `parallel_screens.py` duita
  display alternating, `health` RAM/CPU warn + task auto-pause suggestion.
- Set 3: `cursor` best-effort (shape headless-e pawa jay na, xfixes hang
  verified), `center-check` diff 0px, `slider X Y W PCT`, `select-drag`
  copy verify, `right-menu X Y "Item"`, `move-auto` distance easing.
- Set 4: `app` profile, `popup OK`, `wait-stable` loading detection
  (conservative, cursor blink-e deri hote pare), `find-open name folder`,
  `tile` duita window, `diary N` work log + timing log.
- Mouse+screen: `lasso`, `click-sound` wav, `lock-area/unlock` clamp,
  `screen-zoom` crop upscale, `theme dark|light` X background,
  portrait `./vscreen.sh start 1080x1920`, `annotate` marker/arrow.
- Last set: `vision` bundle, `backup` tar.gz (token/venv/proof bad),
  `speed` report, `preset-list/add/run`, `ready`, `version`, CHANGELOG.md.
- Project: skill `~/workspace/custom-skills/virtual-screen/`, agent
  `virtual-screen-operator`, `test_system.sh` PASS=7, `dashboard` local HTML,
  GUIDE.md, git repo ready (push hoy nai — GitHub-e `bro-virtual-screen`
  empty repo baniye remote add + push korte hobe).
