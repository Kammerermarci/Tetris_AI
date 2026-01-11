from __future__ import annotations

import copy
import random
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np

from utils import add_lists
from logic_constants import (
    BOARD_H, BOARD_W,
    WIDTH, HEIGHT, PLAY_AREA_WIDTH, PLAY_AREA_HEIGHT,
    WORK_TRANSFORM_X, WORK_TRANSFORM_Y, BLOCK_DIM,
    NEXT_TETROMINOES_X0, NEXT_TETROMINOES_Y0,
    HELD_CENTER_X, HELD_CENTER_Y,
    LEVEL_CENTER_X, LEVEL_CENTER_Y,
    ASSET_BG,
    TETROMINOES, PIVOT_POINTS, COLORS,
    LINE_CLEAR_POINTS,
    FPS,
)
from tetromino_logic import Tetromino


# -----------------------------
# Helper functions (logic-only)
# -----------------------------

def calculate_delay(level: int) -> int:
    # identical to the original project
    return int((0.8 - ((level - 1) * 0.007)) ** (level - 1) * 1000)


def random_tetromino(rng: random.Random, last_tetromino: Tetromino) -> Tetromino:
    # identical to the original project
    tetromino_shapes = list(TETROMINOES.keys())
    last_tetromino_shape = last_tetromino.shape
    reroll_value = 8

    roll = rng.randint(1, reroll_value)

    if roll == reroll_value or tetromino_shapes[roll - 1] == last_tetromino_shape:
        roll = rng.randint(1, 7)

    return Tetromino(tetromino_shapes[roll - 1])


def check_finished_rows(placed_tetrominoes: List[List[List[int]]]) -> List[int]:
    # identical to the original project (including its row indexing behaviour)
    row_to_clear: List[int] = []
    for i in range(21):
        block_counter_in_row = 0
        for tetromino in placed_tetrominoes:
            for block in tetromino:
                if block[1] == i - 1:
                    block_counter_in_row += 1
            if block_counter_in_row == 10:
                row_to_clear.append(i - 1)
    return row_to_clear


def clear_and_shift_rows(
    placed_tetrominos: List[List[List[int]]],
    placed_tetromino_colors: List[Tuple[int, int, int]],
    rows_to_clear: List[int],
) -> Tuple[List[List[List[int]]], List[Tuple[int, int, int]]]:
    # identical to the original project, minus sounds
    for row in rows_to_clear:
        new_placed_tetrominos: List[List[List[int]]] = []
        new_placed_tetromino_colors: List[Tuple[int, int, int]] = []

        for i in range(len(placed_tetrominos)):
            new_tetromino = [
                [x, y + 1] if y < row else [x, y]
                for x, y in placed_tetrominos[i]
                if y != row
            ]
            if new_tetromino:
                new_placed_tetrominos.append(new_tetromino)
                new_placed_tetromino_colors.append(placed_tetromino_colors[i])

        placed_tetrominos = new_placed_tetrominos
        placed_tetromino_colors = new_placed_tetromino_colors

    return placed_tetrominos, placed_tetromino_colors


def compute_line_clear_score(
    lines_cleared_now: int,
    level_before_clear: int,
    combo_count: int,
    b2b_active: bool
) -> int:
    base = LINE_CLEAR_POINTS.get(lines_cleared_now, 0) * level_before_clear

    # Back-to-back multiplier only for a Tetris in this rule set (4 lines)
    if lines_cleared_now == 4 and b2b_active:
        base = int(base * 1.5)

    combo_pts = 0
    if combo_count >= 1:
        combo_pts = 50 * combo_count * level_before_clear

    return base + combo_pts


# -----------------------------
# Environment
# -----------------------------

class Actions:
    NOOP = 0
    LEFT = 1
    RIGHT = 2
    SOFT_DROP = 3
    ROTATE_CW = 4
    ROTATE_CCW = 5
    FLIP = 6
    HARD_DROP = 7
    HOLD = 8


@dataclass
class StepInfo:
    lines_cleared_now: int = 0
    locked: bool = False
    hard_drop_cells: int = 0
    soft_drop_cells: int = 0
    game_over: bool = False


