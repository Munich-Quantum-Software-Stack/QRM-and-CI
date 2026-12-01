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

FROM worker-base AS runtime-worker-planqc

ARG QDMI_VERSION
ARG QDMI_DEVICE_LIB
ARG QDMI_DEVICE_PREFIX

USER root

COPY --from=qdmi-driver / /usr/local/lib/qrmci/
COPY --from=planqc-device /artifacts/device/ /usr/local/lib/qrmci/

RUN set -eu; \
    driver_target="mqss_qdmi_driver_v$(echo "${QDMI_VERSION}" | tr '.' '_')"; \
    test -f "/usr/local/lib/qrmci/lib${driver_target}.so"; \
    test -f "/usr/local/lib/qrmci/${QDMI_DEVICE_LIB}"; \
    printf '/usr/local/lib/qrmci/%s %s\n' \
        "${QDMI_DEVICE_LIB}" "${QDMI_DEVICE_PREFIX}" \
        > "${QDMI_CONF}"; \
    chown qrmci:qrmci "${QDMI_CONF}"

ENV QRMCI_SUBMITTER_QDMI_DRIVER=/usr/local/lib/qrmci/libqdmi_example_driver.so

USER qrmci

# --- Versioned PLANQC worker image ------------------------------------
FROM runtime-worker-planqc AS runtime-worker-planqc-versioned

COPY --from=build-metadata --chmod=0444 \
    /build-info.json /usr/local/share/qrmci/build-info.json
