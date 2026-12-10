#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

mode="${1:-Release}"

case "$mode" in
    Debug|Release) ;;
    *)
        echo "Expected Debug or Release"
        exit 1
        ;;
esac

build_dir="build/ci-$mode"

native_option="$(python - <<'PY'
import re
from pathlib import Path

source = Path("CMakeLists.txt").read_text()

match = re.search(
    r'option\s*\(\s*([A-Za-z_][A-Za-z_0-9]*)'
    r'\s+"Build the native Python research interface"',
    source,
    re.IGNORECASE,
)

if not match:
    raise SystemExit("Native CMake option not found")

print(match.group(1))
PY
)"

echo "=== BUILD ENVIRONMENT ==="
uname -sm
python --version
cmake --version
ninja --version

echo "=== DEPENDENCY VALIDATION ==="
python -m pip check

echo "=== CONFIGURE $mode ==="

cmake -S . -B "$build_dir" \
    -G Ninja \
    -DCMAKE_BUILD_TYPE="$mode" \
    -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
    -DBUILD_TESTING=ON \
    "-D${native_option}=ON" \
    "-DPython_EXECUTABLE=$(python -c 'import sys; print(sys.executable)')" \
    "-Dpybind11_DIR=$(python -m pybind11 --cmakedir)"

echo "=== COMPILE ==="

cmake --build "$build_dir" --parallel 2

export PYTHONPATH="$PWD/$build_dir/python:$PWD"
export OMP_NUM_THREADS=1
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1

echo "=== NATIVE AND INTEGRATION TESTS ==="

ctest --test-dir "$build_dir" \
    --output-on-failure \
    --no-tests=error

echo "=== PYTHON REGRESSION TESTS ==="

python -m unittest discover \
    -s tests -p 'test_*.py'

echo "=== VALIDATION PASSED: $mode ==="
