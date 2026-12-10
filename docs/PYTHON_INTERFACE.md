# Native Python Research Interface

MarketMind exposes its existing C++ simulation engine
through a pybind11 extension module.

Python orchestrates experiments without duplicating
the native matching, settlement, or replay algorithms.

## Build

Activate the project virtual environment.

    python -m pip install -r requirements-native.txt

    cmake -S . -B build/python-bindings -G Ninja \
        -DCMAKE_BUILD_TYPE=Release \
        -DBUILD_TESTING=ON \
        -DMARKETMIND_BUILD_PYTHON=ON \
        -DPython_EXECUTABLE="$(command -v python)" \
        -Dpybind11_DIR="$(python -m pybind11 --cmakedir)"

    cmake --build build/python-bindings --parallel 4

    ctest --test-dir build/python-bindings \
        --output-on-failure

For macOS and Linux, expose the local extension and package:

    export PYTHONPATH="$PWD/build/python-bindings/python:$PWD"

    python scripts/demo_counterfactual.py

## API

- Simulation: funding, scheduling, stepping and observation.
- Order: immutable Python-facing order fields.
- EventResult: structured action outcome and execution details.
- Checkpoint: opaque, in-memory simulation checkpoint.
- Simulation.from_checkpoint: independent restored branch.

Python receives value objects for account and exchange
observations. No mutable native order-book pointers are exposed.

## Validation

Python tests cover event processing, financial conservation,
checkpoint replay, counterfactual isolation, source lifetime,
invalid inputs and scheduler sequence preservation.

## Limitations

The native build is optional; the C++-only build remains
independent of Python.

The initial interface targets CPython on macOS and Linux.
Python wheels and Windows packaging are not yet provided.

The Python GIL remains held during native calls.
Shared concurrent simulation access is not supported.

The bindings are intended for correctness-first integration.
Python boundary overhead and batched execution require
separate performance benchmarks.

PyTorch, Gymnasium, stochastic agents, external financial
data, and persistent checkpoints remain future milestones.
