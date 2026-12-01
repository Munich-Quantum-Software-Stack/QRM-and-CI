# Copyright (c) 2026 MQSS Maintainers
# All rights reserved.
#
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

variable "PLANQC_ARTIFACT_REPOSITORY" {
  default = "https://github.com/Quantum-Pathway/third-party-artifacts.git"
}

variable "PLANQC_ARTIFACT_REVISION" {
  default = "fa06c2cbf51a0bee5ff98f4100283f5dab034822"
}

variable "PLANQC_DEVICE_VERSION" {
  default = "v0.4.2"
}

variable "PLANQC_QDMI_VERSION" {
  default = "1.3.2"
}

variable "IMAGE_NAME_DISTRIBUTED_WORKER_PLANQC" {
  default = "qrmci-distributed-worker-planqc"
}

target "_planqc-qdmi-driver" {
  inherits = ["_common"]
  target   = "qdmi-driver-artifact"

  args = {
    QDMI_VERSION = PLANQC_QDMI_VERSION
  }
}

target "worker-planqc" {
  inherits   = ["_common"]
  dockerfile = "apps/distributed/worker/planqc/Dockerfile"
  target     = "runtime-worker-planqc"

  contexts = {
    worker-base = "target:_worker-base"
    qdmi-driver = "target:_planqc-qdmi-driver"
  }

  args = {
    PLANQC_ARTIFACT_REPOSITORY = PLANQC_ARTIFACT_REPOSITORY
    PLANQC_ARTIFACT_REVISION   = PLANQC_ARTIFACT_REVISION
    PLANQC_DEVICE_VERSION      = PLANQC_DEVICE_VERSION
    QDMI_VERSION              = PLANQC_QDMI_VERSION
    QDMI_DEVICE_LIB           = "libplanqc-qdmi-device.so"
    QDMI_DEVICE_PREFIX        = "PLANQC"
  }

  tags = [
    "${IMAGE_NAME_DISTRIBUTED_WORKER_PLANQC}:${IMAGE_TAG_DISTRIBUTED}"
  ]
}
