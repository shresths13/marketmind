import copy
import json
import unittest

import numpy as np

from marketmind.rl.execution import (
    Action,
    available_actions,
)

from marketmind.rl.neural_policy import (
    Transition,
    broad_tape,
    collect_transitions,
    feature_vector,
    bellman_targets,
    fit_finite_horizon,
    FrozenNeuralPolicy,
)


def training_fixture():
    rows = []

    for stage in range(1, 9):
        for spread in (1, 4, 16):
            state = (stage, 6, spread, 0)

            for action in available_actions(state):
                following = (
                    None if stage == 1
                    else (stage - 1, 6, spread, 0)
                )

                rows.append(Transition(
                    state,
                    action,
                    float(spread + int(action)),
                    following,
                ))

    return rows


class NeuralPolicyTests(unittest.TestCase):

    def test_generator_reproducibility(self):
        self.assertEqual(
            broad_tape(42), broad_tape(42)
        )

        for seed in range(20):
            tape = broad_tape(seed)

            self.assertEqual(len(tape), 8)
            self.assertEqual(tape[0].reference, 10000)

            for tick in tape:
                self.assertTrue(
                    1 <= tick.half_spread <= 256
                )

    def test_action_features(self):
        state = (8, 12, 4, 1)

        a = feature_vector(state, Action.WAIT)
        b = feature_vector(state, Action.PASSIVE)

        self.assertEqual(a.shape, (12,))
        self.assertFalse(np.array_equal(a, b))

    def test_terminal_action_mask(self):
        with self.assertRaises(ValueError):
            feature_vector(
                (1, 6, 4, 0), Action.WAIT
            )

    def test_bellman_targets(self):
        rows = [
            Transition(
                (2, 6, 4, 0),
                Action.WAIT,
                2.0,
                (1, 6, 4, 0),
            ),
            Transition(
                (1, 6, 4, 0),
                Action.AGGRESSIVE,
                5.0,
                None,
            ),
        ]

        np.testing.assert_allclose(
            bellman_targets(rows, [3.0]),
            [5.0, 5.0],
        )

    def test_native_transition_generation(self):
        rows = collect_transitions(range(5))

        self.assertGreater(len(rows), 0)

        for row in rows:
            self.assertIn(
                row.action,
                available_actions(row.state),
            )

            if row.following is not None:
                self.assertEqual(
                    row.following[0],
                    row.state[0] - 1,
                )

    def test_ridge_fitted_policy(self):
        policy, diagnostics = fit_finite_horizon(
            training_fixture(), "ridge"
        )

        self.assertEqual(len(diagnostics), 8)

        self.assertEqual(
            policy.choose((1, 6, 4, 0)),
            Action.AGGRESSIVE,
        )

    def test_neural_json_roundtrip(self):
        policy, _ = fit_finite_horizon(
            training_fixture(),
            "neural",
            max_iter=5,
        )

        records = json.loads(json.dumps(
            policy.export_neural()
        ))

        restored = FrozenNeuralPolicy(records)

        for stage in range(1, 9):
            state = (stage, 6, 4, 0)

            np.testing.assert_allclose(
                list(policy.action_costs(state).values()),
                list(restored.action_costs(state).values()),
            )

            self.assertEqual(
                policy.choose(state),
                restored.choose(state),
            )

        invalid = copy.deepcopy(records)
        invalid["1"]["scale"] = 0

        with self.assertRaises(ValueError):
            FrozenNeuralPolicy(invalid)

    def test_noncausal_transition_rejected(self):
        rows = [
            Transition(
                (3, 6, 4, 0),
                Action.WAIT,
                0.0,
                (3, 6, 4, 0),
            )
        ]

        with self.assertRaises(ValueError):
            fit_finite_horizon(rows, "ridge")


if __name__ == "__main__":
    unittest.main(verbosity=2)
