import copy
import unittest

from marketmind.rl.execution import (
    Action,
    ExecutionEnvironment,
    MarketTick,
    generate_tape,
)

from marketmind.rl.qlearning import (
    QPolicy,
    immediate,
    run_policy,
)

from marketmind.rl.counterfactual import (
    audit_episode,
    audit_scenarios,
    evaluate_alternative,
    load_policy,
)


TAPE = (
    MarketTick(100, 2, 3),
    MarketTick(110, 2, 3),
)


class CounterfactualTests(unittest.TestCase):

    def test_known_regret(self):
        result = audit_episode(TAPE, immediate)

        decision = result["decisions"][0]

        self.assertEqual(
            decision["chosen_action"], "AGGRESSIVE"
        )

        self.assertEqual(
            decision["best_realized_alternative"],
            "PASSIVE",
        )

        self.assertAlmostEqual(
            decision["regret_ticks"], 1.0
        )

    def test_forced_action_zero_regret(self):
        result = audit_episode(TAPE, immediate)

        terminal = result["decisions"][-1]

        self.assertEqual(
            terminal["regret_ticks"], 0
        )

        self.assertEqual(
            list(terminal["alternative_costs"]),
            ["AGGRESSIVE"],
        )

    def test_branch_isolation(self):
        environment = ExecutionEnvironment(TAPE)

        before = environment.observation()

        evaluate_alternative(
            environment,
            Action.PASSIVE,
            immediate,
        )

        self.assertEqual(
            environment.observation(), before
        )

        self.assertEqual(environment.total_cost, 0)
        self.assertEqual(environment.remaining, 12)

    def test_original_outcome_reproduction(self):
        tape = generate_tape(42)

        audited = audit_episode(tape, immediate)

        expected = run_policy(tape, immediate)

        self.assertEqual(
            audited["agent_shortfall_ticks"],
            expected["shortfall"],
        )

        for row in audited["decisions"]:
            self.assertAlmostEqual(
                row["chosen_cost_ticks"],
                expected["shortfall"],
            )

    def test_frozen_policy_roundtrip(self):
        policy = QPolicy()

        policy.train(range(20))

        exported = policy.export()

        restored = load_policy(exported)

        self.assertEqual(
            restored.export(), exported
        )

        audit_scenarios(
            restored.choose, range(1000, 1005)
        )

        self.assertEqual(
            restored.export(), exported
        )

    def test_invalid_policy(self):
        policy = QPolicy()

        policy.train(range(20))

        rows = policy.export()

        with self.assertRaises(ValueError):
            load_policy(rows + [rows[0]])

        invalid = copy.deepcopy(rows)
        invalid[0]["q_value"] = float("nan")

        with self.assertRaises(ValueError):
            load_policy(invalid)

    def test_deterministic_audit(self):
        self.assertEqual(
            audit_scenarios(immediate, range(5)),
            audit_scenarios(immediate, range(5)),
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
