/*
 * Copyright (c) 2026 MQSS Maintainers
 * All rights reserved.
 *
 * SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
 */

// Author: Jorge Echavarria
#ifdef MQSS_ENABLE_PULSE
// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
#include "qrmci/PulseCompilation.h"
namespace mqss::qrmci {
// Reuse the suite library rather than invoking a separate translator process.
std::optional<std::string>
compilePulseSource(const std::string &source,
                   mqss::mqssci::PulseReadoutContract contract,
                   std::optional<double> targetDriveHz) {
  using namespace mqss::mqssci;
  CompilerOptions opts{NONE, QIRPULSE, false, contract, targetDriveHz};
  return MQSSCompiler::compilePulseSource(source, opts);
}
} // namespace mqss::qrmci
#endif
