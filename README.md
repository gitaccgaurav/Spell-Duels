# Spell Duel

Cast spells by drawing shapes in the air. Your webcam tracks your hand, and you
duel skeleton monsters in a 3D temple.

![Gameplay: drawing, monster attack, lightning, fire, water and black hole](screenshots.jpg)

*Screenshots were captured with a simulated hand, so the webcam box is blank.*

## Spells

| Draw | Spell | Effect | Cooldown |
|---|---|---|---|
| Circle | Shield | Blocks one attack (lasts 4 s) | 5 s |
| W or M | Lightning | 20 damage | 2 s |
| Triangle | Fire | 20 damage, then 18 burn damage | 6 s |
| Infinity (∞) | Water | Heals 30, deals 12 damage | 10 s |
| Spiral (2+ loops) | Black Hole | 60 damage, stuns the monster | 20 s |

Defeat all four monsters to win: Bone Servant, Grave Stalker, Crypt Warlord and The Lich.

## Requirements

- A Mac with Apple Silicon (M1 or newer)
- Python 3.12 (the system Python 3.9 cannot install Panda3D)
- A webcam

## Setup

```bash
# 1. Get the code
git clone https://github.com/<your-username>/spell_duel.git
cd spell_duel

# 2. Create a virtual environment
brew install python@3.12
/opt/homebrew/bin/python3.12 -m venv spell
source spell/bin/activate

# 3. Install the libraries
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

# 4. Download Google's hand tracking model
curl -L -o hand_landmarker.task https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/latest/hand_landmarker.task

# 5. Play
python spell_game.py
```

Allow camera access when macOS asks. Sounds are generated on launch.

Next time, you only need `source spell/bin/activate` and `python spell_game.py`.

## How to play

1. Show your hand to the camera.
2. **Pinch** thumb and index finger to start drawing.
3. Draw a shape, then **release** to cast.
4. To fix a mistake, trace back along your line to erase it.

| Key | Action |
|---|---|
| `7` `8` `9` | Easy, Normal, Hard (restarts) |
| `R` | Restart |
| `M` | Mute |
| `B` | Glow on or off (try this if it lags) |
| `1` to `5` | Cast without drawing (for testing) |
| `Esc` or `Q` | Quit |

## How it works

```
Webcam -> MediaPipe hand landmarks -> pinch detection and smoothing (pen.py)
       -> shape recognition (recognizer.py) -> game rules (rules.py)
       -> 3D graphics, effects and sound (Panda3D)
```

The recognizer resamples each drawing to 64 points, scales and centres it, and
compares it with saved template shapes. Turning-angle checks separate shapes
that look alike. Hand tracking uses a pretrained model; no model is trained in
this project.

| File | Purpose |
|---|---|
| `spell_game.py` | Main program and on-screen display |
| `tracker.py` | Camera and hand tracking in a background thread |
| `pen.py` | Smoothing, pinch detection, erasing |
| `recognizer.py` | Shape templates and matching |
| `rules.py` | Health, damage, cooldowns, difficulty |
| `world.py` | Temple, wizard and monsters |
| `spell_fx.py`, `shaders.py` | Spell animations |
| `magic.py`, `trail.py` | Spell circles, particles, drawing trail |
| `sounds.py` | Generates all sounds |

## Test results

With 200 computer-generated drawings per shape, all five spell shapes were
recognized every time. Straight lines were rejected, and 2 of 200 random
scribbles were read as infinity. Real hand drawings will be less accurate.

## Troubleshooting

| Problem | Fix |
|---|---|
| `No module named ...` | Run `source spell/bin/activate`, then reinstall the requirements |
| `No matching distribution found for panda3d` | Recreate the environment with Python 3.12 |
| Cannot open camera | System Settings > Privacy & Security > Camera > enable Terminal, then reopen it |
| Model file missing | Repeat setup step 4 in the project folder |
| Poor tracking | Light your face and hand from the front, and keep your hand fully in view |

## Known limits

- A square is recognized as a circle.
- Very tall, narrow W shapes may be partly erased.
- This is a student prototype.

## Credits

- 3D models: [KayKit](https://github.com/KayKit-Game-Assets) by Kay Lousberg (CC0)
- Hand tracking: [MediaPipe](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker)
- 3D engine: [Panda3D](https://www.panda3d.org/)
