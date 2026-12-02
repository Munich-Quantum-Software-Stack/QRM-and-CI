# syntax=docker/dockerfile:1.7

# Copyright (c) 2026 MQSS Maintainers
# All rights reserved.
#
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

FROM ubuntu:26.10 AS planqc-device

ARG PLANQC_ARTIFACT_REPOSITORY
ARG PLANQC_ARTIFACT_REVISION
ARG PLANQC_DEVICE_VERSION

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        git ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN --mount=type=secret,id=github_token,required=true \
    set -eu; \
    token="$(cat /run/secrets/github_token)"; \
    auth="$(printf 'x-access-token:%s' "${token}" | base64 -w0)"; \
    export GIT_CONFIG_COUNT=1; \
    export GIT_CONFIG_KEY_0=http.https://github.com/.extraheader; \
    export GIT_CONFIG_VALUE_0="AUTHORIZATION: basic ${auth}"; \
    git init /workspace/artifacts; \
    git -C /workspace/artifacts remote add origin \
        "${PLANQC_ARTIFACT_REPOSITORY}"; \
    git -C /workspace/artifacts fetch --depth=1 origin \
        "${PLANQC_ARTIFACT_REVISION}"; \
    git -C /workspace/artifacts checkout --detach FETCH_HEAD; \
    test "$(git -C /workspace/artifacts rev-parse HEAD)" = \
        "${PLANQC_ARTIFACT_REVISION}"; \
    cd "/workspace/artifacts/planqc/${PLANQC_DEVICE_VERSION}"; \
    sha256sum --check SHA256SUMS; \
    mkdir -p /artifacts/device; \
    install -m 755 libplanqc-qdmi-device.so /artifacts/device/; \
    rm -rf /workspace/artifacts

FROM scratch AS planqc-device-artifact

COPY --from=planqc-device /artifacts/device/ /