class TetrisEnv:
    """Learning-friendly environment that mirrors the original pygame game's rules.

    - No sounds (logic is side-effect free).
    - Rendering is optional; images are supported (background).
    - Core rules and movement/rotation logic reuse the same Tetromino implementation.
    """

    def __init__(self, seed: Optional[int] = None, render_mode: Optional[str] = None):
        self.render_mode = render_mode  # None | "human" | "rgb_array"
        self._rng = random.Random(seed)

        # pygame objects are created lazily (only when rendering)
        self._pg = None
        self._window = None
        self._background = None
        self._font = None
        self._title_font = None
        self._menu_font = None
        self._clock = None

        self.reset(seed=seed)

    # -----------------------------
    # Copy / deepcopy support
    # -----------------------------
    def __getstate__(self):
        """
        Allow copy.deepcopy(self) without trying to copy pygame module/window/surfaces.
        Heuristic planning clones the env; rendering objects are irrelevant there.
        """
        state = self.__dict__.copy()

        # Drop all pygame/render state (unpickleable)
        for k in ("_pg", "_window", "_background", "_font", "_title_font", "_menu_font", "_clock"):
            if k in state:
                state[k] = None

        # Optional: ensure cloned env never tries to render
        # (safe even if you leave it unchanged)
        state["render_mode"] = None

        return state

    def __setstate__(self, state):
        self.__dict__.update(state)

    # -----------------------------
    # Public API
    # -----------------------------

    def reset(self, seed: Optional[int] = None) -> Dict[str, Any]:
        if seed is not None:
            self._rng = random.Random(seed)

        self.done = False

        self.level = 1
        self.lines_cleared = 0
        self.score = 0

        # These replicate the project's current scoring state logic
        self.combo = -1
        self.back_to_back = False

        self.gravity_delay_ms = calculate_delay(self.level)
        self._gravity_accum_ms = 0.0

        self.placed_tetrominos: List[List[List[int]]] = []
        self.placed_tetromino_colors: List[Tuple[int, int, int]] = []

        self.held_tetromino_shape: Union[int, str] = 10  # sentinel in original
        self.changed = False

        self.tetromino = Tetromino(self._rng.choice(list(TETROMINOES.keys())))

        self.next_tetrominoes: List[Tetromino] = []
        for _ in range(4):
            self.next_tetrominoes.append(random_tetromino(self._rng, self.tetromino))

        return self._get_observation()

    def step(self, action: int, dt_ms: Optional[float] = None) -> Tuple[Dict[str, Any], float, bool, Dict[str, Any]]:
        if self.done:
            return self._get_observation(), 0.0, True, {"warning": "step() called after done"}

        if dt_ms is None:
            dt_ms = 1000.0 / FPS

        prev_score = self.score
        info = StepInfo()

        # Apply agent action (single key-press equivalent)
        self._apply_action(action, info)

        # Apply gravity based on elapsed time
        self._apply_gravity(dt_ms, info)

        # Clear rows + score updates (mirrors original main loop's placement)
        self._post_step_line_clear_and_level(info)

        # done?
        if info.game_over:
            self.done = True

        reward = float(self.score - prev_score)
        obs = self._get_observation()
        return obs, reward, self.done, self._info_dict(info)

    def render(self) -> Optional[np.ndarray]:
        if self.render_mode is None:
            return None

        self._lazy_init_pygame()

        # Draw
        self._draw_grid()
        shadow = self._compute_shadow(self.tetromino, self.placed_tetrominos)
        self._draw_shadow_tetromino(shadow)
        self._draw_tetromino(self.tetromino, self.placed_tetrominos, self.placed_tetromino_colors)
        self._draw_next_tetrominoes(self.next_tetrominoes)
        self._draw_level(self.level)
        self._draw_score(self.score)
        if isinstance(self.held_tetromino_shape, str):
            self._draw_held_tetromino(self.held_tetromino_shape)

        if self.render_mode == "human":
            self._pg.display.update()
            self._clock.tick(FPS)
            return None

        # rgb_array
        frame = self._pg.surfarray.array3d(self._window).swapaxes(0, 1)
        return frame

    def close(self) -> None:
        if self._pg is not None:
            self._pg.quit()
        self._pg = None
        self._window = None

    # -----------------------------
    # Internal: action + gravity
    # -----------------------------

    def _trigger_game_over(self, info: StepInfo) -> None:
        info.game_over = True
        self.done = True

    def _advance_queue(self) -> None:
        self.next_tetrominoes.pop(0)
        self.next_tetrominoes.append(random_tetromino(self._rng, self.next_tetrominoes[-1]))

    def _place_tetromino(self) -> bool:
        # identical to the original project's place_tetromino() logic (minus sounds)
        self.placed_tetrominos.append([b[:] for b in self.tetromino.position])
        self.placed_tetromino_colors.append(self.tetromino.color)

        if any(y < 0 for _, y in self.tetromino.position):
            return True  # game over

        new_tetromino = self.next_tetrominoes[0]

        if new_tetromino.check_collision(new_tetromino.position, self.placed_tetrominos):
            self.tetromino = new_tetromino
            return True

        self.tetromino = new_tetromino
        return False

    def _apply_action(self, action: int, info: StepInfo) -> None:
        if action == Actions.NOOP:
            return

        if action == Actions.LEFT:
            self.tetromino.move("left", self.placed_tetrominos)
            return

        if action == Actions.RIGHT:
            self.tetromino.move("right", self.placed_tetrominos)
            return

        if action == Actions.SOFT_DROP:
            before = [b[:] for b in self.tetromino.position]
            self.tetromino.move("down", self.placed_tetrominos)
            if self.tetromino.position != before:
                self.score += 1
                info.soft_drop_cells += 1
            return

        if action == Actions.ROTATE_CW:
            self.tetromino.rotate(self.placed_tetrominos)
            return

        if action == Actions.ROTATE_CCW:
            for _ in range(3):
                self.tetromino.rotate(self.placed_tetrominos)
            return

        if action == Actions.FLIP:
            for _ in range(2):
                self.tetromino.rotate(self.placed_tetrominos)
            return

        if action == Actions.HARD_DROP:
            dropped = 0
            while True:
                before = [b[:] for b in self.tetromino.position]
                self.tetromino.move("down", self.placed_tetrominos)
                if self.tetromino.position == before:
                    break
                dropped += 1

            self.score += 2 * dropped
            info.hard_drop_cells = dropped

            # lock immediately (matches your SPACE logic)
            game_over = self._place_tetromino()
            info.locked = True
            if game_over:
                self._trigger_game_over(info)
                return

            self._advance_queue()
            self.changed = False
            return

        if action == Actions.HOLD:
            if self.changed:
                return

            if isinstance(self.held_tetromino_shape, str):
                buffer_shape = self.held_tetromino_shape
                self.held_tetromino_shape = self.tetromino.shape
                self.tetromino = Tetromino(buffer_shape)
            else:
                self.held_tetromino_shape = self.tetromino.shape
                self.tetromino = self.next_tetrominoes[0]
                self._advance_queue()

            if self.tetromino.check_collision(self.tetromino.position, self.placed_tetrominos):
                self._trigger_game_over(info)
                return

            self.changed = True
            return

        raise ValueError(f"Unknown action: {action}")

    def _apply_gravity(self, dt_ms: float, info: StepInfo) -> None:
        # Gravity behaves like the original timer event: move down once per delay.
        self._gravity_accum_ms += dt_ms

        while self._gravity_accum_ms >= self.gravity_delay_ms and not self.done:
            self._gravity_accum_ms -= self.gravity_delay_ms

            self.tetromino.move("down", self.placed_tetrominos)

            if self.tetromino.collision and self.tetromino.hard_collision:
                # lock
                game_over = self._place_tetromino()
                info.locked = True

                if game_over:
                    self._trigger_game_over(info)
                    return

                self._advance_queue()
                self.changed = False

    def _post_step_line_clear_and_level(self, info: StepInfo) -> None:
        # Mirrors original main loop location: runs every loop iteration.
        rows_to_clear = check_finished_rows(self.placed_tetrominos)
        cleared_now = len(rows_to_clear)
        info.lines_cleared_now = cleared_now

        self.lines_cleared += cleared_now
        if cleared_now > 0:
            self.placed_tetrominos, self.placed_tetromino_colors = clear_and_shift_rows(
                self.placed_tetrominos, self.placed_tetromino_colors, rows_to_clear
            )

        # scoring for line clears (mirrors your current scoring block placement)
        if cleared_now > 0:
            self.combo += 1
            self.score += compute_line_clear_score(cleared_now, self.level, self.combo, self.back_to_back)

            if cleared_now == 4:
                self.back_to_back = True
            elif cleared_now in (1, 2, 3):
                self.back_to_back = False
        else:
            # Note: this mirrors the current behaviour in your main loop.
            self.combo = -1

        if self.lines_cleared >= 10:
            self.level += 1
            self.lines_cleared -= 10
            self.gravity_delay_ms = calculate_delay(self.level)

    # -----------------------------
    # Observation
    # -----------------------------

    def _board_from_placed(self) -> np.ndarray:
        board = np.zeros((BOARD_H, BOARD_W), dtype=np.int8)
        for tet in self.placed_tetrominos:
            for x, y in tet:
                # snap possible float coords (e.g. 5.0) to integer grid indices
                ix = int(round(x))
                iy = int(round(y))
                if 0 <= iy < BOARD_H and 0 <= ix < BOARD_W:
                    board[iy, ix] = 1
        return board


    def _active_layer(self) -> np.ndarray:
        layer = np.zeros((BOARD_H, BOARD_W), dtype=np.int8)
        for x, y in self.tetromino.position:
            # snap possible float coords (e.g. 5.0) to integer grid indices
            ix = int(round(x))
            iy = int(round(y))
            if 0 <= iy < BOARD_H and 0 <= ix < BOARD_W:
                layer[iy, ix] = 1
        return layer


    def _get_observation(self) -> Dict[str, Any]:
        return {
            "board": self._board_from_placed(),
            "active": self._active_layer(),
            "active_shape": self.tetromino.shape,
            "hold_shape": self.held_tetromino_shape if isinstance(self.held_tetromino_shape, str) else None,
            "next_shapes": [t.shape for t in self.next_tetrominoes],
            "level": self.level,
            "score": self.score,
            "lines": self.lines_cleared,
            "combo": self.combo,
            "b2b": self.back_to_back,
        }

    def _info_dict(self, info: StepInfo) -> Dict[str, Any]:
        return {
            "lines_cleared_now": info.lines_cleared_now,
            "locked": info.locked,
            "hard_drop_cells": info.hard_drop_cells,
            "soft_drop_cells": info.soft_drop_cells,
            "game_over": info.game_over,
        }

    # -----------------------------
    # Rendering (pygame, images)
    # -----------------------------

    def _lazy_init_pygame(self) -> None:
        if self._pg is not None:
            return

        import pygame
        pygame.init()
        pygame.font.init()

        self._pg = pygame
        self._window = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption("Tetris (Learning)")
        self._background = pygame.transform.scale(pygame.image.load(ASSET_BG), (WIDTH, HEIGHT))

        self._font = pygame.font.SysFont("Dubai", 36)
        self._font.set_bold(True)

        self._title_font = pygame.font.Font(None, 96)
        self._menu_font = pygame.font.Font(None, 36)

        self._clock = pygame.time.Clock()

    def _draw_grid(self) -> None:
        self._window.blit(self._background, (0, 0))
        self._pg.draw.rect(self._window, (10, 10, 10), (WORK_TRANSFORM_X, WORK_TRANSFORM_Y, PLAY_AREA_WIDTH, PLAY_AREA_HEIGHT))

    def _draw_tetromino(self, tetromino: Tetromino, placed_tetrominos, placed_colors) -> None:
        for block in tetromino.position:
            x = WORK_TRANSFORM_X + block[0] * BLOCK_DIM
            y = WORK_TRANSFORM_Y + block[1] * BLOCK_DIM
            self._pg.draw.rect(self._window, tetromino.color, (x, y, BLOCK_DIM, BLOCK_DIM))

        for i in range(len(placed_tetrominos)):
            for block in placed_tetrominos[i]:
                x = WORK_TRANSFORM_X + block[0] * BLOCK_DIM
                y = WORK_TRANSFORM_Y + block[1] * BLOCK_DIM
                self._pg.draw.rect(self._window, placed_colors[i], (x, y, BLOCK_DIM, BLOCK_DIM))

        for i in range(11):
            self._pg.draw.line(self._window, (200, 200, 200),
                               [WORK_TRANSFORM_X + i * BLOCK_DIM, WORK_TRANSFORM_Y],
                               [WORK_TRANSFORM_X + i * BLOCK_DIM, WORK_TRANSFORM_Y + PLAY_AREA_HEIGHT], 1)
        for i in range(21):
            self._pg.draw.line(self._window, (200, 200, 200),
                               [WORK_TRANSFORM_X, WORK_TRANSFORM_Y + i * BLOCK_DIM],
                               [WORK_TRANSFORM_X + PLAY_AREA_WIDTH, WORK_TRANSFORM_Y + i * BLOCK_DIM], 1)

    def _draw_shadow_tetromino(self, shadow: Tetromino) -> None:
        for block in shadow.position:
            x = WORK_TRANSFORM_X + block[0] * BLOCK_DIM
            y = WORK_TRANSFORM_Y + block[1] * BLOCK_DIM
            temp_surface = self._pg.Surface((BLOCK_DIM, BLOCK_DIM), self._pg.SRCALPHA)
            temp_surface.fill((156, 156, 156, 90))
            self._window.blit(temp_surface, (x, y))

    def _draw_next_tetrominoes(self, next_tetrominoes: List[Tetromino]) -> None:
        for i, tetromino in enumerate(next_tetrominoes):
            x_offset = NEXT_TETROMINOES_X0 - ((tetromino.max_x - tetromino.min_x + 1) * BLOCK_DIM) / 2
            block_x_min = min(block[0] for block in tetromino.blocks)
            tetromino_blocks = add_lists([[-block_x_min, 0]], tetromino.blocks)

            for block in tetromino_blocks:
                x = x_offset + block[0] * BLOCK_DIM
                y = NEXT_TETROMINOES_Y0 + i * 3 * BLOCK_DIM + block[1] * BLOCK_DIM
                self._pg.draw.rect(self._window, tetromino.color, (x, y, BLOCK_DIM, BLOCK_DIM))

    def _draw_held_tetromino(self, held_shape: str) -> None:
        held = Tetromino(held_shape)
        x_offset = HELD_CENTER_X - ((held.max_x - held.min_x + 1) * BLOCK_DIM) / 2
        y_offset = HELD_CENTER_Y - ((held.max_y - held.min_y + 1) * BLOCK_DIM) / 2

        block_x_min = min(block[0] for block in held.blocks)
        block_y_min = min(block[1] for block in held.blocks)

        tetromino_to_show = add_lists([[-block_x_min, -block_y_min]], held.blocks)

        for block in tetromino_to_show:
            x = x_offset + block[0] * BLOCK_DIM
            y = y_offset + block[1] * BLOCK_DIM
            self._pg.draw.rect(self._window, held.color, (x, y, BLOCK_DIM, BLOCK_DIM))

    def _draw_level(self, level: int) -> None:
        level_text = self._font.render(str(level), True, (255, 255, 255))
        rect = level_text.get_rect(center=(LEVEL_CENTER_X, LEVEL_CENTER_Y))
        self._window.blit(level_text, rect)

    def _draw_score(self, score: int) -> None:
        score_text = self._font.render(str(score), True, (255, 255, 255))
        rect = score_text.get_rect(center=(LEVEL_CENTER_X, LEVEL_CENTER_Y + 50))
        self._window.blit(score_text, rect)

    def _compute_shadow(self, active: Tetromino, placed) -> Tetromino:
        shadow = Tetromino(active.shape)
        shadow.position = [b[:] for b in active.position]
        while shadow.collision == False:
            shadow.move("down", placed)
        return shadow
