# syntax=docker/dockerfile:1.7

# Copyright (c) 2026 MQSS Maintainers
# All rights reserved.
#
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

FROM build-environment AS lrz-device

ARG LRZ_DEVICE_REPOSITORY
ARG LRZ_DEVICE_REVISION

RUN --mount=type=secret,id=github_token \
    --mount=type=cache,target=/root/.cache/ccache,sharing=locked \
    set -eu; \
    if [ -s /run/secrets/github_token ]; then \
        export GIT_CONFIG_COUNT=1; \
        export GIT_CONFIG_KEY_0=http.https://github.com/.extraheader; \
        export GIT_CONFIG_VALUE_0="AUTHORIZATION: basic $(printf 'x-access-token:%s' "$(cat /run/secrets/github_token)" | base64 -w0)"; \
    fi; \
    git init /workspace/lrz; \
    git -C /workspace/lrz remote add origin \
        "${LRZ_DEVICE_REPOSITORY}"; \
    git -C /workspace/lrz fetch --depth=1 origin \
        "${LRZ_DEVICE_REVISION}"; \
    git -C /workspace/lrz checkout --detach FETCH_HEAD; \
    test "$(git -C /workspace/lrz rev-parse HEAD)" = \
        "${LRZ_DEVICE_REVISION}"; \
    cmake -S /workspace/lrz -B /workspace/lrz/build -G Ninja \
        -DCMAKE_BUILD_TYPE=Release \
        -DCMAKE_SKIP_RPATH=ON \
        -DBUILD_MODULE=lrz \
        -DBUILD_BACKEND_TESTS=OFF \
        -DBUILD_DOCUMENTATION=OFF \
        -DCMAKE_C_COMPILER_LAUNCHER=ccache \
        -DCMAKE_CXX_COMPILER_LAUNCHER=ccache; \
    cmake --build /workspace/lrz/build \
        --target lrz_device --parallel "$(nproc)"; \
    mkdir -p /artifacts/device; \
    for lib in liblrz_device.so libmqss_client.so; do \
        path="$(find /workspace/lrz/build -type f -name "${lib}")"; \
        test -f "${path}"; \
        install -m 755 "${path}" /artifacts/device/; \
    done

FROM scratch AS lrz-device-artifact

COPY --from=lrz-device /artifacts/device/ /
