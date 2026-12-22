/*
 * Copyright (c) 2026 MQSS Maintainers
 * All rights reserved.
 *
 * SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
 */

// Author: Jorge Echavarria
#pragma once
#ifdef MQSS_ENABLE_PULSE
#include <MQSSCIInterfaces/MQSSCompiler.h>
namespace mqss::qrmci {
// Explicit compile-only API. Does not submit a task or assign a wire format.
std::optional<std::string>
compilePulseSource(const std::string &source,
                   mqss::mqssci::PulseReadoutContract contract,
                   std::optional<double> targetDriveHz = std::nullopt);
} // namespace mqss::qrmci
#endif
