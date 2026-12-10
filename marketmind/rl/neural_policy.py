"""Finite-horizon fitted Q-learning using native counterfactuals."""

import math
import random
import warnings

from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import Ridge
from sklearn.neural_network import MLPRegressor

from .execution import (
    Action,
    ExecutionEnvironment,
    MarketTick,
    available_actions,
)

from .qlearning import (
    immediate,
    passive_first,
)


HORIZON = 8
SPREADS = (1, 2, 4, 8, 16, 32, 64, 128, 256)


@dataclass(frozen=True)
class Transition:
    state: tuple
    action: Action
    cost: float
    following: tuple | None


def broad_tape(seed):
    rng = random.Random(seed)

    price = 10000
    drift = rng.choice((-12, -4, 0, 4, 12))
    regime = rng.randrange(3)

    spread_groups = (
        SPREADS[:4],
        SPREADS[2:7],
        SPREADS[4:],
    )

    ticks = []

    for i in range(HORIZON):
        if i:
            price += drift + rng.randint(-15, 15)

        ticks.append(MarketTick(
            price,
            rng.choice(spread_groups[regime]),
            rng.randint(0, 4),
        ))

    return tuple(ticks)


def collect_transitions(seeds):
    """Observe all feasible actions at visited native states."""

    rng = random.Random(42)
    transitions = []

    for index, seed in enumerate(seeds):
        env = ExecutionEnvironment(broad_tape(seed))

        while not env.done:
            state = env.observation()
            actions = available_actions(state)

            before = (
                env.index,
                env.remaining,
                env.total_cost,
            )

            for action in actions:
                branch = env.fork()

                following, reward, done, _ = branch.step(
                    action
                )

                if done != (following is None):
                    raise RuntimeError("Invalid termination")

                transitions.append(Transition(
                    state,
                    action,
                    -reward,
                    following,
                ))

            if before != (
                env.index,
                env.remaining,
                env.total_cost,
            ):
                raise RuntimeError("Branch contaminated parent")

            if index % 3 == 0:
                chosen = passive_first(state)
            elif index % 3 == 1:
                chosen = immediate(state)
            else:
                chosen = rng.choice(actions)

            env.step(chosen)

    return transitions


def feature_vector(state, action):
    steps, remaining, spread, direction = state

    if action not in available_actions(state):
        raise ValueError("Unavailable action")

    if not (
        1 <= steps <= HORIZON
        and 1 <= remaining <= 12
        and 1 <= spread <= 1000
        and direction in (-1, 0, 1)
    ):
        raise ValueError("Invalid observable state")

    base = np.array([
        1.0,
        remaining / 12,
        math.log2(spread) / 8,
        float(direction),
    ])

    features = np.zeros(12, dtype=np.float64)

    offset = int(action) * 4

    features[offset:offset + 4] = base

    return features


def bellman_targets(rows, future_values):
    values = iter(future_values)
    targets = []

    for row in rows:
        continuation = (
            0.0
            if row.following is None
            else next(values)
        )

        targets.append(
            row.cost + continuation
        )

    if next(values, None) is not None:
        raise ValueError("Unused continuation values")

    return np.asarray(
        targets, dtype=np.float64
    )


class FittedPolicy:
    def __init__(self):
        self.models = {}

    def predict(self, stage, x):
        model, center, scale = self.models[stage]

        return center + scale * model.predict(x)

    def action_costs(self, state):
        actions = available_actions(state)

        x = np.stack([
            feature_vector(state, action)
            for action in actions
        ])

        values = self.predict(state[0], x)

        return {
            action: float(value)
            for action, value in zip(actions, values)
        }

    def choose(self, state):
        costs = self.action_costs(state)

        return min(
            costs,
            key=lambda action: (
                costs[action],
                action != passive_first(state),
                int(action),
            ),
        )

    def minimum_values(self, states):
        if not states:
            return np.empty(0)

        stage = states[0][0]

        if any(s[0] != stage for s in states):
            raise ValueError("Mixed successor stages")

        actions = available_actions(states[0])

        features = np.stack([
            feature_vector(state, action)
            for state in states
            for action in actions
        ])

        predicted = self.predict(
            stage, features
        ).reshape(len(states), len(actions))

        return predicted.min(axis=1)

    def export_neural(self):
        records = {}

        for stage, (model, center, scale) in self.models.items():
            records[str(stage)] = {
                "center": center,
                "scale": scale,
                "weights": [
                    w.tolist() for w in model.coefs_
                ],
                "biases": [
                    b.tolist() for b in model.intercepts_
                ],
            }

        return records


