import copy
import hashlib
import math
import unittest

from datetime import date, timedelta

import numpy as np

from marketmind.data.journal import canonical_json
from marketmind.research.features import FEATURE_NAMES

from marketmind.research.volatility import (
    arrays,
    chronological_split,
    metrics,
    fit_predict,
    verify_features,
)


def fixture():
    rows = []
    origin = date(2025, 1, 1)

    def day(i):
        return (
            origin + timedelta(days=i)
        ).isoformat()

    for i in range(20, 100):
        for symbol in ("A", "B"):
            volatility = 0.01 + i * 0.0001

            features = {
                name: volatility
                for name in FEATURE_NAMES
            }

            rows.append({
                "symbol": symbol,
                "feature_start": day(i - 20),
                "feature_date": day(i),
                "label_start": day(i + 1),
                "label_end": day(i + 5),
                "features": features,
                "target_volatility_5d": (
                    volatility * 1.05
                ),
            })

    return rows


class VolatilityTests(unittest.TestCase):

    def test_chronological_purging(self):
        split = chronological_split(fixture())

        self.assertLess(
            max(r["label_end"] for r in split["train"]),
            split["validation_start"],
        )

        self.assertLess(
            max(
                r["label_end"]
                for r in split["validation"]
            ),
            split["test_start"],
        )

        self.assertLess(
            max(r["label_end"] for r in split["refit"]),
            split["test_start"],
        )

        self.assertEqual(len(split["purged"]), 20)

    def test_partition_date_isolation(self):
        split = chronological_split(fixture())

        partitions = [
            {
                row["feature_date"]
                for row in split[name]
            }
            for name in (
                "train", "validation", "test"
            )
        ]

        self.assertFalse(
            partitions[0] & partitions[1]
        )

        self.assertFalse(
            partitions[1] & partitions[2]
        )

        self.assertEqual(
            sum(
                len(split[name])
                for name in (
                    "train", "validation",
                    "test", "purged",
                )
            ),
            160,
        )

    def test_duplicate_rejected(self):
        rows = fixture()

        with self.assertRaises(ValueError):
            chronological_split(rows + [rows[0]])

    def test_metrics(self):
        result = metrics(
            [0.01, 0.03],
            [0.02, 0.02],
        )

        self.assertAlmostEqual(
            result["mae"], 0.01
        )

        self.assertAlmostEqual(
            result["rmse"], 0.01
        )

        self.assertAlmostEqual(
            result["bias"], 0
        )

        self.assertGreaterEqual(
            result["qlike"], 0
        )

        perfect = metrics(
            [0.01, 0.02],
            [0.01, 0.02],
        )

        self.assertAlmostEqual(
            perfect["qlike"], 0
        )

    def test_invalid_inputs(self):
        rows = fixture()

        rows[0]["features"][
            FEATURE_NAMES[0]
        ] = math.nan

        with self.assertRaises(ValueError):
            arrays(rows)

        with self.assertRaises(ValueError):
            metrics([0.01], [-0.01])

    def test_dataset_integrity(self):
        dataset = {
            "feature_names": list(FEATURE_NAMES),
            "forecast_horizon_sessions": 5,
            "records": fixture(),
        }

        dataset["content_sha256"] = hashlib.sha256(
            canonical_json(dataset).encode("utf-8")
        ).hexdigest()

        self.assertTrue(verify_features(dataset))

        dataset["records"][0][
            "target_volatility_5d"
        ] = 999

        with self.assertRaises(ValueError):
            verify_features(dataset)

    def test_labels_do_not_affect_predictions(self):
        split = chronological_split(fixture())

        original = split["validation"]

        modified = copy.deepcopy(original)

        for row in modified:
            row["target_volatility_5d"] = 999

        first = fit_predict(
            split["train"], original
        )

        second = fit_predict(
            split["train"], modified
        )

        for name in first:
            np.testing.assert_allclose(
                first[name],
                second[name],
            )

            self.assertTrue(
                np.isfinite(first[name]).all()
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
