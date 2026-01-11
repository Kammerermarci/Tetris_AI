import argparse
import time

from env import TetrisEnv, Actions
from agents import RandomAgent, HeuristicDropAgent


def main():
    parser = argparse.ArgumentParser(description="Watch an agent play the learning-friendly Tetris environment.")
    parser.add_argument("--agent", choices=["random", "heuristic"], default="heuristic")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--max-steps", type=int, default=20000)
    parser.add_argument("--sleep", type=float, default=0.0, help="Extra delay per step (seconds). Use to slow down.")
    args = parser.parse_args()

    env = TetrisEnv(seed=args.seed, render_mode="human")

    if args.agent == "random":
        agent = RandomAgent(seed=args.seed)
    else:
        agent = HeuristicDropAgent(seed=args.seed)

    obs = env.reset(seed=args.seed)

    # IMPORTANT: env initializes pygame lazily on first render.
    # We must render once before calling pygame.event.get().
    env.render()

    import pygame  # only used in this viewer
    running = True
    steps = 0

    while running and steps < args.max_steps:
        # Allow closing the window
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False

        if not running:
            break

        if args.agent == "heuristic":
            action = agent.act(obs, env=env)
        else:
            action = agent.act(obs)

        obs, reward, done, info = env.step(action)

       # env.render()


        if args.sleep > 0:
            time.sleep(args.sleep)

        steps += 1

        if done:
            # show final state briefly
            for _ in range(60):
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        running = False
                env.render()
            break

    env.close()


if __name__ == "__main__":
    main()
