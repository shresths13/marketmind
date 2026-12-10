# MarketMind Research API

A versioned REST interface to the native financial
counterfactual simulation service.

## Installation

Install the existing native and research requirements,
then install requirements-api.txt and requirements-demo.txt.

Build the native Python extension using the instructions
in PYTHON_INTERFACE.md.

From the repository root:

    export PYTHONPATH="$PWD/build/python-bindings/python:$PWD"

    python -m uvicorn marketmind.api.app:app \
        --host 127.0.0.1 --port 8000

Interactive documentation:

    http://127.0.0.1:8000/docs

## Example

    curl -X POST http://127.0.0.1:8000/v1/replay \
      -H 'Content-Type: application/json' \
      -d '{
        "scenario": "Evolutionary stress-test failure",
        "policy": "Original Q-learning",
        "step": 0,
        "action": "AGGRESSIVE"
      }'

The response includes original and counterfactual costs,
observable state, market trajectory, feasible alternative
outcomes and both native execution traces.

## Validation

- Unknown scenario or policy: HTTP 404.
- Invalid request or unavailable intervention: HTTP 422.
- Successful replay: HTTP 200.

Each request creates independent simulation state.
Original-action reproduction and order completion are
checked before a successful response is returned.

## Limitations

The API currently serves versioned synthetic cases only.

The service is intended for local research demonstrations.
It does not implement authentication, public rate limiting,
durable job storage or production operational guarantees.

The health endpoint indicates application liveness,
not comprehensive dependency readiness.

Counterfactual outcomes depend on realized future
market trajectories and therefore use hindsight.

No market orders or real-money transactions are supported.
