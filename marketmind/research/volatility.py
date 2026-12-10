"""Chronological evaluation of financial volatility forecasts."""

import hashlib
import math

from datetime import date

import numpy as np

from sklearn.ensemble import (
    HistGradientBoostingRegressor,
    RandomForestRegressor,
)
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from marketmind.data.journal import canonical_json
from marketmind.research.features import FEATURE_NAMES


SEED = 42
FLOOR = 1e-6
TARGET = "target_volatility_5d"


def verify_features(dataset):
    content = dict(dataset)
    expected = content.pop("content_sha256")

    actual = hashlib.sha256(
        canonical_json(content).encode("utf-8")
    ).hexdigest()

    if expected != actual:
        raise ValueError("Feature dataset integrity mismatch")

    if tuple(dataset["feature_names"]) != FEATURE_NAMES:
        raise ValueError("Unexpected feature schema")

    if dataset["forecast_horizon_sessions"] != 5:
        raise ValueError("Unexpected forecast horizon")

    return True


def chronological_split(rows):
    dates = sorted({
        row["feature_date"] for row in rows
    })

    if len(dates) < 30:
        raise ValueError("Insufficient research dates")

    identities = set()

    for row in rows:
        identity = (row["symbol"], row["feature_date"])

        if identity in identities:
            raise ValueError("Duplicate research observation")

        identities.add(identity)

        times = [
            date.fromisoformat(row[key])
            for key in (
                "feature_start",
                "feature_date",
                "label_start",
                "label_end",
            )
        ]

        if not times[0] <= times[1] < times[2] <= times[3]:
            raise ValueError("Invalid temporal ordering")

    validation_start = dates[int(len(dates) * 0.60)]
    test_start = dates[int(len(dates) * 0.80)]

    train = []
    validation = []
    test = []
    purged = []

    for row in sorted(
        rows,
        key=lambda r: (
            r["feature_date"],
            r["symbol"],
        ),
    ):
        day = row["feature_date"]
        label_end = row["label_end"]

        if day < validation_start:
            if label_end < validation_start:
                train.append(row)
            else:
                purged.append(row)

        elif day < test_start:
            if label_end < test_start:
                validation.append(row)
            else:
                purged.append(row)

        else:
            test.append(row)

    if not all((train, validation, test)):
        raise ValueError("Empty chronological partition")

    refit = [
        row for row in rows
        if row["feature_date"] < test_start
        and row["label_end"] < test_start
    ]

    return {
        "train": train,
        "validation": validation,
        "test": test,
        "purged": purged,
        "refit": refit,
        "validation_start": validation_start,
        "test_start": test_start,
    }


def arrays(rows):
    x = np.asarray([
        [
            row["features"][name]
            for name in FEATURE_NAMES
        ]
        for row in rows
    ], dtype=np.float64)

    y = np.asarray([
        row[TARGET] for row in rows
    ], dtype=np.float64)

    if not np.isfinite(x).all():
        raise ValueError("Nonfinite feature value")

    if not np.isfinite(y).all() or np.any(y < 0):
        raise ValueError("Invalid volatility target")

    return x, y


def metrics(actual, predicted):
    actual = np.asarray(actual, dtype=np.float64)
    predicted = np.asarray(predicted, dtype=np.float64)

    if (
        actual.shape != predicted.shape
        or actual.ndim != 1
        or actual.size == 0
    ):
        raise ValueError("Incompatible evaluation arrays")

    if (
        not np.isfinite(actual).all()
        or not np.isfinite(predicted).all()
        or np.any(actual < 0)
        or np.any(predicted < 0)
    ):
        raise ValueError("Invalid forecast values")

    error = predicted - actual

    actual_variance = np.maximum(actual, FLOOR) ** 2
    forecast_variance = np.maximum(predicted, FLOOR) ** 2

    ratio = actual_variance / forecast_variance

    return {
        "mae": float(np.mean(np.abs(error))),
        "rmse": float(np.sqrt(np.mean(error ** 2))),
        "bias": float(np.mean(error)),
        "qlike": float(np.mean(
            ratio - np.log(ratio) - 1
        )),
        "samples": int(actual.size),
    }


def models():
    return {
        "ridge": make_pipeline(
            StandardScaler(),
            Ridge(alpha=10.0),
        ),
        "gradient_boosting": (
            HistGradientBoostingRegressor(
                max_iter=150,
                learning_rate=0.05,
                max_leaf_nodes=15,
                min_samples_leaf=30,
                l2_regularization=1.0,
                early_stopping=False,
                random_state=SEED,
            )
        ),
        "random_forest": RandomForestRegressor(
            n_estimators=200,
            max_depth=8,
            min_samples_leaf=15,
            max_features=0.8,
            random_state=SEED,
            n_jobs=2,
        ),
    }


def fit_predict(train, evaluation):
    x_train, y_train = arrays(train)
    x_eval, _ = arrays(evaluation)

    predictions = {
        "historical_5d": x_eval[
            :, FEATURE_NAMES.index("volatility_5d")
        ],
        "historical_20d": x_eval[
            :, FEATURE_NAMES.index("volatility_20d")
        ],
    }

    for name, model in models().items():
        model.fit(x_train, y_train)

        predictions[name] = np.maximum(
            model.predict(x_eval), FLOOR
        )

    return predictions


def evaluate(rows, predictions):
    _, actual = arrays(rows)

    symbols = np.asarray([
        row["symbol"] for row in rows
    ])

    result = {}

    for name, predicted in predictions.items():
        by_symbol = {}

        for symbol in sorted(set(symbols)):
            mask = symbols == symbol

            by_symbol[str(symbol)] = metrics(
                actual[mask],
                predicted[mask],
            )

        result[name] = {
            "aggregate": metrics(actual, predicted),
            "by_symbol": by_symbol,
        }

    return result


def run_experiment(rows):
    split = chronological_split(rows)

    validation_predictions = fit_predict(
        split["train"],
        split["validation"],
    )

    validation = evaluate(
        split["validation"],
        validation_predictions,
    )

    winner = min(
        validation,
        key=lambda name: (
            validation[name]["aggregate"]["mae"],
            name,
        ),
    )

    baseline = min(
        ("historical_5d", "historical_20d"),
        key=lambda name: (
            validation[name]["aggregate"]["mae"],
            name,
        ),
    )

    test_predictions = fit_predict(
        split["refit"],
        split["test"],
    )

    test = evaluate(
        split["test"],
        test_predictions,
    )

    baseline_error = test[baseline]["aggregate"]["mae"]
    model_error = test[winner]["aggregate"]["mae"]

    improvement = (
        100 * (1 - model_error / baseline_error)
        if baseline_error > 0 else None
    )

    report = {
        "selection_metric": "validation_mae",
        "selected_model": winner,
        "selected_financial_baseline": baseline,
        "validation_start": split["validation_start"],
        "test_start": split["test_start"],
        "counts": {
            name: len(split[name])
            for name in (
                "train", "validation", "test",
                "purged", "refit",
            )
        },
        "validation": validation,
        "test": test,
        "selected_model_test_mae_improvement_pct": (
            improvement
        ),
    }

    predictions = []

    for i, row in enumerate(split["test"]):
        predictions.append({
            "symbol": row["symbol"],
            "feature_date": row["feature_date"],
            "label_end": row["label_end"],
            "actual": row[TARGET],
            "forecasts": {
                name: float(values[i])
                for name, values in test_predictions.items()
            },
        })

    return report, predictions
