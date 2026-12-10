# Continuous Integration

MarketMind uses GitHub Actions to validate native
financial simulation, Python integration, machine learning
components, REST endpoints and container deployment.

## Validation matrix

| Environment | Configuration |
|---|---|
| Ubuntu 24.04 x86-64 | Debug |
| Ubuntu 24.04 x86-64 | Release |
| macOS 15 ARM64 | Debug |
| macOS 15 ARM64 | Release |
| Ubuntu 24.04 x86-64 | Docker deployment |

Every native build uses CMake, Ninja and CPython 3.12.

The deployment job builds the Linux runtime, checks
service health, verifies deterministic counterfactual
responses, submits concurrent HTTP requests and
checks non-root execution.

No financial API keys are required by CI.

## Local validation

Install all requirements files using the development
virtual environment, then run:

    bash scripts/ci_validate.sh Debug
    bash scripts/ci_validate.sh Release

The same validation script is used by hosted runners.

## Limitations

CI checks correctness, integration and portability.
It does not establish production availability,
security certification or production exchange throughput.

The deployment smoke test is not a load benchmark.

Primary Python dependencies are pinned. Python patch
versions, transitive packages, runner images and action
major-version tags may change.

Historical data requiring provider credentials is not
downloaded during CI. Portable synthetic fixtures are
used for automated testing.
