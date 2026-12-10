"""Interactive native checkpoint replay without UI dependencies."""

import json

from pathlib import Path

from marketmind.rl.execution import (
    Action,
    ExecutionEnvironment,
    MarketTick,
    available_actions,
)

from marketmind.rl.counterfactual import load_policy
from marketmind.rl.neural_policy import FrozenNeuralPolicy

from marketmind.rl.qlearning import (
    immediate,
    passive_first,
)

from marketmind.rl.quote_replay import guarded_action


ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "research" / "results"


def read_result(name):
    return json.loads(
        (RESULTS / name).read_text()
    )


def load_cases():
    audit = read_result(
        "execution-counterfactual-audit.json"
    )

    stress = read_result(
        "execution-adversarial-search.json"
    )

    episodes = {
        "Evolutionary stress-test failure":
            stress["worst_discovered_episode"],
        "Random-scenario audit failure":
            audit["worst_decision_episode"],
    }

    return {
        name: tuple(
            MarketTick(**row)
            for row in episode["tape"]
        )
        for name, episode in episodes.items()
    }


def load_policies():
    agent = load_policy(
        read_result("execution-q-policy.json")
    )

    neural = FrozenNeuralPolicy(
        read_result("execution-neural-weights.json")
    )

    return {
        "Original Q-learning": agent.choose,
        "Guarded Q-learning":
            lambda state: guarded_action(agent, state),
        "Neural fitted Q": neural.choose,
        "Passive-first": passive_first,
        "Immediate aggressive": immediate,
    }


def record_step(env, action):
    state = env.observation()
    index = env.index

    _, reward, _, info = env.step(action)

    return {
        "step": index,
        "action": Action(action).name,
        "filled": info["filled"],
        "remaining": env.remaining,
        "spread": state[2],
        "direction": state[3],
        "cumulative_cost": env.total_cost,
        "reward": reward,
    }


class ReplaySession:
    """Store independent checkpoints before every decision."""

    def __init__(self, tape, policy):
        self.tape = tuple(tape)
        self.policy = policy

        env = ExecutionEnvironment(self.tape)

        self._checkpoints = []
        self._original_trace = []

        while not env.done:
            state = env.observation()

            self._checkpoints.append(env.fork())

            action = Action(policy(state))

            self._original_trace.append(
                record_step(env, action)
            )

        self.original_cost = (
            env.implementation_shortfall()
        )

    @property
    def original_trace(self):
        return [
            dict(row) for row in self._original_trace
        ]

    @property
    def decision_count(self):
        return len(self._checkpoints)

    def _restore(self, step):
        if not 0 <= step < self.decision_count:
            raise ValueError("Invalid replay decision")

        return self._checkpoints[step].fork()

    def state_at(self, step):
        return self._restore(step).observation()

    def branch(self, step, action):
        env = self._restore(step)
        state = env.observation()

        action = Action(action)

        if action not in available_actions(state):
            raise ValueError("Unavailable intervention")

        trace = [
            dict(row)
            for row in self._original_trace[:step]
        ]

        trace.append(record_step(env, action))

        while not env.done:
            state = env.observation()

            trace.append(
                record_step(
                    env, self.policy(state)
                )
            )

        cost = env.implementation_shortfall()

        return {
            "intervention_step": step,
            "intervention_action": action.name,
            "shortfall": cost,
            "savings": self.original_cost - cost,
            "trace": trace,
            "completed": env.done,
        }

    def alternatives(self, step):
        state = self.state_at(step)

        results = {
            action.name: self.branch(step, action)
            for action in available_actions(state)
        }

        chosen = self._original_trace[step]["action"]

        if abs(
            results[chosen]["shortfall"]
            - self.original_cost
        ) > 1e-9:
            raise RuntimeError(
                "Original-action replay mismatch"
            )

        return results


def inventory_series(trace, target=12, horizon=8):
    """Include initial inventory and carry forward completion."""

    values = [target]
    remaining = target

    for row in trace:
        remaining = row["remaining"]
        values.append(remaining)

    while len(values) < horizon + 1:
        values.append(remaining)

    return values
