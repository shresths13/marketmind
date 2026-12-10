import unittest

from marketmind.rl.execution import (
    Action,
    MarketTick,
)

from marketmind.rl.qlearning import immediate

from marketmind.rl.risk_policy import (
    choose_action,
    episode_examples,
    evaluate_policies,
    paired_comparison,
    select_candidate,
    summarize_costs,
)


STATE = (8, 12, 2, 0)


class RiskPolicyTests(unittest.TestCase):

    def test_unknown_state_fallback(self):
        self.assertEqual(
            choose_action(STATE, {}, 0.5),
            Action.PASSIVE,
        )

    def test_insufficient_support(self):
        estimates = {
            (STATE, Action.AGGRESSIVE): {
                "support": 19,
                "mean_delta": -10,
                "mean_downside": 0,
            }
        }

        self.assertEqual(
            choose_action(STATE, estimates, 0),
            Action.PASSIVE,
        )

    def test_risk_penalty(self):
        estimates = {
            (STATE, Action.AGGRESSIVE): {
                "support": 50,
                "mean_delta": -1,
                "mean_downside": 3,
            }
        }

        self.assertEqual(
            choose_action(STATE, estimates, 0),
            Action.AGGRESSIVE,
        )

        self.assertEqual(
            choose_action(STATE, estimates, 1),
            Action.PASSIVE,
        )

    def test_terminal_completion_action(self):
        self.assertEqual(
            choose_action((1, 5, 2, 0), {}, 1),
            Action.AGGRESSIVE,
        )

    def test_paired_native_examples(self):
        tape = (
            MarketTick(100, 2, 3),
            MarketTick(110, 2, 3),
        )

        examples = episode_examples(
            tape, immediate
        )

        values = {
            action: delta
            for _, action, delta in examples
        }

        self.assertAlmostEqual(
            values[Action.AGGRESSIVE], 1.0
        )

        self.assertAlmostEqual(
            values[Action.WAIT], 3.5
        )

    def test_tail_metric(self):
        result = summarize_costs(
            list(range(1, 101))
        )

        self.assertAlmostEqual(
            result["mean_cost"], 50.5
        )

        self.assertEqual(
            result["p95_cost"], 95
        )

        self.assertAlmostEqual(
            result["cvar95_cost"], 98
        )

    def test_validation_tie_prefers_baseline(self):
        scores = {
            "risk_0.0": {"risk_objective": 1},
            "passive_first": {"risk_objective": 1},
        }

        self.assertEqual(
            select_candidate(scores),
            "passive_first",
        )

    def test_paired_comparison(self):
        result = paired_comparison(
            [1, 3, 4],
            [2, 3, 3],
        )

        self.assertEqual(
            result["mean_savings"], 0
        )

        self.assertAlmostEqual(
            result["win_fraction"], 1 / 3
        )

    def test_evaluation_reproducibility(self):
        policies = {"immediate": immediate}

        self.assertEqual(
            evaluate_policies(range(5), policies),
            evaluate_policies(range(5), policies),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
