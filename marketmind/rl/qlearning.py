"""Transparent tabular Q-learning execution policy."""

import random

from collections import defaultdict

from .execution import (
    Action,
    ExecutionEnvironment,
    available_actions,
    generate_tape,
)


class QPolicy:
    def __init__(self, seed=42, alpha=0.15):
        if not 0 < alpha <= 1:
            raise ValueError("Invalid learning rate")

        self.rng = random.Random(seed)
        self.alpha = alpha

        self.values = defaultdict(float)

    def choose(self, state, epsilon=0.0):
        actions = available_actions(state)

        if epsilon and self.rng.random() < epsilon:
            return self.rng.choice(actions)

        return max(
            actions,
            key=lambda action: (
                self.values.get((state, action), 0.0),
                int(action),
            ),
        )

    def update(self, state, action, reward, following):
        key = (state, action)

        continuation = 0.0

        if following is not None:
            continuation = max(
                self.values.get((following, a), 0.0)
                for a in available_actions(following)
            )

        target = reward + continuation

        self.values[key] += self.alpha * (
            target - self.values[key]
        )

    def train(self, seeds):
        seeds = tuple(seeds)

        if not seeds:
            raise ValueError("No training scenarios")

        for i, seed in enumerate(seeds):
            environment = ExecutionEnvironment(
                generate_tape(seed)
            )

            fraction = i / max(1, len(seeds) - 1)

            epsilon = 0.40 - 0.35 * fraction

            while not environment.done:
                state = environment.observation()

                action = self.choose(state, epsilon)

                following, reward, done, _ = (
                    environment.step(action)
                )

                self.update(
                    state,
                    action,
                    reward,
                    following,
                )

    def export(self):
        return [
            {
                "state": list(state),
                "action": action.name,
                "q_value": value,
            }
            for (state, action), value
            in sorted(self.values.items())
        ]


def immediate(state):
    return Action.AGGRESSIVE


def passive_first(state):
    steps, remaining, spread, direction = state

    if steps == 1:
        return Action.AGGRESSIVE

    return Action.PASSIVE


def paced_aggressive(state):
    steps, remaining, spread, direction = state

    if steps == 1 or remaining >= steps * 2:
        return Action.AGGRESSIVE

    return Action.WAIT


def run_policy(tape, policy):
    environment = ExecutionEnvironment(tape)

    rewards = 0.0
    decisions = []

    while not environment.done:
        state = environment.observation()

        action = policy(state)

        following, reward, done, info = (
            environment.step(action)
        )

        rewards += reward
        decisions.append(info)

    shortfall = environment.implementation_shortfall()

    if abs(rewards + shortfall) > 1e-9:
        raise RuntimeError("Reward accounting mismatch")

    return {
        "shortfall": shortfall,
        "filled": environment.target,
        "steps": environment.index,
        "decisions": decisions,
    }
