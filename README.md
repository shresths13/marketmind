# MARKETMIND


## Product Demonstration

[▶ Watch the MarketMind demo (55 seconds)](docs/demo/MarketMind_Demo.mp4)

The demonstration showcases interactive counterfactual execution analysis, native C++ execution evidence, and broker-connected Alpaca paper trading with virtual capital.


### Financial AI Reliability Laboratory

**High-performance native simulation. Quantitative intelligence.
Counterfactual AI debugging.**

![C++20](https://img.shields.io/badge/C%2B%2B-20-00599C)
![Python](https://img.shields.io/badge/Python-3.12-3776AB)
![AI](https://img.shields.io/badge/Research-AI%2FML-7C3AED)
![Docker](https://img.shields.io/badge/Deployment-Docker-2496ED)
![CI](https://github.com/shresths13/marketmind/actions/workflows/ci.yml/badge.svg)

[Research Paper](research/paper/marketmind-paper.pdf) |
[Architecture](research/figures/system-architecture.png) |
[API Documentation](docs/API.md) |
[Deployment](docs/DEPLOYMENT.md)

## Overview

MarketMind is an integrated financial AI research framework
combining a deterministic C++20 exchange simulator,
quantitative machine learning, reinforcement learning,
adversarial stress testing, and counterfactual decision analysis.

Its central capability is a financial AI Time Machine:
restore an exact simulation checkpoint, intervene in an
agent's decision, and independently evaluate alternative
execution trajectories.

## Interactive research terminal

![MarketMind interactive research terminal](docs/images/dashboard.png)

*Deterministic financial AI replay with interactive decision-level
intervention and independent native checkpoint restoration.*


## Broker-connected paper trading

MarketMind extends its native financial AI research
environment with an integrated Alpaca Paper Trading
terminal, supporting broker-connected portfolio monitoring
and explicitly confirmed virtual order execution.

### Brokerage engineering

- Account equity, cash, buying power and position monitoring.
- Risk-controlled limit-order submission and cancellation.
- Persistent SQLite execution ledger and lifecycle auditing.
- Restart-safe and concurrent order deduplication using a shared ledger.
- Broker-side reconciliation of uncertain order outcomes.
- Paper-only endpoint, sanitized errors and optional credentials.
- Unified research and brokerage navigation.

### Verified brokerage lifecycle

| Validation | Observed result |
|---|---|
| External paper brokerage authentication | Passed |
| Order submission | Accepted |
| Broker reconciliation | Successful |
| Cancellation request | Accepted |
| Final order status | Canceled |
| Filled shares | 0 |
| Persistent audit events | 7 |
| Real capital used | $0 |

The December 11, 2026 validation used a deliberately
low-priced virtual limit order to verify submission,
reconciliation and cancellation rather than profitability.

### Release verification

- 204 passing Python regression tests, including
  42 brokerage and interface tests.
- 30 concurrent HTTP deployment requests passed.
- Non-root Docker runtime.
- Persistent storage verified across container recreation.
- Cross-platform GitHub Actions validation passed.

Paper brokerage remains optional. Research functionality
does not require brokerage credentials, and interactive
order execution is disabled by default.

See the [brokerage architecture, configuration and limitations](docs/PAPER_BROKERAGE.md).

The original research architecture and technical report
describe the native simulation and experimental research
subsystem. Broker-reported paper orders are separate
from native simulated research fills.

## Research highlights

| Metric | Experimental result |
|---|---:|
| Native event-step throughput | 4,145,622/s |
| Historical-ID optimization | 300.72x |
| Additional two-phase execution speedup | Up to 2.32x |
| Historical market quotes collected | 3,383,424 |
| Historical-path policy evaluations | 11,565 |
| Counterfactual rollouts | 10,366 |
| Adversarial scenario evaluations | 5,000 |
| Held-out volatility MAE improvement | 13.42% |
| Python regression tests at validated revision | 204 |
| CTest targets | 10 |
| Hosted cross-platform CI jobs | 5/5 passed |

Performance measurements are workload-specific.
Historical execution experiments use simulated fills,
not actual trading outcomes.

## System architecture

![System architecture](research/figures/system-architecture.png)

### Native systems engineering

- C++20 price-time priority matching engine.
- Deterministic discrete-event simulation.
- Atomic financial settlement and transaction rollback.
- Cash and inventory conservation invariants.
- Pre-trade capital reservation and ownership controls.
- Independent native checkpoint restoration.
- Two-phase exchange execution.
- Python interoperability through pybind11.

### Financial data infrastructure

- Alpaca IEX historical prices and bid-ask quotes.
- REST and WebSocket market data ingestion.
- Automatic reconnection and duplicate detection.
- Point-in-time financial event journals.
- Public SEC EDGAR ownership disclosures.
- Calendar-aware financial feature engineering.
- Dataset integrity and provenance validation.

### Machine learning and AI research

- Ridge regression, random forests and gradient boosting.
- Purged chronological evaluation.
- Temporal block-bootstrap statistical analysis.
- Tabular Q-learning and neural fitted-Q iteration.
- Conservative risk-aware policy selection.
- Evolutionary adversarial scenario discovery.
- Counterfactual decision-level failure localization.
- Historical quote-driven distribution-shift evaluation.

## Financial AI Time Machine

MarketMind enables researchers to rewind individual execution
decisions and explore alternative outcomes using independent
native C++ simulation branches.

In a discovered synthetic failure scenario:

| Execution outcome | Shortfall |
|---|---:|
| Original Q-learning trajectory | 43 ticks/share |
| Counterfactual trajectory | 7 ticks/share |
| Realized reduction | 83.72% |

![Counterfactual debugging](research/figures/counterfactual-debugging.png)

This is a retrospective intervention in one synthetic episode,
not a general performance or profitability claim.

![Counterfactual execution comparison](docs/images/counterfactual.png)

*Independent execution branches under an alternative market
scenario and guarded Q-learning policy.*

## High-performance transaction engineering

Two optimization stages eliminate redundant historical-ID
copying and replace exchange cloning with two-phase execution.

![Performance benchmarks](research/figures/performance-speedups.png)

The largest measured paired median speedup was 300.72x
under the large-history workload.

Benchmark methodology includes alternating execution order,
warm-up exclusions, correctness checks, retained measurements,
and differential validation.

Event-step throughput excludes networking and is not
end-to-end exchange throughput.

[Performance methodology](docs/PERFORMANCE.md) |
[Paired benchmarks](docs/PAIRED_PERFORMANCE.md) |
[Two-phase execution results](docs/ACTIVE_STATE_RESULTS.md)

## Quantitative machine learning

Five forecasting models were evaluated across AAPL,
MSFT, NVDA, TSLA, and SPY.

| Model | Held-out MAE (basis points) |
|---|---:|
| Historical 5-day | 112.730 |
| Historical 20-day | 97.488 |
| Gradient boosting | 89.563 |
| Random forest | 88.696 |
| Ridge regression | 84.406 |

Ridge regression was selected on validation performance
and achieved a 13.42% held-out MAE improvement over
the 20-day historical baseline.

![Volatility forecasting](research/figures/volatility-forecasting.png)

### Statistical robustness

The frozen forecasts were evaluated across 143 trading
dates and 715 held-out observations.

| Bootstrap block | Approximate 95% improvement interval |
|---|---|
| 5 sessions | 7.15% to 20.12% |
| 10 sessions | 6.04% to 20.94% |
| 20 sessions | 5.44% to 20.79% |

![Statistical robustness](research/figures/volatility-robustness.png)

## Adversarial AI

MarketMind searches for scenarios in which learned
execution policies exhibit costly failures.

| Search method | Mean maximum discovered excess cost |
|---|---:|
| Random search | 17.733 ticks/share |
| Evolutionary search | 30.300 ticks/share |

Evolutionary search discovered more severe failures
across all five budget-matched paired runs.

![Adversarial search](research/figures/adversarial-failure-discovery.png)

## Reinforcement learning and distribution shift

MarketMind investigates the reliability of learned
execution policies under changing market conditions.

The experiments retain negative findings, including
underperformance against simpler execution baselines,
neural generalization failures, and substantial tail risks.

![Execution policy reliability](research/figures/execution-policy-reliability.png)

![Neural generalization](research/figures/neural-policy-generalization.png)

![Empirical quote reliability](research/figures/empirical-quote-reliability.png)

The objective is to understand and diagnose financial AI
failures rather than selectively report favorable results.

## Quick start

Docker Engine or Docker Desktop with Compose is required.

```bash
docker compose up --build -d
docker compose ps
```

| Service | Local address |
|---|---|
| Unified research and brokerage terminal | http://127.0.0.1:8503 |
| REST API | http://127.0.0.1:8001 |
| Interactive API documentation | http://127.0.0.1:8001/docs |

```bash
curl http://127.0.0.1:8001/health
```

The packaged synthetic demonstrations require no live
financial data credentials.

Stop the services:

```bash
docker compose down
```

[Native Python interface](docs/PYTHON_INTERFACE.md) |
[Deployment guide](docs/DEPLOYMENT.md)

## Verification infrastructure

- C++ and Python regression testing.
- Debug and Release configurations.
- Differential execution validation.
- AddressSanitizer and UndefinedBehaviorSanitizer.
- Financial conservation and replay invariants.
- Interactive UI regression testing.
- Versioned REST API validation.
- Non-root Docker runtime.
- Concurrent HTTP deployment smoke tests.

| Hosted CI configuration | Verified result |
|---|---|
| Ubuntu Debug | Passed |
| Ubuntu Release | Passed |
| macOS Debug | Passed |
| macOS Release | Passed |
| Linux x86-64 container deployment | Passed |

Results refer to the previously validated engineering revision.

## Research and reproducibility

**MarketMind: A High-Performance Counterfactual Simulation
Framework for Financial AI Reliability and Adversarial
Failure Discovery**

[Read the technical research report](research/paper/marketmind-paper.pdf) |
[LaTeX source](research/paper/marketmind-paper.tex)

The independent technical report documents mathematical
methodology, architecture, experimental results,
related literature, and reproducibility procedures.

Research protocols:

- [Volatility forecasting](research/VOLATILITY_EXPERIMENT.md)
- [Statistical robustness](research/VOLATILITY_ROBUSTNESS.md)
- [Execution reinforcement learning](research/EXECUTION_RL.md)
- [Counterfactual debugging](research/COUNTERFACTUAL_DEBUGGER.md)
- [Adversarial search](research/ADVERSARIAL_SEARCH.md)
- [Neural execution](research/NEURAL_EXECUTION.md)
- [Historical replay](research/HISTORICAL_EXECUTION_REPLAY.md)
- [Empirical quote replay](research/EMPIRICAL_QUOTE_REPLAY.md)

Regenerate research figures:

```bash
python -m pip install -r requirements-figures.txt
python scripts/plot_performance.py
python scripts/plot_architecture.py
python scripts/plot_research.py
```

Experimental figure regeneration requires the relevant
locally generated research reports.

Historical data collection requires appropriate provider
credentials and permissions.

## Research limitations

MarketMind is an independent research system, not a
peer-reviewed publication or production trading platform.

Historical quote coverage is limited to IEX.
Execution fills remain simulated.
Counterfactual alternatives use hindsight.
Forecasting results are retrospective.
Live stock streaming requires further verification.
Independent hardware benchmark replication remains future work.
Public ownership disclosures do not establish illegal activity.
No real-money order routing or trading profitability is claimed.

## Author

**Shresth Singh**

Computer Science and Statistics & Data Science,
University of Massachusetts Amherst.

[GitHub](https://github.com/shresths13) |
[LinkedIn](https://www.linkedin.com/in/shresthsingh/)

## Copyright

Copyright © 2026 Shresth Singh. All rights reserved.

MarketMind is publicly available for portfolio and
technical evaluation purposes. No open-source license
is granted. Third-party materials remain subject to
their respective terms.
