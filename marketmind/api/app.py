"""MarketMind versioned financial research API."""

from fastapi import FastAPI, HTTPException

from marketmind.api.schemas import (
    ReplayRequest,
    ReplayResponse,
)

from marketmind.api.service import (
    InvalidIntervention,
    UnknownResource,
    replay,
)

from marketmind.ui.replay import (
    load_cases,
    load_policies,
)


app = FastAPI(
    title="MarketMind Research API",
    version="0.1.0",
    description=(
        "Native counterfactual execution research. "
        "Synthetic market scenarios only. "
        "No real-money trading."
    ),
)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "service": "marketmind",
        "api_version": "v1",
    }


@app.get("/v1/scenarios")
def scenarios():
    return [
        {
            "name": name,
            "decisions": len(tape),
            "market_type": "synthetic",
        }
        for name, tape in load_cases().items()
    ]


@app.get("/v1/policies")
def policies():
    return [
        {"name": name}
        for name in load_policies()
    ]


@app.post(
    "/v1/replay",
    response_model=ReplayResponse,
)
def execute_replay(request: ReplayRequest):
    try:
        return replay(request)

    except UnknownResource as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except InvalidIntervention as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
