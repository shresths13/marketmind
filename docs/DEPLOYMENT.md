# Containerized MarketMind

## Requirements

Docker Engine with Docker Compose.

No financial API credentials, historical market data,
host C++ compiler, or host Python installation are
required to build and launch the included synthetic demo.

## Build and launch

From the repository root:

    docker compose build api
    docker compose up -d --no-build --pull never --wait

Research terminal:

    http://127.0.0.1:8503

REST API documentation:

    http://127.0.0.1:8001/docs

## Architecture

A multi-stage Dockerfile compiles the native C++20
engine and Python extension inside Linux.

The build stage runs the native and Python regression
suites before creating the runtime image.

The runtime image excludes the C++ compiler,
build directories, local credentials, raw provider
data, and private research artifacts.

The API and Streamlit terminal use the same image
with separate processes and simulation state.

The frontend invokes the native replay service directly;
it does not depend on the REST service for rendering.

## Validation

With the services running, optionally use host Python:

    python scripts/smoke_deployment.py

This verifies HTTP connectivity, native execution,
repeatability, and concurrently submitted requests.

It is a correctness smoke test, not a throughput
benchmark or full browser integration test.

## Operations

    docker compose ps
    docker compose logs --tail=100
    docker compose down

## Security and limitations

Services run as a non-root user, with Linux capabilities
dropped and privilege escalation disabled.

Host ports bind to loopback only.

The API does not implement public authentication
or rate limiting. Do not expose it directly to
the public internet.

The image uses pinned Python and primary dependencies,
but transitive packages and operating-system packages
are not fully digest-locked.

Linux architectures require independent verification.

All included demonstrations are synthetic.
No real-money orders are supported.
