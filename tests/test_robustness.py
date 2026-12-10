import unittest

import numpy as np

from marketmind.research.robustness import (
    bootstrap,
    circular_indices,
    paired_losses,
    instrument_results,
)


class RobustnessTests(unittest.TestCase):

    def test_circular_blocks(self):
        indices = circular_indices(
            20, 5, np.random.default_rng(42)
        )

        self.assertEqual(len(indices), 20)

        blocks = indices.reshape(-1, 5)

        for block in blocks:
            self.assertTrue(
                np.all(np.diff(block) % 20 == 1)
            )

    def test_known_improvement(self):
        reference = np.full((30, 5), 0.02)
        candidate = np.full((30, 5), 0.01)

        result = bootstrap(
            candidate, reference, 5, repetitions=200
        )

        self.assertAlmostEqual(
            result["relative_improvement_pct"], 50
        )

        np.testing.assert_allclose(
            result["improvement_interval_pct"],
            [50, 50],
        )

    def test_identical_forecasts(self):
        errors = np.full((30, 5), 0.01)

        result = bootstrap(
            errors, errors, 5, repetitions=200
        )

        self.assertEqual(
            result["relative_improvement_pct"], 0
        )

        self.assertEqual(
            result["positive_resample_fraction"], 0
        )

    def test_reproducibility(self):
        rng = np.random.default_rng(123)

        candidate = rng.uniform(
            0.001, 0.02, size=(30, 5)
        )

        reference = rng.uniform(
            0.001, 0.03, size=(30, 5)
        )

        self.assertEqual(
            bootstrap(
                candidate, reference, 10, repetitions=200
            ),
            bootstrap(
                candidate, reference, 10, repetitions=200
            ),
        )

    def test_invalid_inputs(self):
        valid = np.ones((20, 5))

        with self.assertRaises(ValueError):
            bootstrap(valid, valid, 21)

        with self.assertRaises(ValueError):
            bootstrap(valid, np.zeros((20, 5)), 5)

        with self.assertRaises(ValueError):
            bootstrap(valid, valid[:, :2], 5)

    def test_prediction_panel(self):
        rows = []

        for day in ("2025-01-01", "2025-01-02"):
            for symbol in ("A", "B"):
                rows.append({
                    "symbol": symbol,
                    "feature_date": day,
                    "label_end": "2025-01-10",
                    "actual": 0.02,
                    "forecasts": {
                        "model": 0.01,
                        "baseline": 0.04,
                    },
                })

        dates, symbols, candidate, reference = paired_losses(
            rows, "model", "baseline"
        )

        self.assertEqual(candidate.shape, (2, 2))

        result = instrument_results(
            symbols, candidate, reference
        )

        self.assertAlmostEqual(
            result["A"]["improvement_pct"], 50
        )

        with self.assertRaises(ValueError):
            paired_losses(
                rows + [rows[0]], "model", "baseline"
            )

        with self.assertRaises(ValueError):
            paired_losses(
                rows[:-1], "model", "baseline"
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
