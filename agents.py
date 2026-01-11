from __future__ import annotations

import copy
import random
from dataclasses import dataclass
from typing import List, Optional

import numpy as np

from env import Actions, TetrisEnv


class RandomAgent:
    """Chooses random actions. Useful to validate that the environment runs."""

    def __init__(self, seed: Optional[int] = None):
        self.rng = random.Random(seed)

        # Bias away from no-op so the game progresses
        self.actions = [
            Actions.LEFT, Actions.RIGHT,
            Actions.SOFT_DROP,
            Actions.ROTATE_CW, Actions.ROTATE_CCW, Actions.FLIP,
            Actions.HARD_DROP,
            Actions.HOLD,
        ]

    def act(self, obs) -> int:
        return self.rng.choice(self.actions)


@dataclass
class HeuristicWeights:
    aggregate_height: float = -0.510066
    complete_lines: float = 0.760666
    holes: float = -0.35663
    bumpiness: float = -0.184483


def _board_features(board: np.ndarray) -> tuple[float, int, int, float]:
    """Classic Tetris features for heuristic evaluation.

    board: shape (20,10), 1 for filled.
    """
    h, w = board.shape
    heights = []
    holes = 0
    for x in range(w):
        col = board[:, x]
        filled = np.where(col > 0)[0]
        if len(filled) == 0:
            heights.append(0)
            continue
        top = filled[0]
        height = h - top
        heights.append(height)
        # holes: empty cells below the top filled
        holes += int(np.sum(col[top:] == 0))

    aggregate_height = float(sum(heights))
    bumpiness = float(sum(abs(heights[i] - heights[i + 1]) for i in range(w - 1)))
    complete_lines = int(np.sum(np.all(board > 0, axis=1)))
    return aggregate_height, complete_lines, holes, bumpiness


class HeuristicDropAgent:
    """A simple, strong baseline agent (not a neural net).

    It plans a short sequence of micro-actions ending in HARD_DROP, by simulating
    candidate placements using the current game rules.

    This is useful for:
    - verifying that the environment matches your game behaviour,
    - providing a baseline to compare your future NN against.
    """

    def __init__(self, seed: Optional[int] = None, weights: Optional[HeuristicWeights] = None):
        self.rng = random.Random(seed)
        self.weights = weights or HeuristicWeights()
        self._plan: List[int] = []

    def act(self, obs, env: Optional[TetrisEnv] = None) -> int:
        if env is None:
            # Fallback: act randomly if env is not provided
            return Actions.HARD_DROP

        if not self._plan:
            self._plan = self._make_plan(env)

        if not self._plan:
            return Actions.HARD_DROP

        return self._plan.pop(0)

    def _make_plan(self, env: TetrisEnv) -> List[int]:
        best_score = -1e18
        best_plan: List[int] = [Actions.HARD_DROP]

        # Candidate rotations and target min-x positions
        rotations = [0, 1, 2, 3]
        targets = list(range(0, 10))

        # Candidate: optionally use hold first (if legal)
        hold_options = [False]
        if (not env.changed) and (isinstance(env.held_tetromino_shape, str) or env.held_tetromino_shape == 10):
            hold_options.append(True)

        for use_hold in hold_options:
            for r in rotations:
                for target_min_x in targets:
                    sim = copy.deepcopy(env)

                    # remove gravity influence during planning
                    sim._gravity_accum_ms = 0.0

                    plan: List[int] = []

                    # hold
                    if use_hold:
                        plan.append(Actions.HOLD)
                        sim.step(Actions.HOLD, dt_ms=0.0)
                        if sim.done:
                            continue

                    # rotate
                    for _ in range(r):
                        plan.append(Actions.ROTATE_CW)
                        sim.step(Actions.ROTATE_CW, dt_ms=0.0)

                    # move to target min-x
                    def current_min_x() -> int:
                        return min(x for x, y in sim.tetromino.position)

                    # bounded number of moves to avoid infinite loops
                    for _ in range(20):
                        cur = current_min_x()
                        if cur == target_min_x:
                            break
                        if cur > target_min_x:
                            plan.append(Actions.LEFT)
                            sim.step(Actions.LEFT, dt_ms=0.0)
                        else:
                            plan.append(Actions.RIGHT)
                            sim.step(Actions.RIGHT, dt_ms=0.0)

                    # hard drop
                    plan.append(Actions.HARD_DROP)
                    sim.step(Actions.HARD_DROP, dt_ms=0.0)
                    if sim.done:
                        # still evaluate, but this is usually bad
                        pass

                    board = sim._board_from_placed()
                    agg_h, complete, holes, bump = _board_features(board)

                    value = (
                        self.weights.aggregate_height * agg_h +
                        self.weights.complete_lines * complete +
                        self.weights.holes * holes +
                        self.weights.bumpiness * bump
                    )

                    # small preference for immediate score gains
                    value += (sim.score - env.score) * 0.01

                    if value > best_score:
                        best_score = value
                        best_plan = plan

        return best_plan
