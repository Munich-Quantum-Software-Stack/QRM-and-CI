# Copyright (c) 2026 MQSS Maintainers
# All rights reserved.
#
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception

variable "AWS_DEVICE_REPOSITORY" {
  default = "https://github.com/munich-quantum-software/amazon-braket-qdmi-device.git"
}

variable "AWS_DEVICE_VERSION" {
  default = "v1.2.1"
}

variable "AWS_QDMI_VERSION" {
  default = "1.3.3"
}

variable "IMAGE_NAME_DISTRIBUTED_WORKER_AWS" {
  default = "qrmci-distributed-worker-aws"
}

target "_aws-qdmi-driver" {
  inherits = ["_common"]
  target   = "qdmi-driver-artifact"

  args = {
    QDMI_VERSION = AWS_QDMI_VERSION
  }
}

target "_aws-device" {
  inherits   = ["_common"]
  dockerfile = "apps/distributed/worker/aws/Dockerfile"
  target     = "aws-device-artifact"

  contexts = {
    build-environment = "target:_build-environment"
  }

  args = {
    AWS_DEVICE_REPOSITORY = AWS_DEVICE_REPOSITORY
    AWS_DEVICE_VERSION    = AWS_DEVICE_VERSION
  }
}

target "worker-aws" {
  inherits   = ["_common"]
  dockerfile = "apps/distributed/worker/Dockerfile"
  target     = "runtime-worker"

  contexts = {
    worker-base      = "target:_worker-base"
    qdmi-driver      = "target:_aws-qdmi-driver"
    device-artifacts = "target:_aws-device"
  }

  args = {
    QDMI_VERSION       = AWS_QDMI_VERSION
    QDMI_DEVICE_LIB    = "libamazon-braket-qdmi-device.so"
    QDMI_DEVICE_PREFIX = "AMAZON_BRAKET"
  }

  tags = ["${IMAGE_NAME_DISTRIBUTED_WORKER_AWS}:${IMAGE_TAG_DISTRIBUTED}"]
}
