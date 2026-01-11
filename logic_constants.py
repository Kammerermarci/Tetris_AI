"""Pure constants for the learning-friendly Tetris environment.

This module intentionally avoids importing pygame so it can be used in headless training.
It mirrors the values and game definitions used by the original pygame project.
"""

# Screen/layout (used only for rendering)
WIDTH, HEIGHT = 700, 800
PLAY_AREA_WIDTH = 350
PLAY_AREA_HEIGHT = 700
WORK_TRANSFORM_X = WIDTH / 2 - PLAY_AREA_WIDTH / 2
WORK_TRANSFORM_Y = HEIGHT - 50 - PLAY_AREA_HEIGHT
BLOCK_DIM = PLAY_AREA_WIDTH / 10

NEXT_TETROMINOES_X0 = 609
NEXT_TETROMINOES_Y0 = 130

HELD_CENTER_X = 91
HELD_CENTER_Y = 150

LEVEL_CENTER_X = 616
LEVEL_CENTER_Y = 632

# Board dimensions (core logic)
BOARD_W = 10
BOARD_H = 20

# Asset paths (renderer will try to load these)
ASSET_BG = "Assets/bg.png"
ASSET_MUSIC = "Assets/Tetris.mp3"  # optional, not used by default in learning project

# Tetromino definitions (identical to original)
TETROMINOES = {
    'T': [(0, 0), (-1, 0), (1, 0), (0, -1)],
    'O': [(0, 0), (0, -1), (1, 0), (1, -1)],
    'J': [(0, 0), (-1, 0), (-1, -1), (1, 0)],
    'L': [(0, 0), (1, 0), (1, -1), (-1, 0)],
    'I': [(0, 0), (-1, 0), (1, 0), (2, 0)],
    'S': [(0, 0), (-1, 0), (0, -1), (1, -1)],
    'Z': [(0, 0), (1, 0), (0, -1), (-1, -1)]
}

PIVOT_POINTS = {
    'T': [[0, 0]],
    'O': [[0.5, -0.5]],
    'J': [[0, 0]],
    'L': [[0, 0]],
    'I': [[0.5, 0.5]],
    'S': [[0, 0]],
    'Z': [[0, 0]]
}

COLORS = {
    'T': (165, 63, 155),
    'O': (179, 154, 51),
    'J': (82, 57, 206),
    'L': (180, 100, 50),
    'I': (49, 178, 131),
    'S': (130, 178, 49),
    'Z': (180, 51, 58)
}

# Scoring table (Guideline base line-clear points; multiplied by level)
LINE_CLEAR_POINTS = {1: 100, 2: 300, 3: 500, 4: 800}

# Timing constants (mirrors original)
FPS = 60
KEY_DELAY_MS = 250
KEY_INTERVAL_MS = 15
