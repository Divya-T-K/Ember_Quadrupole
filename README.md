# Ember Quadrupole

A 2D physics puzzle built with HTML5 Canvas and vanilla JavaScript. You play a blacksmith's apprentice who pulls levers to alternate a four-pole (quadrupole) magnetic field between **Configuration A** and **Configuration B**, keeping a drifting ion centred as it travels through a winding glass tube. Water rises every 10 seconds and floods the lower control levers.

- **Level 1, The First Focus:** a guided tutorial with one quadrupole node, one ion and no charcoal drafts.
- **Level 2, The Dying Ember:** two independent nodes, two ions, faster drift, moving charcoal drafts and 15% water surges.

## Run it

Open `index.html` in Chrome or Edge, either by double-clicking it or dragging it into the browser. The game is one self-contained file with no dependencies, no server and no internet access needed.

## Controls

| Action | Keyboard | Mouse |
|---|---|---|
| Move | A/D or ←/→ | – |
| Jump | W, ↑ or Space | – |
| Drop through a ledge | S or ↓ | – |
| Pull a lever (switch the field) | E, next to the lever | Click the lever when in reach |
| Inspect a quadrupole | – | Click it |
| Pause / resume | P or Esc | Pause button |
| Restart the level | R | Restart button |
| Mute | M | Mute button |
| Start / continue / retry | Enter | Buttons |
| Pick a level (title or level select) | 1 / 2 | Level cards |

## How the puzzle works

- Config A puts the + poles left and right. It focuses the ion on **vertical** tube sections.
- Config B puts the + poles top and bottom. It focuses the ion on **horizontal** tube sections.
- The wrong configuration pushes the ion into the tube wall. That costs 15 stability, and the ion restarts from the beginning of that section.
- Switching to the wrong configuration costs 5 stability. Each bend the ion rounds while focused restores 10. A charcoal draft hit costs 20.
- You lose when stability reaches 0, or when every lever for a node that still has an ion to deliver is under water.

## Folder contents

```
ember-quadrupole/
├── index.html        the complete game
├── README.md
├── screenshots/      captures from the automated test run
└── tests/            Playwright QA suite used to verify the game
    ├── suite.py      55 checks: states, controls, collisions, physics, water, drafts,
    │                 both levels completed by scripted runs, restart resets, frame-rate independence
    ├── sweep.py      how late each level tolerates a field switch
    ├── perf.py       render cost and responsive scaling
    └── prof.py       render vs simulation timing
```

## Running the tests (optional)

```bash
pip install playwright
python -m playwright install chromium
python tests/suite.py
```

To test with an installed Chrome or Edge instead, set `CHROME_PATH` to its executable before running the suite. The tests use the game's `window.EmberQuadrupoleQA` hook. You can delete that block at the end of the script in `index.html` for a release build; the game does not need it.

## Known limitations

- Testing was automated in headless Chrome on Linux only. The game was not hand-played on a GPU machine, not tested in Edge, and its sound was never listened to.
- There are no on-screen movement controls, so a keyboard is required. Tapping works for buttons and levers only.
- Progress is not saved between visits, and both levels are always unlocked.
- The physics is a simplified, linearised quadrupole field along the tube, not a full electromagnetic simulation.
