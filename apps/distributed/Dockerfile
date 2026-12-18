# syntax=docker/dockerfile:1.7
# ==========================================
# Common build environment
# ==========================================
ARG DEPS_IMAGE=ghcr.io/munich-quantum-software-stack/mqss-quantum-compilation-suite/mqssci-deps:llvm22.1.0-cudaq0.15.0-catalyst0.15.0
ARG QDMI_VERSION=1.3.3

FROM ${DEPS_IMAGE}-${TARGETARCH} AS deps

FROM ubuntu:26.10 AS build-environment

USER root
ENV DEBIAN_FRONTEND=noninteractive

WORKDIR /workspace

# --- Build toolchain & dev headers -------------------------------------
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    g++ \
    cmake \
    ninja-build \
    ccache \
    git \
    pkg-config \
    ca-certificates \
    curl \
    gnupg \
    lsb-release \
    librabbitmq-dev \
    libcurl4-openssl-dev \
    libspdlog-dev \
    nlohmann-json3-dev \
    libfmt-dev \
    libzstd-dev \
    libprotobuf-dev \
    protobuf-compiler \
    python3-dev \
    python3-pip \
    python-is-python3 \
    pybind11-dev \
    libboost-dev \
    libboost-chrono-dev \
    libboost-graph-dev \
    libz3-dev \
    doxygen \
    graphviz \
    libgtest-dev \
    && rm -rf /var/lib/apt/lists/*

ENV CCACHE_DIR=/root/.cache/ccache

# ==========================================
# QRM&CI builder
# ==========================================
FROM build-environment AS builder

# --- External toolchains (Needed for MQSSCI) ------------
COPY --from=deps /opt/deps /opt/deps
ENV LLVM_DIR=/opt/deps/llvm/lib/cmake/llvm \
    MLIR_DIR=/opt/deps/llvm/lib/cmake/mlir \
    CUDAQ_INSTALL_PREFIX=/opt/deps/cudaq \
    CATALYST_INSTALL_PREFIX=/opt/deps/catalyst

# --- QRM&CI and dependencies build -----------------------------------------
# github_token is an optional BuildKit secret (see scripts/build.py and docker-bake.hcl): when
# provided, it authenticates the FetchContent git clones (e.g. MQSS-Submitter) over
# HTTPS via a per-process git config override -- never written to disk, so it
# never lands in an image layer. Without the secret the clones fall back to
# unauthenticated HTTPS, which only works while those repositories are public.
RUN --mount=type=secret,id=github_token \
    --mount=type=bind,source=.,target=/workspace/src,rw=false \
    --mount=type=cache,target=/root/.cache/ccache,sharing=locked \
    if [ -s /run/secrets/github_token ]; then \
    export GIT_CONFIG_COUNT=1 \
    GIT_CONFIG_KEY_0="http.https://github.com/.extraheader" \
    GIT_CONFIG_VALUE_0="AUTHORIZATION: basic $(printf 'x-access-token:%s' "$(cat /run/secrets/github_token)" | base64 -w0)"; \
    fi && \
    cmake -S /workspace/src -B /workspace/build -G Ninja \
    -DCMAKE_BUILD_TYPE=Release \
    -DBUILD_QDMI_EXAMPLES=ON \
    -DMQSS_SUBMITTER_BUILD_DRIVER=ON \
    -DCMAKE_C_COMPILER_LAUNCHER=ccache \
    -DCMAKE_CXX_COMPILER_LAUNCHER=ccache \
    && cmake --build /workspace/build --target qrmcid-distributed-selector --parallel $(nproc) \
    && cmake --build /workspace/build --target qrmcid-distributed-worker   --parallel $(nproc) \
    && cmake --build /workspace/build --target mqss-opt            --parallel $(nproc)

# ==========================================
# QDMI driver build (selected by worker)
# ==========================================
# MQSSCI currently links against libqdmi_example_driver.so.
# Provide a compatibility symlink to the selected MQSS QDMI driver
# instead of packaging the QDMI example driver implementation.
FROM builder AS qdmi-driver

ARG QDMI_VERSION

RUN --mount=type=bind,source=.,target=/workspace/src,rw=false \
    --mount=type=cache,target=/root/.cache/ccache,sharing=locked \
    set -eu; \
    test -n "${QDMI_VERSION}"; \
    driver_target="mqss_qdmi_driver_v$(echo "${QDMI_VERSION}" | tr '.' '_')"; \
    cmake --build /workspace/build \
        --target "${driver_target}" --parallel "$(nproc)"; \
    driver_lib="$(find /workspace/build -type f \
        -name "lib${driver_target}.so")"; \
    test -f "${driver_lib}"; \
    mkdir -p /artifacts/qdmi-driver; \
    install -m 755 "${driver_lib}" /artifacts/qdmi-driver/; \
    ln -s "lib${driver_target}.so" \
        /artifacts/qdmi-driver/libqdmi_example_driver.so

# --- QDMI driver artifact export --------------------------------------
FROM scratch AS qdmi-driver-artifact

COPY --from=qdmi-driver /artifacts/qdmi-driver/ /

# ==========================================
# STAGE 2a: Selector runtime
# ==========================================
FROM ubuntu:26.10 AS runtime-selector

ENV DEBIAN_FRONTEND=noninteractive

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends \
    libboost-chrono1.90.0 \
    libprotobuf32t64 \
    librabbitmq4 \
    libcurl4t64 \
    libspdlog1.15 \
    libfmt10 \
    libssl4 \
    libzstd1 \
    libc6 \
    libgcc-s1 \
    libstdc++6 \
    zlib1g \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

ARG USERNAME=qrmci
ARG USER_UID=1001
ARG USER_GID=$USER_UID

ENV HOME=/home/${USERNAME} \
    QRMCI_LOG_DIR=/home/${USERNAME}/logs \
    QRMCI_AMQP_HOST=localhost \
    LD_LIBRARY_PATH=/usr/local/lib/qrmci:/usr/local/lib \
    PATH=/usr/local/bin:${PATH}

RUN groupadd --gid ${USER_GID} ${USERNAME} \
    && useradd --uid ${USER_UID} --gid ${USER_GID} -m ${USERNAME} -s /bin/bash \
    && mkdir -p ${HOME}/logs /usr/local/lib/qrmci \
    && chown -R ${USER_UID}:${USER_GID} ${HOME} /usr/local/lib/qrmci

COPY --from=builder --chown=${USER_UID}:${USER_GID} \
    /workspace/build/apps/distributed/qrmcid-distributed-selector \
    /usr/local/bin/

COPY --from=builder --chown=${USER_UID}:${USER_GID} \
    /workspace/build/libqrmci* \
    /workspace/build/_deps/mqss_submitter-build/src/libmqss_submitter.so \
    /workspace/build/_deps/mqss_scheduler-build/libscheduler.so \
    /workspace/build/_deps/mqssci-build/lib/Dialects/libMQSS* \
    /workspace/build/_deps/mqssci-build/lib/MQSSCIInterfaces/libMQSS* \
    /workspace/build/_deps/mqssci-build/lib/Passes/CodeGen/libMQSS* \
    /workspace/build/_deps/mqssci-build/lib/Passes/Transforms/libMQSS* \
    /workspace/build/_deps/mqssci-build/lib/Passes/Pipelines/libMQSS* \
    /workspace/build/_deps/mqssci-build/lib/Translation/libMQSS* \
    /workspace/build/_deps/mqt-core-build/src/na/libmqt-core-na* \
    /workspace/build/_deps/mqt-core-build/src/ir/libmqt-core-ir* \
    /workspace/build/_deps/mqt-core-build/src/dd/libmqt-core-dd* \
    /workspace/build/_deps/mqt-core-build/src/zx/libmqt-core-zx* \
    /workspace/build/_deps/mqt-core-build/src/circuit_optimizer/libmqt-core-circuit-optimizer* \
    /workspace/build/_deps/mqt-core-build/src/algorithms/libmqt-core-algorithms* \
    /workspace/build/_deps/mqt-qmap-build/src/sc/libmqt-qmap-sc* \
    /workspace/build/_deps/mqt-qmap-build/src/sc/heuristic/libmqt-qmap-sc-heuristic* \
    /workspace/build/_deps/mqt-qcec-build/src/libmqt-* \
    /workspace/build/_deps/mqssci-build/lib/Passes/Verification/libMQSS* \
    /workspace/build/_deps/mqssintegrationdeploymentframework-build/libmqss_*.so \
    /workspace/build/_deps/simple_amqp_client-build/libSimple* \
    /usr/local/lib/qrmci/

COPY --from=qdmi-driver /artifacts/qdmi-driver/ /usr/local/lib/qrmci/

USER ${USERNAME}
WORKDIR ${HOME}

ENTRYPOINT ["/usr/local/bin/qrmcid-distributed-selector"]

# --- Versioned selector image -----------------------------------------
FROM runtime-selector AS runtime-selector-versioned

COPY --from=build-metadata --chmod=0444 \
    /build-info.json /usr/local/share/qrmci/build-info.json


# ==========================================
# STAGE 2b: Worker runtime
# ==========================================
FROM ubuntu:26.10 AS runtime-worker

ENV DEBIAN_FRONTEND=noninteractive

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    apt-get update && apt-get install -y --no-install-recommends \
    libboost-chrono1.90.0 \
    libprotobuf32t64 \
    librabbitmq4 \
    libcurl4t64 \
    libspdlog1.15 \
    libfmt10 \
    libssl4 \
    libzstd1 \
    libc6 \
    libgcc-s1 \
    libstdc++6 \
    zlib1g \
    curl \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

ARG USERNAME=qrmci
ARG USER_UID=1001
ARG USER_GID=$USER_UID

ENV HOME=/home/${USERNAME} \
    QRMCI_LOG_DIR=/home/${USERNAME}/logs \
    QDMI_CONF=/home/${USERNAME}/qdmi.conf \
    QRMCI_AMQP_HOST=localhost \
    LD_LIBRARY_PATH=/usr/local/lib/qrmci:/usr/local/lib \
    PATH=/usr/local/bin:${PATH}

RUN groupadd --gid ${USER_GID} ${USERNAME} \
    && useradd --uid ${USER_UID} --gid ${USER_GID} -m ${USERNAME} -s /bin/bash \
    && mkdir -p ${HOME}/logs /usr/local/lib/qrmci \
    && chown -R ${USER_UID}:${USER_GID} ${HOME} /usr/local/lib/qrmci

COPY --from=builder --chown=${USER_UID}:${USER_GID} \
    /workspace/build/apps/distributed/qrmcid-distributed-worker \
    /workspace/build/bin/mqss-opt \
    /usr/local/bin/

COPY --from=builder --chown=${USER_UID}:${USER_GID} \
    /workspace/build/libqrmci* \
    /workspace/build/_deps/mqss_submitter-build/src/libmqss_submitter.so \
    /workspace/build/_deps/mqss_scheduler-build/libscheduler.so \
    /workspace/build/_deps/mqssci-build/lib/Dialects/libMQSS* \
    /workspace/build/_deps/mqssci-build/lib/MQSSCIInterfaces/libMQSS* \
    /workspace/build/_deps/mqssci-build/lib/Passes/CodeGen/libMQSS* \
    /workspace/build/_deps/mqssci-build/lib/Passes/Transforms/libMQSS* \
    /workspace/build/_deps/mqssci-build/lib/Passes/Pipelines/libMQSS* \
    /workspace/build/_deps/mqssci-build/lib/Translation/libMQSS* \
    /workspace/build/_deps/mqt-core-build/src/na/libmqt-core-na* \
    /workspace/build/_deps/mqt-core-build/src/ir/libmqt-core-ir* \
    /workspace/build/_deps/mqt-core-build/src/dd/libmqt-core-dd* \
    /workspace/build/_deps/mqt-core-build/src/zx/libmqt-core-zx* \
    /workspace/build/_deps/mqt-core-build/src/circuit_optimizer/libmqt-core-circuit-optimizer* \
    /workspace/build/_deps/mqt-core-build/src/algorithms/libmqt-core-algorithms* \
    /workspace/build/_deps/mqt-qmap-build/src/sc/libmqt-qmap-sc* \
    /workspace/build/_deps/mqt-qmap-build/src/sc/heuristic/libmqt-qmap-sc-heuristic* \
    /workspace/build/_deps/mqt-qcec-build/src/libmqt-* \
    /workspace/build/_deps/mqssci-build/lib/Passes/Verification/libMQSS* \
    /workspace/build/_deps/mqssintegrationdeploymentframework-build/libmqss_*.so \
    /workspace/build/_deps/simple_amqp_client-build/libSimple* \
    /usr/local/lib/qrmci/

USER ${USERNAME}
WORKDIR ${HOME}

ENTRYPOINT ["/usr/local/bin/qrmcid-distributed-worker"]
