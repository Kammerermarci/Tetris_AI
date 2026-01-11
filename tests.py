from env import Actions, TetrisEnv

env = TetrisEnv(seed=0, render_mode=None)

obs = env.reset(seed=0)

done = False
for i in range(4):
    action = Actions.HARD_DROP
    obs, reward, done, info = env.step(action)
    
print(type(obs))
print(obs.keys())
print(obs["board"])
print(obs["next_shapes"])

