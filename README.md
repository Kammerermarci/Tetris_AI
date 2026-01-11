# Tetris Learning Project (Side-effect-free + Optional Renderer)

This folder is a *separate* project from your existing `tetris pygame` game.

Goals:

- Preserve the same gameplay rules and Tetromino logic you currently use.
- Remove **sound** (no mixer dependencies, no audio side-effects).
- Provide a **learning-friendly** API (`reset()`, `step()`) for AI/RL.
- Keep a **pygame renderer** (with the same background image layout) so you can watch agents play.

## Files

- `env.py` — `TetrisEnv` with `reset/step/render`.
- `tetromino_logic.py` — copy of your Tetromino logic, with sound calls removed.
- `logic_constants.py` — pure constants (no pygame, no window, no sounds).
- `agents.py` — simple agents (Random + a strong heuristic baseline).
- `watch_ai.py` — visual runner to watch an agent play.

## Requirements

- Python 3.10+
- numpy
- pygame (only required for rendering)

Your `Assets/bg.png` should exist at the same relative path as in your current game.

## Watch an agent play

From this folder:

```bash
python watch_ai.py --agent heuristic --seed 0
```

Try random:

```bash
python watch_ai.py --agent random --seed 0 --sleep 0.02
```

## Use in training (headless)

```python
from env import TetrisEnv, Actions

env = TetrisEnv(seed=0, render_mode=None)
obs = env.reset()

done = False
while not done:
    action = Actions.HARD_DROP
    obs, reward, done, info = env.step(action)
```

Notes:
- `render_mode=None` avoids initializing pygame entirely.
- `step(action)` returns reward as `score_delta` (difference in score since last step).
