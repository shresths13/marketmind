import unittest

from marketmind.rl.execution import Action
from marketmind.rl.qlearning import run_policy

from marketmind.ui.replay import (
    ReplaySession,
    inventory_series,
    load_cases,
    load_policies,
    read_result,
)


class TimeMachineTests(unittest.TestCase):

    def setUp(self):
        self.cases = load_cases()
        self.policies = load_policies()

        self.tape = self.cases[
            "Evolutionary stress-test failure"
        ]

        self.policy = self.policies[
            "Original Q-learning"
        ]

        self.session = ReplaySession(
            self.tape, self.policy
        )

    def test_recorded_failure_reproduced(self):
        recorded = read_result(
            "execution-adversarial-search.json"
        )["worst_discovered_episode"]

        self.assertAlmostEqual(
            self.session.original_cost,
            recorded["agent_shortfall_ticks"],
        )

    def test_every_original_action_replays(self):
        for step in range(
            self.session.decision_count
        ):
            chosen = self.session.original_trace[
                step
            ]["action"]

            branch = self.session.alternatives(
                step
            )[chosen]

            self.assertAlmostEqual(
                branch["savings"], 0
            )

    def test_independent_branching(self):
        before = self.session.original_trace

        first = self.session.branch(
            0, Action.AGGRESSIVE
        )

        self.session.branch(0, Action.WAIT)

        self.assertEqual(
            first,
            self.session.branch(
                0, Action.AGGRESSIVE
            ),
        )

        self.assertEqual(
            before,
            self.session.original_trace,
        )

    def test_prefix_preserved(self):
        branch = self.session.branch(
            2, Action.PASSIVE
        )

        self.assertEqual(
            branch["trace"][:2],
            self.session.original_trace[:2],
        )

    def test_terminal_action_constraint(self):
        last = self.session.decision_count - 1

        self.assertEqual(
            list(self.session.alternatives(last)),
            ["AGGRESSIVE"],
        )

        with self.assertRaises(ValueError):
            self.session.branch(last, Action.WAIT)

    def test_invalid_rewind(self):
        with self.assertRaises(ValueError):
            self.session.state_at(-1)

        with self.assertRaises(ValueError):
            self.session.state_at(
                self.session.decision_count
            )

    def test_all_policies_reconcile(self):
        for tape in self.cases.values():
            for policy in self.policies.values():
                session = ReplaySession(
                    tape, policy
                )

                expected = run_policy(
                    tape, policy
                )

                self.assertAlmostEqual(
                    session.original_cost,
                    expected["shortfall"],
                )

                self.assertEqual(
                    session.original_trace[-1][
                        "remaining"
                    ],
                    0,
                )

    def test_inventory_timeline(self):
        values = inventory_series(
            self.session.original_trace
        )

        self.assertEqual(len(values), 9)
        self.assertEqual(values[0], 12)
        self.assertEqual(values[-1], 0)

    def test_returned_trace_is_independent(self):
        trace = self.session.original_trace
        trace[0]["remaining"] = -100

        self.assertGreaterEqual(
            self.session.original_trace[0][
                "remaining"
            ],
            0,
        )


if __name__ == "__main__":
    unittest.main()
