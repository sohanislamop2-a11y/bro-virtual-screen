# Virtual Screen Guide (Romanized Bengali)

Eta computer-er vitore ekta screen. Bro screenshot dekhe mouse/keyboard chalate pare.

## Shuru
```bash
cd ~/workspace/virtual-screen
./vscreen.sh start 1280x800
./vscreen.sh preset test
./vscreen.sh shot proof/shot.png
./vscreen.sh ctl click-text "CLICK ME"
./vscreen.sh stop
```

## Mouse
- `ctl move-smooth 640 400 600` — aste aste mouse jawa
- `ctl drag 100 100 400 300 slow 200` — tene newa
- `ctl scroll 640 400 3 down` / `ctl pinch 640 400 3` — scroll / zoom
- `ctl gesture circle 700 420 80` — gol dag aka
- `ctl safe-click 640 124` — click-er age dag diye check (dry-run)
- `ctl click-proof 640 124` — click-e kaj holo kina proof
- Blender: `ctl blender-orbit 500 400 220 90`, `blender-pan`, `zoom`

## Keyboard
- `ctl type "Hello"`, `ctl type-bangla "আমার নাম সোহান"`
- `ctl shortcut copy|paste|save|undo|select-all`

## Screen bujha
- `ctl understand proof/understanding.json` — lekha + window list
- `ctl app` — kon app, ki shortcut
- `ctl popup OK` — error popup bondho
- `ctl wait-stable 20` — loading ses howa porjonto wait
- `ctl health` — RAM/CPU check

## Mone rekho
- RAM kom: kaj ses hole `./vscreen.sh stop`
- Live view public na, password lock ache
- Cursor shape (arrow/hand) headless-e pora jay na
