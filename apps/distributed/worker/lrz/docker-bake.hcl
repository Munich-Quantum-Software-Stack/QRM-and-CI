# Copyright (c) 2026 MQSS Maintainers
# All rights reserved.
#
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

variable "LRZ_DEVICE_REPOSITORY" {
  default = "https://github.com/Munich-Quantum-Software-Stack/MQSS-QDMI-Devices-Suite.git"
}

variable "LRZ_DEVICE_REVISION" {
  default = "e28566d0514631cb6d662d42fbb68dd85fb9e198"
}

variable "LRZ_QDMI_VERSION" {
  default = "1.3.2"
}

variable "IMAGE_NAME_DISTRIBUTED_WORKER_LRZ" {
  default = "qrmci-distributed-worker-lrz"
}

target "_lrz-qdmi-driver" {
  inherits = ["_common"]
  target   = "qdmi-driver-artifact"

  args = {
    QDMI_VERSION = LRZ_QDMI_VERSION
  }
}

target "_lrz-device" {
  inherits   = ["_common"]
  dockerfile = "apps/distributed/worker/lrz/Dockerfile"
  target     = "lrz-device-artifact"

  contexts = {
    build-environment = "target:_build-environment"
  }

  args = {
    LRZ_DEVICE_REPOSITORY = LRZ_DEVICE_REPOSITORY
    LRZ_DEVICE_REVISION   = LRZ_DEVICE_REVISION
  }
}

target "worker-lrz" {
  inherits   = ["_common"]
  dockerfile = "apps/distributed/worker/Dockerfile"
  target     = "runtime-worker"

  contexts = {
    worker-base      = "target:_worker-base"
    qdmi-driver      = "target:_lrz-qdmi-driver"
    device-artifacts = "target:_lrz-device"
  }

  args = {
    QDMI_VERSION       = LRZ_QDMI_VERSION
    QDMI_DEVICE_LIB    = "liblrz_device.so"
    QDMI_DEVICE_PREFIX = "LRZ"
  }

  tags = [
    "${IMAGE_NAME_DISTRIBUTED_WORKER_LRZ}:${IMAGE_TAG_DISTRIBUTED}"
  ]
}