class FrozenNeuralPolicy(FittedPolicy):
    """Inference from plain JSON weights without pickle."""

    def __init__(self, records):
        super().__init__()

        expected_shapes = (
            (12, 24), (24, 16), (16, 1)
        )

        if set(records) != {
            str(i) for i in range(1, HORIZON + 1)
        }:
            raise ValueError("Incomplete neural stages")

        for stage, row in records.items():
            weights = [
                np.asarray(w, dtype=np.float64)
                for w in row["weights"]
            ]

            biases = [
                np.asarray(b, dtype=np.float64)
                for b in row["biases"]
            ]

            if tuple(
                w.shape for w in weights
            ) != expected_shapes:
                raise ValueError("Invalid weight dimensions")

            if tuple(
                b.shape for b in biases
            ) != ((24,), (16,), (1,)):
                raise ValueError("Invalid bias dimensions")

            center = float(row["center"])
            scale = float(row["scale"])

            if (
                not math.isfinite(center)
                or not math.isfinite(scale)
                or scale <= 0
                or not all(
                    np.isfinite(a).all()
                    for a in weights + biases
                )
            ):
                raise ValueError("Invalid neural parameters")

            self.models[int(stage)] = (
                weights, biases, center, scale
            )

    def predict(self, stage, x):
        weights, biases, center, scale = (
            self.models[stage]
        )

        values = x

        for i, (weight, bias) in enumerate(
            zip(weights, biases)
        ):
            values = values @ weight + bias

            if i < len(weights) - 1:
                values = np.maximum(values, 0)

        return center + scale * values.ravel()


def fit_finite_horizon(
    transitions,
    architecture="neural",
    max_iter=180,
):
    if architecture not in ("neural", "ridge"):
        raise ValueError("Unknown architecture")

    grouped = defaultdict(list)

    for row in transitions:
        stage = row.state[0]

        if row.following is not None:
            if row.following[0] != stage - 1:
                raise ValueError("Noncausal transition")

        grouped[stage].append(row)

    policy = FittedPolicy()
    diagnostics = {}

    for stage in range(1, HORIZON + 1):
        rows = grouped[stage]

        if not rows:
            raise ValueError("Missing training stage")

        following = [
            row.following
            for row in rows
            if row.following is not None
        ]

        future = policy.minimum_values(following)

        y = bellman_targets(rows, future)

        x = np.stack([
            feature_vector(row.state, row.action)
            for row in rows
        ])

        center = float(y.mean())
        scale = max(float(y.std()), 1e-6)

        if architecture == "neural":
            model = MLPRegressor(
                hidden_layer_sizes=(24, 16),
                activation="relu",
                solver="adam",
                alpha=0.001,
                learning_rate_init=0.003,
                max_iter=max_iter,
                early_stopping=False,
                random_state=42 + stage,
            )
        else:
            model = Ridge(alpha=1.0)

        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter(
                "always", ConvergenceWarning
            )

            model.fit(x, (y - center) / scale)

        convergence_warning = any(
            issubclass(w.category, ConvergenceWarning)
            for w in caught
        )

        policy.models[stage] = (
            model, center, scale
        )

        predicted = policy.predict(stage, x)

        diagnostics[str(stage)] = {
            "transitions": len(rows),
            "training_rmse": float(
                np.sqrt(np.mean((predicted - y) ** 2))
            ),
            "convergence_warning": convergence_warning,
        }

    return policy, diagnostics
