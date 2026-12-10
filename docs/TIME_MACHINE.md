# MarketMind Time Machine

An interactive counterfactual debugging interface for
financial execution policies.

## Start

From the repository root, using the existing native build:

    python -m pip install -r requirements-demo.txt

    export PYTHONPATH="$PWD/build/python-bindings/python:$PWD"

    python -m streamlit run marketmind/ui/app.py \
        --server.address 127.0.0.1 \
        --server.port 8502

## Functionality

- Select a previously discovered synthetic market failure.
- Switch between five financial execution policies.
- Restore the native simulation before a chosen decision.
- Execute an alternative action in an independent branch.
- Resume the original policy for the remaining decisions.
- Compare execution costs and remaining inventory.
- Verify that the original action reproduces the outcome.

The included demonstration uses versioned synthetic scenarios
and plain-JSON learned model weights.

No API credentials or historical provider data are required.

The Python replay service is separated from the Streamlit
presentation layer and can support a future REST API.

## Testing

The replay service has native integration tests.

Streamlit AppTest checks initial rendering, action selection,
deadline constraints, policy changes and scenario changes.

## Limitations

Interventions hold the exogenous market tape fixed.

The best realized alternative uses hindsight.

Execution prices and fills are simulated.

The application is a local research demonstration,
not a production trading system.

Historical provider-derived scenarios are not included
in the first portable demonstration.
