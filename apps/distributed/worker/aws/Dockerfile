# syntax=docker/dockerfile:1.7

# Copyright (c) 2026 MQSS Maintainers
# All rights reserved.
#
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

FROM build-environment AS aws-device

ARG AWS_DEVICE_REPOSITORY
ARG AWS_DEVICE_VERSION

RUN --mount=type=cache,target=/root/.cache/ccache,sharing=locked \
    set -eu; \
    git clone --depth=1 --branch "${AWS_DEVICE_VERSION}" \
        "${AWS_DEVICE_REPOSITORY}" /workspace/aws; \
    cmake -S /workspace/aws -B /workspace/aws/build -G Ninja \
        -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_SKIP_RPATH=ON \
        -DBUILD_AMAZON_BRAKET_TESTS=OFF \
        -DBUILD_AMAZON_BRAKET_LIVE_TESTS=OFF \
        -DBUILD_AMAZON_BRAKET_SPANK_PLUGIN=OFF \
        -DENABLE_COVERAGE=OFF \
        -DCMAKE_C_COMPILER_LAUNCHER=ccache \
        -DCMAKE_CXX_COMPILER_LAUNCHER=ccache; \
    cmake --build /workspace/aws/build \
        --target amazon-braket-qdmi-device --parallel "$(nproc)"; \
    mkdir -p /artifacts/device; \
    cp -a /workspace/aws/build/src/libamazon-braket-qdmi-device.so* \
        /artifacts/device/; \
    test -f /artifacts/device/libamazon-braket-qdmi-device.so

FROM scratch AS aws-device-artifact

COPY --from=aws-device /artifacts/device/ /
