/*
 * Copyright (c) 2026 MQSS Maintainers
 * All rights reserved.
 *
 * SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
 */

// Author: Jorge Echavarria
#include "CircuitFixtures.h"
#include "qrmci/PulseCompilation.h"

#include <gtest/gtest.h>
#include <optional>
#include <string>
#include <string_view>

namespace mqss::qrmci::test {
namespace {
using mqss::mqssci::CompilerOptions;
using mqss::mqssci::MQSSCompiler;
using mqss::mqssci::NONE;
using mqss::mqssci::PulseReadoutContract;
using mqss::mqssci::QIRPULSE;

// Synthetic, not a Euro-Q-Exa calibration.
constexpr PulseReadoutContract contract{7e9, .05, 2e-6, true, true};
} // namespace

TEST(PulseCompilation, NativeCompilerOutputAgreesWithQrmApi) {
  const auto source = readCircuitFixture("single-pulse.mlir");
  MQSSCompiler compiler;
  const auto result = compilePulseSource(source, contract);
  ASSERT_TRUE(result.has_value());
  const CompilerOptions opts{NONE, QIRPULSE, false, contract};
  EXPECT_EQ(result, compiler.compileSource(source, opts));
  EXPECT_NE(result->find("!qir.pulse.waveforms"), std::string::npos);
  EXPECT_NE(result->find("\"qir_profiles\"=\"pulse_profile\""),
            std::string::npos);
  EXPECT_NE(result->find("__quantum__qis__pulse__play__body"),
            std::string::npos);
}

TEST(PulseCompilation, ExplicitCorrectionIsIsolatedToDriveCarrier) {
  const auto source = readCircuitFixture("single-pulse.mlir");
  auto detuned = source;
  const std::string frequency = "frequency_hz = 5.000000e+09 : f64";
  const auto at = detuned.find(frequency);
  ASSERT_NE(at, std::string::npos);
  detuned.replace(at, frequency.size(), "frequency_hz = 5.100000e+09 : f64");
  const auto baseline = compilePulseSource(source, contract);
  const auto uncorrected = compilePulseSource(detuned, contract);
  ASSERT_TRUE(baseline.has_value());
  ASSERT_TRUE(uncorrected.has_value());
  EXPECT_NE(baseline, uncorrected);
  EXPECT_EQ(baseline, compilePulseSource(detuned, contract, 5e9));
}

// These are captures of native NVIDIA frontend output, not synthetic LLVM
// stand-ins. Compare the public QRM entry point and the compiler API.
TEST(PulseCompilation, AdditionalStaticPulseSequences) {
  struct Case {
    const char *name;
    unsigned plays, delays, shifts;
  };
  const Case cases[] = {{"readout", 0, 0, 0},
                        {"pair", 2, 0, 0},
                        {"delayed", 2, 1, 0},
                        {"shifted", 2, 0, 1},
                        {"ramsey", 2, 1, 1}};
  for (const auto &c : cases) {
    SCOPED_TRACE(c.name);
    const auto source =
        readCircuitFixture(std::string("pulse-") + c.name + ".mlir");
    const auto result = compilePulseSource(source, contract);
    ASSERT_TRUE(result);
    MQSSCompiler compiler;
    EXPECT_EQ(result, compiler.compileSource(
                          source, {NONE, QIRPULSE, false, contract}));
    auto count = [&](std::string_view word) {
      unsigned n = 0;
      for (size_t pos = 0; (pos = result->find(word, pos)) != std::string::npos;
           pos += word.size())
        ++n;
      return n;
    };
    EXPECT_EQ(count("call void @__quantum__qis__pulse__play__body"), c.plays);
    EXPECT_EQ(count("call void @__quantum__qis__pulse__delay__body"), c.delays);
    EXPECT_EQ(count("call void @__quantum__qis__pulse__shift__phase__body"),
              c.shifts);
    EXPECT_EQ(count("!qir.pulse.waveforms = !{}"), c.plays == 0 ? 1U : 0U);
  }
}

TEST(PulseCompilation, RejectsInvalidSourceContractAndFrequency) {
  const auto source = readCircuitFixture("single-pulse.mlir");
  auto invalid = contract;
  invalid.classifiedBinaryReadout = false;
  EXPECT_FALSE(compilePulseSource(source, invalid).has_value());
  EXPECT_FALSE(compilePulseSource(source, contract, -1.0).has_value());
  EXPECT_FALSE(compilePulseSource("module {}", contract).has_value());
}
} // namespace mqss::qrmci::test
