# syntax=docker/dockerfile:1.7

# Copyright (c) 2026 MQSS Maintainers
# All rights reserved.
#
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

FROM worker-base AS runtime-worker

ARG QDMI_VERSION
ARG QDMI_DEVICE_LIB
ARG QDMI_DEVICE_PREFIX

USER root

COPY --from=qdmi-driver / /usr/local/lib/qrmci/
COPY --from=device-artifacts / /usr/local/lib/qrmci/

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

# --- Versioned worker image ------------------------------------
FROM runtime-worker AS runtime-worker-versioned

COPY --from=build-metadata --chmod=0444 \
    /build-info.json /usr/local/share/qrmci/build-info.json
