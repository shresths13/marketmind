FROM python:3.12.16-slim-trixie AS base

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    OMP_NUM_THREADS=1 \
    OPENBLAS_NUM_THREADS=1 \
    MKL_NUM_THREADS=1

WORKDIR /opt/marketmind

FROM base AS build

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential ninja-build \
    && rm -rf /var/lib/apt/lists/*

RUN python -m venv /opt/build-tools \
    && /opt/build-tools/bin/pip install \
        --no-cache-dir cmake==4.5.1

COPY requirements*.txt ./

RUN python -m pip install --no-cache-dir \
        -r requirements-native.txt \
        -r requirements-research.txt \
        -r requirements-data.txt \
        -r requirements-demo.txt \
        -r requirements-api.txt \
    && python -m pip check

COPY . .

RUN /opt/build-tools/bin/cmake \
        -S . -B build/container \
        -G Ninja \
        -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
        -DBUILD_TESTING=ON \
        -DMARKETMIND_BUILD_PYTHON=ON \
        -DPython_EXECUTABLE=/usr/local/bin/python \
        -Dpybind11_DIR="$(python -m pybind11 --cmakedir)" \
    && /opt/build-tools/bin/cmake \
        --build build/container --parallel 2

ENV PYTHONPATH=/opt/marketmind/build/container/python:/opt/marketmind

RUN /opt/build-tools/bin/ctest \
        --test-dir build/container \
        --output-on-failure \
    && python -m unittest discover \
        -s tests -p 'test_*.py'

FROM base AS runtime

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        libstdc++6 libgcc-s1 libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home \
        --uid 10001 --user-group marketmind

COPY --from=build \
    /usr/local/lib/python3.12/site-packages/ \
    /usr/local/lib/python3.12/site-packages/

COPY --from=build \
    /opt/marketmind/build/container/python/ \
    /opt/marketmind/native/

COPY --from=build \
    /opt/marketmind/marketmind/ \
    /opt/marketmind/marketmind/

COPY --from=build \
    /opt/marketmind/research/results/ \
    /opt/marketmind/research/results/

COPY --from=build \
    /opt/marketmind/.streamlit/ \
    /opt/marketmind/.streamlit/

ENV PYTHONPATH=/opt/marketmind/native:/opt/marketmind

RUN install -d -m 700 -o 10001 -g 10001 \
    /home/marketmind/.marketmind/paper

USER 10001:10001

EXPOSE 8000 8502

CMD ["python", "-m", "uvicorn", "marketmind.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
