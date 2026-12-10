import random
import unittest

from marketmind.rl.adversarial import (
    random_tape,
    mutate,
    validate_tape,
    search,
    stress_experiment,
)

from marketmind.rl.qlearning import immediate


def simple_score(tape):
    return sum(
        tick.reference - 10000
        for tick in tape
    )


class AdversarialTests(unittest.TestCase):

    def test_random_tape_reproducibility(self):
        self.assertEqual(
            random_tape(random.Random(42)),
            random_tape(random.Random(42)),
        )

    def test_mutation_constraints(self):
        rng = random.Random(42)

        tape = random_tape(rng)
        original = tuple(tape)

        for _ in range(200):
            changed = mutate(tape, rng)
            self.assertTrue(validate_tape(changed))

        self.assertEqual(tape, original)

    def test_equal_evaluation_budget(self):
        for evolutionary in (False, True):
            calls = []

            def score(tape):
                calls.append(tape)
                return simple_score(tape)

            result = search(
                score, 42,
                budget=60,
                elite_size=10,
                evolutionary=evolutionary,
            )

            self.assertEqual(len(calls), 60)
            self.assertEqual(len(set(calls)), 60)
            self.assertEqual(result["unique_scenarios"], 60)

    def test_identical_initial_population(self):
        populations = []

        for evolutionary in (False, True):
            calls = []

            def score(tape):
                calls.append(tape)
                return simple_score(tape)

            search(
                score, 42,
                budget=40,
                elite_size=10,
                evolutionary=evolutionary,
            )

            populations.append(calls[:10])

        self.assertEqual(
            populations[0], populations[1]
        )

    def test_best_score_is_monotonic(self):
        result = search(
            simple_score, 42,
            budget=100,
            evolutionary=True,
        )

        history = [
            row["best_score"]
            for row in result["search_history"]
        ]

        self.assertEqual(history, sorted(history))

    def test_deterministic_search(self):
        first = search(
            simple_score, 42,
            budget=50,
            evolutionary=True,
        )

        second = search(
            simple_score, 42,
            budget=50,
            evolutionary=True,
        )

        self.assertEqual(first, second)

    def test_invalid_budget(self):
        with self.assertRaises(ValueError):
            search(
                simple_score, 42,
                budget=5, elite_size=10,
            )

    def test_native_failure_replay(self):
        result = stress_experiment(
            immediate, [123], budget=25
        )

        self.assertEqual(
            result["total_scenario_evaluations"], 50
        )

        run = result["runs"][0]

        expected = max(
            run["random"]["best_score"],
            run["evolutionary"]["best_score"],
        )

        self.assertAlmostEqual(
            result["worst_discovered_episode"][
                "excess_cost_vs_passive_ticks"
            ],
            expected,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
